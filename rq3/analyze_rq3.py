"""Aggregate RQ3 raw RunArtifacts and ReplayResults into /6 sample tables."""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path
from typing import Any

PROTOCOL_PATH = Path(__file__).with_name("evaluation_protocol.json")
DEFAULT_RESULTS_DIR = Path(__file__).with_name("results")


def _load_protocol_samples() -> list[str]:
    cfg = json.loads(PROTOCOL_PATH.read_text(encoding="utf-8"))
    return list(cfg["sample_ids"])


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _median_or_blank(values: list[float]) -> str:
    if not values:
        return ""
    return f"{statistics.median(values):.3f}"


def load_artifacts(results_dir: Path, *, include_mock: bool = False) -> tuple[list[dict[str, Any]], dict[tuple[str, str, int | None], dict[str, Any]]]:
    raw_dir = results_dir / "raw"
    replay_dir = results_dir / "replay"

    runs: list[dict[str, Any]] = []
    if raw_dir.exists():
        for p in sorted(raw_dir.rglob("*.json")):
            data = _load_json(p)
            if data.get("is_mock") and not include_mock:
                continue
            runs.append(data)

    replays: dict[tuple[str, str, int | None], dict[str, Any]] = {}
    if replay_dir.exists():
        for p in sorted(replay_dir.rglob("*.json")):
            data = _load_json(p)
            if data.get("is_mock") and not include_mock:
                continue
            key = (data["sample_id"], data["mode"], data.get("seed"))
            replays[key] = data

    return runs, replays


def load_validation(results_dir: Path) -> dict[str, Any]:
    val_path = results_dir / "validation.json"
    if not val_path.exists():
        return {}
    return _load_json(val_path)


def _is_validated(validation: dict[str, Any], sample_id: str, mode: str, seed: int | None) -> bool:
    if not validation:
        return False
    key = f"{sample_id}::{mode}::seed{seed}"
    if key in validation:
        return bool(validation[key].get("validated"))
    sample_entry = validation.get(sample_id, {})
    if isinstance(sample_entry, dict):
        mode_entry = sample_entry.get(mode, {})
        if isinstance(mode_entry, dict) and str(seed) in mode_entry:
            return bool(mode_entry[str(seed)].get("validated"))
        if isinstance(mode_entry, dict) and "validated" in mode_entry:
            return bool(mode_entry["validated"])
    return False


def _exact_decision(validation: dict[str, Any], sample_id: str, mode: str, seed: int | None) -> Any:
    """Return only a decision tied to one candidate; never a mode-wide flag."""
    key = f"{sample_id}::{mode}::seed{seed}"
    if key in validation:
        return validation[key]
    sample = validation.get(sample_id)
    if isinstance(sample, dict):
        mode_entry = sample.get(mode)
        if isinstance(mode_entry, dict):
            return mode_entry.get(str(seed))
    return None


