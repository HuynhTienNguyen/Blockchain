"""
Harness triển khai cho từng cặp dev (khoá cặp `<nhóm>/<Tên><đuôi>`), dùng chung cho bản Vuln_ và Fixed_.

Một harness trả lời: triển khai contract với tham số nào, ai nạp thanh khoản, người dùng bình thường (nạn nhân)
gửi gì, trong lúc fuzz nạn nhân có thể làm gì (victim_actions), và cuối cùng nạn nhân rút ra thế nào
(victim_exit). Harness KHÔNG mô tả cách tấn công và không có bất biến riêng cho từng lỗi.

    from core.dynamic.harnesses import build_world
    world = build_world("dataset/dev/access/Vuln_Treasury.vy")
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import boa

from core.dataset import Dataset, pair_key
from core.dynamic.world import E18, ETH_PRICE, MAX_UINT, Builder, World

HARNESSES: dict[str, Callable[[Builder], World]] = {}
DAY = 86_400


def harness(*keys: str):
    def wrap(fn):
        for k in keys:
            HARNESSES[k] = fn
        return fn
    return wrap


def _safe(fn):
    """Thủ tục rút ra của nạn nhân: một bước hỏng (revert) thì bỏ qua – phần tiền kẹt lại được tính là thiệt hại."""
    def run(world):
        try:
            fn(world)
        except Exception:   # noqa: BLE001  (revert của contract đích)
            pass
    return run


# ---------------------------------------------------------------- access
@harness("access/Treasury.vy", "access/Treasury.sol")
def treasury(b: Builder) -> World:
    usdc = b.usdc
    t = b.deploy_target(usdc.address)
    b.victim = b.deployer                                     # quỹ thuộc về owner (deployer)

    def setup(w):
        usdc.transfer(t.address, 100_000 * E18)

    def exit_(w):
        with boa.env.prank(b.deployer):
            t.withdrawAll(b.deployer)
    return b.build(t, victim_funds={"USDC": 100_000 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[100_000 * E18])


# ---------------------------------------------------------------- inflation / rounding
@harness("inflation/Vault.vy")
def vault(b: Builder) -> World:
    usdc = b.usdc
    v = b.deploy_target(usdc.address)

    def deposit(w):
        with boa.env.prank(b.victim):
            v.deposit(10_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            v.redeem(v.balanceOf(b.victim))
    return b.build(v, victim_funds={"USDC": 10_000 * E18}, victim_actions=[("victim_deposit", deposit)],
                   victim_exit=_safe(exit_), amounts=[10_000 * E18])


@harness("rounding/RoundingVault.vy")
def rounding_vault(b: Builder) -> World:
    usdc = b.usdc
    v = b.deploy_target(usdc.address)
    b.victim = b.deployer

    def setup(w):
        v.deposit(1_000 * E18)
        v.harvest(2_000 * E18)                                # lợi nhuận của kho → 1 cổ phần = 3 tài sản

    def exit_(w):
        with boa.env.prank(b.deployer):
            v.withdraw(v.balanceOf(b.deployer) * v.totalAssets() // v.totalSupply())
    with boa.env.prank(b.deployer):
        usdc.approve(v.address, MAX_UINT)
    return b.build(v, victim_funds={"USDC": 3_000 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[1_000 * E18, 3_000 * E18])


# ---------------------------------------------------------------- oracle
@harness("oracle/SpotLending.vy")
def spot_lending(b: Builder) -> World:
    weth, usdc = b.weth, b.usdc
    b.with_amm()
    t = b.deploy_target(weth.address, usdc.address, b.amm.address)
    usdc.mint(t.address, 500_000 * E18)                       # thanh khoản cho vay của giao thức
    return b.build(t, amounts=[500_000 * E18])


@harness("oracle/FeedLending.vy")
def feed_lending(b: Builder) -> World:
    weth, usdc = b.weth, b.usdc
    b.with_feed()
    t = b.deploy_target(weth.address, usdc.address, b.feed.address)
    usdc.mint(t.address, 500_000 * E18)
    return b.build(t, amounts=[500_000 * E18])


# ---------------------------------------------------------------- flashloan
@harness("flashloan/RewardPool.vy")
def reward_pool(b: Builder) -> World:
    usdc = b.usdc
    b.with_lender()
    p = b.deploy_target(usdc.address)
    usdc.mint(b.deployer, 10_000 * E18)
    usdc.approve(p.address, MAX_UINT)
    p.fundRewards(10_000 * E18)                               # nhà tài trợ nạp quỹ thưởng

    def setup(w):
        p.deposit(10_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            boa.env.time_travel(blocks=1)
            try:
                p.claim()
            except Exception:   # noqa: BLE001
                pass
            p.withdraw(p.stake(b.victim))
    return b.build(p, victim_funds={"USDC": 10_000 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[10_000 * E18])


# ---------------------------------------------------------------- reentrancy
@harness("reentrancy/EthVault.vy")
def eth_vault(b: Builder) -> World:
    usdc = b.usdc
    vault = b.deploy_target()
    lender = b.deploy_extra(Dataset().contract_path("reentrancy", "VaultLender.vy"), usdc.address, vault.address,
                            name="VaultLender")
    vault.setLender(lender.address)
    usdc.mint(lender.address, 100_000 * E18)

    def setup(w):
        vault.deposit(value=5 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            vault.withdraw(vault.balanceOf(b.victim))
    return b.build(vault, victim_funds={"ETH": 5 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[5 * E18, 100_000 * E18])


@harness("reentrancy/Bank.vy")
def bank(b: Builder) -> World:
    bank_ = b.deploy_target()

    def setup(w):
        bank_.deposit(value=5 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            bank_.withdraw(bank_.balances(b.victim))
    return b.build(bank_, victim_funds={"ETH": 5 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[5 * E18])


# ---------------------------------------------------------------- governance
@harness("governance/Governor.vy")
def governor(b: Builder) -> World:
    usdc = b.usdc
    gov = b.token("GOV", 0)                                   # token quản trị: không tính vào lãi
    dao = b.deploy_target(gov.address, usdc.address)
    usdc.mint(dao.address, 100_000 * E18)                     # quỹ DAO
    gov.mint(b.deployer, 700 * E18)                           # đa số không tham gia bỏ phiếu
    gov.mint(b.attacker, 300 * E18)
    return b.build(dao, amounts=[300 * E18, 100_000 * E18], ids=[0, 1])


@harness("governance/Council.vy")
def council(b: Builder) -> World:
    usdc = b.usdc
    from core.dynamic.world import named_address
    members = [b.deployer, named_address("member1"), named_address("member2")]
    c = b.deploy_target(usdc.address, members, 2)
    usdc.mint(c.address, 100_000 * E18)
    return b.build(c, amounts=[100_000 * E18], ids=[0, 1])


# ---------------------------------------------------------------- unchecked
@harness("unchecked/TokenVault.sol")
def token_vault(b: Builder) -> World:
    usdc = b.usdc
    v = b.deploy_target(usdc.address)

    def setup(w):
        v.deposit(10_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            v.withdraw(v.balanceOf(b.victim))
    return b.build(v, victim_funds={"USDC": 10_000 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[10_000 * E18])


@harness("unchecked/Exchange.vy")
def exchange(b: Builder) -> World:
    weth, usdc = b.weth, b.usdc
    ex = b.deploy_target(weth.address, usdc.address)
    weth.mint(ex.address, 10 * E18)                           # hàng của chủ quầy
    return b.build(ex, amounts=[10 * E18])


# ---------------------------------------------------------------- slippage
@harness("slippage/Zapper.vy")
def zapper(b: Builder) -> World:
    weth, usdc = b.weth, b.usdc
    b.with_amm()
    z = b.deploy_target(b.amm.address, usdc.address, weth.address)
    amount = 20_000 * E18                                     # lệnh lớn của một người dùng bình thường (10% pool)
    min_out = b.amm.getAmountOut(usdc.address, amount) * 99 // 100   # báo giá lúc nạn nhân gửi lệnh, trượt giá 1%

    def zap(w):
        with boa.env.prank(b.victim):
            z.zap(amount, min_out)
    return b.build(z, victim_funds={"USDC": amount}, victim_actions=[("victim_zap", zap)], amounts=[amount])


# ---------------------------------------------------------------- state
@harness("state/SelfTransferBank.sol")
def self_transfer_bank(b: Builder) -> World:
    usdc = b.usdc
    bank_ = b.deploy_target(usdc.address)

    def setup(w):
        bank_.deposit(10_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            bank_.withdraw(bank_.balanceOf(b.victim))
    return b.build(bank_, victim_funds={"USDC": 10_000 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[10_000 * E18])


@harness("state/Escrow.sol")
def escrow(b: Builder) -> World:
    usdc = b.usdc
    e = b.deploy_target(usdc.address)
    order_id = 1

    def open_order(w):
        with boa.env.prank(b.victim):
            e.open(order_id, 5_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            if e.orderOf(order_id)[0] == b.victim:
                e.withdrawTo(order_id, b.victim)
    return b.build(e, victim_funds={"USDC": 5_000 * E18}, victim_actions=[("victim_open", open_order)],
                   victim_exit=_safe(exit_), amounts=[5_000 * E18], ids=[0, 1, 2])


# ---------------------------------------------------------------- arith
@harness("arith/TimeLock.sol")
def time_lock(b: Builder) -> World:
    tl = b.deploy_target()

    def setup(w):
        tl.deposit(value=E18)

    def exit_(w):
        boa.env.time_travel(seconds=8 * DAY)                  # chờ hết khoá rồi rút
        with boa.env.prank(b.victim):
            tl.withdraw()
    return b.build(tl, victim_funds={"ETH": E18}, setup_victim=setup, victim_exit=_safe(exit_), amounts=[E18])


@harness("arith/CreditLine.sol")
def credit_line(b: Builder) -> World:
    weth, usdc = b.weth, b.usdc
    cl = b.deploy_target(weth.address, usdc.address)
    usdc.mint(cl.address, 100_000 * E18)
    return b.build(cl, amounts=[100_000 * E18, 10 * E18])


# ---------------------------------------------------------------- composability
@harness("composability/FeeVault.vy")
def fee_vault(b: Builder) -> World:
    fee = b.token("FEE", E18, fee_on_transfer=True)
    v = b.deploy_target(fee.address)

    def setup(w):
        v.deposit(10_000 * E18)

    def exit_(w):
        with boa.env.prank(b.victim):
            v.withdraw(v.balanceOf(b.victim))
    b.fund(b.attacker, {"FEE": 100_000 * E18})
    return b.build(v, victim_funds={"FEE": 10_000 * E18}, setup_victim=setup, victim_exit=_safe(exit_),
                   amounts=[10_000 * E18])


@harness("composability/Leverage.vy")
def leverage(b: Builder) -> World:
    usdc = b.usdc
    b.with_lender()
    s = b.deploy_target(usdc.address, b.lender.address)
    usdc.mint(s.address, 50_000 * E18)                        # vốn của chiến lược (thuộc owner)
    return b.build(s, amounts=[50_000 * E18])


# ---------------------------------------------------------------- API
def build_world(path: str | Path) -> World:
    """Dựng World cho một file dev (Vuln_ hoặc Fixed_) theo harness của cặp."""
    path = Path(path)
    name = path.stem
    key = pair_key(f"{path.parent.name}/{name}{path.suffix}")
    if key not in HARNESSES:
        raise KeyError(f"chưa có harness cho {key}")
    return HARNESSES[key](Builder(path))


__all__ = ["HARNESSES", "build_world", "E18", "ETH_PRICE"]
