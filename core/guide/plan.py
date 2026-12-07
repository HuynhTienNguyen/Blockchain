"""
Lập kế hoạch định hướng (GuidancePlan) từ kết quả phân tích tĩnh `StaticReport`.

Module này CHỈ đọc `StaticReport` (`ContractFacts` + `Finding`), không phụ thuộc ngôn ngữ
của contract (Vyper hay Solidity) và không cần biết tên contract cụ thể trong dataset.
Ba thành phần định hướng độc lập có thể bật/tắt riêng để thực nghiệm ablation:
    - use_prio  : ưu tiên entrypoint/hàm liên quan cảnh báo và loại hành động phù hợp
    - use_seq   : sinh chuỗi giao dịch theo mẫu phụ thuộc dữ liệu đọc/ghi và cảnh báo tĩnh
    - use_seeds : chọn hạt giống tham số (ID dùng chung, view số dư/hạn mức, hằng ép kiểu, tài khoản)
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from core.static.detectors import MOVE_VALUE, is_scalar, root_name
from core.static.facts import ContractFacts, FunctionFacts
from core.static.findings import StaticReport

CONF_WEIGHT = {"high": 4.0, "medium": 3.0, "low": 1.5}
_INT_BITS_RE = re.compile(r"\b(?:u?int)(\d+)\b")
_ID_NAMES = {"id", "pid", "orderid", "proposalid", "index", "idx", "nonce"}


@dataclass(frozen=True)
class GuideFlags:
    """Cờ bật/tắt 3 cơ chế định hướng để phục vụ đánh giá ablation."""

    use_prio: bool = True
    use_seq: bool = True
    use_seeds: bool = True


GUIDE_MODES: dict[str, GuideFlags] = {
    "D": GuideFlags(use_prio=False, use_seq=False, use_seeds=False),
    "G_prio": GuideFlags(use_prio=True, use_seq=False, use_seeds=False),
    "G_seq": GuideFlags(use_prio=False, use_seq=True, use_seeds=False),
    "G_seed": GuideFlags(use_prio=False, use_seq=False, use_seeds=True),
    "G": GuideFlags(use_prio=True, use_seq=True, use_seeds=True),
}


@dataclass(frozen=True)
class SeqTemplate:
    """Một khuôn mẫu chuỗi giao dịch suy ra từ phụ thuộc tĩnh và cảnh báo."""

    kind: str
    steps: tuple[str, ...]
    weight: float = 1.0
    force_agent: bool = False
    small_init: bool = False


@dataclass
class GuidancePlan:
    """Kế hoạch định hướng ngôn ngữ-độc lập cho fuzzer."""

    contract: str
    lang: str
    static_elapsed_s: float = 0.0
    fn_weights: dict[str, float] = field(default_factory=dict)
    action_mults: dict[str, float] = field(default_factory=dict)
    reenter_targets: list[tuple[str, bool]] = field(default_factory=list)
    def_use_next: dict[str, list[str]] = field(default_factory=dict)
    templates: list[SeqTemplate] = field(default_factory=list)
    id_params: dict[str, list[bool]] = field(default_factory=dict)
    dec_vars: dict[str, list[str]] = field(default_factory=dict)
    token_in_vars: dict[str, list[str]] = field(default_factory=dict)
    token_out_fns: list[str] = field(default_factory=list)
    small_seed_fns: list[str] = field(default_factory=list)
    narrow_bits: list[int] = field(default_factory=list)
    prefer_sybil_fns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GuidancePlan":
        return cls(
            contract=d["contract"],
            lang=d["lang"],
            static_elapsed_s=d.get("static_elapsed_s", 0.0),
            fn_weights=dict(d.get("fn_weights", {})),
            action_mults=dict(d.get("action_mults", {})),
            reenter_targets=[tuple(x) for x in d.get("reenter_targets", [])],
            def_use_next={k: list(v) for k, v in d.get("def_use_next", {}).items()},
            templates=[
                SeqTemplate(
                    kind=t["kind"],
                    steps=tuple(t["steps"]),
                    weight=t.get("weight", 1.0),
                    force_agent=t.get("force_agent", False),
                    small_init=t.get("small_init", False),
                )
                for t in d.get("templates", [])
            ],
            id_params={k: list(v) for k, v in d.get("id_params", {}).items()},
            dec_vars={k: list(v) for k, v in d.get("dec_vars", {}).items()},
            token_in_vars={k: list(v) for k, v in d.get("token_in_vars", {}).items()},
            token_out_fns=list(d.get("token_out_fns", [])),
            small_seed_fns=list(d.get("small_seed_fns", [])),
            narrow_bits=list(d.get("narrow_bits", [])),
            prefer_sybil_fns=list(d.get("prefer_sybil_fns", [])),
        )


def _is_protected(fn: FunctionFacts) -> bool:
    return bool(fn.sender_checks or fn.auth_vars)


def _moves_value_out(fn: FunctionFacts) -> bool:
    for c in fn.calls:
        if c.sends_value or c.kind == "send_eth":
            return True
        if c.function in ("transfer", "safeTransfer"):
            return True
    return False


def _is_id_param(name: str, ptype: str) -> bool:
    if not ptype.startswith("uint"):
        return False
    norm = name.lstrip("_").lower()
    return norm in _INT_BITS_RE.sub("", norm) and (norm in _ID_NAMES or norm.endswith("id"))


def _dedup_templates(raw: list[SeqTemplate]) -> list[SeqTemplate]:
    best: dict[tuple[str, ...], SeqTemplate] = {}
    for tpl in raw:
        if not tpl.steps:
            continue
        prev = best.get(tpl.steps)
        if prev is None or tpl.weight > prev.weight:
            best[tpl.steps] = tpl
    return sorted(best.values(), key=lambda t: (-t.weight, t.kind, t.steps))


def build_plan(report: StaticReport) -> GuidancePlan:
    """Biến `StaticReport` (dữ kiện + cảnh báo) thành `GuidancePlan` cho fuzzer."""
    facts: ContractFacts = report.facts
    eps = [f for f in facts.functions if f.is_entrypoint]
    ep_map = {f.name: f for f in eps}

    # Các biến quyền hạn chỉ được kiểm tra mà không có entrypoint không-bảo-vệ nào ghi đè.
    open_writes = {
        w.var for f in eps if not _is_protected(f) for w in f.writes if w.op in ("=", "+=", "-=")
    }
    auth_scalars = {v for f in facts.functions for v in f.auth_vars if is_scalar(facts, v)}
    locked_auth = auth_scalars - open_writes

    fn_weights: dict[str, float] = {}
    for f in eps:
        fn_weights[f.name] = 0.15 if (set(f.auth_vars) & locked_auth) else 1.0

    # Nếu chỉ toàn cảnh báo mức low thì vẫn nâng trọng số đủ lớn để hướng fuzzer kiểm chứng.
    all_low = bool(report.findings) and all(fd.confidence == "low" for fd in report.findings)
    seed_actions: set[str] = set()
    detectors: set[str] = set()
    reenter_targets: list[tuple[str, bool]] = []
    prefer_sybil: list[str] = []

    for fd in report.findings:
        detectors.add(fd.detector)
        ep_name = fd.hints.get("entrypoint") or fd.function
        w_conf = 3.0 if all_low else CONF_WEIGHT.get(fd.confidence, 2.0)

        for act in fd.hints.get("seed_actions", ()):
            seed_actions.add(act)

        if ep_name in fn_weights:
            fn_weights[ep_name] += w_conf
        ep_fn = ep_map.get(ep_name)
        if ep_fn is not None:
            for f in eps:
                if f.name == ep_name or (set(f.auth_vars) & locked_auth):
                    continue
                if any(w.var in ep_fn.reads and w.op in ("=", "+=") for w in f.writes):
                    fn_weights[f.name] = fn_weights.get(f.name, 1.0) + 0.6 * w_conf

        tvar = fd.hints.get("target_var")
        if tvar:
            for f in eps:
                if set(f.auth_vars) & locked_auth:
                    continue
                if tvar in f.sender_checks or any(
                    w.var == tvar and w.op in ("=", "+=", "-=") for w in f.writes
                ):
                    fn_weights[f.name] = fn_weights.get(f.name, 1.0) + 0.5 * w_conf

        if fd.detector == "reentrancy_cei" and ep_fn is not None:
            pair = (ep_name, ep_fn.nonreentrant)
            if pair not in reenter_targets:
                reenter_targets.append(pair)

        if fd.detector == "unchecked_call" and ep_name in ep_map and ep_name not in prefer_sybil:
            prefer_sybil.append(ep_name)

    has_time = any(set(f.env_reads) & {"block.timestamp", "block.number"} for f in eps) or (
        "time_travel" in seed_actions
    )
    action_mults = {
        "swap": 3.0 if "amm_swap" in seed_actions else 1.0,
        "crash": 6.0 if "time_travel" in seed_actions else 1.0,
        "time": 1.2 if has_time else 0.2,
        "transfer": 2.5 if "donate" in seed_actions else 1.0,
        "victim": 3.0
        if ({"donate", "amm_swap"} & seed_actions or "mapping_struct_delete" in detectors)
        else 1.0,
        "flash": 3.0 if "flash_loan" in seed_actions else 1.0,
        "reenter": 3.5 if "reentrancy_cei" in detectors else 1.0,
    }

    # Đồ thị phụ thuộc Def-Use giữa các entrypoint (không tính hàm owner đã khoá).
    def_use_next: dict[str, list[str]] = {}
    for fa in eps:
        written = {w.var for w in fa.writes}
        if not written:
            continue
        nxt = [
            fb.name
            for fb in eps
            if fb.name != fa.name
            and not (set(fb.auth_vars) & locked_auth)
            and (written & set(fb.reads))
        ]
        if nxt:
            def_use_next[fa.name] = nxt

    # Tạo danh sách SeqTemplate từ Finding + ContractFacts.
    raw_templates: list[SeqTemplate] = []
    for fd in report.findings:
        ep_name = fd.hints.get("entrypoint") or fd.function
        ep_fn = ep_map.get(ep_name)
        if ep_fn is None:
            continue
        fd_actions = set(fd.hints.get("seed_actions", ()))
        tvar = fd.hints.get("target_var")

        setup_fns = [
            f.name
            for f in eps
            if f.name != ep_name
            and not (set(f.auth_vars) & locked_auth)
            and any(w.var in ep_fn.reads and w.op in ("=", "+=") for w in f.writes)
        ][:2]

        ep_inc_vars = {w.var for w in ep_fn.writes if w.op in ("=", "+=")}
        for s_name in setup_fns:
            ep_inc_vars |= {w.var for w in ep_map[s_name].writes if w.op in ("=", "+=")}
        dec_fns = [
            f.name
            for f in eps
            if f.name != ep_name
            and not (set(f.auth_vars) & locked_auth)
            and any(w.var in ep_inc_vars and w.op == "-=" for w in f.writes)
        ]

        if "amm_swap" in fd_actions:
            raw_templates.append(
                SeqTemplate("swap_setup_call", ("@swap", *setup_fns, ep_name), weight=3.0)
            )
            raw_templates.append(
                SeqTemplate("sandwich", ("@swap", "@victim", "@swap_back"), weight=3.0)
            )

        if "time_travel" in fd_actions:
            raw_templates.append(
                SeqTemplate("crash_setup_call", ("@crash", *setup_fns, ep_name), weight=3.5)
            )
            if setup_fns:
                raw_templates.append(
                    SeqTemplate("crash_setup_call", (*setup_fns, "@crash", ep_name), weight=3.5)
                )

        if "donate" in fd_actions:
            raw_templates.append(
                SeqTemplate(
                    "donate_victim_exit",
                    (ep_name, "@donate", "@victim", *dec_fns[:1]),
                    weight=4.0,
                    small_init=True,
                )
            )

        if "flash_loan" in fd_actions:
            inner_chain = (*setup_fns[:1], ep_name, *dec_fns[:1])
            raw_templates.append(
                SeqTemplate(
                    "flash_chain",
                    (f"@flash:{','.join(inner_chain)}",),
                    weight=3.0,
                    force_agent=True,
                )
            )
            raw_templates.append(SeqTemplate("flash_direct", inner_chain, weight=2.5))

        if fd.detector == "reentrancy_cei":
            raw_templates.append(
                SeqTemplate(
                    "reenter_chain",
                    (*setup_fns[:1], f"@reenter:{ep_name}"),
                    weight=4.0,
                    force_agent=True,
                )
            )

        if tvar:
            clear_fns = [
                f.name
                for f in eps
                if f.name != ep_name
                and not (set(f.auth_vars) & locked_auth)
                and any(w.var == tvar and w.op == "-=" for w in f.writes)
            ]
            exit_fns = [
                f.name
                for f in eps
                if f.name != ep_name
                and not (set(f.auth_vars) & locked_auth)
                and tvar in f.sender_checks
                and _moves_value_out(f)
            ]
            if clear_fns and exit_fns and any(w.var == tvar and w.op in ("=", "+=") for w in ep_fn.writes):
                raw_templates.append(
                    SeqTemplate(
                        "state_escape_cycle",
                        (*setup_fns[:1], ep_name, clear_fns[0], exit_fns[0]),
                        weight=4.0,
                    )
                )

            if any(w.var == tvar and w.op == "delete" for w in ep_fn.writes):
                init_fns = [
                    f.name
                    for f in eps
                    if f.name != ep_name
                    and not (set(f.auth_vars) & locked_auth)
                    and tvar not in f.sender_checks
                    and any(w.var == tvar and w.op == "=" for w in f.writes)
                ]
                mod_fns = [
                    f.name
                    for f in eps
                    if f.name != ep_name
                    and not (set(f.auth_vars) & locked_auth)
                    and tvar in f.sender_checks
                    and any(w.var == tvar and w.op == "=" for w in f.writes)
                ]
                raw_templates.append(
                    SeqTemplate(
                        "delete_reuse_cycle",
                        (*init_fns[:1], *mod_fns[:1], ep_name, "@victim", ep_name),
                        weight=4.0,
                    )
                )

            if any(w.var == tvar and w.op == "=" for w in ep_fn.writes) and setup_fns and dec_fns:
                raw_templates.append(
                    SeqTemplate(
                        "write_cycle",
                        (*setup_fns[:1], ep_name, *dec_fns[:1]),
                        weight=2.5,
                    )
                )

    # Luôn bổ sung cặp Def-Use (hàm ghi -> hàm đọc có chuyển giá trị ra ngoài) ngay cả khi không có Finding.
    for fa in eps:
        if set(fa.auth_vars) & locked_auth:
            continue
        written = {w.var for w in fa.writes}
        if not written:
            continue
        for fb in eps:
            if fb.name == fa.name or (set(fb.auth_vars) & locked_auth):
                continue
            if (written & set(fb.reads)) and _moves_value_out(fb):
                raw_templates.append(
                    SeqTemplate("def_use_pair", (fa.name, fb.name), weight=1.5)
                )

    # Thông tin cho bước Seed Selection.
    id_params: dict[str, list[bool]] = {}
    dec_vars: dict[str, list[str]] = {}
    token_in_vars: dict[str, list[str]] = {}
    token_out_fns: list[str] = []
    small_seed_set: set[str] = set()

    for f in eps:
        id_params[f.name] = [_is_id_param(pname, ptype) for pname, ptype in f.params]
        dvars = list(dict.fromkeys(w.var for w in f.writes if w.op == "-="))
        if dvars:
            dec_vars[f.name] = dvars
        tin = list(
            dict.fromkeys(
                root_name(c.target)
                for c in f.calls
                if c.function == "transferFrom" and c.args and c.args[0] == "msg.sender"
            )
        )
        if tin:
            token_in_vars[f.name] = tin
        if _moves_value_out(f):
            token_out_fns.append(f.name)
        if any(a.op == "div" and not a.rounds_up for a in f.arithmetic):
            small_seed_set.add(f.name)

    for fd in report.findings:
        if fd.detector in ("balance_as_accounting", "rounding_down_debit"):
            ep_name = fd.hints.get("entrypoint") or fd.function
            if ep_name in ep_map:
                small_seed_set.add(ep_name)

    narrow_bits_set: set[int] = set()
    for vtype in facts.state_vars.values():
        for m in _INT_BITS_RE.finditer(vtype):
            bits = int(m.group(1))
            if 8 <= bits < 256:
                narrow_bits_set.add(bits)
    if any(a.op == "downcast" for f in eps for a in f.arithmetic) and not narrow_bits_set:
        narrow_bits_set.update((64, 128))

    return GuidancePlan(
        contract=report.contract,
        lang=report.lang,
        static_elapsed_s=round(report.elapsed_s, 4),
        fn_weights=fn_weights,
        action_mults=action_mults,
        reenter_targets=reenter_targets,
        def_use_next=def_use_next,
        templates=_dedup_templates(raw_templates),
        id_params=id_params,
        dec_vars=dec_vars,
        token_in_vars=token_in_vars,
        token_out_fns=token_out_fns,
        small_seed_fns=sorted(small_seed_set),
        narrow_bits=sorted(narrow_bits_set),
        prefer_sybil_fns=prefer_sybil,
    )
