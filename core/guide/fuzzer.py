"""
Fuzzer định hướng bởi phân tích tĩnh (`GuidedGenerator` + `fuzz_with_guide`).

Kế thừa `Generator`, `Executor`, `DynamicReport` từ `core.dynamic.fuzzer` mà không sửa
file gốc của RQ1. Khi chạy ở chế độ `"D"`, vòng lặp dùng nguyên `Generator` và giữ
nguyên trình tự `rng` giống hệt `core.dynamic.fuzzer.fuzz`.
"""
from __future__ import annotations

import json
import random
import re
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from core.dynamic.fuzzer import (
    CALLERS,
    CORPUS_MAX,
    MAX_LEN,
    TIME_STEPS,
    DynamicReport,
    Executor,
    Fn,
    Generator,
    MAX_UINT,
    View,
    _caller,
    _target_functions,
    minimize,
)
from core.dynamic.world import E18, World, _balance_of
from core.guide.plan import GUIDE_MODES, GuidancePlan, GuideFlags, SeqTemplate

COV_CHECKPOINTS = (1, 10, 25, 50, 100, 250, 500, 1000, 1500, 2000, 2500, 3000)
_OUT_VIEW_PREFIXES = ("max", "preview", "convert", "quote")


@dataclass
class GuidedReport(DynamicReport):
    """Mở rộng `DynamicReport` với thông tin chế độ định hướng và đường cong độ phủ."""

    mode: str = "G"
    static_seconds: float = 0.0
    cov_curve: list[list[int]] = field(default_factory=list)

    def save(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1), encoding="utf-8")
        return Path(path)

    @classmethod
    def load(cls, path):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))


