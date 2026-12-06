"""Test bộ định hướng tĩnh `core.guide`: lập kế hoạch từ StaticReport, tương thích chế độ D,
phát hiện các ca chuỗi sâu trên bản Vuln và không báo nhầm trên bản Fixed."""
import boa
import pytest

from core.dataset import Dataset
from core.datapipe.validate import validate
from core.dynamic.fuzzer import fuzz
from core.dynamic.harnesses import build_world
from core.guide import GUIDE_MODES, GuidancePlan, GuidedReport, build_plan, fuzz_with_guide
from core.static import analyze

DEV = Dataset().root / "dev"


@pytest.fixture(autouse=True)
def fresh_state():
    with boa.env.anchor():
        yield


def test_build_plan_vyper_and_solidity_roundtrip():
    for rel in ("oracle/Vuln_SpotLending.vy", "state/Vuln_Escrow.sol"):
        rep = analyze(DEV / rel)
        plan = build_plan(rep)
        assert plan.contract == rep.contract
        assert plan.lang == rep.lang
        assert plan.templates
        assert GuidancePlan.from_dict(plan.to_dict()) == plan


def test_mode_d_matches_original_fuzzer_exactly():
    path = DEV / "unchecked/Vuln_TokenVault.sol"
    with boa.env.anchor():
        orig = fuzz(build_world(path), seed=0, budget=300, file="unchecked/Vuln_TokenVault.sol")
    with boa.env.anchor():
        guided_d = fuzz_with_guide(
            build_world(path),
            None,
            mode="D",
            seed=0,
            budget=300,
            file="unchecked/Vuln_TokenVault.sol",
        )
    assert guided_d.found == orig.found
    assert guided_d.sequences == orig.sequences
    assert guided_d.txs == orig.txs
    assert guided_d.coverage == orig.coverage
    assert guided_d.trace == orig.trace
    assert guided_d.cov_curve


@pytest.mark.parametrize(
    "rel",
    [
        "oracle/Vuln_SpotLending.vy",
        "oracle/Vuln_FeedLending.vy",
        "inflation/Vuln_Vault.vy",
        "arith/Vuln_CreditLine.sol",
        "state/Vuln_Escrow.sol",
        "reentrancy/Vuln_EthVault.vy",
        "governance/Vuln_Council.vy",
    ],
)
def test_guided_finds_deep_and_logic_vulns(rel):
    path = DEV / rel
    plan = build_plan(analyze(path))
    rep = fuzz_with_guide(build_world(path), plan, mode="G", seed=0, budget=250, file=rel)
    assert rep.found, f"G không tìm thấy lỗi ở {rel} trong 250 chuỗi"


@pytest.mark.parametrize(
    "rel",
    [
        "oracle/Fixed_SpotLending.vy",
        "oracle/Fixed_FeedLending.vy",
        "inflation/Fixed_Vault.vy",
        "arith/Fixed_CreditLine.sol",
        "state/Fixed_Escrow.sol",
        "reentrancy/Fixed_EthVault.vy",
        "governance/Fixed_Council.vy",
    ],
)
def test_guided_does_not_false_positive_on_fixed(rel):
    path = DEV / rel
    plan = build_plan(analyze(path))
    rep = fuzz_with_guide(build_world(path), plan, mode="G", seed=0, budget=250, file=rel)
    assert not rep.found, f"G báo nhầm trên {rel}: {rep.trace}"


def test_ablation_modes_and_report_roundtrip(tmp_path):
    path = DEV / "access/Vuln_Treasury.vy"
    plan = build_plan(analyze(path))
    for mode in GUIDE_MODES:
        if mode in ("D", "G"):
            continue
        with boa.env.anchor():
            rep = fuzz_with_guide(build_world(path), plan, mode=mode, seed=0, budget=100, file="access/Vuln_Treasury.vy")
        assert rep.mode == mode
        loaded = GuidedReport.load(rep.save(tmp_path / f"{mode}.json"))
        assert loaded == rep


def test_datapipe_validate_clean():
    res = validate()
    assert res.ok, f"validate có lỗi: {res.errors}"
    assert not res.warnings, f"validate có cảnh báo: {res.warnings}"
