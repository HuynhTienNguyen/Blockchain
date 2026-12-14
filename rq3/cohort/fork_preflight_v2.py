"""Read-only archive-RPC probe for the two pinned RQ3 v2 mainnet forks.

The endpoint is read from MAINNET_FORKING_URL and is never printed. A successful
probe writes a small lock of block and code hashes, not a fork-state snapshot.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK = HERE / "fork_rpc_probe_v2.json"
RPC_ENV = "MAINNET_FORKING_URL"
WETH = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
FORKS = {
    "dvdf/curvy-puppet": {
        "block": 20190356,
        "contracts": {
            "permit2": "0x000000000022D473030F116dDEE9F6B43aC78BA3",
            "curve_steth_eth": "0xDC24316b9AE028F1497c275EB9192a3Ea0f67022",
            "steth": "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
            "weth": WETH,
        },
    },
    "dvdf/puppet-v3": {
        "block": 15450164,
        "contracts": {
            "uniswap_v3_factory": "0x1F98431c8aD98523631AE4a59f267346ea31F984",
            "position_manager": "0xC36442b4a4522E871399CD717aBDD847Ab11FE88",
            "weth": WETH,
        },
    },
}


class ProbeError(RuntimeError):
    pass


def rpc_call(url: str, method: str, params: list) -> object:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    request = urllib.request.Request(url, payload, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except Exception as exc:
        # HTTP error messages can contain the credential-bearing URL.
        raise ProbeError(f"RPC request failed for {method} ({type(exc).__name__})") from None
    if not isinstance(data, dict) or data.get("error") or "result" not in data:
        raise ProbeError(f"RPC returned no valid result for {method}")
    return data["result"]


def probe(url: str, call=rpc_call) -> dict:
    if call(url, "eth_chainId", []) != "0x1":
        raise ProbeError("RPC is not Ethereum mainnet (chain ID 1)")
    result = {"schema_version": 1, "chain_id": 1, "forks": {}}
    for sample_id, spec in FORKS.items():
        block = spec["block"]
        tag = hex(block)
        header = call(url, "eth_getBlockByNumber", [tag, False])
        if (not isinstance(header, dict) or header.get("number") != tag
                or not isinstance(header.get("hash"), str)
                or len(header["hash"]) != 66):
            raise ProbeError(f"historical block {block} unavailable or malformed")
        contracts = {}
        for name, address in spec["contracts"].items():
            code = call(url, "eth_getCode", [address, tag])
            if not isinstance(code, str) or not code.startswith("0x") or len(code) <= 2:
                raise ProbeError(f"historical code unavailable: {sample_id}/{name} at {block}")
            try:
                raw = bytes.fromhex(code[2:])
            except ValueError:
                raise ProbeError(f"malformed historical code: {sample_id}/{name}") from None
            contracts[name] = {"address": address, "code_sha256": hashlib.sha256(raw).hexdigest()}
        result["forks"][sample_id] = {"block": block, "block_hash": header["hash"],
                                      "contracts": contracts}
    return result


def main() -> int:
    url = os.environ.get(RPC_ENV)
    if not url:
        print(f"BLOCKED: set {RPC_ENV} to an archive mainnet RPC endpoint", file=sys.stderr)
        return 2
    try:
        result = probe(url)
    except ProbeError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1
    LOCK.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for sample_id, item in result["forks"].items():
        print(f"OK: {sample_id} block {item['block']} hash {item['block_hash']}")
    print(f"Wrote {LOCK.relative_to(HERE.parent.parent)}; fork runtime setup remains to be validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