def analyze_results(results_dir: Path, *, include_mock: bool = False) -> dict[str, Any]:
    protocol = _load_json(PROTOCOL_PATH)
    samples = list(protocol["sample_ids"])
    runs, replays = load_artifacts(results_dir, include_mock=include_mock)
    validation = load_validation(results_dir)
    strict_v2 = protocol.get("protocol_id") == "rq3-dvdf-preregistered-v2"
    if strict_v2:
        from rq3.cohort.adjudication_v2 import criteria_for_protocol, validate_decision

        criteria = criteria_for_protocol(protocol)
        if set(criteria) != set(samples):
            raise ValueError("v2 protocol sample IDs do not match locked ground truth")

    def adjudicated(run: dict[str, Any]) -> bool:
        sample_id, mode, seed = run["sample_id"], run["mode"], run.get("seed")
        if not strict_v2:
            return _is_validated(validation, sample_id, mode, seed)
        decision = _exact_decision(validation, sample_id, mode, seed)
        if not isinstance(decision, dict) or decision.get("validated") is not True:
            return False
        errors = validate_decision(
            decision, run, replays.get((sample_id, mode, seed)), criteria[sample_id]
        )
        if errors:
            raise ValueError(f"invalid v2 adjudication for {sample_id}::{mode}::seed{seed}: "
                             + "; ".join(errors))
        return True

    def oracle_replay_ok(replay: dict[str, Any]) -> bool:
        if not strict_v2:
            return bool(replay.get("oracle_reproduced"))
        attempts = replay.get("attempts")
        return (
            replay.get("attempts_total") == 3
            and replay.get("oracle_attempts_passed") == 3
            and isinstance(attempts, list) and len(attempts) == 3
            and all(isinstance(item, dict) and item.get("attempt") == index
                    and all(item.get(field) is True for field in
                            ("setup_ok", "actions_ok", "oracle_reproduced"))
                    and item.get("error") is None
                    for index, item in enumerate(attempts, 1))
        )

    if strict_v2:
        for run in runs:
            if run.get("status") == "found" and _exact_decision(
                validation, run["sample_id"], run["mode"], run.get("seed")
            ) is not None:
                adjudicated(run)

    by_sample_mode: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for run in runs:
        by_sample_mode.setdefault((run["sample_id"], run["mode"]), []).append(run)

    sample_rows: list[dict[str, Any]] = []
    mode_totals: dict[str, dict[str, Any]] = {}

    for mode in ("S", "D", "G"):
        mode_totals[mode] = {
            "mode": mode,
            "total_samples": len(samples),
            "flagged_samples": 0,
            "candidate_samples": 0,
            "oracle_reproduced_samples": 0,
            "replayed_samples": 0,
            "validated_samples": 0,
            "runs_total": 0,
            "runs_found": 0,
            "runs_exhausted": 0,
            "runs_timeout": 0,
            "runs_error": 0,
            "replays_passed": 0,
            "replays_total": 0,
        }

    for sample_id in samples:
        s_runs = by_sample_mode.get((sample_id, "S"), [])
        s_flagged = any(r.get("status") == "found" or bool(r.get("findings")) for r in s_runs)

        for mode in ("S", "D", "G"):
            m_runs = sorted(
                by_sample_mode.get((sample_id, mode), []),
                key=lambda r: (-1 if r.get("seed") is None else int(r["seed"])),
            )
            found_runs = [r for r in m_runs if r.get("status") == "found"]
            exhausted_runs = [r for r in m_runs if r.get("status") == "exhausted"]
            timeout_runs = [r for r in m_runs if r.get("status") == "timeout"]
            error_runs = [r for r in m_runs if r.get("status") == "error"]

            if mode == "S":
                flagged = s_flagged
                candidate_found = False
                oracle_reproduced = False
                replayed = False
                validated = False
                oracle_reproduced_seeds = 0
                replayed_seeds = 0
                validated_seeds = 0
            else:
                flagged = s_flagged or any(bool(r.get("findings")) for r in m_runs)
                candidate_found = len(found_runs) > 0
                oracle_reproduced_seeds = sum(
                    1
                    for r in found_runs
                    if oracle_replay_ok(replays.get((sample_id, mode, r.get("seed")), {}))
                )
                oracle_reproduced = oracle_reproduced_seeds > 0
                replayed_seeds = sum(
                    1
                    for r in found_runs
                    if (
                        oracle_replay_ok(replays.get((sample_id, mode, r.get("seed")), {}))
                        and replays.get((sample_id, mode, r.get("seed")), {}).get("replayed", False)
                        and replays.get((sample_id, mode, r.get("seed")), {}).get(
                            "ground_truth_validated", False
                        )
                    )
                )
                replayed = replayed_seeds > 0
                validated_seeds = sum(
                    1
                    for r in found_runs
                    if (
                        oracle_replay_ok(replays.get((sample_id, mode, r.get("seed")), {}))
                        and adjudicated(r)
                    )
                )
                validated = validated_seeds > 0

            success_times = [
                float(r.get("cost", {}).get("total_seconds", 0.0))
                for r in found_runs
            ]
            success_seqs = [
                float(r.get("cost", {}).get("sequences_executed", 0))
                for r in found_runs
            ]
            success_txs = [
                float(r.get("cost", {}).get("transactions_executed", 0))
                for r in found_runs
            ]

            oracle_gap = (
                sample_id.startswith("unstoppable/")
                and mode in ("D", "G")
                and not candidate_found
                and len(timeout_runs) == 0
                and len(error_runs) == 0
            )

            sample_rows.append(
                {
                    "sample_id": sample_id,
                    "mode": mode,
                    "runs": len(m_runs),
                    "flagged": int(flagged),
                    "candidate_found": int(candidate_found),
                    "oracle_reproduced": int(oracle_reproduced),
                    "replayed": int(replayed),
                    "validated": int(validated),
                    "found_seeds": len(found_runs),
                    "oracle_reproduced_seeds": oracle_reproduced_seeds,
                    "replayed_seeds": replayed_seeds,
                    "validated_seeds": validated_seeds,
                    "exhausted_seeds": len(exhausted_runs),
                    "timeout_seeds": len(timeout_runs),
                    "error_seeds": len(error_runs),
                    "median_found_seconds": _median_or_blank(success_times),
                    "median_found_sequences": _median_or_blank(success_seqs),
                    "median_found_txs": _median_or_blank(success_txs),
                    "oracle_gap": int(oracle_gap),
                }
            )

            mt = mode_totals[mode]
            mt["flagged_samples"] += int(flagged)
            mt["candidate_samples"] += int(candidate_found)
            mt["oracle_reproduced_samples"] += int(oracle_reproduced)
            mt["replayed_samples"] += int(replayed)
            mt["validated_samples"] += int(validated)
            mt["runs_total"] += len(m_runs)
            mt["runs_found"] += len(found_runs)
            mt["runs_exhausted"] += len(exhausted_runs)
            mt["runs_timeout"] += len(timeout_runs)
            mt["runs_error"] += len(error_runs)
            if mode != "S":
                mt["replays_total"] += len(found_runs)
                mt["replays_passed"] += replayed_seeds

    return {
        "sample_rows": sample_rows,
        "mode_rows": [mode_totals[m] for m in ("S", "D", "G")],
    }


