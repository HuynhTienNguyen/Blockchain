"""End-to-end mock tests for rq3.run_rq3 and rq3.analyze_rq3."""
from __future__ import annotations

import json

from rq3.analyze_rq3 import analyze_results, write_reports
from rq3.run_rq3 import run_suite


def test_mock_runner_resume_and_aggregator(tmp_path):
    results_dir = tmp_path / "results_mock"
    poc_dir = tmp_path / "poc_mock"

    counts = run_suite(
        results_dir=results_dir,
        poc_dir=poc_dir,
        is_mock=True,
    )
    assert counts["executed"] == 66
    assert counts["skipped"] == 0
    assert counts["error"] == 0
    assert counts["timeout"] == 0

    meta = json.loads((results_dir / "run_meta.json").read_text(encoding="utf-8"))
    assert meta["protocol_id"] == "rq3-heldout-v1"
    assert meta["dataset_version"] == "961130b4b17c"
    assert meta["is_mock"] is True

    # Resume should skip all 66 completed mock runs.
    resumed = run_suite(
        results_dir=results_dir,
        poc_dir=poc_dir,
        resume=True,
        is_mock=True,
    )
    assert resumed["executed"] == 0
    assert resumed["skipped"] == 66

    # Official mode (include_mock=False) must exclude mock artifacts.
    official = analyze_results(results_dir, include_mock=False)
    assert all(r["runs_total"] == 0 for r in official["mode_rows"])

    # Mock aggregation checks /6 denominator, statuses, replays, and CSV determinism.
    summary = analyze_results(results_dir, include_mock=True)
    by_mode = {r["mode"]: r for r in summary["mode_rows"]}

    assert by_mode["S"]["total_samples"] == 6
    assert by_mode["S"]["runs_total"] == 6
    assert by_mode["S"]["flagged_samples"] == 5

    assert by_mode["D"]["runs_total"] == 30
    assert by_mode["D"]["runs_error"] == 1
    assert by_mode["D"]["runs_timeout"] == 1
    assert by_mode["D"]["candidate_samples"] == 2

    assert by_mode["G"]["runs_total"] == 30
    assert by_mode["G"]["runs_timeout"] == 1
    assert by_mode["G"]["candidate_samples"] == 5
    assert by_mode["G"]["oracle_reproduced_samples"] == 5
    assert by_mode["G"]["replayed_samples"] == 0
    assert by_mode["G"]["replays_passed"] == 0
    assert by_mode["G"]["replays_passed"] < by_mode["G"]["replays_total"]
    assert by_mode["G"]["validated_samples"] == 0

    # Add manual validation for one sample and verify validated count updates.
    (results_dir / "validation.json").write_text(
        json.dumps({"truster/Vuln_TrusterPool.sol": {"G": {"0": {"validated": True}}}}),
        encoding="utf-8",
    )
    summary_val = analyze_results(results_dir, include_mock=True)
    by_mode_val = {r["mode"]: r for r in summary_val["mode_rows"]}
    assert by_mode_val["G"]["validated_samples"] == 1

    csv1, mcsv1, md1 = write_reports(results_dir, summary_val)
    snap1 = (csv1.read_text(encoding="utf-8"), mcsv1.read_text(encoding="utf-8"), md1.read_text(encoding="utf-8"))
    csv2, mcsv2, md2 = write_reports(results_dir, summary_val)
    snap2 = (csv2.read_text(encoding="utf-8"), mcsv2.read_text(encoding="utf-8"), md2.read_text(encoding="utf-8"))
    assert snap1 == snap2
