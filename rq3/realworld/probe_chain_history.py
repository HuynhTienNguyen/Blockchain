"""Read-only transaction/block-history probe; it does not verify archive state."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTRY = HERE / "candidate_incidents_v1.json"
OUTPUT = HERE / "chain_history_probe_v1.json"
ENV = "REALWORLD_RPC_URL"


class HistoryUnavailable(RuntimeError):
    pass


def call(url: str, method: str, params: list) -> object:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.load(response)
    except Exception as exc:
        # Provider error text can contain the credential-bearing endpoint.
        raise HistoryUnavailable(f"{method} failed ({type(exc).__name__})") from None
    if not isinstance(data, dict) or data.get("error") or data.get("result") is None:
        raise HistoryUnavailable(f"{method} returned no result")
    return data["result"]


def probe(url: str, registry: dict, rpc=call) -> dict:
    if rpc(url, "eth_chainId", []) != "0x1":
        raise HistoryUnavailable("endpoint is not Ethereum mainnet")
    cases = {}
    for item in registry["candidates"]:
        tx_hash = item["reference_transaction"]
        tx = rpc(url, "eth_getTransactionByHash", [tx_hash])
        if (not isinstance(tx, dict) or not isinstance(tx.get("hash"), str)
                or tx["hash"].lower() != tx_hash):
            raise HistoryUnavailable(f"transaction unavailable for {item['id']}")
        try:
            incident_block = int(tx["blockNumber"], 16)
        except (KeyError, TypeError, ValueError):
            raise HistoryUnavailable(f"transaction block unavailable for {item['id']}") from None
        prior = incident_block - 1
        header = rpc(url, "eth_getBlockByNumber", [hex(prior), False])
        if (not isinstance(header, dict) or header.get("number") != hex(prior)
                or not isinstance(header.get("hash"), str)
                or re.fullmatch(r"0x[0-9a-fA-F]{64}", header["hash"]) is None):
            raise HistoryUnavailable(f"prior block unavailable for {item['id']}")
        cases[item["id"]] = {
            "reference_transaction": tx_hash,
            "incident_block": incident_block,
            "preincident_block": prior,
            "preincident_block_hash": header["hash"],
        }
    return {"schema_version": 1, "chain_id": 1, "status": "history_only_not_archive_state",
            "cases": cases}


def main() -> int:
    url = os.environ.get(ENV)
    if not url:
        print(f"BLOCKED: set {ENV} to a mainnet RPC endpoint", file=sys.stderr)
        return 2
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    try:
        result = probe(url, registry)
    except HistoryUnavailable as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for case_id, row in result["cases"].items():
        print(f"{case_id}: prior block {row['preincident_block']} {row['preincident_block_hash']}")
    print("History metadata saved; archive state and deployed-bytecode verification remain pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