def write_reports(results_dir: Path, summary: dict[str, Any]) -> tuple[Path, Path, Path]:
    results_dir.mkdir(parents=True, exist_ok=True)
    samples_csv = results_dir / "summary_samples.csv"
    modes_csv = results_dir / "summary_modes.csv"
    summary_md = results_dir / "summary.md"

    sample_rows = summary["sample_rows"]
    if sample_rows:
        with samples_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(sample_rows[0].keys()))
            writer.writeheader()
            writer.writerows(sample_rows)

    mode_rows = summary["mode_rows"]
    if mode_rows:
        with modes_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(mode_rows[0].keys()))
            writer.writeheader()
            writer.writerows(mode_rows)

    lines = [
        "# RQ3 Summary",
        "",
        "## Mode Summary (/6 samples)",
        "",
        "| Mode | Flagged | Candidate | Oracle replayed | Ground-truth validated | Manually validated | Runs (F/Ex/To/Err) | Replays |",
        "|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for r in mode_rows:
        runs_str = f"{r['runs_found']}/{r['runs_exhausted']}/{r['runs_timeout']}/{r['runs_error']}"
        rep_str = f"{r['replays_passed']}/{r['replays_total']}"
        lines.append(
            f"| {r['mode']} | {r['flagged_samples']}/6 | {r['candidate_samples']}/6 | "
            f"{r['oracle_reproduced_samples']}/6 | {r['replayed_samples']}/6 | "
            f"{r['validated_samples']}/6 | {runs_str} | {rep_str} |"
        )
    lines.extend(
        [
            "",
            "## Per-Sample Breakdown",
            "",
            "| Sample | Mode | Flagged | Cand | Oracle replayed | Ground-truth validated | Manually validated | Found/Ex/To/Err | Median s | Oracle gap |",
            "|---|---|---:|---:|---:|---:|---:|---|---:|---:|",
        ]
    )
    for r in sample_rows:
        counts = f"{r['found_seeds']}/{r['exhausted_seeds']}/{r['timeout_seeds']}/{r['error_seeds']}"
        lines.append(
            f"| {r['sample_id']} | {r['mode']} | {r['flagged']} | {r['candidate_found']} | "
            f"{r['oracle_reproduced']} | {r['replayed']} | {r['validated']} | {counts} | "
            f"{r['median_found_seconds'] or '-'} | {r['oracle_gap']} |"
        )
    summary_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return samples_csv, modes_csv, summary_md


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--include-mock", action="store_true")
    args = parser.parse_args()

    summary = analyze_results(args.results_dir, include_mock=args.include_mock)
    samples_csv, modes_csv, summary_md = write_reports(args.results_dir, summary)
    print(f"Wrote {samples_csv}, {modes_csv}, {summary_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
