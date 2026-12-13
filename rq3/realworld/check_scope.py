"""Verify the frozen four-group selection and its evaluator-only case rubric."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCOPE = HERE / "scope_v1.json"
REGISTRY = HERE / "candidate_incidents_v1.json"
CASE_FIELDS = (
    "id", "protocol", "chain_id", "incident_date", "mechanism_group",
    "secondary_groups", "first_party_evidence", "reference_transaction",
    "provisional_criteria_id", "normal_behavior", "effect_to_verify",
    "negative_control", "reject_if",
)


def selection_projection(registry: dict) -> list[dict]:
    return sorted(({key: case[key] for key in CASE_FIELDS} for case in registry["candidates"]),
                  key=lambda item: item["id"])


def scope_digest(scope: dict, registry: dict) -> str:
    content = {
        "scope": {key: value for key, value in scope.items() if key != "scope_sha256"},
        "cases": selection_projection(registry),
    }
    payload = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_scope(scope: dict, registry: dict) -> list[str]:
    errors = []
    cases = registry.get("candidates", [])
    groups = scope.get("primary_groups", [])
    if (scope.get("scope_id") != "rq3-production-incidents-scope-v1"
            or scope.get("source_registry") != "rq3/realworld/candidate_incidents_v1.json"
            or scope.get("chain_id") != 1 or scope.get("case_count") != 4
            or len(cases) != 4 or len(groups) != 4):
        errors.append("scope identity, chain or four-case count differs")
    by_id = {case.get("id"): case for case in cases}
    if len(by_id) != 4 or len({case.get("protocol") for case in cases}) != 4:
        errors.append("cases must have four distinct IDs and protocols")
    group_ids = [group.get("id") for group in groups]
    group_cases = [group.get("case_id") for group in groups]
    if len(set(group_ids)) != 4 or len(set(group_cases)) != 4 or set(group_cases) != set(by_id):
        errors.append("each primary group must map to one distinct selected case")
    allowed_tags = set(scope.get("secondary_tags", []))
    if allowed_tags != {"flash_loan_assisted", "liquidation_logic"}:
        errors.append("secondary tag set differs")
    for group in groups:
        case = by_id.get(group.get("case_id"))
        if not case or case.get("mechanism_group") != group.get("id"):
            errors.append(f"primary group mismatch: {group.get('id')}")
    for case in cases:
        tags = case.get("secondary_groups")
        if (case.get("chain_id") != 1 or case.get("role") != "production_incident_candidate"
                or not isinstance(tags, list) or len(tags) != len(set(tags))
                or not set(tags).issubset(allowed_tags)
                or case.get("mechanism_group") in tags):
            errors.append(f"invalid chain, role or secondary tags: {case.get('id')}")
    ids = [case.get("provisional_criteria_id") for case in cases]
    if len(set(ids)) != 4:
        errors.append("criteria IDs must be distinct")
    if scope.get("scope_sha256") != scope_digest(scope, registry):
        errors.append("scope digest differs from selection and rules")
    return errors


def main() -> int:
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    errors = validate_scope(scope, registry)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        return 1
    print(f"OK: 4 primary groups, 4 fixed candidate cases; scope digest {scope['scope_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
