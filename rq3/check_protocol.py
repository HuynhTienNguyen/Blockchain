"""Read-only preflight for the frozen RQ3 evaluation protocol."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(__file__).with_name("evaluation_protocol.json")

sys.path.insert(0, str(ROOT))

from core.dataset import Dataset  # noqa: E402
from core.dynamic.fuzzer import MAX_LEN  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-clean", action="store_true", help="fail if Git has staged, modified or untracked files")
    args = parser.parse_args()

    raw = CONFIG.read_bytes()
    cfg = json.loads(raw)
    ds = Dataset()
    manifest = ds.check_ready()
    samples = sorted(e.file for e in ds.entries("heldout") if e.role == "sample")
    expected = sorted(cfg["sample_ids"])
    errors = []
    if manifest["dataset_version"] != cfg["dataset_version"]:
        errors.append("dataset_version does not match the frozen protocol")
    if samples != expected or len(samples) != 6:
        errors.append(f"heldout sample list differs: actual={samples}, expected={expected}")
    if MAX_LEN != cfg["max_top_level_actions_per_sequence"]:
        errors.append(f"MAX_LEN={MAX_LEN} differs from protocol limit")
    if cfg["dynamic_seeds"] != [0, 1, 2, 3, 4] or cfg["budget_sequences_per_seed"] != 3000:
        errors.append("seed/budget fields differ from rq3-heldout-v1")

    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    dirty = bool(status)
    if args.require_clean and dirty:
        errors.append("Git worktree is not clean; commit the evaluation implementation before the main heldout run")

    print(f"protocol_id: {cfg['protocol_id']}")
    print(f"protocol_sha256: {hashlib.sha256(raw).hexdigest()}")
    print(f"dataset_version: {manifest['dataset_version']}")
    print(f"samples: {len(samples)}")
    print(f"HEAD: {head}")
    print(f"git_dirty: {str(dirty).lower()}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
