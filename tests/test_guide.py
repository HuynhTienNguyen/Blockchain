"""
Test định hướng tĩnh (core.guide) và móc nối vào fuzzer:
    - plan() đọc đúng hàm mục tiêu, cạnh đọc-sau-ghi, hằng số và biên ép kiểu từ StaticReport;
    - fuzz(guide=None) cho kết quả TRÙNG từng bit với RQ1 (không đổi luồng ngẫu nhiên);
    - fuzz(guide=...) chạy được và tái lập được;
    - bật/tắt từng cơ chế cho kế hoạch khác nhau.
"""
from pathlib import Path

import boa
import pytest

from core.dynamic.fuzzer import fuzz
from core.dynamic.harnesses import build_world
from core.guide import GuidePlan, plan
from core.static import analyze, extract_facts
from core.dataset import Dataset

DS = Dataset()
DEV = DS.root / "dev"
REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def fresh_state():
    with boa.env.anchor():
        yield


def test_constants_extracted_vyper_and_solidity():
    vy = extract_facts(DEV / "oracle/Vuln_FeedLending.vy")
    assert 10_000 in vy.function("borrow").constants and 8_000 in vy.function("borrow").constants
    sol = extract_facts(DEV / "arith/Vuln_TimeLock.sol")
    assert 604_800 in sol.function("deposit").constants          # 1 weeks


def test_downcast_bits_recorded():
    f = extract_facts(DEV / "arith/Vuln_CreditLine.sol").function("borrow")
    assert any(a.narrowing and a.bits == 64 for a in f.arithmetic)


def test_plan_targets_and_edges():
    gp = plan(analyze(DEV / "oracle/Vuln_SpotLending.vy"))
    assert "borrow" in gp.targets
    assert ("depositCollateral", "borrow") in gp.rw_edges      # borrow đọc collateral mà depositCollateral ghi
    assert gp.fn_weights["borrow"] > gp.fn_weights.get("repay", 1.0)


def test_plan_values_include_downcast_boundary():
    gp = plan(analyze(DEV / "arith/Vuln_CreditLine.sol"))
    assert 2 ** 64 in gp.values and 2000 in gp.values


def test_plan_no_findings_still_has_structure():
    """Council không có cảnh báo nào: F/E rỗng nhưng Q/V vẫn dựng được từ facts."""
    gp = plan(analyze(DEV / "governance/Vuln_Council.vy"))
    assert gp.targets == [] and gp.fn_weights == {}
    assert gp.rw_edges and gp.values


def test_mechanism_subset():
    rep = analyze(DEV / "oracle/Vuln_SpotLending.vy")
    only_v = plan(rep, {"V"})
    assert only_v.values and not only_v.fn_weights and not only_v.rw_edges
    assert only_v.mechanisms == ("V",)


def test_guide_none_is_identical_to_rq1():
    """fuzz(guide=None) phải cho đúng kết quả RQ1 (cùng seed, cùng ngân sách) → định hướng không phá luồng cũ."""
    import json
    ref = json.loads((REPO / "rq1" / "results" / "raw" / "dynamic"
                      / "unchecked__Vuln_TokenVault_sol__s0.json").read_text())
    r = fuzz(build_world(DEV / "unchecked/Vuln_TokenVault.sol"), seed=0, budget=300)
    assert r.config == "D"
    assert (r.found, r.sequences, r.oracle) == (ref["found"], ref["sequences"], ref["oracle"])


def test_guided_run_is_reproducible():
    gp = plan(analyze(DEV / "unchecked/Vuln_TokenVault.sol"))
    runs = []
    for _ in range(2):
        with boa.env.anchor():
            r = fuzz(build_world(DEV / "unchecked/Vuln_TokenVault.sol"), seed=1, budget=150, guide=gp)
        r.seconds = 0
        runs.append((r.found, r.sequences, r.oracle, r.config))
    assert runs[0] == runs[1] and runs[0][3] == "G"


def test_empty_plan_falls_back_to_random():
    """GuidePlan rỗng ⇒ fuzz coi như D (không định hướng)."""
    assert GuidePlan().empty
    r = fuzz(build_world(DEV / "unchecked/Vuln_TokenVault.sol"), seed=0, budget=50, guide=GuidePlan())
    assert r.config == "D"
