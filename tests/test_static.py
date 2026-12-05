"""
Test phân tích tĩnh: rút trích ContractFacts (Vyper + Solidity) và từng detector
(mỗi detector có một ca phải báo và một ca không được báo, lấy từ các cặp dev).
"""
import pytest

from core.dataset import Dataset
from core.static import analyze, extract_facts
from core.static.detectors import REGISTRY
from core.static.findings import StaticReport

DEV = Dataset().root / "dev"


def facts(rel):
    return extract_facts(DEV / rel)


def detectors_of(rel, min_conf="low"):
    order = ["low", "medium", "high"]
    return {f.detector for f in analyze(DEV / rel).findings if order.index(f.confidence) >= order.index(min_conf)}


# ---------- rút trích dữ kiện ----------
def test_vyper_call_before_write_order():
    vuln = facts("reentrancy/Vuln_Bank.vy").function("withdraw")
    fixed = facts("reentrancy/Fixed_Bank.vy").function("withdraw")
    assert vuln.calls[0].sends_value and vuln.calls[0].order < vuln.writes[0].order
    assert fixed.nonreentrant and fixed.writes[0].order < fixed.calls[0].order


def test_vyper_raw_call_checked_flag():
    assert not facts("unchecked/Vuln_Exchange.vy").function("buy").calls[0].checked
    assert facts("unchecked/Fixed_Exchange.vy").function("buy").calls[0].checked


def test_vyper_sender_checks_ignore_call_arguments():
    t = facts("access/Vuln_Treasury.vy")
    assert t.function("withdrawAll").auth_vars == ["owner"]
    assert t.function("setOwner").sender_checks == []
    ex = facts("unchecked/Vuln_Exchange.vy").function("buy")       # assert extcall weth.transfer(msg.sender, …)
    assert ex.sender_checks == []


def test_vyper_internal_flattening_and_rounding():
    borrow = facts("oracle/Vuln_FeedLending.vy").function("borrow")
    assert "_price" in borrow.internal_calls and any(c.function == "latestRoundData" for c in borrow.calls)
    wd = facts("rounding/Fixed_RoundingVault.vy").function("withdraw")
    assert any(a.op == "div" and a.rounds_up and a.assigned_to == "shares" for a in wd.arithmetic)


def test_vyper_abi_decode_is_calldata_derived():
    fn = facts("composability/Vuln_Leverage.vy").function("onFlashLoan")
    assert {"recipient", "payout"} <= set(fn.param_derived)


def test_solidity_facts():
    tv = facts("unchecked/Vuln_TokenVault.sol").function("deposit")
    assert tv.calls[0].low_level and not tv.calls[0].checked and tv.calls[0].function == "transferFrom"
    assert facts("unchecked/Fixed_TokenVault.sol").function("deposit").calls[0].checked
    tl = facts("arith/Vuln_TimeLock.sol")
    assert tl.solidity_pre_08 and tl.function("increaseLockTime").arithmetic[0].op == "unsafe_add"
    es = facts("state/Vuln_Escrow.sol")
    assert es.struct_with_mapping == ["Order"]
    w = es.function("withdrawTo")
    assert "_close" in w.internal_calls and w.writes[0].op == "delete" and w.line_start > 0
    assert any(a.op == "downcast" for a in facts("arith/Vuln_CreditLine.sol").function("borrow").arithmetic)


def test_report_roundtrip(tmp_path):
    r = analyze(DEV / "access/Vuln_Treasury.sol")
    back = StaticReport.load(r.save(tmp_path / "r.json"))
    assert back.findings == r.findings and back.facts.function("setOwner").writes == r.facts.function("setOwner").writes


# ---------- detector: ca báo (bản lỗi) và ca không báo (bản sửa) ----------
CASES = [
    ("missing_access_control", "access/Vuln_Treasury.vy", "access/Fixed_Treasury.vy"),
    ("missing_access_control", "access/Vuln_Treasury.sol", "access/Fixed_Treasury.sol"),
    ("unchecked_call", "unchecked/Vuln_Exchange.vy", "unchecked/Fixed_Exchange.vy"),
    ("unchecked_call", "unchecked/Vuln_TokenVault.sol", "unchecked/Fixed_TokenVault.sol"),
    ("reentrancy_cei", "reentrancy/Vuln_Bank.vy", "reentrancy/Fixed_Bank.vy"),
    ("reentrancy_cei", "reentrancy/Vuln_EthVault.vy", "reentrancy/Fixed_EthVault.vy"),
    ("spot_price_oracle", "oracle/Vuln_SpotLending.vy", "oracle/Fixed_SpotLending.vy"),
    ("stale_oracle", "oracle/Vuln_FeedLending.vy", "oracle/Fixed_FeedLending.vy"),
    ("balance_as_accounting", "inflation/Vuln_Vault.vy", "inflation/Fixed_Vault.vy"),
    ("rounding_down_debit", "rounding/Vuln_RoundingVault.vy", "rounding/Fixed_RoundingVault.vy"),
    ("integer_overflow", "arith/Vuln_TimeLock.sol", "arith/Vuln_CreditLine.sol"),
    ("unsafe_downcast", "arith/Vuln_CreditLine.sol", "arith/Fixed_CreditLine.sol"),
    ("instant_share_payout", "flashloan/Vuln_RewardPool.vy", "flashloan/Fixed_RewardPool.vy"),
    ("missing_slippage", "slippage/Vuln_Zapper.vy", "slippage/Fixed_Zapper.vy"),
    ("fee_on_transfer_credit", "composability/Vuln_FeeVault.vy", "composability/Fixed_FeeVault.vy"),
    ("unprotected_payout", "composability/Vuln_Leverage.vy", "composability/Fixed_Leverage.vy"),
    ("mapping_struct_delete", "state/Vuln_Escrow.sol", "reentrancy/Vuln_Bank.vy"),
    ("movable_vote_weight", "governance/Vuln_Governor.vy", "governance/Fixed_Governor.vy"),
]


@pytest.mark.parametrize("name, positive, negative", CASES, ids=[f"{c[0]}-{c[1].split('/')[1]}" for c in CASES])
def test_detector_positive_and_negative(name, positive, negative):
    assert name in detectors_of(positive)
    assert name not in detectors_of(negative)


def test_every_detector_has_a_case():
    assert {c[0] for c in CASES} == set(REGISTRY)


def test_findings_point_to_defining_function():
    """Hàm internal được trải phẳng: cảnh báo trỏ về hàm chứa dòng lỗi (so với cột vuln_function)."""
    f = next(x for x in analyze(DEV / "oracle/Vuln_SpotLending.vy").findings if x.detector == "spot_price_oracle")
    assert f.function == "_price" and f.hints["entrypoint"] == "borrow"
