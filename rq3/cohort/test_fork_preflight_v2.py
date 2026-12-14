"""The archive probe fails closed without a historical state source."""

from __future__ import annotations

import hashlib

import pytest

from rq3.cohort import fork_preflight_v2 as preflight


def test_missing_rpc_does_not_create_probe_lock(monkeypatch, tmp_path):
    monkeypatch.delenv(preflight.RPC_ENV, raising=False)
    monkeypatch.setattr(preflight, "LOCK", tmp_path / "probe.json")
    assert preflight.main() == 2
    assert not preflight.LOCK.exists()


def test_probe_checks_both_historical_blocks_and_contract_code():
    calls = []

    def fake_call(url, method, params):
        calls.append((method, params))
        if method == "eth_chainId":
            return "0x1"
        if method == "eth_getBlockByNumber":
            return {"number": params[0], "hash": "0x" + "ab" * 32}
        if method == "eth_getCode":
            return "0x6000"
        raise AssertionError(method)

    result = preflight.probe("unused", fake_call)
    assert set(result["forks"]) == set(preflight.FORKS)
    assert len([method for method, _ in calls if method == "eth_getCode"]) == 7
    for sample in result["forks"].values():
        assert all(entry["code_sha256"] == hashlib.sha256(bytes.fromhex("6000")).hexdigest()
                   for entry in sample["contracts"].values())


def test_probe_rejects_unavailable_historical_code():
    def fake_call(url, method, params):
        if method == "eth_chainId":
            return "0x1"
        if method == "eth_getBlockByNumber":
            return {"number": params[0], "hash": "0x" + "ab" * 32}
        return "0x"

    with pytest.raises(preflight.ProbeError, match="historical code unavailable"):
        preflight.probe("unused", fake_call)
