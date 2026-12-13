"""Step 2 helper: verify local source revisions/hashes and fetch on-chain pre-incident metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

REGISTRY_PATH = Path(__file__).with_name("candidate_incidents_v1.json")
ROOT = REGISTRY_PATH.parents[2]
EVIDENCE_DIR = Path(__file__).with_name("evidence")

# Primary deployed contract addresses on Ethereum mainnet (chain_id=1) for each incident.
MAINNET_TARGETS: dict[str, list[tuple[str, str]]] = {
    "harvest-2020-10": [
        ("VaultUSDC", "0xf0358e8c3CD5Fa238a29301d0bEa3D63A17bEdBE"),
        ("VaultUSDT", "0x053c80eA73Dc6941F518a68E2FC52Ac45BDE7c9C"),
    ],
    "cream-amp-2021-08": [
        ("crAMP", "0x2Db6c82CE72C8d7D770ba1b5F5Ed0b6E075066d6"),
        ("Comptroller", "0x3d5BC3c8d13dcB8bF317092d84783c2697AE9258"),
    ],
    "beanstalk-2022-04": [
        ("BeanstalkDiamond", "0xC1E088fC1323b20BCBee9bd1B9fC9546db5624C5"),
    ],
    "euler-v1-2023-03": [
        ("EulerProxy", "0x27182842E098f60e3D576794A5bFFb0777E025d3"),
    ],
}


def _rpc_call(rpc_url: str, method: str, params: list[Any]) -> Any:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(rpc_url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "error" in body and body["error"] is not None:
        raise RuntimeError(f"RPC {method} error: {body['error']}")
    return body["result"]


def verify_local_sources(case: dict[str, Any]) -> list[str]:
    """Check local git revision and SHA-256 of every pinned source file."""
    errors: list[str] = []
    root = case.get("source_root")
    if not isinstance(root, str) or not root:
        return ["missing source_root"]
    repo = (ROOT / root).resolve()
    if not repo.is_dir():
        return [f"missing local directory: {root}"]

    proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True)
    head = proc.stdout.strip() if proc.returncode == 0 else None
    if head != case.get("source_revision"):
        errors.append(f"HEAD mismatch: actual={head}, expected={case.get('source_revision')}")

    for rel, expected_sha in (case.get("source_files_sha256") or {}).items():
        fpath = repo / rel
        if not fpath.is_file():
            errors.append(f"missing source file: {rel}")
            continue
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if actual_sha != expected_sha:
            errors.append(f"sha256 mismatch for {rel}: actual={actual_sha}")
    return errors


def fetch_onchain_metadata(case: dict[str, Any], rpc_url: str) -> dict[str, Any]:
    """Fetch tx block, pre-incident block hash, and runtime bytecode at pre-incident block."""
    tx_hash = case["reference_transaction"]
    tx = _rpc_call(rpc_url, "eth_getTransactionByHash", [tx_hash])
    if not tx or not tx.get("blockNumber"):
        raise RuntimeError(f"Transaction not found on chain: {tx_hash}")

    tx_block = int(tx["blockNumber"], 16)
    pre_block = tx_block - 1
    blk = _rpc_call(rpc_url, "eth_getBlockByNumber", [hex(pre_block), False])
    if not blk or not blk.get("hash"):
        raise RuntimeError(f"Block {pre_block} not found")

    contracts: list[dict[str, Any]] = []
    for label, addr in MAINNET_TARGETS.get(case["id"], []):
        code = _rpc_call(rpc_url, "eth_getCode", [addr, hex(pre_block)])
        raw_bytes = bytes.fromhex(code[2:]) if isinstance(code, str) and code.startswith("0x") else b""
        contracts.append(
            {
                "label": label,
                "address": addr,
                "code_bytes_len": len(raw_bytes),
                "runtime_bytecode_sha256": hashlib.sha256(raw_bytes).hexdigest() if raw_bytes else None,
            }
        )

    return {
        "case_id": case["id"],
        "reference_transaction": tx_hash,
        "tx_block": tx_block,
        "preincident_block": pre_block,
        "preincident_block_hash": blk["hash"],
        "contracts": contracts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rpc-url", default=os.environ.get("ETH_RPC_URL", ""), help="Ethereum mainnet archive RPC URL")
    parser.add_argument("--write", action="store_true", help="Write fetched pre-incident block & evidence files")
    args = parser.parse_args()

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    all_ok = True

    for case in registry["candidates"]:
        cid = case["id"]
        src_errs = verify_local_sources(case)
        if src_errs:
            all_ok = False
            print(f"[LOCAL FAIL] {cid}: {'; '.join(src_errs)}")
        else:
            print(f"[LOCAL OK]   {cid}: revision & {len(case['source_files_sha256'])} source hashes verified")

        if args.rpc_url:
            try:
                info = fetch_onchain_metadata(case, args.rpc_url)
                print(
                    f"[ONCHAIN OK] {cid}: preincident_block={info['preincident_block']} "
                    f"hash={info['preincident_block_hash'][:18]}... contracts={len(info['contracts'])}"
                )
                if args.write:
                    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
                    ev_path = EVIDENCE_DIR / f"{cid}_onchain.json"
                    ev_path.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
                    case["preincident_block"] = info["preincident_block"]
                    case["preincident_block_hash"] = info["preincident_block_hash"]
            except Exception as exc:  # noqa: BLE001
                all_ok = False
                print(f"[ONCHAIN FAIL] {cid}: {exc}")

    if args.write and args.rpc_url:
        REGISTRY_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {REGISTRY_PATH}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
