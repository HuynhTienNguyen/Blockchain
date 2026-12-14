"""RQ3 multi-mode evaluation runner (S, D, G) with isolated subprocess timeouts."""
from __future__ import annotations

import argparse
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

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import boa
import boa.interpret

from core.dataset import Dataset
from core.dynamic.fuzzer import MAX_LEN
from core.guide import build_plan, fuzz_with_guide
from core.static import analyze
from rq3.harnesses import build_world
from rq3.poc_schema import build_poc_from_report, save_poc_artifact
from rq3.replay import availability_loss_invariant, render_pytest_poc, replay_poc

PROTOCOL_PATH = Path(__file__).with_name("evaluation_protocol.json")
DEFAULT_RESULTS_DIR = Path(__file__).with_name("results")
DEFAULT_MOCK_RESULTS_DIR = Path(__file__).with_name("results_mock")
DEFAULT_POC_DIR = Path(__file__).with_name("poc")
VALID_STATUSES = frozenset({"found", "exhausted", "timeout", "error"})


def load_protocol() -> tuple[dict[str, Any], str]:
    raw = PROTOCOL_PATH.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def sample_slug(sample_id: str) -> str:
    stem = sample_id.rsplit(".", 1)[0]
    return stem.replace("/", "__").replace("\\", "__")


def artifact_path(results_dir: Path, sample_id: str, mode: str, seed: int | None) -> Path:
    name = "S.json" if mode == "S" else f"{mode}_seed{seed}.json"
    return results_dir / "raw" / sample_slug(sample_id) / name


def replay_path(results_dir: Path, sample_id: str, mode: str, seed: int | None) -> Path:
    return results_dir / "replay" / sample_slug(sample_id) / f"{mode}_seed{seed}.json"


def _git_info() -> tuple[str, bool]:
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=normal"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return head, bool(status)


def _pkg_version(module_name: str) -> str:
    try:
        mod = __import__(module_name)
        return str(getattr(mod, "__version__", "unknown"))
    except Exception:  # noqa: BLE001
        return "unavailable"


def _solc_version() -> str:
    try:
        import solcx

        return str(solcx.get_solc_version())
    except Exception:  # noqa: BLE001
        return "unavailable"


