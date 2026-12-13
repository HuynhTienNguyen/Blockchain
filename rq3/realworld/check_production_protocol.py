"""Preflight gate for Step 5: verify locked production protocol, admitted cases, and Git state."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.dynamic.fuzzer import MAX_LEN  # noqa: E402
from rq3.realworld.check_admission import missing_evidence  # noqa: E402

PROTOCOL_PATH = HERE / "production_protocol_v1.json"
SCOPE_V2_PATH = HERE / "scope_v2.json"
REGISTRY_PATH = HERE / "candidate_incidents_v1.json"


def _has_null(obj) -> bool:
    if obj is None:
        return True
    if isinstance(obj, dict):
        return any(_has_null(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_has_null(v) for v in obj)
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, default=PROTOCOL_PATH)
    parser.add_argument("--scope", type=Path, default=SCOPE_V2_PATH)
    parser.add_argument("--require-clean", action="store_true", help="fail if Git worktree is dirty")
    args = parser.parse_args()

    raw = args.protocol.read_bytes()
    proto = json.loads(raw)
    scope = json.loads(args.scope.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in registry["candidates"]}

    errors: list[str] = []
    if _has_null(proto):
        errors.append("production_protocol_v1.json contains null/draft fields")
    if proto.get("status") != "locked":
        errors.append("production_protocol_v1.json status is not 'locked'")
    if proto.get("scope_id") != scope.get("scope_id"):
        errors.append("scope_id mismatch between protocol and scope_v2.json")
    if MAX_LEN != proto.get("max_top_level_actions_per_sequence"):
        errors.append(f"MAX_LEN={MAX_LEN} differs from protocol")
    if proto.get("dynamic_seeds") != [0, 1, 2, 3, 4] or proto.get("budget_sequences_per_seed") != 3000:
        errors.append("seed/budget mismatch")

    for cid in proto.get("case_ids", []):
        case = by_id.get(cid)
        if not case:
            errors.append(f"missing case in registry: {cid}")
            continue
        missing = missing_evidence(case)
        if missing:
            errors.append(f"{cid} is not admissible: {', '.join(missing)}")
        p_case = proto["cases"].get(cid, {})
        for field in ("source_revision", "preincident_block", "preincident_block_hash", "state_snapshot_sha256", "state_snapshot_path"):
            if p_case.get(field) != case.get(field):
                errors.append(f"{cid} field mismatch: {field}")
        if not (ROOT / p_case.get("model_contract", "")).is_file():
            errors.append(f"{cid} missing model_contract: {p_case.get('model_contract')}")

    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
    if args.require_clean and dirty:
        errors.append("Git worktree is dirty; commit before running production S/D/G evaluation")

    print(f"protocol_id: {proto['protocol_id']}")
    print(f"protocol_sha256: {hashlib.sha256(raw).hexdigest()}")
    print(f"admitted_cases: {len(proto['case_ids'])}")
    print(f"HEAD: {head}")
    print(f"git_dirty: {str(dirty).lower()}")
    for err in errors:
        print(f"ERROR: {err}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
