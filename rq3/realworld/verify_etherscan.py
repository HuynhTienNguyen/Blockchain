"""Verify Beanstalk and Euler deployed bytecode using Etherscan verified Standard JSON."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE_DIR = HERE / "evidence"
ETHERSCAN_DIR = EVIDENCE_DIR / "etherscan"
REGISTRY_PATH = HERE / "candidate_incidents_v1.json"

TARGETS = [
    ("beanstalk-2022-04", "GovernanceFacet", "0xf480eE81a54E21Be47aa02D0F9E29985Bc7667c4"),
    ("euler-v1-2023-03", "EToken", "0x1E21CAc3eB590a5f5482e1CCe07174DcDb7f7FCe"),
    ("euler-v1-2023-03", "RiskManager", "0xe83B69EdfD12e477fe47152C0e1D65576B91A1cf"),
    ("euler-v1-2023-03", "Liquidation", "0x0Bf04952a5b3eF6bAD343C2218F584a7413bb44d"),
]


def _strip_cbor_metadata(bytecode: bytes) -> bytes:
    if len(bytecode) < 4:
        return bytecode
    meta_len = int.from_bytes(bytecode[-2:], "big")
    if 0 < meta_len < len(bytecode) - 2 and bytecode[-2 - meta_len : -2 - meta_len + 1] in (b"\xa1", b"\xa2", b"\xa3"):
        return bytecode[: -2 - meta_len]
    return bytecode


def _fetch_etherscan(addr: str, api_key: str) -> dict[str, Any]:
    url = (
        f"https://api.etherscan.io/v2/api?chainid=1&module=contract"
        f"&action=getsourcecode&address={addr}&apikey={api_key}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "rq3-etherscan-verify/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("status") != "1" or not data.get("result"):
        raise RuntimeError(f"Etherscan error for {addr}: {data}")
    return data["result"][0]


def _rpc(rpc_url: str, method: str, params: list[Any]) -> Any:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(rpc_url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if body.get("error") is not None:
        raise RuntimeError(f"RPC {method} error: {body['error']}")
    return body["result"]


def _mask_immutables(raw: bytes, imm_refs: dict[str, Any]) -> bytes:
    buf = bytearray(raw)
    for slots in imm_refs.values():
        for slot in slots:
            start = int(slot["start"])
            length = int(slot["length"])
            if start + length <= len(buf):
                buf[start : start + length] = b"\x00" * length
    return bytes(buf)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-key", default=os.environ.get("ETHERSCAN_API_KEY", ""))
    parser.add_argument("--rpc-url", default=os.environ.get("ETHERSCAN_RPC_URL", os.environ.get("ETH_RPC_URL", "")))
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.api_key or not args.rpc_url:
        print("ERROR: pass --api-key (or ETHERSCAN_API_KEY) and --rpc-url (or ETH_RPC_URL)", file=sys.stderr)
        return 1

    import solcx

    ETHERSCAN_DIR.mkdir(parents=True, exist_ok=True)
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in registry["candidates"]}
    case_results: dict[str, list[bool]] = {}

    for case_id, label, addr in TARGETS:
        case = by_id[case_id]
        block = case["preincident_block"]
        onchain_hex = _rpc(args.rpc_url, "eth_getCode", [addr, hex(block)])
        onchain_bytes = bytes.fromhex(onchain_hex[2:])
        onchain_stripped = _strip_cbor_metadata(onchain_bytes)

        info = _fetch_etherscan(addr, args.api_key)
        cname = info["ContractName"]
        ver_match = re.search(r"(\d+\.\d+\.\d+)", info["CompilerVersion"])
        solc_ver = ver_match.group(1) if ver_match else ""
        if solc_ver not in [str(v) for v in solcx.get_installed_solc_versions()]:
            solcx.install_solc(solc_ver)

        src_raw = info["SourceCode"]
        if src_raw.startswith("{{") and src_raw.endswith("}}"):
            std_in = json.loads(src_raw[1:-1])
        else:
            runs = int(info.get("Runs") or 200)
            opt = info.get("OptimizationUsed") == "1"
            std_in = {
                "language": "Solidity",
                "sources": {f"{cname}.sol": {"content": src_raw}},
                "settings": {"optimizer": {"enabled": opt, "runs": runs}},
            }

        settings = std_in.setdefault("settings", {})
        settings["outputSelection"] = {
            "*": {"*": ["evm.deployedBytecode.object", "evm.deployedBytecode.immutableReferences"]}
        }
        out = solcx.compile_standard(std_in, solc_version=solc_ver)

        matched = False
        matched_detail = {}
        for fkey, contracts in out.get("contracts", {}).items():
            if cname in contracts:
                bc_obj = contracts[cname]["evm"]["deployedBytecode"]
                comp_bytes = bytes.fromhex(bc_obj["object"])
                comp_stripped = _strip_cbor_metadata(comp_bytes)
                imm_refs = bc_obj.get("immutableReferences") or {}
                exact_match = comp_stripped == onchain_stripped
                masked_match = (
                    len(comp_stripped) == len(onchain_stripped)
                    and _mask_immutables(comp_stripped, imm_refs) == _mask_immutables(onchain_stripped, imm_refs)
                )
                matched = exact_match or masked_match
                matched_detail = {
                    "file": fkey,
                    "contract": cname,
                    "solc_version": solc_ver,
                    "onchain_len": len(onchain_bytes),
                    "compiled_len": len(comp_bytes),
                    "exact_stripped_match": exact_match,
                    "immutable_masked_match": masked_match,
                    "onchain_stripped_sha256": hashlib.sha256(onchain_stripped).hexdigest(),
                }
                break

        ev_file = ETHERSCAN_DIR / f"{case_id}_{label}.json"
        ev_file.write_text(
            json.dumps({"metadata": matched_detail, "standard_json": std_in}, indent=2) + "\n",
            encoding="utf-8",
        )
        case_results.setdefault(case_id, []).append(matched)
        print(f"[{ 'MATCH' if matched else 'MISMATCH' }] {case_id} {label}: {matched_detail}")

    if args.write:
        for cid, flags in case_results.items():
            if all(flags):
                ev_rel = f"rq3/realworld/evidence/etherscan/{cid}_GovernanceFacet.json" if cid == "beanstalk-2022-04" else f"rq3/realworld/evidence/etherscan/{cid}_EToken.json"
                by_id[cid]["deployment_bytecode_match"] = {
                    "verified": True,
                    "via": "etherscan_standard_json",
                    "evidence_ref": ev_rel,
                }
        REGISTRY_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {REGISTRY_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
