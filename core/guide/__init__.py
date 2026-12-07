"""
Định hướng: biến StaticReport (core.static.findings) thành kế hoạch cho fuzzer.

Chỉ đọc các trường đã có trong StaticReport (facts + findings.hints), không chứa kiến thức riêng cho từng
contract và không phụ thuộc ngôn ngữ. Bốn cơ chế, bật/tắt riêng để làm ablation:

    F  function selection   : tăng trọng số cho hàm bị cảnh báo và hàm ghi biến mà hàm bị cảnh báo đọc.
    Q  sequence ordering    : cạnh phụ thuộc đọc-sau-ghi giữa hàm (writes var v → reads var v); dịch
                              hints.seed_actions của detector thành loại hành động môi trường.
    V  seed values          : hằng số trong mã (facts.constants) + biên của phép ép kiểu hẹp (Arithmetic.bits).
    E  state exploration    : tập hàm mục tiêu (hàm bị cảnh báo) để ưu tiên năng lượng cho seed chạm tới chúng.

Tham khảo: Smartian (Choi et al. 2021) và ConFuzzius (Torres et al. 2021) cho định hướng theo luồng dữ liệu
tĩnh; Harvey (Wüstholz & Christakis 2020) và AFLGo cho fuzzing có hướng mục tiêu; ItyFuzz (Shou et al. 2023)
cho chọn trạng thái.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from core.static.facts import ContractFacts, FunctionFacts
from core.static.findings import StaticReport

MECHANISMS = ("F", "Q", "V", "E")
_CONF_WEIGHT = {"low": 2.0, "medium": 5.0, "high": 10.0}

# dịch seed_actions (do detector gợi ý) sang loại hành động của fuzzer – bảng trung lập, chung mọi contract
_ACTION_OF = {"amm_swap": "swap", "time_travel": "time", "donate": "transfer",
              "flash_loan": "flash", "direct_call": "call"}


@dataclass
class GuidePlan:
    """Kế hoạch định hướng cho một contract (rỗng ⇒ fuzzer chạy như ngẫu nhiên)."""
    fn_weights: dict[str, float] = field(default_factory=dict)   # tên hàm → trọng số chọn (F); mặc định 1.0
    targets: list[str] = field(default_factory=list)            # hàm bị cảnh báo (F, E)
    rw_edges: list[tuple[str, str]] = field(default_factory=list)  # (hàm ghi v, hàm đọc v) (Q)
    env_actions: list[str] = field(default_factory=list)        # loại hành động môi trường nên thử trước (Q)
    values: list[int] = field(default_factory=list)             # giá trị seed cho tham số uint (V)
    mechanisms: tuple[str, ...] = MECHANISMS

    @property
    def empty(self) -> bool:
        return not (self.fn_weights or self.rw_edges or self.env_actions or self.values or self.targets)


def _boundary_values(facts: ContractFacts) -> list[int]:
    vals: set[int] = set()
    for f in facts.functions:
        for a in f.arithmetic:
            if a.narrowing and a.bits:
                for v in (2 ** a.bits - 1, 2 ** a.bits, 2 ** a.bits + 1):
                    vals.add(v)
    return sorted(vals)


def plan(report: StaticReport, mechanisms: tuple[str, ...] | set[str] = MECHANISMS) -> GuidePlan:
    facts = report.facts
    mech = tuple(m for m in MECHANISMS if m in mechanisms)
    gp = GuidePlan(mechanisms=mech)

    # hàm mục tiêu: entrypoint do detector gắn, nếu thiếu thì dùng trường function
    targets: list[str] = []
    for fnd in report.findings:
        name = fnd.hints.get("entrypoint") or fnd.function
        if name and name not in targets:
            targets.append(name)
    entrypoints = {f.name for f in facts.functions if f.is_entrypoint}
    gp.targets = [t for t in targets if t in entrypoints]

    # F: trọng số hàm
    if "F" in mech:
        w: dict[str, float] = {}
        for fnd in report.findings:
            name = fnd.hints.get("entrypoint") or fnd.function
            if name in entrypoints:
                w[name] = max(w.get(name, 1.0), _CONF_WEIGHT.get(fnd.confidence, 5.0))
        # hàm ghi biến mà hàm mục tiêu đọc → giúp dựng trạng thái trước
        read_by_target: set[str] = set()
        for t in gp.targets:
            fn = _fn(facts, t)
            if fn:
                read_by_target.update(fn.reads)
        for f in facts.functions:
            if f.is_entrypoint and f.name not in w and any(wr.var in read_by_target for wr in f.writes):
                w[f.name] = 3.0
        gp.fn_weights = w

    # Q: cạnh đọc-sau-ghi + hành động môi trường
    if "Q" in mech:
        writers: dict[str, list[str]] = {}
        for f in facts.functions:
            for wr in f.writes:
                writers.setdefault(wr.var, []).append(f.name)
        edges: list[tuple[str, str]] = []
        for f in facts.functions:
            if not f.is_entrypoint:
                continue
            for v in f.reads:
                for wf in writers.get(v, []):
                    if wf != f.name and (wf, f.name) not in edges and _fn(facts, wf) and _fn(facts, wf).is_entrypoint:
                        edges.append((wf, f.name))
        gp.rw_edges = edges
        acts: list[str] = []
        for fnd in report.findings:
            for sa in fnd.hints.get("seed_actions", []):
                a = _ACTION_OF.get(sa)
                if a and a not in acts:
                    acts.append(a)
        gp.env_actions = acts

    # V: hằng số trong mã + biên ép kiểu
    if "V" in mech:
        vals: set[int] = set()
        for f in facts.functions:
            vals.update(f.constants)
        vals.update(_boundary_values(facts))
        gp.values = sorted(v for v in vals if v > 0)

    return gp


def _fn(facts: ContractFacts, name: str) -> FunctionFacts | None:
    return next((f for f in facts.functions if f.name == name), None)
