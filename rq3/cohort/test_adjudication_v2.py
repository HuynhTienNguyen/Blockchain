"""V2 scoring rejects unbound or incomplete positive review records."""

from __future__ import annotations

import json

import pytest

from rq3 import analyze_rq3
from rq3.cohort.adjudication_v2 import COHORT, replay_sha256
from rq3.poc_schema import build_poc_artifact, save_poc_artifact


def _fixture(tmp_path, monkeypatch):
    protocol = json.loads((COHORT / "evaluation_protocol_v2.draft.json").read_text(encoding="utf-8"))
    protocol_path = tmp_path / "protocol.json"
    protocol_path.write_text(json.dumps(protocol), encoding="utf-8")
    monkeypatch.setattr(analyze_rq3, "PROTOCOL_PATH", protocol_path)
    sample_id = protocol["sample_ids"][0]
    poc = build_poc_artifact(
        sample_id=sample_id, dataset_version="fixture", engine_version="fixture",
        mode="D", seed=0, actions=[{"k": "time", "seconds": 1}], oracle="O1",
    )
    poc_path = save_poc_artifact(poc, tmp_path / "poc.json")
    run = {"sample_id": sample_id, "mode": "D", "seed": 0, "status": "found",
           "poc_path": str(poc_path)}
    replay = {"sample_id": sample_id, "mode": "D", "seed": 0,
              "artifact_hash": poc["artifact_hash"], "oracle_reproduced": True,
              "attempts_total": 3, "oracle_attempts_passed": 3,
              "attempts": [{"attempt": i, "setup_ok": True, "actions_ok": True,
                            "oracle_reproduced": True, "error": None} for i in (1, 2, 3)]}
    decision = {"validated": True, "method": "manual_ground_truth",
                "criteria_id": "gt.rewarder.claim-state-accounting.v1",
                "reviewer": "independent-reviewer", "artifact_hash": poc["artifact_hash"],
                "replay_sha256": replay_sha256(replay),
                "evidence": {"oracle_attempts_passed": 3,
                             "postconditions": [{"attempt": i, "effect": "accounting delta",
                                                 "evidence_ref": f"review/attempt-{i}.json"}
                                                for i in (1, 2, 3)]}}
    results = tmp_path / "results"
    (results / "raw").mkdir(parents=True)
    (results / "replay").mkdir()
    (results / "raw" / "run.json").write_text(json.dumps(run), encoding="utf-8")
    (results / "replay" / "replay.json").write_text(json.dumps(replay), encoding="utf-8")
    (results / "validation.json").write_text(
        json.dumps({f"{sample_id}::D::seed0": decision}), encoding="utf-8")
    return results, sample_id, decision, replay


def test_v2_positive_review_is_bound_to_candidate_and_three_replays(tmp_path, monkeypatch):
    results, sample_id, decision, replay = _fixture(tmp_path, monkeypatch)
    summary = analyze_rq3.analyze_results(results)
    assert next(row for row in summary["mode_rows"] if row["mode"] == "D")["validated_samples"] == 1

    decision["artifact_hash"] = "0" * 64
    (results / "validation.json").write_text(
        json.dumps({f"{sample_id}::D::seed0": decision}), encoding="utf-8")
    with pytest.raises(ValueError, match="artifact_hash"):
        analyze_rq3.analyze_results(results)

    decision["artifact_hash"] = replay["artifact_hash"]
    replay["attempts"][2]["oracle_reproduced"] = False
    decision["replay_sha256"] = replay_sha256(replay)
    (results / "validation.json").write_text(
        json.dumps({f"{sample_id}::D::seed0": decision}), encoding="utf-8")
    (results / "replay" / "replay.json").write_text(json.dumps(replay), encoding="utf-8")
    with pytest.raises(ValueError, match="attempt 3"):
        analyze_rq3.analyze_results(results)


def test_v2_mode_wide_flag_cannot_validate_a_candidate(tmp_path, monkeypatch):
    results, sample_id, _, _ = _fixture(tmp_path, monkeypatch)
    (results / "validation.json").write_text(
        json.dumps({sample_id: {"D": {"validated": True}}}), encoding="utf-8")
    summary = analyze_rq3.analyze_results(results)
    assert next(row for row in summary["mode_rows"] if row["mode"] == "D")["validated_samples"] == 0