def _norm_ident(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


class GuidedGenerator(Generator):
    """Bộ sinh chuỗi giao dịch mở rộng `Generator`, hỗ trợ bật/tắt 3 cơ chế định hướng."""

    def __init__(self, world: World, rng: random.Random, plan: GuidancePlan, flags: GuideFlags):
        super().__init__(world, rng)
        self.plan = plan
        self.flags = flags
        self.target_addr = str(world.target.address)
        self.target_fns = [f for f in self.fns if f.addr == self.target_addr]
        self.target_fn_map = {f.name: f for f in self.target_fns}
        self.extra_fns = [f for f in self.fns if f.addr != self.target_addr]
        self.target_views = [v for v in self.views if v.addr == self.target_addr]

        if flags.use_seeds:
            extra_consts = []
            for bits in plan.narrow_bits:
                extra_consts.extend([("c", 2**bits), ("c", 2**bits + 1)])
            self.const_uints = self.const_uints + extra_consts

        # Hồ sơ số dư ban đầu của 3 tài khoản tấn công để chọn caller hợp lệ.
        self.initial_holders: dict[str, set[str]] = {}
        for sym, tok in world.tokens.items():
            holders = set()
            for actor in CALLERS:
                if _balance_of(str(tok.contract.address), world.actors[actor]) > 0:
                    holders.add(actor)
            self.initial_holders[sym] = holders

    # -------------------------------------------------------------- Token roles
    def _quote_sym(self) -> str:
        """Token dùng để mua trong swap/flash loan. Giữ đúng RQ2 (USDC) khi world có USDC."""
        if "USDC" in self.w.tokens or self.w.amm is None:
            return "USDC"
        others = [t for t in self.w.tokens if t != "WETH"]
        return others[0] if others else next(iter(self.w.tokens), "USDC")

    def _base_sym(self) -> str:
        """Token bị đẩy giá / bán lại. Giữ đúng RQ2 (WETH) khi world có WETH."""
        if "WETH" in self.w.tokens:
            return "WETH"
        quote = self._quote_sym()
        others = [t for t in self.w.tokens if t != quote]
        return others[0] if others else quote

    def _has_pair(self) -> bool:
        q, b = self._quote_sym(), self._base_sym()
        return q != b and q in self.w.tokens and b in self.w.tokens

    # -------------------------------------------------------------- Seed selection
    def _match_token_sym(self, hint_var: str) -> str | None:
        if not self.w.tokens:
            return None
        hv = _norm_ident(hint_var)
        for sym in self.w.tokens:
            if _norm_ident(sym) == hv:
                return sym
        if len(self.w.tokens) == 1:
            return next(iter(self.w.tokens))
        return None

    def _find_view_for_var(self, var_name: str) -> View | None:
        nv = _norm_ident(var_name)
        for v in self.target_views:
            vn = _norm_ident(v.name)
            if vn == nv or vn.rstrip("s") == nv.rstrip("s"):
                return v
        if "bal" in nv:
            for v in self.target_views:
                if "balance" in v.name.lower():
                    return v
        return None

    def _find_out_view(self) -> View | None:
        for v in self.target_views:
            low = v.name.lower()
            if low.startswith(_OUT_VIEW_PREFIXES):
                return v
        return None

    def _pick_caller(self, fn: Fn | None = None, default_caller: str | None = None) -> str:
        if not self.flags.use_seeds:
            if default_caller and self.rng.random() < 0.7:
                return default_caller
            return self.rng.choice(CALLERS)

        if fn is not None and fn.name in self.plan.prefer_sybil_fns and self.rng.random() < 0.65:
            return "sybil"

        # Nếu không có AMM để đổi token, ưu tiên tài khoản nắm giữ token cần thiết (vd agent có sẵn WETH).
        if self.w.amm is None and fn is not None and fn.to == "target":
            for tvar in self.plan.token_in_vars.get(fn.name, ()):
                sym = self._match_token_sym(tvar)
                if sym and sym in self.initial_holders:
                    holders = self.initial_holders[sym]
                    if holders and "attacker" not in holders and "agent" in holders and self.rng.random() < 0.75:
                        return "agent"

        if self.w.amm is None and self.initial_holders:
            att_missing = any("attacker" not in hs and "agent" in hs for hs in self.initial_holders.values())
            if att_missing and self.rng.random() < 0.65:
                return "agent"

        if default_caller and self.rng.random() < 0.7:
            return default_caller
        return self.rng.choice(CALLERS)

    def _pick_template_caller(self, tpl: SeqTemplate) -> str:
        if tpl.force_agent:
            return "agent"
        if not self.flags.use_seeds:
            return self.rng.choice(CALLERS)
        for step in tpl.steps:
            if step in self.plan.prefer_sybil_fns and self.rng.random() < 0.65:
                return "sybil"
        if "@swap" in tpl.steps and "attacker" in self.initial_holders.get(self._quote_sym(), set()):
            return "attacker"
        if self.w.amm is None:
            for step in tpl.steps:
                for tvar in self.plan.token_in_vars.get(step, ()):
                    sym = self._match_token_sym(tvar)
                    if sym and "attacker" not in self.initial_holders.get(sym, set()) and "agent" in self.initial_holders.get(sym, set()):
                        return "agent"
            if any("attacker" not in hs and "agent" in hs for hs in self.initial_holders.values()):
                return "agent" if self.rng.random() < 0.8 else "attacker"
        return self.rng.choice(["attacker", "agent"])

    def _moderate_amount_spec(self, sym: str | None = None):
        cands = [("c", v) for v in (E18, 10 * E18, 100 * E18, 1_000 * E18, 10_000 * E18)]
        for a in self.w.amounts:
            cands.append(("c", a))
            if a >= 10:
                cands.append(("c", a // 2))
        if sym and sym in self.w.tokens:
            cands.append(("bal", sym, "target"))
        return self.rng.choice(cands)

    def _arg_spec_for(
        self,
        fn: Fn,
        idx: int,
        ptype: str,
        *,
        in_flash: bool = False,
        shared_id: int | None = None,
        force_small: bool = False,
    ):
        if not self.flags.use_seeds:
            return self.arg_spec(ptype, in_flash)

        if ptype.endswith("[]"):
            return self.arg_spec(ptype, in_flash)

        if ptype == "address":
            if self.rng.random() < 0.85:
                return ("a", "self") if self.rng.random() < 0.65 else ("a", self.rng.choice(["attacker", "agent"]))
            return self.arg_spec(ptype, in_flash)

        if not ptype.startswith("uint"):
            return self.arg_spec(ptype, in_flash)

        if fn.to == "target":
            id_flags = self.plan.id_params.get(fn.name, ())
            if idx < len(id_flags) and id_flags[idx]:
                if shared_id is not None and self.rng.random() < 0.9:
                    return ("c", shared_id)
                ids = list(self.w.ids) or [0, 1, 2]
                if self.rng.random() < 0.85:
                    return ("c", self.rng.choice(ids))

            if force_small or (fn.name in self.plan.small_seed_fns and self.rng.random() < 0.45):
                return ("c", self.rng.choice([1, 2]))

            if fn.name in self.plan.dec_vars and self.rng.random() < 0.75:
                for var_name in self.plan.dec_vars[fn.name]:
                    v = self._find_view_for_var(var_name)
                    if v is not None:
                        return ("view", v.addr, v.sel, "self" if v.takes_address else None)

            if fn.name in self.plan.token_in_vars and self.rng.random() < 0.65:
                sym = self._match_token_sym(self.plan.token_in_vars[fn.name][0])
                if sym:
                    if self.rng.random() < 0.65:
                        return ("bal", sym, "self")
                    if self.w.amounts:
                        return ("c", self.rng.choice(self.w.amounts))

            if fn.name in self.plan.token_out_fns:
                v = self._find_out_view()
                if v is not None and self.rng.random() < 0.7:
                    return ("view", v.addr, v.sel, "self" if v.takes_address else None)
                if self.rng.random() < 0.7:
                    return self._moderate_amount_spec()
        else:
            # Hàm trên contract phụ (extras, vd VaultLender.borrow): ưu tiên mức vay vừa phải thay vì MAX_UINT.
            if self.rng.random() < 0.75:
                return self._moderate_amount_spec()

        return self.uint_spec(in_flash)

    # -------------------------------------------------------------- Function & action prioritization
    def _weighted_fn(self, pool: list[Fn] | None = None) -> Fn:
        fns = pool or self.fns
        if not self.flags.use_prio:
            return self.rng.choice(fns)
        weights = [
            self.plan.fn_weights.get(f.name, 1.0) if f.addr == self.target_addr else 1.2
            for f in fns
        ]
        return self.rng.choices(fns, weights=weights, k=1)[0]

    def call_spec(self, in_flash=False, fn: Fn | None = None, shared_id: int | None = None, force_small: bool = False):
        chosen = fn or self._weighted_fn()
        args = [
            self._arg_spec_for(
                chosen,
                i,
                t,
                in_flash=in_flash,
                shared_id=shared_id,
                force_small=force_small,
            )
            for i, t in enumerate(chosen.inputs)
        ]
        args = self.compose_call_args(chosen, args, in_flash)
        return {
            "fn": chosen,
            "args": args,
            "value": self.eth_spec(chosen, in_flash),
        }

    def _swap_amount_spec(self, tok: str, in_flash: bool = False):
        if not self.flags.use_seeds:
            return self.uint_spec(in_flash)
        if self._has_pair() and tok == self._base_sym():
            return ("bal", tok, "self") if self.rng.random() < 0.7 else self._moderate_amount_spec(tok)
        if self._has_pair() and tok == self._quote_sym():
            cands = [("c", 100_000 * E18), ("c", 200_000 * E18), ("c", 50_000 * E18), ("frac", ("bal", tok, "self"), 1, 4)]
            for a in self.w.amounts:
                cands.append(("c", min(a, 200_000 * E18)))
            return self.rng.choice(cands)
        cands = [("bal", tok, "self"), ("c", E18), ("c", 10 * E18), ("c", 100 * E18)]
        cands.extend(("c", min(a, 200_000 * E18)) for a in self.w.amounts)
        return self.rng.choice(cands)

    def _reenter_action(self, ep_name: str | None = None, shared_id: int | None = None) -> dict:
        outer_fn = None
        nonreentrant = False
        if ep_name and ep_name in self.target_fn_map:
            outer_fn = self.target_fn_map[ep_name]
            nonreentrant = any(n == ep_name and nr for n, nr in self.plan.reenter_targets)
        elif self.flags.use_prio and self.plan.reenter_targets and self.rng.random() < 0.8:
            ep_pick, nonreentrant = self.rng.choice(self.plan.reenter_targets)
            outer_fn = self.target_fn_map.get(ep_pick)

        outer = self.call_spec(fn=outer_fn, shared_id=shared_id)
        if nonreentrant and self.extra_fns:
            inner_fn = self._weighted_fn(self.extra_fns)
            inner = self.call_spec(fn=inner_fn, shared_id=shared_id)
            times = 1
        elif outer_fn is not None:
            inner = dict(outer) if self.rng.random() < 0.6 else self.call_spec(shared_id=shared_id)
            times = self.rng.choice([1, 2, 3, 5])
        else:
            inner = outer if self.rng.random() < 0.5 else self.call_spec(shared_id=shared_id)
            times = self.rng.choice([1, 2, 3, 5])
        return {"k": "reenter", "outer": outer, "inner": {**inner, "value": ("c", 0)}, "times": times}

    # -------------------------------------------------------------- Sequence templates & actions
    def _instantiate_step(
        self,
        token: str,
        caller: str,
        shared_id: int | None,
        *,
        in_flash: bool = False,
        force_small: bool = False,
    ) -> dict | None:
        if token == "@swap":
            if self.w.amm is None:
                return None
            tok = self._quote_sym() if self._quote_sym() in self.w.tokens else self.rng.choice(list(self.w.tokens))
            return {"k": "swap", "by": caller, "token": tok, "amount": self._swap_amount_spec(tok, in_flash)}
        if token == "@swap_back":
            if self.w.amm is None:
                return None
            tok = self._base_sym() if self._base_sym() in self.w.tokens else self.rng.choice(list(self.w.tokens))
            return {"k": "swap", "by": caller, "token": tok, "amount": self._swap_amount_spec(tok, in_flash)}
        if token == "@crash":
            if self.w.feed is not None:
                return {"k": "crash"}
            return {"k": "time", "seconds": self.rng.choice(TIME_STEPS)}
        if token == "@donate":
            sym = self.rng.choice(list(self.w.tokens) or ["ETH"])
            amt = (
                ("c", self.w.amounts[0])
                if (self.flags.use_seeds and self.w.amounts and self.rng.random() < 0.75)
                else self.uint_spec(in_flash)
            )
            return {"k": "transfer", "by": caller, "token": sym, "to": "target", "amount": amt}
        if token == "@victim":
            if not self.w.victim_actions:
                return None
            return {"k": "victim", "i": self.rng.randrange(len(self.w.victim_actions))}
        if token.startswith("@reenter:"):
            ep = token.split(":", 1)[1]
            return self._reenter_action(ep_name=ep, shared_id=shared_id)
        if token.startswith("@flash:"):
            if self.w.lender is None:
                return None
            inner_names = [s for s in token.split(":", 1)[1].split(",") if s]
            queue = []
            for nm in inner_names[:3]:
                act = self._instantiate_step(nm, "agent", shared_id, in_flash=True)
                if act is not None:
                    queue.append(act)
            if not queue:
                queue = [self.action(in_flash=True)]
            amt = self._moderate_amount_spec(self._quote_sym()) if self.flags.use_seeds else self.uint_spec()
            return {"k": "flash", "amount": amt, "queue": queue}

        fn = self.target_fn_map.get(token)
        if fn is None:
            return None
        return {"k": "call", "by": caller, **self.call_spec(in_flash=in_flash, fn=fn, shared_id=shared_id, force_small=force_small)}

    def instantiate_template(self, tpl: SeqTemplate) -> list[dict]:
        """Chuyển một `SeqTemplate` thành chuỗi hành động cụ thể trên `World`."""
        caller = self._pick_template_caller(tpl)
        ids = list(self.w.ids) or [0, 1, 2]
        shared_id = self.rng.choice(ids)
        seq: list[dict] = []
        for idx, step in enumerate(tpl.steps):
            act = self._instantiate_step(
                step,
                caller,
                shared_id,
                force_small=(tpl.small_init and idx == 0),
            )
            if act is not None:
                seq.append(act)
        if not seq:
            return super().sequence()
        return seq[:MAX_LEN]

    def action(self, in_flash=False, caller_hint=None):
        w, rng = self.w, self.rng
        menu = [("call", 40.0)]
        if not in_flash:
            menu += [("reenter", 8.0), ("time", 5.0)] + ([("approve", 3.0)] if w.tokens else [])
            if w.lender is not None:
                menu.append(("flash", 6.0))
            if w.enable_composed_actions and self.callback_fns:
                menu.append(("callback", 5.0))
            if w.feed is not None:
                menu.append(("crash", 3.0))
            if w.victim_actions:
                menu.append(("victim", 6.0))
        if w.amm is not None:
            menu.append(("swap", 8.0))
        menu.append(("transfer", 8.0))

        if self.flags.use_prio:
            menu = [(k, wt * self.plan.action_mults.get(k, 1.0)) for k, wt in menu]

        kind = rng.choices([m[0] for m in menu], [m[1] for m in menu])[0]
        if kind == "call":
            spec = self.call_spec(in_flash)
            caller = "agent" if in_flash else self._pick_caller(spec["fn"], caller_hint)
            return {"k": "call", "by": caller, **spec}
        if kind == "reenter":
            return self._reenter_action()
        caller = "agent" if in_flash else (caller_hint if caller_hint and rng.random() < 0.7 else rng.choice(CALLERS))
        if kind == "flash":
            amt = self._moderate_amount_spec(self._quote_sym()) if self.flags.use_seeds else self.uint_spec()
            return {"k": "flash", "amount": amt, "queue": [self.action(in_flash=True) for _ in range(rng.randint(1, 3))]}
        if kind == "callback":
            return self.callback_action()
        if kind == "swap":
            if self._has_pair():
                q, b = self._quote_sym(), self._base_sym()
                tok = rng.choice([q, b]) if not self.flags.use_seeds else (q if rng.random() < 0.7 else b)
            else:
                tok = rng.choice(list(w.tokens))
            return {"k": "swap", "by": caller, "token": tok, "amount": self._swap_amount_spec(tok, in_flash)}
        if kind == "transfer":
            sym = rng.choice(list(w.tokens) + ["ETH"])
            to = "target" if (self.flags.use_prio and self.plan.action_mults.get("transfer", 1.0) > 1.0 and rng.random() < 0.75) else rng.choice(["target", "target", "attacker", "sybil", "agent"])
            return {"k": "transfer", "by": caller, "token": sym, "to": to, "amount": self.uint_spec(in_flash)}
        if kind == "approve":
            return {
                "k": "approve",
                "token": rng.choice(list(w.tokens)),
                "spender": rng.choice(
                    [n for n in ("target", "amm", "lender") if n in self.ctx.names]
                    + [w.names[str(c.address)] for c in w.extras]
                ),
            }
        if kind == "time":
            return {"k": "time", "seconds": rng.choice(TIME_STEPS)}
        if kind == "crash":
            return {"k": "crash"}
        return {"k": "victim", "i": rng.randrange(len(w.victim_actions))}

    def sequence(self):
        if self.flags.use_seq and self.plan.templates and self.rng.random() < 0.55:
            weights = [t.weight for t in self.plan.templates]
            tpl = self.rng.choices(self.plan.templates, weights=weights, k=1)[0]
            return self.instantiate_template(tpl)

        seq = []
        length = self.rng.randint(1, MAX_LEN // 2)
        shared_id = self.rng.choice(list(self.w.ids) or [0, 1, 2])
        for _ in range(length):
            prev_caller = _caller(seq[-1]) if seq else None
            if (
                self.flags.use_seq
                and seq
                and seq[-1]["k"] == "call"
                and seq[-1]["fn"].addr == self.target_addr
                and seq[-1]["fn"].name in self.plan.def_use_next
                and self.rng.random() < 0.55
            ):
                nxt_name = self.rng.choice(self.plan.def_use_next[seq[-1]["fn"].name])
                nxt_fn = self.target_fn_map.get(nxt_name)
                if nxt_fn is not None:
                    caller = prev_caller if (prev_caller and self.rng.random() < 0.85) else self._pick_caller(nxt_fn)
                    seq.append({"k": "call", "by": caller, **self.call_spec(fn=nxt_fn, shared_id=shared_id)})
                    continue
            act = self.action(caller_hint=prev_caller)
            if self.flags.use_seq and prev_caller and act.get("by") and self.rng.random() < 0.85:
                act["by"] = prev_caller
            seq.append(act)
        return seq


def fuzz_with_guide(
    world: World,
    plan: GuidancePlan | None = None,
    *,
    mode: str = "G",
    seed: int = 0,
    budget: int = 2000,
    file: str = "",
) -> GuidedReport:
    """Chạy fuzzer ở chế độ ngẫu nhiên (`D`) hoặc định hướng tĩnh (`G`, `G_prio`, `G_seq`, `G_seed`)."""
    if mode not in GUIDE_MODES:
        raise ValueError(f"mode '{mode}' không thuộc {tuple(GUIDE_MODES)}")
    flags = GUIDE_MODES[mode]
    static_s = plan.static_elapsed_s if (plan is not None and mode != "D") else 0.0

    rng = random.Random(seed)
    if mode == "D" or plan is None:
        gen: Generator = Generator(world, rng)
    else:
        gen = GuidedGenerator(world, rng, plan, flags)

    ex = Executor(world, gen.ctx)
    rep = GuidedReport(
        file=file or world.target_path,
        seed=seed,
        budget=budget,
        mode=mode,
        static_seconds=static_s,
    )
    if not gen.fns:
        return rep

    corpus: list[list] = []
    seen: set = set()
    best_profit = best_loss = None
    warmup_n = 0
    if flags.use_seq and isinstance(gen, GuidedGenerator) and gen.plan.templates:
        warmup_n = min(budget, len(gen.plan.templates) * 6)

    t0 = time.perf_counter()
    for it in range(budget):
        if it < warmup_n and isinstance(gen, GuidedGenerator):
            tpl = gen.plan.templates[it % len(gen.plan.templates)]
            seq = gen.instantiate_template(tpl)
        else:
            seq = gen.mutate(rng.choice(corpus), corpus) if corpus and rng.random() < 0.7 else gen.sequence()

        r = ex.run(seq)
        rep.sequences, rep.txs = it + 1, rep.txs + r.txs
        if r.o1_time:
            rep.o1_time_hits += 1
            if not rep.o1_time_example:
                rep.o1_time_example = ex.run(minimize(ex, seq, lambda x: x.o1_time), trace=True).trace
        if r.o1 or r.o2 or r.o3:
            def check(x, r=r):
                return (x.o1 or not r.o1) and (x.o2 or not r.o2) and (x.o3 or not r.o3)

            seq = minimize(ex, seq, check)
            final = ex.run(seq, trace=True)
            rep.found = True
            rep.oracle = "+".join(o for o, hit in (("O1", final.o1), ("O2", final.o2), ("O3", final.o3)) if hit) or (
                "O1" if r.o1 else "O2" if r.o2 else "O3")
            rep.profit_usd = final.profit / E18
            rep.victim_loss_usd = final.victim_loss / E18
            rep.trace = final.trace
            rep.availability_failures = final.availability_failures
            from core.dynamic.action_codec import encode_actions
            rep.actions = encode_actions(seq, world)
            rep.functions = _target_functions(seq, str(world.target.address))
            if (it + 1) in COV_CHECKPOINTS or not rep.cov_curve:
                rep.cov_curve.append([it + 1, len(seen | r.cov)])
            break
        new = r.cov - seen
        better = (best_profit is None or r.profit > best_profit) or (
            r.victim_loss and (best_loss is None or r.victim_loss > best_loss)
        )
        if new or better:
            seen |= r.cov
            best_profit = r.profit if best_profit is None else max(best_profit, r.profit)
            best_loss = r.victim_loss if best_loss is None else max(best_loss, r.victim_loss)
            if len(corpus) < CORPUS_MAX:
                corpus.append(seq)
            else:
                corpus[rng.randrange(CORPUS_MAX)] = seq
        if (it + 1) in COV_CHECKPOINTS:
            rep.cov_curve.append([it + 1, len(seen)])
    else:
        if not rep.cov_curve or rep.cov_curve[-1][0] != rep.sequences:
            rep.cov_curve.append([rep.sequences, len(seen)])

    rep.seconds = round(time.perf_counter() - t0, 3)
    rep.corpus, rep.coverage = len(corpus), len(seen)
    return rep
