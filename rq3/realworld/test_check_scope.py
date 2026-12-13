"""Selection lock catches outcome-driven group/rubric edits while allowing source enrichment."""

from __future__ import annotations

import copy
import json

from rq3.realworld.check_scope import REGISTRY, SCOPE, validate_scope


def test_scope_lock_catches_selection_drift():
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert validate_scope(scope, registry) == []

    changed = copy.deepcopy(registry)
    changed["candidates"][0]["mechanism_group"] = "governance_manipulation"
    assert validate_scope(scope, changed)

    changed = copy.deepcopy(scope)
    changed["replacement_policy"] = "replace after observing results"
    assert "scope digest differs from selection and rules" in validate_scope(changed, registry)

    enriched = copy.deepcopy(registry)
    enriched["candidates"][0]["source_revision"] = "a" * 40
    assert validate_scope(scope, enriched) == []
