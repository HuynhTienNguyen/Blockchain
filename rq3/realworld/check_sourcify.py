"""Probe Sourcify for verified sources & compiler settings of Beanstalk and Euler."""
from __future__ import annotations

import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from eth_utils import to_checksum_address

HERE = Path(__file__).resolve().parent
EVIDENCE_DIR = HERE / "evidence"
SOURCIFY_DIR = EVIDENCE_DIR / "sourcify"

TARGETS = [
    ("beanstalk-2022-04", "GovernanceFacet", "0xf480ee81a54e21be47aa02d0f9e29985bc7667c4"),
    ("euler-v1-2023-03", "EToken", "0x1e21cac3eb590a5f5482e1cce07174dcdb7f7fce"),
    ("euler-v1-2023-03", "RiskManager", "0xe83b69edfd12e477fe47152c0e1d65576b91a1cf"),
    ("euler-v1-2023-03", "Liquidation", "0x0bf04952a5b3ef6bad343c2218f584a7413bb44d"),
]


def _fetch_json(url: str) -> Any | None:
    req = urllib.request.Request(url, headers={"User-Agent": "rq3-sourcify-probe/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def main() -> int:
    for case_id, label, raw_addr in TARGETS:
        addr = to_checksum_address(raw_addr)
        match_type = None
        for kind in ("full_match", "partial_match"):
            meta = _fetch_json(f"https://repo.sourcify.dev/contracts/{kind}/1/{addr}/metadata.json")
            if meta is not None:
                match_type = kind
                break

        if match_type is None:
            print(f"[NOT FOUND] {case_id} {label} ({addr}): not on Sourcify")
            continue

        files_resp = _fetch_json(f"https://sourcify.dev/server/files/any/1/{addr}")
        files = files_resp.get("files", []) if isinstance(files_resp, dict) else (files_resp or [])
        out_dir = SOURCIFY_DIR / case_id / label
        out_dir.mkdir(parents=True, exist_ok=True)

        sol_count = 0
        for f in files:
            name = f.get("name") or Path(f.get("path", "")).name
            content = f.get("content", "")
            if name.endswith(".sol"):
                sol_count += 1
            rel = f.get("path") or name
            # Normalize relative path under out_dir
            clean_rel = rel.lstrip("/").replace("sources/", "")
            target_file = out_dir / clean_rel
            target_file.parent.mkdir(parents=True, exist_ok=True)
            target_file.write_text(content, encoding="utf-8")

        comp = meta.get("compiler", {}).get("version", "?")
        opt = meta.get("settings", {}).get("optimizer", {})
        print(
            f"[FOUND:{match_type}] {case_id} {label} ({addr}): "
            f"compiler={comp}, optimizer={opt}, sol_files={sol_count}, saved={out_dir}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
