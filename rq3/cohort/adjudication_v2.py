"""Fail-closed manual PoC adjudication for the preregistered RQ3 v2 cohort.

This checks evidence binding, not the scientific truth of a reviewer's judgment.
"""

from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Any

from rq3.poc_schema import validate_poc_artifact

ROOT = Path(__file__).resolve().parents[2]
COHORT = Path(__file__).resolve().parent


def replay_sha256(replay: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(replay, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def criteria_for_protocol(protocol: dict[str, Any]) -> dict[str, str]:
    """Map physical dataset sample IDs to locked criteria IDs."""
    raw = (COHORT / "ground_truth_v2.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != protocol.get("ground_truth_sha256"):
        raise ValueError("ground truth differs from protocol digest")
    truth = json.loads(raw)
    mapping = protocol.get("sample_id_map", {})
    return {mapping[row["sample_id"]]: row["criteria_id"] for row in truth["criteria"]
            if row["sample_id"] in mapping}


def validate_decision(
    decision: Any,
    run: dict[str, Any],
    replay: dict[str, Any] | None,
    criteria_id: str,
    *,
    root: Path = ROOT,
) -> list[str]:
    """Validate one positive review against its exact candidate and three replays."""
    errors: list[str] = []
    if not isinstance(decision, dict) or decision.get("validated") is not True:
        return ["positive adjudication must set validated=true"]
    if decision.get("method") != "manual_ground_truth":
        errors.append("method must be manual_ground_truth")
    if decision.get("criteria_id") != criteria_id:
        errors.append("criteria_id differs from the locked rubric")
    if not isinstance(decision.get("reviewer"), str) or not decision["reviewer"].strip():
        errors.append("reviewer identity is required")
    if run.get("status") != "found" or run.get("mode") not in {"D", "G"}:
        errors.append("no matching D/G candidate was found")

    poc_path = run.get("poc_path")
    if not isinstance(poc_path, str) or not poc_path:
        errors.append("candidate PoC path is missing")
    else:
        path = Path(poc_path)
        if not path.is_absolute():
            path = root / path
        try:
            poc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            errors.append("candidate PoC cannot be read")
        else:
            errors.extend(f"candidate PoC: {error}" for error in validate_poc_artifact(poc))
            for field in ("sample_id", "mode", "seed"):
                if poc.get(field) != run.get(field):
                    errors.append(f"candidate PoC {field} differs from run")
            if decision.get("artifact_hash") != poc.get("artifact_hash"):
                errors.append("artifact_hash differs from candidate PoC")
            if isinstance(replay, dict) and replay.get("artifact_hash") != poc.get("artifact_hash"):
                errors.append("replay artifact_hash differs from candidate PoC")

    if not isinstance(replay, dict):
        errors.append("matching replay result is missing")
    else:
        if decision.get("replay_sha256") != replay_sha256(replay):
            errors.append("replay_sha256 differs from reviewed replay result")
        for field in ("sample_id", "mode", "seed"):
            if replay.get(field) != run.get(field):
                errors.append(f"replay {field} differs from run")
        attempts = replay.get("attempts")
        if replay.get("attempts_total") != 3 or replay.get("oracle_attempts_passed") != 3:
            errors.append("oracle must reproduce in all three fresh Worlds")
        if not isinstance(attempts, list) or len(attempts) != 3:
            errors.append("three individual replay records are required")
        else:
            for index, attempt in enumerate(attempts, 1):
                if (not isinstance(attempt, dict) or attempt.get("attempt") != index
                        or not all(attempt.get(key) is True for key in
                                   ("setup_ok", "actions_ok", "oracle_reproduced"))
                        or attempt.get("error") is not None):
                    errors.append(f"replay attempt {index} did not pass cleanly")

    evidence = decision.get("evidence")
    if not isinstance(evidence, dict):
        errors.append("per-attempt consequence evidence is required")
    else:
        if evidence.get("oracle_attempts_passed") != 3:
            errors.append("evidence must bind all three oracle replays")
        postconditions = evidence.get("postconditions")
        if not isinstance(postconditions, list) or len(postconditions) != 3:
            errors.append("three consequence records are required")
        else:
            for index, item in enumerate(postconditions, 1):
                if (not isinstance(item, dict) or item.get("attempt") != index
                        or not isinstance(item.get("effect"), str) or not item["effect"].strip()
                        or not isinstance(item.get("evidence_ref"), str)
                        or not item["evidence_ref"].strip()):
                    errors.append(f"consequence evidence for attempt {index} is incomplete")
    return errors
