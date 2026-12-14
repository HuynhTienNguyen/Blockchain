"""
Thế giới (World) mà fuzzer tấn công: contract đích + môi trường DeFi + các tác nhân + cách định giá tài sản.

Harness (harnesses.py) chỉ mô tả CÁCH TRIỂN KHAI một contract như file cấu hình của Echidna: tham số constructor,
nạp thanh khoản, người dùng bình thường (nạn nhân) gửi tiền, việc nạn nhân làm được trong lúc fuzz, và cách
nạn nhân rút ra ở cuối. Harness không chứa kiến thức về lỗi; hai bản Vuln/Fixed dùng chung một harness.

Định giá: mỗi token có giá tham chiếu cố định (USD, nhân 1e18) – "giá thị trường thật". Pool AMM chỉ là một nơi
giao dịch: mua/bán lệch giá tham chiếu là lỗ, nên thao túng pool không tự tạo ra "lãi" giả. Lãi/lỗ tính theo giá
CUỐI chuỗi cho cả số dư đầu và cuối (mark-to-market), nên sự kiện giá sập không bị tính thành lỗ của kẻ tấn công.

Kẻ tấn công có ba tài khoản: `attacker` (EOA có vốn, đã approve sẵn), `sybil` (EOA trống, chưa approve gì) và
`agent` (AttackerAgent: gọi lại, nhận callback vay chớp nhoáng).

Oracle chung (không phụ thuộc lỗi) – xem fuzzer.py:
    O1 attacker_profit : tổng giá trị ba tài khoản của kẻ tấn công tăng, trong cùng một block (nguyên tử);
    O2 victim_loss     : nạn nhân làm thủ tục rút ra (victim_exit) mà thu về ít hơn 95% giá trị ban đầu.
    O3 availability    : thao tác hợp lệ được harness khai báo pass ở trạng thái sạch nhưng fail sau chuỗi.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import boa
from eth_utils import keccak, to_checksum_address

from core.compiler import compile_contract
from core.dataset import Dataset
from core.deploy import deploy

E18 = 10**18
MAX_UINT = 2**256 - 1
ETH_PRICE = 2_000 * E18
VICTIM_LOSS_TOLERANCE = 0.05          # nạn nhân được phép mất ≤ 5% (phí swap, phí token, làm tròn)
AGENT_PATH = str(Path(__file__).with_name("AttackerAgent.vy"))


def named_address(name: str) -> str:
    """Địa chỉ cố định theo tên (không phụ thuộc bộ sinh ngẫu nhiên của boa) → chạy lại cho cùng kết quả."""
    return to_checksum_address(keccak(text=f"is355-actor:{name}")[12:])


@dataclass
class Token:
    contract: object
    symbol: str
    price: int                         # USD cho 1e18 đơn vị, nhân 1e18


@dataclass(frozen=True)
class AvailabilityCheck:
    name: str
    target: str
    sender: str
    calldata: bytes
    value: int = 0


@dataclass
class World:
    target: object
    target_path: str
    attacker: str
    agent: object
    victims: list[str]
    tokens: dict[str, Token]
    deployer: str
    amm: object | None = None
    lender: object | None = None
    feed: object | None = None
    extras: list[object] = field(default_factory=list)           # contract khác fuzzer được gọi (support, pool…)
    victim_actions: list[tuple[str, Callable[["World"], None]]] = field(default_factory=list)
    victim_exit: Callable[["World"], None] | None = None
    abis: dict[str, list] = field(default_factory=dict)            # địa chỉ → ABI
    names: dict[str, str] = field(default_factory=dict)            # địa chỉ → tên (để in chuỗi giao dịch)
    amounts: list[int] = field(default_factory=list)               # số lượng "tự nhiên" của harness (tiền gửi…)
    ids: list[int] = field(default_factory=list)                   # mã số tự nhiên (proposal id, order id…)

    actors: dict[str, str] = field(default_factory=dict)          # tên → địa chỉ (attacker, sybil, agent, victim…)
    victim_baseline: dict = field(default_factory=dict)            # số dư ví nạn nhân trước khi gửi vào giao thức
    availability_checks: list[AvailabilityCheck] = field(default_factory=list)
    enable_composed_actions: bool = False

    # ---- định giá (gọi balanceOf ở mức thấp cho nhanh)
    def holdings(self, addrs) -> dict[tuple[str, str], int]:
        out = {}
        for a in addrs:
            for s, t in self.tokens.items():
                out[(a, s)] = _balance_of(t.contract.address, a)
            out[(a, "ETH")] = boa.env.get_balance(a)
        return out

    def price(self, sym: str) -> int:
        return ETH_PRICE if sym == "ETH" else self.tokens[sym].price

    def value(self, holdings: dict[tuple[str, str], int]) -> int:
        return sum(bal * self.price(sym) // E18 for (_, sym), bal in holdings.items())

    @property
    def attacker_accounts(self) -> list[str]:
        return [self.actors["attacker"], self.actors["sybil"], self.actors["agent"]]


_BALANCE_OF = bytes.fromhex("70a08231")


def _balance_of(token: str, who: str) -> int:
    r = boa.env.execute_code(token, data=_BALANCE_OF + bytes(12) + bytes.fromhex(str(who)[2:]), is_modifying=False)
    return int.from_bytes(r.output, "big") if not r.is_error and r.output else 0


class Builder:
    """Công cụ dựng World cho harness: token, AMM, flash lender, oracle, nạn nhân, vốn của kẻ tấn công."""

    ATTACKER_CAPITAL = {"USDC": 1_000_000 * E18, "ETH": 1_000 * E18}     # vốn lớn bằng stablecoin (≈ vốn vay chớp nhoáng)
    AGENT_CAPITAL = {"USDC": 100_000 * E18, "WETH": 50 * E18, "ETH": 100 * E18}

    def __init__(self, target_path: str):
        self.path = str(target_path)
        self.deployer = boa.env.eoa
        self.attacker = named_address("attacker")
        self.victim = named_address("victim")
        self.sybil = named_address("sybil")
        self.tokens: dict[str, Token] = {}
        self.amm = self.lender = self.feed = None
        self.extras: list = []
        self.abis: dict[str, list] = {}
        self.names: dict[str, str] = {self.deployer: "deployer", self.attacker: "attacker", self.victim: "victim",
                                     self.sybil: "sybil"}

    # ---- hạ tầng
    def _track(self, contract, path, name):
        self.abis[str(contract.address)] = compile_contract(path).abi
        self.names[str(contract.address)] = name
        return contract

    def token(self, symbol: str, price: int, fee_on_transfer: bool = False):
        path = Dataset().common_path("FeeERC20" if fee_on_transfer else "ERC20")
        c = self._track(deploy(path, symbol, symbol), path, symbol)
        self.tokens[symbol] = Token(c, symbol, price)
        return c

    @property
    def usdc(self):
        return self.tokens["USDC"].contract if "USDC" in self.tokens else self.token("USDC", E18)

    @property
    def weth(self):
        return self.tokens["WETH"].contract if "WETH" in self.tokens else self.token("WETH", ETH_PRICE)

    def with_amm(self, weth_amount: int = 100 * E18, usdc_amount: int = 200_000 * E18):
        path = Dataset().common_path("MiniAMM")
        weth, usdc = self.weth, self.usdc
        self.amm = self._track(deploy(path, weth.address, usdc.address), path, "amm")
        weth.mint(self.deployer, weth_amount)
        usdc.mint(self.deployer, usdc_amount)
        weth.approve(self.amm.address, MAX_UINT)
        usdc.approve(self.amm.address, MAX_UINT)
        self.amm.addLiquidity(weth_amount, usdc_amount)
        return self.amm

    def with_lender(self, liquidity: int = 1_000_000 * E18):
        path = Dataset().common_path("FlashLender")
        self.lender = self._track(deploy(path, self.usdc.address), path, "lender")
        self.usdc.mint(self.lender.address, liquidity)
        return self.lender

    def with_feed(self, price_8dec: int = 2_000 * 10**8):
        path = Dataset().common_path("MockPriceFeed")
        self.feed = self._track(deploy(path, price_8dec), path, "feed")
        return self.feed

    def deploy_extra(self, path, *args, name=None):
        c = deploy(path, *args)
        self._track(c, path, name or Path(path).stem)
        self.extras.append(c)
        return c

    def deploy_target(self, *args, value: int = 0):
        if value:
            boa.env.set_balance(self.deployer, boa.env.get_balance(self.deployer) + value)
        c = deploy(self.path, *args, value=value)
        return self._track(c, self.path, "target")

    # ---- tác nhân
    def fund(self, who: str, amounts: dict[str, int]):
        for sym, amt in amounts.items():
            if sym == "ETH":
                boa.env.set_balance(who, boa.env.get_balance(who) + amt)
            elif sym in self.tokens:
                self.tokens[sym].contract.mint(who, amt)

    def as_victim(self, fn: Callable[[], None]):
        with boa.env.prank(self.victim):
            fn()

    def build(self, target, *, victim_funds: dict[str, int] | None = None, setup_victim=None,
              victim_actions=(), victim_exit=None, amounts=(), ids=(), approve_extra=(),
              availability_checks=(), enable_composed_actions=False) -> World:
        """Hoàn tất: cấp vốn, tạo agent, approve token cho contract đích / AMM / lender, chạy bước gửi tiền của nạn nhân."""
        self.fund(self.attacker, {k: v for k, v in self.ATTACKER_CAPITAL.items() if k == "ETH" or k in self.tokens})
        with boa.env.prank(self.attacker):
            agent = deploy(AGENT_PATH)
        self.abis[str(agent.address)] = compile_contract(AGENT_PATH).abi
        self.names[str(agent.address)] = "agent"
        self.fund(str(agent.address), {k: v for k, v in self.AGENT_CAPITAL.items() if k == "ETH" or k in self.tokens})
        spenders = [target.address] + [c.address for c in (self.amm, self.lender) if c is not None] \
            + [c.address for c in self.extras] + list(approve_extra)
        for t in self.tokens.values():
            for spender in spenders:
                with boa.env.prank(self.attacker):
                    t.contract.approve(spender, MAX_UINT)
                with boa.env.prank(self.victim):
                    t.contract.approve(spender, MAX_UINT)
                boa.env.execute_code(agent.address, sender=self.attacker,
                                     data=agent.act.prepare_calldata(
                                         t.contract.address, t.contract.approve.prepare_calldata(spender, MAX_UINT), 0))
        world = World(target=target, target_path=self.path, attacker=self.attacker, agent=agent,
                      victims=[self.victim], tokens=self.tokens, deployer=self.deployer, amm=self.amm,
                      lender=self.lender, feed=self.feed, extras=self.extras, victim_actions=list(victim_actions),
                      victim_exit=victim_exit, abis=self.abis, names=self.names, amounts=list(amounts), ids=list(ids),
                      actors={"attacker": self.attacker, "sybil": self.sybil, "agent": str(agent.address),
                              "victim": self.victim, "deployer": self.deployer},
                      availability_checks=list(availability_checks),
                      enable_composed_actions=enable_composed_actions)
        if victim_funds:
            self.fund(self.victim, victim_funds)
        world.victim_baseline = world.holdings(world.victims)         # ví nạn nhân TRƯỚC khi gửi vào giao thức
        if setup_victim:
            with boa.env.prank(self.victim):
                setup_victim(world)
        return world
