"""PoC artifact schema, builder, and validator for RQ3."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.dynamic.action_codec import SCHEMA_VERSION as ACTION_SCHEMA_VERSION
from core.dynamic.action_codec import sha256
from core.dynamic.fuzzer import MAX_LEN

POC_SCHEMA_VERSION = 1
VALID_ORACLES = frozenset({
    "O1", "O2", "O3", "O1+O2", "O1+O3", "O2+O3", "O1+O2+O3",
})
REQUIRED_FIELDS = (
    "schema_version",
    "sample_id",
    "dataset_version",
    "engine_version",
    "mode",
    "seed",
    "setup_id",
    "actions",
    "oracle_claim",
    "artifact_hash",
)


def compute_artifact_hash(artifact: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hash of a PoC artifact excluding artifact_hash."""
    payload = {k: v for k, v in artifact.items() if k != "artifact_hash"}
    return sha256(payload)


def build_poc_artifact(
    *,
    sample_id: str,
    dataset_version: str,
    engine_version: str,
    mode: str,
    seed: int | None,
    actions: list[dict[str, Any]],
    oracle: str,
    profit_usd: float = 0.0,
    victim_loss_usd: float = 0.0,
    functions: list[str] | None = None,
    trace: list[str] | None = None,
    setup_id: str | None = None,
    expected_effect: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a canonical, hash-verified PoC artifact from a fuzzer report."""
    artifact: dict[str, Any] = {
        "schema_version": POC_SCHEMA_VERSION,
        "action_schema_version": ACTION_SCHEMA_VERSION,
        "sample_id": sample_id,
        "dataset_version": dataset_version,
        "engine_version": engine_version,
        "mode": mode,
        "seed": seed,
        "setup_id": setup_id or sample_id,
        "actions": actions,
        "oracle_claim": {
            "oracle": oracle,
            "profit_usd": float(profit_usd),
            "victim_loss_usd": float(victim_loss_usd),
            "functions": list(functions or []),
        },
        "expected_effect": expected_effect
        or {
            "o1": "O1" in oracle,
            "o2": "O2" in oracle,
            "o3": "O3" in oracle,
        },
        "trace": list(trace or []),
    }
    artifact["artifact_hash"] = compute_artifact_hash(artifact)
    errors = validate_poc_artifact(artifact)
    if errors:
        raise ValueError(f"Invalid PoC artifact: {'; '.join(errors)}")
    return artifact


def build_poc_from_report(
    report: Any,
    *,
    sample_id: str,
    dataset_version: str,
    engine_version: str,
    mode: str | None = None,
    setup_id: str | None = None,
) -> dict[str, Any]:
    """Create a PoC artifact directly from a DynamicReport or GuidedReport."""
    if not getattr(report, "found", False):
        raise ValueError("Cannot build PoC artifact from a report with found=False")
    return build_poc_artifact(
        sample_id=sample_id,
        dataset_version=dataset_version,
        engine_version=engine_version,
        mode=mode or getattr(report, "mode", "D"),
        seed=getattr(report, "seed", None),
        actions=list(getattr(report, "actions", [])),
        oracle=getattr(report, "oracle", ""),
        profit_usd=getattr(report, "profit_usd", 0.0),
        victim_loss_usd=getattr(report, "victim_loss_usd", 0.0),
        functions=list(getattr(report, "functions", [])),
        trace=list(getattr(report, "trace", [])),
        setup_id=setup_id,
    )


def validate_poc_artifact(artifact: Any) -> list[str]:
    """Validate PoC artifact structure, protocol limits, and hash integrity."""
    if not isinstance(artifact, dict):
        return ["artifact must be a JSON object"]

    errors: list[str] = []
    for key in REQUIRED_FIELDS:
        if key not in artifact:
            errors.append(f"missing required field: {key}")

    if artifact.get("schema_version") != POC_SCHEMA_VERSION:
        errors.append(f"unsupported schema_version: {artifact.get('schema_version')}")

    actions = artifact.get("actions")
    if not isinstance(actions, list) or not actions:
        errors.append("actions must be a non-empty list of structured actions (text trace is insufficient)")
    else:
        if len(actions) > MAX_LEN:
            errors.append(f"actions length {len(actions)} exceeds MAX_LEN={MAX_LEN}")
        if not all(isinstance(a, dict) and "k" in a for a in actions):
            errors.append("each action must be a structured dict containing 'k'")

    claim = artifact.get("oracle_claim")
    if not isinstance(claim, dict):
        errors.append("oracle_claim must be a dict")
    elif claim.get("oracle") not in VALID_ORACLES:
        errors.append(f"invalid oracle_claim.oracle: {claim.get('oracle')!r}")

    expected_hash = artifact.get("artifact_hash")
    if isinstance(expected_hash, str):
        actual_hash = compute_artifact_hash(artifact)
        if expected_hash != actual_hash:
            errors.append("artifact_hash mismatch")
    elif "artifact_hash" in artifact:
        errors.append("artifact_hash must be a string")

    return errors


def save_poc_artifact(artifact: dict[str, Any], path: str | Path) -> Path:
    """Validate and save a PoC artifact as formatted JSON."""
    errors = validate_poc_artifact(artifact)
    if errors:
        raise ValueError(f"Cannot save invalid PoC artifact: {'; '.join(errors)}")
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def load_poc_artifact(path: str | Path) -> dict[str, Any]:
    """Load and validate a PoC artifact from JSON."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    errors = validate_poc_artifact(data)
    if errors:
        raise ValueError(f"Invalid PoC artifact in {path}: {'; '.join(errors)}")
    return data
