"""
Fuzzer chuỗi giao dịch có agent tấn công + oracle chung (không phụ thuộc lỗi).

Mỗi lần thử: chạy một chuỗi ≤ MAX_LEN hành động trong boa.env.anchor() (trạng thái được hoàn tác sau đó), rồi kiểm tra:
    O1 attacker_profit : tổng giá trị 3 tài khoản kẻ tấn công (attacker, sybil, agent) tăng, tính theo giá cuối chuỗi,
                         và chuỗi KHÔNG tua thời gian (lãi trong cùng block = nguyên tử, kiểu tấn công vay chớp nhoáng).
                         Lãi có tua thời gian được ghi riêng (o1_time) vì có thể là lợi suất hợp lệ (staking…).
    O2 victim_loss     : sau chuỗi, nạn nhân chạy victim_exit mà thu về < 95% giá trị ví ban đầu (bị lấy tiền / kẹt tiền).
    O3 availability    : một thao tác hợp lệ được World khai báo thành công trước chuỗi nhưng thất bại sau chuỗi.

Hành động (xem gen_action):
    call     gọi hàm không-view của contract đích / contract phụ / token / flash lender, từ attacker, sybil hoặc agent
    reenter  agent gọi một hàm; khi nhận ETH thì gọi lại một hàm khác (hoặc chính nó) tối đa k lần
    flash    agent vay chớp nhoáng từ lender, trong callback chạy 1–3 lời gọi rồi trả nợ
    swap     đổi token trên AMM (thao túng giá)        transfer  chuyển token/ETH (tặng thẳng cho contract, chuyển nội bộ)
    approve  sybil approve token                       time      tua thời gian      crash  oracle ngừng cập nhật + giá sập
    victim   nạn nhân làm thao tác bình thường (gửi tiền, zap…) do harness mô tả

Tham số được lưu dưới dạng ĐẶC TẢ, tính ra giá trị lúc chạy (hằng số, số dư của bên gọi, giá trị view của contract
đích cho bên gọi…) như từ điển giá trị của Echidna. Corpus giữ chuỗi mở độ phủ mới (cặp hàm/thành công) hoặc tăng
lãi/thiệt hại; vòng lặp đột biến các chuỗi đó.
"""
from __future__ import annotations

import json
import random
import time
from contextlib import nullcontext
from dataclasses import asdict, dataclass, field
from pathlib import Path

import boa
from eth_abi import decode, encode
from eth_utils import function_signature_to_4byte_selector as selector

from core.dynamic.world import E18, MAX_UINT, VICTIM_LOSS_TOLERANCE, World

