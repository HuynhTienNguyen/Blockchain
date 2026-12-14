"""Step 6: Run S, D, G once on admitted production incidents and adjudicate PoCs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import subprocess
import sys
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import gettempdir
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import boa
import boa.interpret

from core.dynamic.fuzzer import MAX_LEN
from core.guide import build_plan, fuzz_with_guide
from core.static import analyze
from rq3.poc_schema import build_poc_from_report, save_poc_artifact
from rq3.replay import render_pytest_poc
from rq3.realworld.adjudicate import adjudicate_poc
from rq3.realworld.check_admission import missing_evidence
from rq3.realworld.harnesses import build_realworld_world

PROTOCOL_PATH = HERE / "production_protocol_v1.json"
REGISTRY_PATH = HERE / "candidate_incidents_v1.json"
DEFAULT_RESULTS_DIR = HERE / "results_production"
VALID_STATUSES = frozenset({"found", "exhausted", "timeout", "error"})


def _git_info() -> tuple[str, bool]:
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=normal"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
    return head, dirty


def _write_json(path: Path, data: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _has_valid(path: Path, *, retry_errors: bool = False) -> bool:
    if not path.exists():
        return False
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        valid = {"found", "exhausted", "timeout"} if retry_errors else VALID_STATUSES
        return isinstance(d, dict) and d.get("status") in valid
    except Exception:  # noqa: BLE001
        return False


def _artifact_path(results_dir: Path, case_id: str, mode: str, seed: int | None) -> Path:
    name = "S.json" if mode == "S" else f"{mode}_seed{seed}.json"
    return results_dir / "raw" / case_id / name


def run_worker(*, case_id: str, mode: str, seed: int | None, results_dir: Path, engine_version: str, protocol_path: Path = PROTOCOL_PATH) -> Path:
    proto = json.loads(protocol_path.read_text(encoding="utf-8"))
    p_case = proto["cases"][case_id]
    model_path = ROOT / p_case["model_contract"]
    out = _artifact_path(results_dir, case_id, mode, seed)

    boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))
    art: dict[str, Any] = {
        "schema_version": 1,
        "protocol_id": proto["protocol_id"],
        "case_id": case_id,
        "criteria_id": p_case["criteria_id"],
        "engine_version": engine_version,
        "mode": mode,
        "seed": seed,
        "budget_sequences": None if mode == "S" else proto["budget_sequences_per_seed"],
        "status": "error",
        "findings": [],
        "evidence": None,
        "replay": None,
        "adjudication": None,
        "cost": {
            "setup_seconds": 0.0,
            "static_seconds": 0.0,
            "dynamic_seconds": 0.0,
            "total_seconds": 0.0,
            "sequences_executed": 0,
            "transactions_executed": 0,
        },
        "error": None,
    }

    t0 = time.perf_counter()
    try:
        if mode == "S":
            srep = analyze(model_path)
            findings = [asdict(f) for f in srep.findings]
            art["status"] = "found" if findings else "exhausted"
            art["findings"] = findings
            art["cost"]["static_seconds"] = round(float(srep.elapsed_s), 4)
            art["cost"]["total_seconds"] = round(time.perf_counter() - t0, 4)
            return _write_json(out, art)

        if seed is None:
            raise ValueError(f"seed required for mode={mode}")

        plan = None
        static_s = 0.0
        if mode == "G":
            srep = analyze(model_path)
            art["findings"] = [asdict(f) for f in srep.findings]
            t_plan = time.perf_counter()
            plan = build_plan(srep)
            static_s = float(srep.elapsed_s) + (time.perf_counter() - t_plan)

        t_setup = time.perf_counter()
        with boa.env.anchor():
            world = build_realworld_world(case_id)
            setup_s = time.perf_counter() - t_setup
            rep = fuzz_with_guide(
                world,
                plan,
                mode=mode,
                seed=seed,
                budget=proto["budget_sequences_per_seed"],
                file=str(model_path),
            )

        art["cost"] = {
            "setup_seconds": round(setup_s, 4),
            "static_seconds": round(static_s, 4),
            "dynamic_seconds": round(float(rep.seconds), 4),
            "total_seconds": round(time.perf_counter() - t0, 4),
            "sequences_executed": int(rep.sequences),
            "transactions_executed": int(rep.txs),
        }
        art["status"] = "found" if rep.found else "exhausted"

        if rep.found:
            poc = build_poc_from_report(
                rep,
                sample_id=case_id,
                dataset_version=proto["protocol_id"],
                engine_version=engine_version,
                mode=mode,
            )
            poc_path = save_poc_artifact(poc, results_dir / "poc" / f"{case_id}__{mode}_seed{seed}.json")
            rep_res, decision = adjudicate_poc(
                case_id, poc, attempts=int(proto["replay_fresh_world_attempts"])
            )
            _write_json(results_dir / "replay" / case_id / f"{mode}_seed{seed}.json", rep_res.to_dict())
            art["replay"] = {"replayed": rep_res.replayed, "attempts_passed": rep_res.attempts_passed}
            art["adjudication"] = decision.to_dict()
            if decision.validated:
                poc_test_path = results_dir / "poc" / f"test_poc_{case_id.replace('-', '_')}__{mode}_seed{seed}.py"
                poc_test_path.write_text(
                    f'"""Auto-generated replayable PoC test for {poc_path.name}."""\n'
                    "from pathlib import Path\n\n"
                    "from rq3.poc_schema import load_poc_artifact\n"
                    "from rq3.realworld.adjudicate import adjudicate_poc\n\n"
                    f'POC_PATH = Path(__file__).resolve().parent / "{poc_path.name}"\n\n\n'
                    "def test_replay_poc():\n"
                    "    poc = load_poc_artifact(POC_PATH)\n"
                    '    rep, decision = adjudicate_poc(poc["sample_id"], poc, attempts=3)\n'
                    "    assert rep.replayed and decision.validated, decision.reason\n",
                    encoding="utf-8",
                )
            art["evidence"] = {
                "oracle": rep.oracle,
                "profit_usd": float(rep.profit_usd),
                "victim_loss_usd": float(rep.victim_loss_usd),
                "target_functions": list(rep.functions),
                "trace": list(rep.trace),
                "poc_path": poc_path.resolve().relative_to(ROOT).as_posix(),
            }
    except Exception as exc:  # noqa: BLE001
        art["status"] = "error"
        art["error"] = f"{type(exc).__name__}: {exc}"
        art["cost"]["total_seconds"] = round(time.perf_counter() - t0, 4)

    return _write_json(out, art)


def summarize_production(results_dir: Path, proto: dict[str, Any]) -> Path:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    group_by_id = {c["id"]: c["mechanism_group"] for c in registry["candidates"]}
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((results_dir / "raw").rglob("*.json"))]

    rows: list[dict[str, Any]] = []
    for cid in proto["case_ids"]:
        for mode in proto["modes"]:
            m_runs = [r for r in runs if r["case_id"] == cid and r["mode"] == mode]
            found = sum(1 for r in m_runs if r["status"] == "found")
            exhausted = sum(1 for r in m_runs if r["status"] == "exhausted")
            timeout = sum(1 for r in m_runs if r["status"] == "timeout")
            err = sum(1 for r in m_runs if r["status"] == "error")
            replayed = sum(1 for r in m_runs if (r.get("replay") or {}).get("replayed"))
            validated = sum(1 for r in m_runs if (r.get("adjudication") or {}).get("validated"))
            rows.append(
                {
                    "case_id": cid,
                    "mechanism_group": group_by_id.get(cid, ""),
                    "mode": mode,
                    "runs": len(m_runs),
                    "found": found,
                    "replayed": replayed,
                    "validated": validated,
                    "exhausted": exhausted,
                    "timeout": timeout,
                    "error": err,
                }
            )

    csv_path = results_dir / "summary_production.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    md_lines = [
        f"# RQ3 Production Evaluation Summary (`{proto['protocol_id']}`)",
        "",
        "| Case | Group | Mode | Runs | Found | Replayed (3/3) | Validated | Exhausted | Timeout | Error |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        md_lines.append(
            f"| {r['case_id']} | {r['mechanism_group']} | {r['mode']} | {r['runs']} | "
            f"{r['found']} | {r['replayed']} | {r['validated']} | {r['exhausted']} | {r['timeout']} | {r['error']} |"
        )
    md_path = results_dir / "summary_production.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return md_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--case-id")
    parser.add_argument("--mode", choices=["S", "D", "G"])
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--engine-version", default="unknown")
    parser.add_argument("--protocol", type=Path, default=PROTOCOL_PATH)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--retry-errors", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args()

    if args.worker:
        run_worker(
            case_id=args.case_id,
            mode=args.mode,
            seed=args.seed,
            results_dir=args.results_dir,
            engine_version=args.engine_version,
            protocol_path=args.protocol,
        )
        return 0

    raw_proto = args.protocol.read_bytes()
    proto = json.loads(raw_proto)
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in registry["candidates"]}
    for cid in proto["case_ids"]:
        if missing_evidence(by_id[cid]):
            raise RuntimeError(f"{cid} is not admissible")
    if MAX_LEN != proto["max_top_level_actions_per_sequence"]:
        raise RuntimeError("MAX_LEN mismatch")

    head, dirty = _git_info()
    if dirty and not args.allow_dirty:
        raise RuntimeError("Git worktree is dirty. Commit changes or pass --allow-dirty.")

    args.results_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        args.results_dir / "run_meta.json",
        {
            "protocol_id": proto["protocol_id"],
            "protocol_sha256": hashlib.sha256(raw_proto).hexdigest(),
            "scope_id": proto["scope_id"],
            "git_commit": head,
            "git_dirty": dirty,
            "python_version": platform.python_version(),
            "started_at": datetime.now(timezone.utc).isoformat(),
        },
    )

    timeout_s = int(proto["run_timeout_seconds"])
    for cid in proto["case_ids"]:
        for mode in proto["modes"]:
            seeds = [None] if mode == "S" else list(proto["dynamic_seeds"])
            for seed in seeds:
                out = _artifact_path(args.results_dir, cid, mode, seed)
                if args.resume and _has_valid(out, retry_errors=args.retry_errors):
                    print(f"[SKIP] {cid} {mode} seed={seed}")
                    continue
                print(f"[RUN]  {cid} {mode} seed={seed}", flush=True)
                cmd = [
                    sys.executable,
                    "-m",
                    "rq3.realworld.run_production",
                    "--worker",
                    "--case-id",
                    cid,
                    "--mode",
                    mode,
                    "--protocol",
                    str(args.protocol),
                    "--results-dir",
                    str(args.results_dir),
                    "--engine-version",
                    head,
                ]
                if seed is not None:
                    cmd.extend(["--seed", str(seed)])
                try:
                    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=timeout_s)
                    if proc.returncode != 0 and not _has_valid(out):
                        _write_json(
                            out,
                            {
                                "schema_version": 1,
                                "protocol_id": proto["protocol_id"],
                                "case_id": cid,
                                "mode": mode,
                                "seed": seed,
                                "status": "error",
                                "error": f"worker exited {proc.returncode}: {proc.stderr.strip()}",
                            },
                        )
                except subprocess.TimeoutExpired:
                    _write_json(
                        out,
                        {
                            "schema_version": 1,
                            "protocol_id": proto["protocol_id"],
                            "case_id": cid,
                            "mode": mode,
                            "seed": seed,
                            "status": "timeout",
                            "error": f"timeout after {timeout_s}s",
                        },
                    )

    md_path = summarize_production(args.results_dir, proto)
    print(f"Wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