def write_run_meta(
    results_dir: Path,
    cfg: dict[str, Any],
    protocol_sha256: str,
    git_commit: str,
    git_dirty: bool,
    *,
    is_mock: bool,
) -> Path:
    results_dir.mkdir(parents=True, exist_ok=True)
    meta = {
        "protocol_id": cfg["protocol_id"],
        "protocol_sha256": protocol_sha256,
        "dataset_version": cfg["dataset_version"],
        "git_commit": git_commit,
        "git_dirty": git_dirty,
        "is_mock": is_mock,
        "python_version": platform.python_version(),
        "vyper_version": _pkg_version("vyper"),
        "solc_version": _solc_version(),
        "titanoboa_version": _pkg_version("boa"),
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    out = results_dir / "run_meta.json"
    out.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def _write_json(path: Path, data: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _has_valid_artifact(path: Path) -> bool:
    if not path.exists():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return isinstance(data, dict) and data.get("status") in VALID_STATUSES
    except Exception:  # noqa: BLE001
        return False


def _finding_to_dict(f: Any) -> dict[str, Any]:
    if isinstance(f, dict):
        return f
    return asdict(f)


def _mock_worker(
    sample_id: str,
    mode: str,
    seed: int | None,
    cfg: dict[str, Any],
    results_dir: Path,
    engine_version: str,
) -> dict[str, Any]:
    """Deterministic mock worker covering found, exhausted, timeout, and error."""
    base: dict[str, Any] = {
        "schema_version": 1,
        "protocol_id": cfg["protocol_id"],
        "sample_id": sample_id,
        "dataset_version": cfg["dataset_version"],
        "engine_version": engine_version,
        "mode": mode,
        "seed": seed,
        "budget_sequences": None if mode == "S" else cfg["budget_sequences_per_seed"],
        "is_mock": True,
        "findings": [],
        "evidence": None,
        "error": None,
    }
    if mode == "S":
        flagged = not sample_id.startswith("unstoppable/")
        base["status"] = "found" if flagged else "exhausted"
        if flagged:
            base["findings"] = [{"detector": "mock-static", "severity": "high", "function": "mockFn"}]
        base["cost"] = {
            "setup_seconds": 0.0,
            "static_seconds": 0.05,
            "dynamic_seconds": 0.0,
            "total_seconds": 0.05,
            "sequences_executed": 0,
            "transactions_executed": 0,
        }
        return base

    # Deterministic mix of statuses across samples/seeds for testing aggregator.
    if sample_id.startswith("unstoppable/") and seed == 4:
        base["status"] = "timeout"
        base["error"] = "mock timeout after 600s"
        base["cost"] = {
            "setup_seconds": 0.1,
            "static_seconds": 0.0,
            "dynamic_seconds": 600.0,
            "total_seconds": 600.1,
            "sequences_executed": 1200,
            "transactions_executed": 4800,
        }
        return base

    if sample_id.startswith("selfie/") and mode == "D" and seed == 3:
        base["status"] = "error"
        base["error"] = "MockRuntimeError: simulated execution error"
        base["cost"] = {
            "setup_seconds": 0.1,
            "static_seconds": 0.0,
            "dynamic_seconds": 0.2,
            "total_seconds": 0.3,
            "sequences_executed": 10,
            "transactions_executed": 25,
        }
        return base

    found = (mode == "G" and seed in (0, 1) and not sample_id.startswith("unstoppable/")) or (
        mode == "D" and seed == 0 and sample_id.startswith(("truster/", "puppet/"))
    )
    base["status"] = "found" if found else "exhausted"
    base["cost"] = {
        "setup_seconds": 0.1,
        "static_seconds": 0.05 if mode == "G" else 0.0,
        "dynamic_seconds": 1.2 if found else 4.5,
        "total_seconds": (0.1 + (0.05 if mode == "G" else 0.0) + (1.2 if found else 4.5)),
        "sequences_executed": 120 if found else cfg["budget_sequences_per_seed"],
        "transactions_executed": 360 if found else cfg["budget_sequences_per_seed"] * 3,
    }
    if found:
        base["evidence"] = {
            "oracle": "O1",
            "profit_usd": 1000.0,
            "victim_loss_usd": 0.0,
            "target_functions": ["mockExploit"],
            "actions": [{"k": "time", "seconds": 12}],
            "trace": ["mock: target.mockExploit()"],
            "poc_path": None,
        }
        replayed_ok = not (sample_id.startswith("freerider/") and seed == 1)
        _write_json(
            replay_path(results_dir, sample_id, mode, seed),
            {
                "sample_id": sample_id,
                "mode": mode,
                "seed": seed,
                "is_mock": True,
                "replayed": False,
                "attempts_passed": 0,
                "oracle_attempts_passed": 3 if replayed_ok else 0,
                "attempts_total": cfg["replay_fresh_world_attempts"],
                "setup_ok": True,
                "actions_ok": replayed_ok,
                "oracle_reproduced": replayed_ok,
                "invariant_checked": False,
                "invariant_confirmed": False,
                "ground_truth_validated": False,
                "validation_status": "oracle_only" if replayed_ok else "oracle_mismatch",
                "observed_effect": {"o1": replayed_ok, "o2": False, "profit_usd": 1000.0 if replayed_ok else 0.0},
                "error": "ground-truth invariant checker was not provided"
                if replayed_ok
                else "mock replay mismatch",
            },
        )
    return base


def run_single_worker(
    *,
    sample_id: str,
    mode: str,
    seed: int | None,
    results_dir: Path,
    poc_dir: Path,
    engine_version: str,
    is_mock: bool = False,
) -> Path:
    cfg, _ = load_protocol()
    out = artifact_path(results_dir, sample_id, mode, seed)

    if is_mock:
        art = _mock_worker(sample_id, mode, seed, cfg, results_dir, engine_version)
        return _write_json(out, art)

    boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))
    ds = Dataset()
    target_path = ds.contract_path(*Path(sample_id).parts, split=cfg["split"])

    art: dict[str, Any] = {
        "schema_version": 1,
        "protocol_id": cfg["protocol_id"],
        "sample_id": sample_id,
        "dataset_version": cfg["dataset_version"],
        "engine_version": engine_version,
        "mode": mode,
        "seed": seed,
        "budget_sequences": None if mode == "S" else cfg["budget_sequences_per_seed"],
        "is_mock": False,
        "status": "error",
        "findings": [],
        "evidence": None,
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

    t_start = time.perf_counter()
    try:
        if mode == "S":
            static_rep = analyze(target_path)
            findings = [_finding_to_dict(f) for f in static_rep.findings]
            art["status"] = "found" if findings else "exhausted"
            art["findings"] = findings
            art["cost"]["static_seconds"] = round(float(static_rep.elapsed_s), 4)
            art["cost"]["total_seconds"] = round(time.perf_counter() - t_start, 4)
            return _write_json(out, art)

        if seed is None:
            raise ValueError(f"seed is required for mode={mode}")

        plan = None
        static_s = 0.0
        if mode == "G":
            static_rep = analyze(target_path)
            art["findings"] = [_finding_to_dict(f) for f in static_rep.findings]
            t_plan = time.perf_counter()
            plan = build_plan(static_rep)
            static_s = float(static_rep.elapsed_s) + (time.perf_counter() - t_plan)

        t_setup = time.perf_counter()
        with boa.env.anchor():
            world = build_world(sample_id)
            setup_s = time.perf_counter() - t_setup
            rep = fuzz_with_guide(
                world,
                plan,
                mode=mode,
                seed=seed,
                budget=cfg["budget_sequences_per_seed"],
                file=str(target_path),
            )

        art["cost"] = {
            "setup_seconds": round(setup_s, 4),
            "static_seconds": round(static_s, 4),
            "dynamic_seconds": round(float(rep.seconds), 4),
            "total_seconds": round(time.perf_counter() - t_start, 4),
            "sequences_executed": int(rep.sequences),
            "transactions_executed": int(rep.txs),
        }
        art["status"] = "found" if rep.found else "exhausted"

        if rep.found:
            poc = build_poc_from_report(
                rep,
                sample_id=sample_id,
                dataset_version=cfg["dataset_version"],
                engine_version=engine_version,
                mode=mode,
            )
            poc_json_path = save_poc_artifact(
                poc, poc_dir / f"{sample_slug(sample_id)}__{mode}_seed{seed}.json"
            )
            invariant_check = (
                availability_loss_invariant
                if "O3" in poc["oracle_claim"]["oracle"]
                else None
            )
            rep_res = replay_poc(
                poc,
                lambda: build_world(sample_id),
                attempts=cfg["replay_fresh_world_attempts"],
                invariant_check=invariant_check,
            )
            _write_json(
                replay_path(results_dir, sample_id, mode, seed),
                {**rep_res.to_dict(), "mode": mode, "seed": seed,
                 "artifact_hash": poc["artifact_hash"]},
            )
            if rep_res.replayed:
                render_pytest_poc(
                    poc_json_path,
                    poc_dir / f"test_poc_{sample_slug(sample_id)}__{mode}_seed{seed}.py",
                    invariant_check_expr=(
                        "availability_loss_invariant" if invariant_check is not None else None
                    ),
                )
            art["evidence"] = {
                "oracle": rep.oracle,
                "profit_usd": float(rep.profit_usd),
                "victim_loss_usd": float(rep.victim_loss_usd),
                "oracle_reproduced": rep_res.oracle_reproduced,
                "ground_truth_validated": rep_res.ground_truth_validated,
                "replay_validation_status": rep_res.validation_status,
                "target_functions": list(rep.functions),
                "actions": list(rep.actions),
                "trace": list(rep.trace),
                "poc_path": poc_json_path.resolve().relative_to(ROOT).as_posix(),
            }
    except Exception as exc:  # noqa: BLE001
        art["status"] = "error"
        art["error"] = f"{type(exc).__name__}: {exc}"
        art["cost"]["total_seconds"] = round(time.perf_counter() - t_start, 4)

    return _write_json(out, art)


def run_suite(
    *,
    modes: list[str] | None = None,
    samples: list[str] | None = None,
    seeds: list[int] | None = None,
    results_dir: Path | None = None,
    poc_dir: Path | None = None,
    timeout_s: int | None = None,
    resume: bool = False,
    allow_dirty: bool = False,
    is_mock: bool = False,
) -> dict[str, int]:
    cfg, protocol_sha = load_protocol()
    ds = Dataset()
    manifest = ds.check_ready()
    if manifest["dataset_version"] != cfg["dataset_version"]:
        raise RuntimeError(
            f"dataset_version mismatch: actual={manifest['dataset_version']}, expected={cfg['dataset_version']}"
        )
    if MAX_LEN != cfg["max_top_level_actions_per_sequence"]:
        raise RuntimeError(f"MAX_LEN={MAX_LEN} differs from protocol")

    git_commit, git_dirty = _git_info()
    if git_dirty and not (allow_dirty or is_mock):
        raise RuntimeError("Git worktree is dirty. Commit changes or pass --allow-dirty / --mock.")

    out_dir = results_dir or (DEFAULT_MOCK_RESULTS_DIR if is_mock else DEFAULT_RESULTS_DIR)
    out_poc_dir = poc_dir or ((out_dir / "poc") if is_mock else DEFAULT_POC_DIR)
    write_run_meta(out_dir, cfg, protocol_sha, git_commit, git_dirty, is_mock=is_mock)

    target_samples = samples or list(cfg["sample_ids"])
    target_modes = modes or list(cfg["modes"])
    target_seeds = seeds if seeds is not None else list(cfg["dynamic_seeds"])
    run_timeout = timeout_s if timeout_s is not None else int(cfg["run_timeout_seconds"])

    counts = {"executed": 0, "skipped": 0, "timeout": 0, "error": 0}
    for sample_id in target_samples:
        for mode in target_modes:
            mode_seeds: list[int | None] = [None] if mode == "S" else list(target_seeds)
            for seed in mode_seeds:
                out_file = artifact_path(out_dir, sample_id, mode, seed)
                if resume and _has_valid_artifact(out_file):
                    counts["skipped"] += 1
                    continue

                if is_mock:
                    run_single_worker(
                        sample_id=sample_id,
                        mode=mode,
                        seed=seed,
                        results_dir=out_dir,
                        poc_dir=out_poc_dir,
                        engine_version=git_commit,
                        is_mock=True,
                    )
                    counts["executed"] += 1
                    continue

                cmd = [
                    sys.executable,
                    "-m",
                    "rq3.run_rq3",
                    "--worker",
                    "--sample",
                    sample_id,
                    "--mode",
                    mode,
                    "--results-dir",
                    str(out_dir),
                    "--poc-dir",
                    str(out_poc_dir),
                    "--engine-version",
                    git_commit,
                ]
                if seed is not None:
                    cmd.extend(["--seed", str(seed)])
                try:
                    proc = subprocess.run(
                        cmd,
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                        timeout=run_timeout,
                    )
                    if proc.returncode != 0 and not _has_valid_artifact(out_file):
                        _write_json(
                            out_file,
                            {
                                "schema_version": 1,
                                "protocol_id": cfg["protocol_id"],
                                "sample_id": sample_id,
                                "dataset_version": cfg["dataset_version"],
                                "engine_version": git_commit,
                                "mode": mode,
                                "seed": seed,
                                "budget_sequences": None if mode == "S" else cfg["budget_sequences_per_seed"],
                                "is_mock": is_mock,
                                "status": "error",
                                "findings": [],
                                "evidence": None,
                                "cost": {
                                    "setup_seconds": 0.0,
                                    "static_seconds": 0.0,
                                    "dynamic_seconds": 0.0,
                                    "total_seconds": 0.0,
                                    "sequences_executed": 0,
                                    "transactions_executed": 0,
                                },
                                "error": f"worker exited {proc.returncode}: {proc.stderr.strip()}",
                            },
                        )
                        counts["error"] += 1
                    else:
                        counts["executed"] += 1
                except subprocess.TimeoutExpired:
                    _write_json(
                        out_file,
                        {
                            "schema_version": 1,
                            "protocol_id": cfg["protocol_id"],
                            "sample_id": sample_id,
                            "dataset_version": cfg["dataset_version"],
                            "engine_version": git_commit,
                            "mode": mode,
                            "seed": seed,
                            "budget_sequences": None if mode == "S" else cfg["budget_sequences_per_seed"],
                            "is_mock": is_mock,
                            "status": "timeout",
                            "findings": [],
                            "evidence": None,
                            "cost": {
                                "setup_seconds": 0.0,
                                "static_seconds": 0.0,
                                "dynamic_seconds": float(run_timeout),
                                "total_seconds": float(run_timeout),
                                "sequences_executed": 0,
                                "transactions_executed": 0,
                            },
                            "error": f"timeout after {run_timeout}s",
                        },
                    )
                    counts["timeout"] += 1
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", action="store_true", help="internal single-run worker mode")
    parser.add_argument("--sample", help="single sample_id for --worker")
    parser.add_argument("--mode", choices=["S", "D", "G"], help="single mode for --worker")
    parser.add_argument("--seed", type=int, default=None, help="seed for --worker")
    parser.add_argument("--engine-version", default="unknown")
    parser.add_argument("--modes", nargs="+", choices=["S", "D", "G"])
    parser.add_argument("--samples", nargs="+")
    parser.add_argument("--seeds", nargs="+", type=int)
    parser.add_argument("--results-dir", type=Path, default=None)
    parser.add_argument("--poc-dir", type=Path, default=None)
    parser.add_argument("--timeout", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()

    if args.worker:
        if not args.sample or not args.mode:
            parser.error("--worker requires --sample and --mode")
        out_dir = args.results_dir or (DEFAULT_MOCK_RESULTS_DIR if args.mock else DEFAULT_RESULTS_DIR)
        out_poc_dir = args.poc_dir or ((out_dir / "poc") if args.mock else DEFAULT_POC_DIR)
        run_single_worker(
            sample_id=args.sample,
            mode=args.mode,
            seed=args.seed,
            results_dir=out_dir,
            poc_dir=out_poc_dir,
            engine_version=args.engine_version,
            is_mock=args.mock,
        )
        return 0

    counts = run_suite(
        modes=args.modes,
        samples=args.samples,
        seeds=args.seeds,
        results_dir=args.results_dir,
        poc_dir=args.poc_dir,
        timeout_s=args.timeout,
        resume=args.resume,
        allow_dirty=args.allow_dirty,
        is_mock=args.mock,
    )
    print(json.dumps(counts, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