MAX_LEN = 10
CORPUS_MAX = 300
DAY = 86_400
TIME_STEPS = [12, 3_600, DAY, 3 * DAY + 1, 8 * DAY, 30 * DAY]
CONSTS = [0, 1, 2, 3, 100, E18, 10 * E18, 100 * E18, 1_000 * E18, 10_000 * E18, 100_000 * E18, 1_000_000 * E18,
          2**64, 2**64 + 1, 2**128, MAX_UINT // 2, MAX_UINT]
ETH_VALUES = [1, E18, 5 * E18, 10 * E18, 50 * E18]
CALLERS = ["attacker", "sybil", "agent"]

SEL_ACT = selector("act(address,bytes,uint256)")
SEL_QUEUE = selector("setQueue((address,bytes,uint256)[])")
SEL_REENTRY = selector("setReentry(address,bytes,uint256)")
SEL_REENTRY_OK = selector("reentryOk()")
SEL_QUEUE_OK = selector("queueOk()")
SEL_TRANSFER = selector("transfer(address,uint256)")
SEL_APPROVE = selector("approve(address,uint256)")
SEL_SWAP = selector("swap(address,uint256,uint256)")
SEL_FLASH = selector("flashLoan(address,uint256,bytes)")
ZERO = "0x" + "00" * 20


# ------------------------------------------------------------------ ABI
@dataclass(frozen=True)
class Fn:
    to: str               # tên contract trong world (target, lender, VaultLender…)
    addr: str
    name: str
    inputs: tuple[str, ...]
    payable: bool
    input_names: tuple[str, ...] = ()

    @property
    def sig(self):
        return f"{self.name}({','.join(self.inputs)})"

    @property
    def sel(self):
        return selector(self.sig)


def _supported(t: str) -> bool:
    if t.endswith("[]"):
        base = t[:-2]
        return base.startswith(("uint", "int")) and "[" not in base
    return t in ("address", "bool", "bytes") or (t.startswith(("uint", "int")) and "[" not in t)


def _canonical(inp: dict) -> str:
    return inp["type"]


@dataclass(frozen=True)
class View:
    addr: str
    name: str
    takes_address: bool

    @property
    def sel(self):
        return selector(f"{self.name}({'address' if self.takes_address else ''})")


def fuzz_surface(
    world: World, *, include_tokens: bool = False, include_composed: bool = False
) -> tuple[list[Fn], list[View]]:
    """Hàm được fuzz (không-view) và hàm view trả uint (nguồn giá trị động) của contract đích + phụ + lender."""
    contracts = [world.target] + list(world.extras) + ([world.lender] if world.lender is not None else [])
    if include_tokens:
        contracts.extend(token.contract for token in world.tokens.values())
    fns, views = [], []
    for c in contracts:
        addr = str(c.address)
        for f in world.abis[addr]:
            if f.get("type") != "function":
                continue
            types = tuple(_canonical(i) for i in f["inputs"])
            mut = f.get("stateMutability", "nonpayable")
            if mut in ("view", "pure"):
                outs = [o["type"] for o in f.get("outputs", [])]
                if outs and outs[0].startswith("uint") and types in ((), ("address",)):
                    views.append(View(addr, f["name"], types == ("address",)))
                continue
            if all(_supported(t) for t in types) and (
                include_composed or all("[" not in t for t in types)
            ):
                fns.append(Fn(world.names[addr], addr, f["name"], types, mut == "payable",
                              tuple(i.get("name", "") for i in f["inputs"])))
    return fns, views


# ------------------------------------------------------------------ đặc tả giá trị
class Ctx:
    """Môi trường tính đặc tả: world, bên gọi hiện tại, số tiền vay chớp nhoáng (nếu trong callback)."""

    def __init__(self, world: World):
        self.w = world
        self.names = dict(world.actors)
        self.names.update({"target": str(world.target.address), "zero": ZERO})
        for sym, t in world.tokens.items():
            self.names[sym] = str(t.contract.address)
        for k in ("amm", "lender", "feed"):
            c = getattr(world, k)
            if c is not None:
                self.names[k] = str(c.address)
        for c in world.extras:
            self.names[world.names[str(c.address)]] = str(c.address)
        self.caller = world.actors["attacker"]
        self.loan = 0
        self.last: dict[str, int] = {}          # bên gọi → số lượng của lời gọi thành công gần nhất ("prev")
        self.used: list[int] = []               # các số lượng của lời gọi đang dựng

    def addr(self, name):
        return self.caller if name == "self" else self.names[name]

    def uint(self, spec) -> int:
        kind = spec[0]
        if kind == "c":
            return spec[1]
        if kind == "loan":
            return self.loan
        if kind == "prev":
            return self.last.get(self.caller, 0)
        if kind == "bal":
            _, sym, who = spec
            a = self.addr(who)
            if sym == "ETH":
                return boa.env.get_balance(a)
            from core.dynamic.world import _balance_of
            return _balance_of(self.names[sym], a)
        if kind == "view":
            _, addr, sel, who = spec
            data = sel + (encode(["address"], [self.addr(who)]) if who else b"")
            r = boa.env.execute_code(addr, data=data, is_modifying=False)
            return int.from_bytes(r.output[:32], "big") if not r.is_error and len(r.output) >= 32 else 0
        if kind == "frac":
            return self.uint(spec[1]) * spec[2] // spec[3]
        raise ValueError(spec)

    def value(self, t: str, spec):
        if t == "address":
            return self.addr(spec[1])
        if t == "bool":
            return spec[1]
        if t == "bytes":
            if spec[0] == "raw":
                return spec[1]
            if spec[0] == "calldata":
                return self.calldata(spec[1], spec[2])
            _, aspec, uspec = spec                                   # ("enc", địa chỉ, số lượng)
            return encode(["address", "uint256"], [self.addr(aspec), self.uint(uspec)])
        if t.endswith("[]"):
            return [self.value(t[:-2], item) for item in spec[1]]
        v = self.uint(spec)
        bits = int(t[4:] or 256) if t.startswith("uint") else int(t[3:] or 256)
        v %= 2**bits
        if t.startswith("int") and v >= 2 ** (bits - 1):
            v -= 2**bits
        return v

    def calldata(self, fn: Fn, args) -> bytes:
        vals = [self.value(t, s) for t, s in zip(fn.inputs, args)]
        self.used = [
            v for t, v in zip(fn.inputs, vals)
            if t.startswith("uint") and not t.endswith("[]") and v > 3
        ]
        return fn.sel + encode(list(fn.inputs), vals)


# ------------------------------------------------------------------ sinh hành động
class Generator:
    def __init__(self, world: World, rng: random.Random):
        self.w, self.rng = world, rng
        self.fns, self.views = fuzz_surface(
            world,
            include_tokens=world.enable_composed_actions,
            include_composed=world.enable_composed_actions,
        )
        self.ctx = Ctx(world)
        self.nested_fns = [
            fn for fn in self.fns
            if all(t != "bytes" and not t.endswith("[]") for t in fn.inputs)
        ] if world.enable_composed_actions else []
        self.callback_fns = [
            fn for fn in self.fns
            if fn.to not in world.tokens and fn.name.casefold() == "flashloan"
        ] if world.enable_composed_actions else []
        harness = list(world.amounts) + [a // 2 for a in world.amounts] + [a // 10 for a in world.amounts]
        self.const_uints = [("c", v) for v in CONSTS + harness + list(world.ids)]
        syms = list(world.tokens) + ["ETH"]
        self.dyn_uints = [("bal", s, w) for s in syms for w in ("self", "target")]
        for v in self.views:
            for who in (("self", "victim") if v.takes_address else (None,)):
                self.dyn_uints.append(("view", v.addr, v.sel, who))
        self.addr_names = ["self", "attacker", "sybil", "agent", "victim", "deployer", "target", "zero"] + \
            [n for n in self.ctx.names if n not in ("attacker", "sybil", "agent", "victim", "deployer", "target", "zero")]

    # -- tham số
    def uint_spec(self, in_flash=False):
        r = self.rng.random()
        if in_flash and r < 0.25:
            return ("loan",)
        if r > 0.88:
            return ("prev",)
        if r < 0.55 and self.dyn_uints:
            spec = self.rng.choice(self.dyn_uints)
            return ("frac", spec, 1, 2) if self.rng.random() < 0.1 else spec
        return self.rng.choice(self.const_uints)

    def arg_spec(self, t, in_flash=False):
        if t == "address":
            return ("a", self.rng.choice(self.addr_names[:4] * 2 + self.addr_names))
        if t == "bool":
            return ("b", self.rng.random() < 0.5)
        if t == "bytes":
            if self.rng.random() < 0.3:
                return ("raw", b"")
            return ("enc", self.rng.choice(["attacker", "sybil", "agent"]), self.uint_spec(in_flash))
        if t.endswith("[]"):
            base = t[:-2]
            if base.startswith("uint") and self.w.ids and self.rng.random() < 0.3:
                values = list(self.w.ids)
            else:
                values = [self.rng.choice(CONSTS[:8]) for _ in range(self.rng.randint(1, 3))]
            return ("array", [("c", value) for value in values])
        return self.uint_spec(in_flash)

    def eth_spec(self, fn: Fn, in_flash=False):
        if not fn.payable:
            return ("c", 0)
        if in_flash and self.w.enable_composed_actions and self.rng.random() < 0.5:
            return ("loan",)
        return ("c", self.rng.choice(ETH_VALUES + [a for a in self.w.amounts if a <= 100 * E18]))

    def compose_call_args(self, fn: Fn, args: list, in_flash=False) -> list:
        if not self.w.enable_composed_actions:
            return args
        for i, t in enumerate(fn.inputs):
            if t != "bytes" or not self.nested_fns or self.rng.random() >= 0.65:
                continue
            nested_fn = self.rng.choice(self.nested_fns)
            nested_args = []
            for idx, arg_type in enumerate(nested_fn.inputs):
                input_name = nested_fn.input_names[idx].lower() if idx < len(nested_fn.input_names) else ""
                if arg_type == "address" and any(word in input_name for word in ("spender", "recipient", "receiver", "owner")):
                    nested_args.append(("a", "attacker"))
                else:
                    nested_args.append(self.arg_spec(arg_type, in_flash))
            args[i] = ("calldata", nested_fn, nested_args)
            outer_names = fn.input_names
            target_idx = next(
                (idx for idx, arg_type in enumerate(fn.inputs)
                 if arg_type == "address" and idx != i and idx < len(outer_names)
                 and any(word in outer_names[idx].lower() for word in ("target", "contract"))),
                None,
            )
            if target_idx is not None:
                args[target_idx] = ("a", nested_fn.to)
        return args

    def call_spec(self, in_flash=False, fn: Fn | None = None):
        chosen = fn or self.rng.choice(self.fns)
        args = self.compose_call_args(
            chosen, [self.arg_spec(t, in_flash) for t in chosen.inputs], in_flash
        )
        return {"fn": chosen, "args": args, "value": self.eth_spec(chosen, in_flash)}

    def callback_action(self):
        fn = self.rng.choice(self.callback_fns)
        call = self.call_spec(fn=fn)
        amount = self.uint_spec()
        amount_index = None
        for idx, arg_type in enumerate(fn.inputs):
            input_name = fn.input_names[idx].lower() if idx < len(fn.input_names) else ""
            if arg_type == "address" and any(word in input_name for word in ("receiver", "borrower", "recipient")):
                call["args"][idx] = ("a", "agent")
            elif arg_type.startswith("uint") and amount_index is None:
                amount_index = idx
                if "amount" in input_name or "value" in input_name:
                    call["args"][idx] = amount
        if amount_index is not None and call["args"][amount_index] != amount:
            call["args"][amount_index] = amount
        return {
            "k": "callback",
            "call": call,
            "amount": amount,
            "queue": [self.action(in_flash=True) for _ in range(self.rng.randint(1, 3))],
        }

    # -- hành động
    def action(self, in_flash=False, caller_hint=None):
        w, rng = self.w, self.rng
        menu = [("call", 40)]
        if not in_flash:
            menu += [("reenter", 8), ("time", 5)] + ([("approve", 3)] if w.tokens else [])
            if w.lender is not None:
                menu.append(("flash", 6))
            if w.enable_composed_actions and self.callback_fns:
                menu.append(("callback", 5))
            if w.feed is not None:
                menu.append(("crash", 3))
            if w.victim_actions:
                menu.append(("victim", 6))
        if w.amm is not None and w.tokens:
            menu.append(("swap", 8))
        menu.append(("transfer", 8))
        kind = rng.choices([m[0] for m in menu], [m[1] for m in menu])[0]
        caller = "agent" if in_flash else (caller_hint if caller_hint and rng.random() < 0.7 else rng.choice(CALLERS))
        if kind == "call":
            return {"k": "call", "by": caller, **self.call_spec(in_flash)}
        if kind == "reenter":
            outer = self.call_spec()
            inner = outer if rng.random() < 0.5 else self.call_spec()
            return {"k": "reenter", "outer": outer, "inner": {**inner, "value": ("c", 0)},
                    "times": rng.choice([1, 2, 3, 5])}
        if kind == "flash":
            return {"k": "flash", "amount": self.uint_spec(),
                    "queue": [self.action(in_flash=True) for _ in range(rng.randint(1, 3))]}
        if kind == "callback":
            return self.callback_action()
        if kind == "swap":
            return {"k": "swap", "by": caller, "token": rng.choice(list(w.tokens)), "amount": self.uint_spec(in_flash)}
        if kind == "transfer":
            sym = rng.choice(list(w.tokens) + ["ETH"])
            to = rng.choice(["target", "target", "attacker", "sybil", "agent"])
            return {"k": "transfer", "by": caller, "token": sym, "to": to, "amount": self.uint_spec(in_flash)}
        if kind == "approve":
            return {"k": "approve", "token": rng.choice(list(w.tokens)),
                    "spender": rng.choice([n for n in ("target", "amm", "lender") if n in self.ctx.names] +
                                          [w.names[str(c.address)] for c in w.extras])}
        if kind == "time":
            return {"k": "time", "seconds": rng.choice(TIME_STEPS)}
        if kind == "crash":
            return {"k": "crash"}
        return {"k": "victim", "i": rng.randrange(len(w.victim_actions))}

    def sequence(self):
        seq = []
        for _ in range(self.rng.randint(1, MAX_LEN // 2)):
            seq.append(self.action(caller_hint=_caller(seq[-1]) if seq else None))
        return seq

    def mutate(self, seq, corpus):
        rng = self.rng
        seq = list(seq)
        op = rng.choice(["insert", "insert", "delete", "replace", "args", "args", "splice", "dup"])
        if op == "insert" and len(seq) < MAX_LEN:
            i = rng.randint(0, len(seq))
            seq.insert(i, self.action(caller_hint=_caller(seq[i - 1]) if i else None))
        elif op == "delete" and len(seq) > 1:
            seq.pop(rng.randrange(len(seq)))
        elif op == "replace":
            i = rng.randrange(len(seq))
            seq[i] = self.action(caller_hint=_caller(seq[i]))
        elif op == "args":
            i = rng.randrange(len(seq))
            a = dict(seq[i])
            if a["k"] == "call":
                a["args"] = [self.arg_spec(t) for t in a["fn"].inputs]
                a["value"] = self.eth_spec(a["fn"])
                if rng.random() < 0.3:
                    a["by"] = rng.choice(CALLERS)
            elif a["k"] in ("swap", "transfer"):
                a["amount"] = self.uint_spec()
            elif a["k"] == "flash":
                a["amount"] = self.uint_spec()
            elif a["k"] == "reenter":
                a["times"] = rng.choice([1, 2, 3, 5])
            seq[i] = a
        elif op == "splice" and corpus:
            other = rng.choice(corpus)
            seq = (seq[: rng.randint(0, len(seq))] + other[rng.randint(0, len(other)):])[:MAX_LEN] or seq
        elif op == "dup" and len(seq) < MAX_LEN:
            i = rng.randrange(len(seq))
            seq.insert(i, seq[i])
        return seq


# ------------------------------------------------------------------ thực thi
@dataclass
class RunResult:
    profit: int = 0
    time_passed: bool = False
    victim_loss: int = 0
    victim_base: int = 0
    o1: bool = False
    o1_time: bool = False
    o2: bool = False
    o3: bool = False
    availability_before: dict[str, bool] = field(default_factory=dict)
    availability_after: dict[str, bool] = field(default_factory=dict)
    availability_failures: list[str] = field(default_factory=list)
    txs: int = 0
    cov: set = field(default_factory=set)
    trace: list[str] = field(default_factory=list)


class Executor:
    def __init__(self, world: World, ctx: Ctx):
        self.w, self.ctx = world, ctx
        self.prev_fn: dict[str, str] = {}
        self.agent = world.actors["agent"]
        self.attacker = world.actors["attacker"]

    def _exec(self, to, sender, data=b"", value=0):
        if value and boa.env.get_balance(sender) < value:          # py-evm ném InsufficientFunds thay vì revert
            return False
        try:
            r = boa.env.execute_code(to, sender=sender, data=data, value=value)
        except Exception:   # noqa: BLE001  (lỗi mức EVM khác: coi như giao dịch hỏng)
            return False
        return not r.is_error

    def _as(self, by, to, data, value=0):
        """Gửi lời gọi từ attacker / sybil (EOA) hoặc qua agent.act."""
        if by == "agent":
            return self._exec(self.agent, self.attacker, SEL_ACT + encode(["address", "bytes", "uint256"],
                                                                             [to, data, value]))
        return self._exec(to, self.ctx.names[by], data, value)

    def _view(self, to, sel):
        r = boa.env.execute_code(to, data=sel, is_modifying=False)
        return int.from_bytes(r.output[:32], "big") if not r.is_error and r.output else 0

    def _call_parts(self, c, by):
        self.ctx.caller = self.ctx.names[by]
        return c["fn"], self.ctx.calldata(c["fn"], c["args"]), self.ctx.uint(c["value"])

    def describe(self, a) -> str:
        k = a["k"]
        if k == "call":
            return f"{a['by']}: {a['fn'].to}.{a['fn'].name}({', '.join(map(_fmt, a['args']))})" + \
                (f" value={_fmt(a['value'])}" if a["value"] != ("c", 0) else "")
        if k == "reenter":
            o, i = a["outer"], a["inner"]
            return (f"agent: {o['fn'].to}.{o['fn'].name}({', '.join(map(_fmt, o['args']))})"
                    + (f" value={_fmt(o['value'])}" if o["value"] != ("c", 0) else "")
                    + f"  ⟲ khi nhận ETH gọi lại {i['fn'].to}.{i['fn'].name}({', '.join(map(_fmt, i['args']))}) ×{a['times']}")
        if k == "flash":
            return f"agent vay chớp nhoáng {_fmt(a['amount'])}: [" + "; ".join(self.describe(q) for q in a["queue"]) + "]"
        if k == "callback":
            call = a["call"]
            return (f"agent gọi callback qua {call['fn'].to}.{call['fn'].name}"
                    f"({_fmt(a['amount'])}): [" + "; ".join(self.describe(q) for q in a["queue"]) + "]")
        if k == "swap":
            return f"{a['by']}: amm.swap({a['token']}, {_fmt(a['amount'])})"
        if k == "transfer":
            return f"{a['by']}: chuyển {_fmt(a['amount'])} {a['token']} → {a['to']}"
        if k == "approve":
            return f"sybil: {a['token']}.approve({a['spender']}, MAX)"
        if k == "time":
            return f"tua thời gian {a['seconds']} giây"
        if k == "crash":
            return "oracle ngừng cập nhật, 1 ngày sau giá WETH giảm 50%"
        return f"nạn nhân: {self.w.victim_actions[a['i']][0]}"

    def step(self, a, res: RunResult):
        k, ctx, w = a["k"], self.ctx, self.w
        if k == "call":
            fn, data, value = self._call_parts(a, a["by"])
            ok = self._as(a["by"], fn.addr, data, value)
            prev = self.prev_fn.get(a["by"])
            res.cov.add((fn.addr, fn.name, a["by"], ok))
            res.cov.add(("edge", prev, fn.name, a["by"], ok))                 # cặp (hàm trước → hàm này) cùng bên gọi
            if ok:
                self.prev_fn[a["by"]] = fn.name
                if ctx.used:
                    ctx.last[ctx.caller] = ctx.used[0]
            res.txs += 1
        elif k == "reenter":
            fn_i, data_i, _ = self._call_parts(a["inner"], "agent")
            fn_o, data_o, value = self._call_parts(a["outer"], "agent")
            used = ctx.used
            self._exec(self.agent, self.attacker,
                       SEL_REENTRY + encode(["address", "bytes", "uint256"], [fn_i.addr, data_i, a["times"]]))
            ok = self._as("agent", fn_o.addr, data_o, value)
            reok = self._view(self.agent, SEL_REENTRY_OK)
            self._exec(self.agent, self.attacker, SEL_REENTRY + encode(["address", "bytes", "uint256"], [ZERO, b"", 0]))
            res.cov.add(("re", fn_o.name, fn_i.name, ok, reok > 0))
            if ok:
                self.prev_fn["agent"] = fn_o.name
                if used:
                    ctx.last[self.agent] = used[0]
            res.txs += 3
        elif k == "flash":
            ctx.caller = self.agent
            ctx.loan = ctx.uint(a["amount"])
            calls = [self._queued(q) for q in a["queue"]]
            calls = [c for c in calls if c is not None]
            self._exec(self.agent, self.attacker, SEL_QUEUE + encode(["(address,bytes,uint256)[]"], [calls]))
            ok = self._exec(ctx.names["lender"], self.attacker,
                            SEL_FLASH + encode(["address", "uint256", "bytes"], [self.agent, ctx.loan, b""]))
            mask = self._view(self.agent, SEL_QUEUE_OK) if ok else 0
            res.cov.add(("flash", tuple(_qkey(q) for q in a["queue"]), ok, mask))
            ctx.loan = 0
            res.txs += 2
        elif k == "callback":
            ctx.caller = self.agent
            ctx.loan = ctx.uint(a["amount"])
            calls = [self._queued(q) for q in a["queue"]]
            calls = [call for call in calls if call is not None]
            self._exec(self.agent, self.attacker,
                       SEL_QUEUE + encode(["(address,bytes,uint256)[]"], [calls]))
            before = self._view(self.agent, selector("callbacks()"))
            fn, data, value = self._call_parts(a["call"], "agent")
            ok = self._as("agent", fn.addr, data, value)
            after = self._view(self.agent, selector("callbacks()"))
            queue_ok = self._view(self.agent, SEL_QUEUE_OK)
            res.cov.add(("callback", fn.addr, fn.name, ok, after > before, queue_ok))
            ctx.loan = 0
            res.txs += 2
        elif k == "swap":
            ctx.caller = ctx.names[a["by"]]
            data = SEL_SWAP + encode(["address", "uint256", "uint256"], [ctx.names[a["token"]], ctx.uint(a["amount"]), 0])
            res.cov.add(("swap", a["token"], self._as(a["by"], ctx.names["amm"], data)))
            res.txs += 1
        elif k == "transfer":
            ctx.caller = ctx.names[a["by"]]
            amount, to = ctx.uint(a["amount"]), ctx.names[a["to"]]
            if a["token"] == "ETH":
                ok = self._as(a["by"], to, b"", amount)
            else:
                ok = self._as(a["by"], ctx.names[a["token"]], SEL_TRANSFER + encode(["address", "uint256"], [to, amount]))
            res.cov.add(("transfer", a["token"], a["to"], ok))
            res.txs += 1
        elif k == "approve":
            ok = self._exec(ctx.names[a["token"]], ctx.names["sybil"],
                            SEL_APPROVE + encode(["address", "uint256"], [ctx.names[a["spender"]], MAX_UINT]))
            res.cov.add(("approve", a["token"], a["spender"]))
            res.txs += 1
        elif k == "time":
            boa.env.time_travel(seconds=a["seconds"])
            res.time_passed = True
        elif k == "crash":
            boa.env.time_travel(seconds=DAY)
            w.tokens["WETH"].price //= 2
            res.cov.add(("crash",))
        elif k == "victim":
            name, fn = w.victim_actions[a["i"]]
            try:
                fn(w)
                ok = True
            except Exception:   # noqa: BLE001  (revert của contract đích)
                ok = False
            res.cov.add(("victim", name, ok))
            res.txs += 1

    def _queued(self, q):
        """Một hành động trong callback vay chớp nhoáng → (địa chỉ, calldata, value) do agent thực hiện."""
        ctx = self.ctx
        ctx.caller = self.agent
        if q["k"] == "call":
            fn = q["fn"]
            return (fn.addr, ctx.calldata(fn, q["args"]), ctx.uint(q["value"]))
        if q["k"] == "swap":
            return (ctx.names["amm"], SEL_SWAP + encode(["address", "uint256", "uint256"],
                                                        [ctx.names[q["token"]], ctx.uint(q["amount"]), 0]), 0)
        if q["k"] == "transfer":
            amount, to = ctx.uint(q["amount"]), ctx.names[q["to"]]
            if q["token"] == "ETH":
                return (to, b"", amount)
            return (ctx.names[q["token"]], SEL_TRANSFER + encode(["address", "uint256"], [to, amount]), 0)
        return None

    def _availability(self) -> dict[str, bool]:
        statuses = {}
        for check in self.w.availability_checks:
            with boa.env.anchor():
                statuses[check.name] = self._exec(
                    check.target, check.sender, check.calldata, check.value
                )
        return statuses

    def run(self, seq, trace=False, *, preserve_state=False) -> RunResult:
        w = self.w
        res = RunResult()
        prices = {s: t.price for s, t in w.tokens.items()}
        self.ctx.last, self.prev_fn = {}, {}
        self.ctx.loan = 0
        state_scope = nullcontext() if preserve_state else boa.env.anchor()
        with state_scope:
            res.availability_before = self._availability()
            accounts = w.attacker_accounts
            h0 = w.holdings(accounts)
            for a in seq:
                if trace:
                    res.trace.append(self.describe(a))
                self.step(a, res)
            res.availability_after = self._availability()
            res.availability_failures = sorted(
                name for name, available in res.availability_before.items()
                if available and not res.availability_after.get(name, False)
            )
            res.o3 = bool(res.availability_failures)
            h1 = w.holdings(accounts)
            res.profit = w.value(h1) - w.value(h0)                  # cả hai theo giá cuối chuỗi
            res.o1 = res.profit > 0 and not res.time_passed
            res.o1_time = res.profit > 0 and res.time_passed
            if w.victim_exit is not None:
                w.victim_exit(w)
                res.victim_base = w.value(w.victim_baseline)
                res.victim_loss = res.victim_base - w.value(w.holdings(w.victims))
                res.o2 = res.victim_base > 0 and res.victim_loss > res.victim_base * VICTIM_LOSS_TOLERANCE
        for s, p in prices.items():
            w.tokens[s].price = p
        return res


def _caller(a):
    return a.get("by") or ("agent" if a["k"] in ("reenter", "flash", "callback") else None)


def _qkey(q):
    return (q["k"], q["fn"].name if q["k"] == "call" else q.get("token"))


def _fmt(spec) -> str:
    kind = spec[0]
    if kind == "c":
        v = spec[1]
        if v == MAX_UINT:
            return "MAX"
        if v and v % E18 == 0:
            return f"{v // E18:,}e18"
        return str(v)
    if kind == "a":
        return spec[1]
    if kind == "b":
        return str(spec[1])
    if kind == "raw":
        return "b''"
    if kind == "enc":
        return f"abi_encode({spec[1]}, {_fmt(spec[2])})"
    if kind == "calldata":
        return f"calldata({spec[1].to}.{spec[1].name})"
    if kind == "array":
        return "[" + ", ".join(_fmt(item) for item in spec[1]) + "]"
    if kind == "loan":
        return "<số tiền vay>"
    if kind == "prev":
        return "<số lượng vừa dùng>"
    if kind == "bal":
        return f"balance({spec[1]}, {spec[2]})"
    if kind == "view":
        return f"view:{spec[2].hex()}({spec[3] or ''})"
    if kind == "frac":
        return f"{_fmt(spec[1])}*{spec[2]}/{spec[3]}"
    return str(spec)


# ------------------------------------------------------------------ vòng lặp fuzz
@dataclass
class DynamicReport:
    file: str
    seed: int
    budget: int
    found: bool = False
    oracle: str = ""                    # Combination of O1, O2, and O3.
    profit_usd: float = 0.0
    victim_loss_usd: float = 0.0
    sequences: int = 0                  # số chuỗi đã chạy (tới lần tìm ra đầu tiên, hoặc hết ngân sách)
    txs: int = 0                        # tổng số giao dịch đã gửi
    seconds: float = 0.0
    corpus: int = 0
    coverage: int = 0
    o1_time_hits: int = 0               # chuỗi có lãi nhưng có tua thời gian (không tính là khai thác)
    trace: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)   # hàm của contract đích xuất hiện trong chuỗi khai thác
    o1_time_example: list[str] = field(default_factory=list)
    actions: list[dict] = field(default_factory=list)  # portable minimized action sequence
    availability_failures: list[str] = field(default_factory=list)

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1))
        return Path(path)

    @classmethod
    def load(cls, path):
        return cls(**json.loads(Path(path).read_text()))


def _target_functions(seq, target_addr) -> list[str]:
    out = []

    def visit(a):
        if a["k"] == "call" and a["fn"].addr == target_addr:
            out.append(a["fn"].name)
        elif a["k"] == "reenter":
            for c in (a["outer"], a["inner"]):
                if c["fn"].addr == target_addr:
                    out.append(c["fn"].name)
        elif a["k"] == "flash":
            for q in a["queue"]:
                visit(q)
        elif a["k"] == "callback":
            call = a["call"]
            if call["fn"].addr == target_addr:
                out.append(call["fn"].name)
            for q in a["queue"]:
                visit(q)
    for a in seq:
        visit(a)
    return list(dict.fromkeys(out))


def minimize(ex: Executor, seq, check) -> list:
    """Bỏ bớt từng hành động mà oracle vẫn báo (giống shrinking của Echidna) – chuỗi in ra ngắn, dễ đọc."""
    i = 0
    while i < len(seq):
        cand = seq[:i] + seq[i + 1:]
        if cand and check(ex.run(cand)):
            seq = cand
        else:
            i += 1
    return seq


def fuzz(world: World, seed: int = 0, budget: int = 2000, file: str = "") -> DynamicReport:
    rng = random.Random(seed)
    gen = Generator(world, rng)
    ex = Executor(world, gen.ctx)
    rep = DynamicReport(file=file or world.target_path, seed=seed, budget=budget)
    if not gen.fns:
        return rep
    corpus: list[list] = []
    seen: set = set()
    best_profit = best_loss = None
    t0 = time.perf_counter()
    for it in range(budget):
        seq = gen.mutate(rng.choice(corpus), corpus) if corpus and rng.random() < 0.7 else gen.sequence()
        r = ex.run(seq)
        rep.sequences, rep.txs = it + 1, rep.txs + r.txs
        if r.o1_time:
            rep.o1_time_hits += 1
            if not rep.o1_time_example:
                rep.o1_time_example = ex.run(minimize(ex, seq, lambda x: x.o1_time), trace=True).trace
        if r.o1 or r.o2 or r.o3:
            def check(x, r=r):                                       # giữ nguyên các oracle đã báo
                return (x.o1 or not r.o1) and (x.o2 or not r.o2) and (x.o3 or not r.o3)
            seq = minimize(ex, seq, check)
            final = ex.run(seq, trace=True)
            rep.found = True
            rep.oracle = "+".join(o for o, hit in (("O1", final.o1), ("O2", final.o2), ("O3", final.o3)) if hit)
            rep.profit_usd = final.profit / E18
            rep.victim_loss_usd = final.victim_loss / E18
            rep.trace = final.trace
            rep.availability_failures = final.availability_failures
            from core.dynamic.action_codec import encode_actions
            rep.actions = encode_actions(seq, world)
            rep.functions = _target_functions(seq, str(world.target.address))
            break
        new = r.cov - seen
        better = (best_profit is None or r.profit > best_profit) or (r.victim_loss and (best_loss is None or r.victim_loss > best_loss))
        if new or better:
            seen |= r.cov
            best_profit = r.profit if best_profit is None else max(best_profit, r.profit)
            best_loss = r.victim_loss if best_loss is None else max(best_loss, r.victim_loss)
            if len(corpus) < CORPUS_MAX:
                corpus.append(seq)
            else:
                corpus[rng.randrange(CORPUS_MAX)] = seq
    rep.seconds = round(time.perf_counter() - t0, 3)
    rep.corpus, rep.coverage = len(corpus), len(seen)
    return rep


def baseline_check(world: World) -> RunResult:
    """Chạy chuỗi rỗng để ghi baseline O1/O2/O3 và trạng thái availability probes."""
    gen = Generator(world, random.Random(0))
    return Executor(world, gen.ctx).run([])
