"""Step 3a: Fetch and hash offline historical state snapshots at preincident_block."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any

from eth_utils import function_signature_to_4byte_selector as selector

REGISTRY_PATH = Path(__file__).with_name("candidate_incidents_v1.json")
ROOT = REGISTRY_PATH.parents[2]
SNAPSHOT_DIR = Path(__file__).with_name("snapshots")


def _rpc(rpc_url: str, method: str, params: list[Any]) -> Any:
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode("utf-8")
    req = urllib.request.Request(rpc_url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if body.get("error") is not None:
        raise RuntimeError(f"RPC {method} error: {body['error']}")
    return body["result"]


def _eth_call_uint(rpc_url: str, to: str, sig: str, args_hex: str = "", block: int = 0) -> int:
    data = "0x" + selector(sig).hex() + args_hex
    res = _rpc(rpc_url, "eth_call", [{"to": to, "data": data}, hex(block)])
    raw = bytes.fromhex(res[2:]) if isinstance(res, str) and res.startswith("0x") else b""
    return int.from_bytes(raw[:32], "big") if raw else 0


def _eth_call_uint_safe(rpc_url: str, to: str, sig: str, args_hex: str = "", block: int = 0) -> int | None:
    try:
        return _eth_call_uint(rpc_url, to, sig, args_hex, block=block)
    except Exception:  # noqa: BLE001
        return None


def _eth_call_addr(rpc_url: str, to: str, sig: str, block: int = 0) -> str:
    data = "0x" + selector(sig).hex()
    res = _rpc(rpc_url, "eth_call", [{"to": to, "data": data}, hex(block)])
    raw = bytes.fromhex(res[2:]) if isinstance(res, str) and res.startswith("0x") else b""
    return "0x" + raw[-20:].hex() if len(raw) >= 32 else "0x" + "00" * 20


def _addr_word(addr: str) -> str:
    return addr.lower().replace("0x", "").rjust(64, "0")


def _uint_word(val: int) -> str:
    return hex(val)[2:].rjust(64, "0")


def snapshot_harvest(rpc_url: str, block: int, block_hash: str) -> dict[str, Any]:
    blk = _rpc(rpc_url, "eth_getBlockByNumber", [hex(block), False])
    vault_usdc = "0xf0358e8c3CD5Fa238a29301d0bEa3D63A17bEdBE"
    usdc = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
    usdt = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
    curve_ypool = "0x45F783CCE6B7FF23B2ab2D70e416cdb7D6055f51"

    return {
        "schema_version": 1,
        "case_id": "harvest-2020-10",
        "chain_id": 1,
        "preincident_block": block,
        "preincident_block_hash": block_hash,
        "block_timestamp": int(blk["timestamp"], 16),
        "contracts": {
            "VaultUSDC": vault_usdc,
            "USDC": usdc,
            "USDT": usdt,
            "CurveYPool": curve_ypool,
        },
        "state": {
            "vault_total_supply": str(_eth_call_uint(rpc_url, vault_usdc, "totalSupply()", block=block)),
            "vault_underlying_with_investment": str(
                _eth_call_uint(rpc_url, vault_usdc, "underlyingBalanceWithInvestment()", block=block)
            ),
            "vault_price_per_full_share": str(
                _eth_call_uint(rpc_url, vault_usdc, "getPricePerFullShare()", block=block)
            ),
            "vault_usdc_balance": str(
                _eth_call_uint(rpc_url, usdc, "balanceOf(address)", _addr_word(vault_usdc), block=block)
            ),
            "curve_dai_balance": str(_eth_call_uint(rpc_url, curve_ypool, "balances(int128)", _uint_word(0), block=block)),
            "curve_usdc_balance": str(_eth_call_uint(rpc_url, curve_ypool, "balances(int128)", _uint_word(1), block=block)),
            "curve_usdt_balance": str(_eth_call_uint(rpc_url, curve_ypool, "balances(int128)", _uint_word(2), block=block)),
            "curve_virtual_price": str(_eth_call_uint(rpc_url, curve_ypool, "get_virtual_price()", block=block)),
        },
    }


def snapshot_cream(rpc_url: str, block: int, block_hash: str) -> dict[str, Any]:
    blk = _rpc(rpc_url, "eth_getBlockByNumber", [hex(block), False])
    cr_amp = "0x2Db6c82CE72C8d7D770ba1b5F5Ed0b6E075066d6"
    cr_eth = "0xD06527D5e56A3495252A528C496700637128a54A"
    comptroller = "0x3d5BC3c8d13dcB8bF317092d84783c2697AE9258"
    oracle = _eth_call_addr(rpc_url, comptroller, "oracle()", block=block)

    return {
        "schema_version": 1,
        "case_id": "cream-amp-2021-08",
        "chain_id": 1,
        "preincident_block": block,
        "preincident_block_hash": block_hash,
        "block_timestamp": int(blk["timestamp"], 16),
        "contracts": {
            "crAMP": cr_amp,
            "crETH": cr_eth,
            "Comptroller": comptroller,
            "PriceOracle": oracle,
        },
        "state": {
            "crAMP_cash": str(_eth_call_uint(rpc_url, cr_amp, "getCash()", block=block)),
            "crAMP_total_borrows": str(_eth_call_uint(rpc_url, cr_amp, "totalBorrows()", block=block)),
            "crAMP_total_reserves": str(_eth_call_uint(rpc_url, cr_amp, "totalReserves()", block=block)),
            "crAMP_total_supply": str(_eth_call_uint(rpc_url, cr_amp, "totalSupply()", block=block)),
            "crAMP_exchange_rate": str(_eth_call_uint(rpc_url, cr_amp, "exchangeRateStored()", block=block)),
            "crETH_cash": str(_eth_call_uint(rpc_url, cr_eth, "getCash()", block=block)),
            "crETH_total_borrows": str(_eth_call_uint(rpc_url, cr_eth, "totalBorrows()", block=block)),
            "crETH_exchange_rate": str(_eth_call_uint(rpc_url, cr_eth, "exchangeRateStored()", block=block)),
            "crAMP_oracle_price": str(
                _eth_call_uint(rpc_url, oracle, "getUnderlyingPrice(address)", _addr_word(cr_amp), block=block)
            ),
            "crETH_oracle_price": str(
                _eth_call_uint_safe(rpc_url, oracle, "getUnderlyingPrice(address)", _addr_word(cr_eth), block=block) or 0
            ),
        },
    }


def snapshot_beanstalk(rpc_url: str, block: int, block_hash: str) -> dict[str, Any]:
    blk = _rpc(rpc_url, "eth_getBlockByNumber", [hex(block), False])
    diamond = "0xC1E088fC1323b20BCBee9bd1B9fC9546db5624C5"
    bean = "0xDC59ac4FeFa32293A95889Dc396682858d52e5Db"
    return {
        "schema_version": 1,
        "case_id": "beanstalk-2022-04",
        "chain_id": 1,
        "preincident_block": block,
        "preincident_block_hash": block_hash,
        "block_timestamp": int(blk["timestamp"], 16),
        "contracts": {
            "BeanstalkDiamond": diamond,
            "BEAN": bean,
        },
        "state": {
            "total_roots": str(_eth_call_uint_safe(rpc_url, diamond, "totalRoots()", block=block) or 0),
            "total_stalk": str(_eth_call_uint_safe(rpc_url, diamond, "totalStalk()", block=block) or 0),
            "bean_total_supply": str(_eth_call_uint_safe(rpc_url, bean, "totalSupply()", block=block) or 0),
            "diamond_bean_balance": str(
                _eth_call_uint_safe(rpc_url, bean, "balanceOf(address)", _addr_word(diamond), block=block) or 0
            ),
        },
    }


def snapshot_euler(rpc_url: str, block: int, block_hash: str) -> dict[str, Any]:
    blk = _rpc(rpc_url, "eth_getBlockByNumber", [hex(block), False])
    euler = "0x27182842E098f60e3D576794A5bFFb0777E025d3"
    dai = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
    e_dai = "0xe025E3ca2bE02316033184551D4d3Aa22024D9DC"
    return {
        "schema_version": 1,
        "case_id": "euler-v1-2023-03",
        "chain_id": 1,
        "preincident_block": block,
        "preincident_block_hash": block_hash,
        "block_timestamp": int(blk["timestamp"], 16),
        "contracts": {
            "Euler": euler,
            "DAI": dai,
            "eDAI": e_dai,
        },
        "state": {
            "euler_dai_balance": str(
                _eth_call_uint_safe(rpc_url, dai, "balanceOf(address)", _addr_word(euler), block=block) or 0
            ),
            "edai_total_supply": str(_eth_call_uint_safe(rpc_url, e_dai, "totalSupply()", block=block) or 0),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rpc-url", default=os.environ.get("ETH_RPC_URL", ""))
    args = parser.parse_args()
    if not args.rpc_url:
        print("ERROR: set ETH_RPC_URL or pass --rpc-url", file=sys.stderr)
        return 1

    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "harvest-2020-10": snapshot_harvest,
        "cream-amp-2021-08": snapshot_cream,
        "beanstalk-2022-04": snapshot_beanstalk,
        "euler-v1-2023-03": snapshot_euler,
    }

    for case in registry["candidates"]:
        cid = case["id"]
        if cid not in builders:
            continue
        block = case["preincident_block"]
        bhash = case["preincident_block_hash"]
        snap = builders[cid](args.rpc_url, block, bhash)
        out_path = SNAPSHOT_DIR / f"{cid}_{block}.json"
        raw_bytes = (json.dumps(snap, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        out_path.write_bytes(raw_bytes)
        digest = hashlib.sha256(raw_bytes).hexdigest()
        rel = out_path.relative_to(ROOT).as_posix()
        case["state_snapshot_path"] = rel
        case["state_snapshot_sha256"] = digest
        print(f"[SNAPSHOT OK] {cid}: path={rel} sha256={digest[:18]}...")

    REGISTRY_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {REGISTRY_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
