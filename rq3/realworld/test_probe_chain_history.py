"""Historical header evidence is pinned to the block before each reference tx."""

from __future__ import annotations

from rq3.realworld.probe_chain_history import probe


def test_history_probe_keeps_only_verified_preincident_headers():
    registry = {"candidates": [
        {"id": "case-a", "reference_transaction": "0x" + "a" * 64},
        {"id": "case-b", "reference_transaction": "0x" + "b" * 64},
    ]}

    def rpc(url, method, params):
        if method == "eth_chainId":
            return "0x1"
        if method == "eth_getTransactionByHash":
            return {"hash": params[0], "blockNumber": "0x64"}
        if method == "eth_getBlockByNumber":
            assert params == ["0x63", False]
            return {"number": "0x63", "hash": "0x" + "c" * 64}
        raise AssertionError(method)

    result = probe("unused", registry, rpc)
    assert result["status"] == "history_only_not_archive_state"
    assert set(result["cases"]) == {"case-a", "case-b"}
    assert all(row["preincident_block"] == 99 for row in result["cases"].values())
