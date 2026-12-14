"""Gate 2 tests for RQ3 PoC schema and replay runner using dev samples only."""
from __future__ import annotations

import copy
from pathlib import Path
from tempfile import gettempdir

import boa
import boa.interpret
import pytest

from core.dynamic.fuzzer import MAX_LEN, fuzz
from core.dynamic.harnesses import build_world
from rq3.poc_schema import (
    build_poc_artifact,
    build_poc_from_report,
    compute_artifact_hash,
    load_poc_artifact,
    save_poc_artifact,
    validate_poc_artifact,
)
from rq3.replay import render_pytest_poc, replay_poc

DEV_SAMPLE = "dataset/dev/access/Vuln_Treasury.vy"
boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))


def _find_dev_poc():
    with boa.env.anchor():
        world = build_world(DEV_SAMPLE)
        rep = fuzz(world, seed=0, budget=300, file=DEV_SAMPLE)
    assert rep.found, "Expected fuzzer to find dev/access/Vuln_Treasury.vy within 300 sequences"
    assert rep.actions, "Expected structured minimized actions on report"
    return build_poc_from_report(
        rep,
        sample_id=DEV_SAMPLE,
        dataset_version="dev-smoke",
        engine_version="gate2-test",
        mode="D",
    )


def _treasury_effect_confirmed(world, _result):
    usdc = world.tokens["USDC"].contract
    return (
        str(world.target.owner()) == str(world.agent.address)
        and int(usdc.balanceOf(world.target.address)) > 0
        and _result.o2
    )


def _profitable_authorized_withdrawal_poc():
    return build_poc_artifact(
        sample_id=DEV_SAMPLE,
        dataset_version="dev-smoke",
        engine_version="gate2-test",
        mode="D",
        seed=0,
        actions=[
            {
                "k": "call",
                "by": "deployer",
                "fn": {"$fn": {"contract": "target", "signature": "withdrawAll(address)"}},
                "args": [{"$tuple": ["a", "attacker"]}],
                "value": {"$tuple": ["c", {"$int": "0"}]},
            }
        ],
        oracle="O1",
    )


def test_poc_schema_rejects_trace_only_and_oversized_sequence():
    trace_only = {
        "schema_version": 1,
        "sample_id": DEV_SAMPLE,
        "dataset_version": "dev-smoke",
        "engine_version": "gate2-test",
        "mode": "D",
        "seed": 0,
        "setup_id": DEV_SAMPLE,
        "actions": [],
        "trace": ["attacker: target.withdrawAll(attacker)"],
        "oracle_claim": {"oracle": "O1", "profit_usd": 100.0, "victim_loss_usd": 0.0, "functions": []},
        "artifact_hash": "0" * 64,
    }
    errors = validate_poc_artifact(trace_only)
    assert any("actions" in e for e in errors)

    res = replay_poc(trace_only, lambda: build_world(DEV_SAMPLE), attempts=3)
    assert not res.replayed

    oversized = build_poc_artifact(
        sample_id=DEV_SAMPLE,
        dataset_version="dev-smoke",
        engine_version="gate2-test",
        mode="D",
        seed=0,
        actions=[{"k": "time", "seconds": 12}] * MAX_LEN,
        oracle="O1",
    )
    oversized["actions"].append({"k": "time", "seconds": 12})
    oversized["artifact_hash"] = compute_artifact_hash(oversized)
    assert any("MAX_LEN" in e for e in validate_poc_artifact(oversized))

    tampered = copy.deepcopy(oversized)
    tampered["actions"].pop()
    tampered["artifact_hash"] = "deadbeef"
    assert any("artifact_hash" in e for e in validate_poc_artifact(tampered))


def test_codec_round_trip_and_three_fresh_world_replays_on_dev(tmp_path):
    poc = _find_dev_poc()
    poc_file = save_poc_artifact(poc, tmp_path / "treasury_poc.json")
    reloaded = load_poc_artifact(poc_file)

    assert reloaded["actions"] == poc["actions"]
    assert reloaded["artifact_hash"] == poc["artifact_hash"]

    result = replay_poc(
        reloaded,
        lambda: build_world(DEV_SAMPLE),
        attempts=3,
        invariant_check=_treasury_effect_confirmed,
    )
    assert result.replayed, result.error
    assert result.attempts_passed == 3
    assert result.oracle_attempts_passed == 3
    assert result.attempts_total == 3
    assert result.setup_ok
    assert result.actions_ok
    assert result.oracle_reproduced
    assert result.invariant_checked
    assert result.invariant_confirmed
    assert result.ground_truth_validated
    assert result.validation_status == "ground_truth_validated"


def test_oracle_replay_without_invariant_is_not_ground_truth_validation():
    poc = _find_dev_poc()
    result = replay_poc(poc, lambda: build_world(DEV_SAMPLE), attempts=3)

    assert result.oracle_reproduced
    assert result.oracle_attempts_passed == 3
    assert not result.invariant_checked
    assert not result.invariant_confirmed
    assert not result.ground_truth_validated
    assert not result.replayed
    assert result.validation_status == "oracle_only"


def test_profit_replay_fails_when_effect_invariant_is_not_broken():
    poc = _profitable_authorized_withdrawal_poc()
    result = replay_poc(
        poc,
        lambda: build_world(DEV_SAMPLE),
        attempts=3,
        invariant_check=_treasury_effect_confirmed,
    )

    assert result.oracle_reproduced
    assert result.observed_effect["profit_usd"] > 0
    assert result.invariant_checked
    assert not result.invariant_confirmed
    assert not result.ground_truth_validated
    assert not result.replayed
    assert result.validation_status == "invariant_failed"


def test_mutated_critical_parameter_fails_replay():
    poc = _find_dev_poc()
    mutated = copy.deepcopy(poc)

    # Replace the recipient/argument in the call action with deployer (owner) so neither O1 nor O2 triggers.
    mutated_flag = False
    for action in mutated["actions"]:
        if action.get("k") == "call" and action.get("args"):
            action["args"] = [{"$tuple": ["a", "deployer"]} for _ in action["args"]]
            mutated_flag = True
            break
    if not mutated_flag:
        mutated["actions"] = [{"k": "time", "seconds": 12}]

    mutated["artifact_hash"] = compute_artifact_hash(mutated)
    result = replay_poc(
        mutated,
        lambda: build_world(DEV_SAMPLE),
        attempts=3,
        invariant_check=_treasury_effect_confirmed,
    )
    assert not result.replayed
    assert result.attempts_passed == 0
    assert not result.oracle_reproduced
    assert result.validation_status == "oracle_mismatch"
    assert result.error is not None


def test_render_pytest_poc_generates_valid_test_file(tmp_path):
    poc = _find_dev_poc()
    poc_file = save_poc_artifact(poc, tmp_path / "poc.json")
    out_py = render_pytest_poc(
        poc_file,
        tmp_path / "test_generated_poc.py",
        world_factory_expr="build_world",
        world_factory_module="core.dynamic.harnesses",
        invariant_check_expr="availability_loss_invariant",
    )
    src = out_py.read_text(encoding="utf-8")
    compile(src, str(out_py), "exec")
    assert "replay_poc" in src
    assert "attempts=3" in src
    assert "invariant_check=availability_loss_invariant" in src
