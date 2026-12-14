"""Check the versioned PoC-validation engine revision against its source lock."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOCK = Path(__file__).with_name("stage4_engine_source_lock.json")
PARENT = Path(__file__).with_name("engine_source_lock_v2.json")


def snapshot() -> dict:
    paths = sorted(set(
        p for pattern in ("core/**/*.py", "rq3/*.py", "shared/**/*.py")
        for p in ROOT.glob(pattern) if p.is_file()
    ) | {Path(__file__), Path(__file__).with_name("adjudication_v2.py"),
         Path(__file__).with_name("test_adjudication_v2.py")})
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(
        p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in paths}
    tree = hashlib.sha256("\n".join(f"{name}:{digest}" for name, digest in hashes.items()).encode()).hexdigest()
    return {
        "schema_version": 1,
        "status": "stage4_poc_validation_revision_not_final_evaluation_engine",
        "parent_stage2_engine_lock_sha256": hashlib.sha256(
            PARENT.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "hash_mode": "sha256 of bytes with CRLF normalized to LF",
        "source_tree_sha256": tree,
        "files_sha256_lf": hashes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the versioned snapshot after review")
    args = parser.parse_args()
    current = snapshot()
    if args.write:
        LOCK.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif not LOCK.exists() or json.loads(LOCK.read_text(encoding="utf-8")) != current:
        print("BLOCKED: stage 4 engine source differs from its versioned lock")
        return 1
    print(f"OK: {len(current['files_sha256_lf'])} engine files; stage 4 revision locked, protocol draft")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
