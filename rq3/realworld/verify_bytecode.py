"""Resolve mainnet proxy/diamond/module implementations at preincident_block and verify bytecode."""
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

from eth_utils import function_signature_to_4byte_selector as selector

REGISTRY_PATH = Path(__file__).with_name("candidate_incidents_v1.json")
ROOT = REGISTRY_PATH.parents[2]
EVIDENCE_DIR = Path(__file__).with_name("evidence")

EIP1967_IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
ZEPPELINOS_IMPL_SLOT = "0x7050c9e0f4ca769c69bd3a8ef740bc37934f8e2c036e5a723fd8ee048ed3f8c3"


def _rpc(rpc_url: str, method: str, params: list[Any]) -> Any:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(rpc_url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if body.get("error") is not None:
        raise RuntimeError(f"RPC {method} error: {body['error']}")
    return body["result"]


def _eth_call(rpc_url: str, to: str, sig: str, arg_words: list[int] | None = None, block: int = 0) -> bytes:
    data = selector(sig)
    for w in arg_words or []:
        data += w.to_bytes(32, "big")
    res = _rpc(rpc_url, "eth_call", [{"to": to, "data": "0x" + data.hex()}, hex(block)])
    return bytes.fromhex(res[2:]) if isinstance(res, str) and res.startswith("0x") else b""


def _addr_from_word(word: bytes | str) -> str | None:
    raw = bytes.fromhex(word[2:]) if isinstance(word, str) and word.startswith("0x") else word
    if not raw or len(raw) < 32 or int.from_bytes(raw[-20:], "big") == 0:
        return None
    return "0x" + raw[-20:].hex()


def _strip_cbor_metadata(bytecode: bytes) -> bytes:
    """Strip trailing Solidity CBOR metadata (last 2 bytes encode metadata length)."""
    if len(bytecode) < 4:
        return bytecode
    meta_len = int.from_bytes(bytecode[-2:], "big")
    if 0 < meta_len < len(bytecode) - 2 and bytecode[-2 - meta_len : -2 - meta_len + 1] in (b"\xa1", b"\xa2", b"\xa3"):
        return bytecode[: -2 - meta_len]
    return bytecode


def _get_code_info(rpc_url: str, addr: str, block: int) -> dict[str, Any]:
    hex_code = _rpc(rpc_url, "eth_getCode", [addr, hex(block)])
    raw = bytes.fromhex(hex_code[2:]) if isinstance(hex_code, str) and hex_code.startswith("0x") else b""
    stripped = _strip_cbor_metadata(raw)
    return {
        "address": addr,
        "code_bytes_len": len(raw),
        "runtime_sha256": hashlib.sha256(raw).hexdigest() if raw else None,
        "stripped_sha256": hashlib.sha256(stripped).hexdigest() if stripped else None,
    }


def _collect_imported_sources(repo: Path, base_path: Path, entry_rel: str) -> dict[str, dict[str, str]]:
    """Collect only the entry file and its transitive Solidity imports."""
    sources: dict[str, dict[str, str]] = {}
    queue = [entry_rel]
    seen: set[str] = set()
    import_re = re.compile(r'import\s+(?:[^;]*?\s+from\s+)?["\']([^"\']+)["\']\s*;')

    def _resolve_disk(key: str) -> Path | None:
        if key.startswith("@") or "/" in key and not (base_path / key).is_file():
            for nm_base in (repo, base_path):
                cand = nm_base / "node_modules" / key
                if cand.is_file():
                    return cand
        cand = base_path / key
        return cand if cand.is_file() else None

    while queue:
        cur = queue.pop(0)
        if cur in seen:
            continue
        seen.add(cur)
        disk = _resolve_disk(cur)
        if disk is None:
            continue
        text = disk.read_text(encoding="utf-8")
        sources[cur] = {"content": text}
        for imp in import_re.findall(text):
            if imp.startswith("."):
                resolved = (Path(cur).parent / imp).as_posix()
                # Normalize '..' segments
                parts: list[str] = []
                for p in resolved.split("/"):
                    if p == "..":
                        if parts:
                            parts.pop()
                    elif p and p != ".":
                        parts.append(p)
                nxt = "/".join(parts)
            else:
                nxt = imp
            if nxt not in seen:
                queue.append(nxt)
    return sources


def _try_compile_standard_and_compare(
    source_root: str,
    base_subdir: str,
    rel_file: str,
    contract_name: str,
    solc_version: str,
    onchain_stripped_sha256: str | None,
    *,
    runs: int = 200,
    install_solc: bool = False,
) -> dict[str, Any]:
    """Compile using solcx.compile_standard with transitive-only in-memory sources."""
    repo = (ROOT / source_root).resolve()
    base_path = repo / base_subdir if base_subdir else repo
    if not (base_path / rel_file).is_file():
        return {"compiled": False, "matched": False, "reason": f"missing {rel_file}"}
    try:
        import solcx

        installed = [str(v) for v in solcx.get_installed_solc_versions()]
        if solc_version not in installed:
            if install_solc:
                solcx.install_solc(solc_version)
            else:
                return {"compiled": False, "matched": False, "reason": f"solc {solc_version} not installed (have {installed})"}

        sources = _collect_imported_sources(repo, base_path, rel_file)

        std_input = {
            "language": "Solidity",
            "sources": sources,
            "settings": {
                "optimizer": {"enabled": True, "runs": runs},
                "outputSelection": {rel_file: {contract_name: ["evm.deployedBytecode.object"]}},
            },
        }
        out = solcx.compile_standard(std_input, solc_version=solc_version)
        rt_hex = out["contracts"][rel_file][contract_name]["evm"]["deployedBytecode"]["object"]
        rt_bytes = bytes.fromhex(rt_hex)
        compiled_stripped = hashlib.sha256(_strip_cbor_metadata(rt_bytes)).hexdigest()
        return {
            "compiled": True,
            "matched": compiled_stripped == onchain_stripped_sha256,
            "compiled_bytes_len": len(rt_bytes),
            "compiled_stripped_sha256": compiled_stripped,
            "onchain_stripped_sha256": onchain_stripped_sha256,
        }
    except Exception as exc:  # noqa: BLE001
        detail = getattr(exc, "stderr_data", None) or str(exc)
        first_line = next((ln.strip() for ln in str(detail).splitlines() if "Error" in ln or ln.strip()), str(exc))
        return {"compiled": False, "matched": False, "reason": first_line}


def _try_compile_and_compare(
    source_root: str,
    rel_file: str,
    contract_name: str,
    solc_version: str,
    onchain_stripped_sha256: str | None,
    *,
    runs: int = 200,
    install_solc: bool = False,
) -> dict[str, Any]:
    """Attempt local solcx compilation and compare stripped runtime bytecode."""
    repo = (ROOT / source_root).resolve()
    target = repo / rel_file
    if not target.is_file():
        return {"compiled": False, "matched": False, "reason": f"missing {rel_file}"}
    try:
        import solcx

        installed = [str(v) for v in solcx.get_installed_solc_versions()]
        if solc_version not in installed:
            if install_solc:
                solcx.install_solc(solc_version)
            else:
                return {"compiled": False, "matched": False, "reason": f"solc {solc_version} not installed (have {installed})"}

        base_path = repo / "protocol" if (repo / "protocol").is_dir() and rel_file.startswith("protocol/") else repo
        remappings = []
        for nm_base in (repo, repo / "protocol"):
            nm = nm_base / "node_modules"
            if nm.is_dir():
                remappings.append(f"@openzeppelin/={(nm / '@openzeppelin').as_posix()}/")
        rel_target = target.relative_to(base_path).as_posix()
        compile_kwargs: dict[str, Any] = {
            "output_values": ["bin-runtime"],
            "solc_version": solc_version,
            "allow_paths": repo.as_posix(),
            "import_remappings": remappings or None,
            "optimize": True,
            "optimize_runs": runs,
        }
        prev_cwd = Path.cwd()
        try:
            os.chdir(base_path)
            if not solc_version.startswith("0.5."):
                compile_kwargs["base_path"] = "."
            out = solcx.compile_files([rel_target], **compile_kwargs)
        finally:
            os.chdir(prev_cwd)
        key = next((k for k in out if k.endswith(f":{contract_name}")), None)
        if not key:
            return {"compiled": False, "matched": False, "reason": f"contract {contract_name} not in compile output"}
        rt_hex = out[key]["bin-runtime"]
        rt_bytes = bytes.fromhex(rt_hex)
        compiled_stripped = hashlib.sha256(_strip_cbor_metadata(rt_bytes)).hexdigest()
        return {
            "compiled": True,
            "matched": compiled_stripped == onchain_stripped_sha256,
            "compiled_bytes_len": len(rt_bytes),
            "compiled_stripped_sha256": compiled_stripped,
            "onchain_stripped_sha256": onchain_stripped_sha256,
        }
    except Exception as exc:  # noqa: BLE001
        detail = getattr(exc, "stderr_data", None) or str(exc)
        first_line = next((ln.strip() for ln in str(detail).splitlines() if "Error" in ln or ln.strip()), str(exc))
        return {"compiled": False, "matched": False, "reason": first_line}


def resolve_case_implementations(case: dict[str, Any], rpc_url: str, *, install_solc: bool = False) -> dict[str, Any]:
    cid = case["id"]
    block = case["preincident_block"]
    if not isinstance(block, int) or block <= 0:
        raise RuntimeError(f"{cid}: missing preincident_block (run admit_step2.py --write first)")

    items: list[dict[str, Any]] = []
    if cid == "harvest-2020-10":
        for label, proxy in [
            ("VaultUSDC", "0xf0358e8c3CD5Fa238a29301d0bEa3D63A17bEdBE"),
            ("VaultUSDT", "0x053c80eA73Dc6941F518a68E2FC52Ac45BDE7c9C"),
        ]:
            slot_val = _rpc(rpc_url, "eth_getStorageAt", [proxy, ZEPPELINOS_IMPL_SLOT, hex(block)])
            impl = _addr_from_word(slot_val) or _addr_from_word(
                _rpc(rpc_url, "eth_getStorageAt", [proxy, EIP1967_IMPL_SLOT, hex(block)])
            )
            info = _get_code_info(rpc_url, impl, block) if impl else {}
            comp = _try_compile_and_compare(
                case["source_root"], "contracts/Vault.sol", "Vault", "0.5.16", info.get("stripped_sha256"), install_solc=install_solc
            )
            items.append({"label": label, "proxy": proxy, "implementation": info, "compile_check": comp})

    elif cid == "cream-amp-2021-08":
        cr_amp = "0x2Db6c82CE72C8d7D770ba1b5F5Ed0b6E075066d6"
        impl_amp = _addr_from_word(_eth_call(rpc_url, cr_amp, "implementation()", block=block))
        info_amp = _get_code_info(rpc_url, impl_amp, block) if impl_amp else {}
        comp_amp = _try_compile_and_compare(
            case["source_root"], "contracts/CCollateralCapErc20Delegate.sol", "CCollateralCapErc20Delegate", "0.5.16", info_amp.get("stripped_sha256"), install_solc=install_solc
        )
        items.append({"label": "crAMP", "proxy": cr_amp, "implementation": info_amp, "compile_check": comp_amp})

        unitroller = "0x3d5BC3c8d13dcB8bF317092d84783c2697AE9258"
        impl_comp = _addr_from_word(_eth_call(rpc_url, unitroller, "comptrollerImplementation()", block=block))
        info_comp = _get_code_info(rpc_url, impl_comp, block) if impl_comp else {}
        comp_comp = _try_compile_and_compare(
            case["source_root"], "contracts/Comptroller.sol", "Comptroller", "0.5.16", info_comp.get("stripped_sha256"), install_solc=install_solc
        )
        items.append({"label": "Comptroller", "proxy": unitroller, "implementation": info_comp, "compile_check": comp_comp})

    elif cid == "beanstalk-2022-04":
        diamond = "0xC1E088fC1323b20BCBee9bd1B9fC9546db5624C5"
        # GovernanceFacet.vote(uint32) selector
        vote_sel = int.from_bytes(selector("vote(uint32)").ljust(32, b"\x00"), "big")
        facet = _addr_from_word(_eth_call(rpc_url, diamond, "facetAddress(bytes4)", [vote_sel], block=block))
        info = _get_code_info(rpc_url, facet, block) if facet else {}
        comp = _try_compile_standard_and_compare(
            case["source_root"],
            "protocol",
            "contracts/farm/facets/GovernanceFacet/GovernanceFacet.sol",
            "GovernanceFacet",
            "0.7.6",
            info.get("stripped_sha256"),
            runs=1000,
            install_solc=install_solc,
        )
        items.append({"label": "GovernanceFacet", "proxy": diamond, "implementation": info, "compile_check": comp})

    elif cid == "euler-v1-2023-03":
        euler = "0x27182842E098f60e3D576794A5bFFb0777E025d3"
        for label, mod_id, rel, cname in [
            ("EToken", 2, "contracts/modules/EToken.sol", "EToken"),
            ("RiskManager", 4, "contracts/modules/RiskManager.sol", "RiskManager"),
            ("Liquidation", 5, "contracts/modules/Liquidation.sol", "Liquidation"),
        ]:
            impl = _addr_from_word(
                _eth_call(rpc_url, euler, "moduleIdToImplementation(uint256)", [mod_id], block=block)
            )
            info = _get_code_info(rpc_url, impl, block) if impl else {}
            if impl:
                git_commit_raw = _eth_call(rpc_url, impl, "moduleGitCommit()", block=block)
                info["onchain_moduleGitCommit"] = "0x" + git_commit_raw.hex() if git_commit_raw else None
            comp = _try_compile_standard_and_compare(
                case["source_root"], "", rel, cname, "0.8.10", info.get("stripped_sha256"), runs=1000000, install_solc=install_solc
            )
            items.append({"label": label, "proxy": euler, "implementation": info, "compile_check": comp})

    return {
        "case_id": cid,
        "preincident_block": block,
        "preincident_block_hash": case["preincident_block_hash"],
        "implementations": items,
        "all_implementations_have_code": all(bool(i["implementation"].get("code_bytes_len")) for i in items),
        "all_compiled_matched": all(bool(i["compile_check"].get("matched")) for i in items),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rpc-url", default=os.environ.get("ETH_RPC_URL", ""))
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--install-solc", action="store_true")
    args = parser.parse_args()
    if not args.rpc_url:
        print("ERROR: set ETH_RPC_URL or pass --rpc-url", file=sys.stderr)
        return 1

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    for case in registry["candidates"]:
        cid = case["id"]
        res = resolve_case_implementations(case, args.rpc_url, install_solc=args.install_solc)
        ev_rel = f"rq3/realworld/evidence/{cid}_bytecode_match.json"
        if args.write:
            (ROOT / ev_rel).write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
            case["deployment_bytecode_match"] = {
                "verified": bool(res["all_compiled_matched"]),
                "onchain_implementations_resolved": bool(res["all_implementations_have_code"]),
                "evidence_ref": ev_rel,
            }
        print(
            f"{cid}: impls_onchain={res['all_implementations_have_code']}, "
            f"compiled_match={res['all_compiled_matched']}"
        )
        for item in res["implementations"]:
            cc = item["compile_check"]
            print(
                f"  - {item['label']}: impl={item['implementation'].get('address')} "
                f"len={item['implementation'].get('code_bytes_len')} "
                f"matched={cc.get('matched')} ({cc.get('reason', 'ok')})"
            )

    if args.write:
        REGISTRY_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {REGISTRY_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
