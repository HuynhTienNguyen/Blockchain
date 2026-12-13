"""Fail-closed metadata gate before a production incident joins RQ3 evaluation."""

from __future__ import annotations

import json
import hashlib
import re
import subprocess
import sys
from pathlib import Path

REGISTRY = Path(__file__).with_name("candidate_incidents_v1.json")
ROOT = REGISTRY.parents[2]
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
TX = re.compile(r"0x[0-9a-f]{64}\Z")
BLOCK_HASH = TX


def _local_file(path: str | None) -> Path | None:
    if not isinstance(path, str) or not path:
        return None
    candidate = (ROOT / path).resolve()
    if candidate == ROOT or ROOT not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def _hash_matches(path: str | None, digest: str | None) -> bool:
    local = _local_file(path)
    return bool(local and isinstance(digest, str) and HEX64.fullmatch(digest)
                and hashlib.sha256(local.read_bytes()).hexdigest() == digest)


def _repo_revision(path: str | None) -> str | None:
    if not isinstance(path, str) or not path:
        return None
    repo = (ROOT / path).resolve()
    if ROOT not in repo.parents or not repo.is_dir():
        return None
    result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                            capture_output=True, text=True, timeout=10)
    return result.stdout.strip() if result.returncode == 0 else None


def missing_evidence(case: dict) -> list[str]:
    missing = []
    if case.get("role") != "production_incident_candidate" or case.get("chain_id") != 1:
        missing.append("candidate role and Ethereum chain ID")
    if not isinstance(case.get("first_party_evidence"), str) or not case["first_party_evidence"].startswith("https://"):
        missing.append("first-party incident evidence")
    if not isinstance(case.get("reference_transaction"), str) or not TX.fullmatch(case["reference_transaction"]):
        missing.append("reference transaction hash")
    if not isinstance(case.get("source_revision"), str) or not HEX40.fullmatch(case["source_revision"]):
        missing.append("pinned source revision")
    hashes = case.get("source_files_sha256")
    if not isinstance(hashes, dict) or not hashes or any(
        not isinstance(path, str) or not path or not isinstance(digest, str)
        or not HEX64.fullmatch(digest) for path, digest in hashes.items()
    ):
        missing.append("source file SHA-256 map")
    else:
        source_root = case.get("source_root")
        if not isinstance(source_root, str) or not source_root:
            missing.append("local source root")
        elif _repo_revision(source_root) != case.get("source_revision"):
            missing.append("local source checkout at pinned revision")
        elif any(not _hash_matches(str(Path(source_root) / path), digest)
                 for path, digest in hashes.items()):
            missing.append("local source files matching SHA-256 map")
    match = case.get("deployment_bytecode_match")
    if (not isinstance(match, dict) or match.get("verified") is not True
            or not isinstance(match.get("evidence_ref"), str) or not match["evidence_ref"].strip()):
        missing.append("deployment/source bytecode match evidence")
    elif _local_file(match["evidence_ref"]) is None:
        missing.append("local bytecode match evidence file")
    if type(case.get("preincident_block")) is not int or case["preincident_block"] <= 0:
        missing.append("pre-incident block number")
    block_hash = case.get("preincident_block_hash")
    if not isinstance(block_hash, str) or not BLOCK_HASH.fullmatch(block_hash):
        missing.append("preincident_block_hash")
    snapshot_hash = case.get("state_snapshot_sha256")
    if not isinstance(snapshot_hash, str) or not HEX64.fullmatch(snapshot_hash):
        missing.append("state_snapshot_sha256")
    if not _hash_matches(case.get("state_snapshot_path"), case.get("state_snapshot_sha256")):
        missing.append("local historical state snapshot matching SHA-256")
    checks = case.get("verification")
    for name in ("clean_setup", "normal_behavior", "negative_control", "reference_effect", "three_fresh_replays"):
        entry = checks.get(name) if isinstance(checks, dict) else None
        if (not isinstance(entry, dict) or entry.get("passed") is not True
                or not isinstance(entry.get("evidence_ref"), str) or not entry["evidence_ref"].strip()):
            missing.append(f"verified {name}")
        elif _local_file(entry["evidence_ref"]) is None:
            missing.append(f"local evidence file for {name}")
    return missing


def main() -> int:
    sys.path.insert(0, str(ROOT))
    from rq3.realworld.check_scope import SCOPE, validate_scope

    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    scope_errors = validate_scope(scope, registry)
    if scope_errors:
        print("BLOCKED: production case selection differs from the scope lock")
        for error in scope_errors:
            print(f"  {error}")
        return 1
    cases = registry["candidates"]
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)) or len(cases) < 4:
        print("BLOCKED: duplicate or incomplete real-world candidate registry")
        return 1
    admitted = 0
    for case in cases:
        missing = missing_evidence(case)
        if not missing:
            admitted += 1
        print(f"{case['id']}: {'ADMISSIBLE' if not missing else 'BLOCKED'}"
              + (f" ({', '.join(missing)})" if missing else ""))
    print(f"Admissible production incidents: {admitted}/{len(cases)}")
    return 0 if admitted == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
