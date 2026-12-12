"""Runner and FPR/Recall aggregator for Priority 6 (rq3-extended-v2)."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from tempfile import gettempdir
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import boa
import boa.interpret

from core.guide import build_plan, fuzz_with_guide
from core.static import analyze
from rq3.extended.harnesses import build_extended_world, contract_path_for
from rq3.poc_schema import build_poc_from_report, save_poc_artifact
from rq3.replay import replay_poc

PROTOCOL_V2_PATH = Path(__file__).with_name("evaluation_protocol_v2.json")
RESULTS_V2_DIR = ROOT / "rq3" / "results_v2"


def run_v2(
    *,
    modes: list[str] | None = None,
    seeds: list[int] | None = None,
    budget: int | None = None,
) -> Path:
    boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))
    cfg = json.loads(PROTOCOL_V2_PATH.read_text(encoding="utf-8"))
    target_modes = modes or list(cfg["modes"])
    target_seeds = seeds if seeds is not None else list(cfg["dynamic_seeds"])
    run_budget = budget if budget is not None else int(cfg["budget_sequences_per_seed"])

    RESULTS_V2_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    for entry in cfg["samples"]:
        sid = entry["sample_id"]
        vuln = bool(entry["vulnerable"])
        cpath = contract_path_for(sid)

        static_rep = analyze(cpath)
        if "S" in target_modes:
            rows.append(
                {
                    "sample_id": sid,
                    "vulnerable": vuln,
                    "mode": "S",
                    "seed": None,
                    "flagged": len(static_rep.findings) > 0,
                    "found": False,
                    "replayed": False,
                    "oracle_reproduced": False,
                    "ground_truth_validated": False,
                    "validation_status": "not_applicable",
                    "seconds": round(float(static_rep.elapsed_s), 4),
                    "error": None,
                }
            )

        for mode in [m for m in target_modes if m in ("D", "G")]:
            plan = build_plan(static_rep) if mode == "G" else None
            for seed in target_seeds:
                t0 = time.perf_counter()
                err = None
                found = False
                replayed = False
                oracle_reproduced = False
                ground_truth_validated = False
                validation_status = "not_run"
                try:
                    with boa.env.anchor():
                        world = build_extended_world(sid)
                        rep = fuzz_with_guide(world, plan, mode=mode, seed=seed, budget=run_budget, file=str(cpath))
                    found = bool(rep.found)
                    if found:
                        poc = build_poc_from_report(
                            rep,
                            sample_id=sid,
                            dataset_version="rq3-extended-v2",
                            engine_version="v2-extended",
                            mode=mode,
                        )
                        slug = sid.replace("/", "__").rsplit(".", 1)[0]
                        save_poc_artifact(poc, RESULTS_V2_DIR / "poc" / f"{slug}__{mode}_seed{seed}.json")
                        rep_res = replay_poc(
                            poc,
                            lambda s=sid: build_extended_world(s),
                            attempts=int(cfg["replay_fresh_world_attempts"]),
                        )
                        replayed = rep_res.replayed
                        oracle_reproduced = rep_res.oracle_reproduced
                        ground_truth_validated = rep_res.ground_truth_validated
                        validation_status = rep_res.validation_status
                except Exception as exc:  # noqa: BLE001
                    err = f"{type(exc).__name__}: {exc}"
                    validation_status = "execution_failed"

                rows.append(
                    {
                        "sample_id": sid,
                        "vulnerable": vuln,
                        "mode": mode,
                        "seed": seed,
                        "flagged": len(static_rep.findings) > 0,
                        "found": found,
                        "replayed": replayed,
                        "oracle_reproduced": oracle_reproduced,
                        "ground_truth_validated": ground_truth_validated,
                        "validation_status": validation_status,
                        "seconds": round(time.perf_counter() - t0, 4),
                        "error": err,
                    }
                )

    (RESULTS_V2_DIR / "raw_v2.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    # Summarize Recall (on vulnerable) and FPR (on Fixed safe contracts).
    summary_lines = [
        "# RQ3 Extended v2 Summary (Priority 6)",
        "",
        "| Mode | Vuln Flagged | Vuln Oracle Reproduced | Vuln Ground-truth Validated | Safe Flagged (Static FP) | Safe Oracle Reproduced | Safe Ground-truth Validated | Errors |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    vuln_ids = [e["sample_id"] for e in cfg["samples"] if e["vulnerable"]]
    safe_ids = [e["sample_id"] for e in cfg["samples"] if not e["vulnerable"]]
    for mode in target_modes:
        m_rows = [r for r in rows if r["mode"] == mode]
        v_flag = sum(1 for s in vuln_ids if any(r["sample_id"] == s and r["flagged"] for r in m_rows))
        v_oracle = sum(1 for s in vuln_ids if any(r["sample_id"] == s and r["oracle_reproduced"] for r in m_rows))
        v_validated = sum(
            1 for s in vuln_ids
            if any(r["sample_id"] == s and r["ground_truth_validated"] for r in m_rows)
        )
        s_flag = sum(1 for s in safe_ids if any(r["sample_id"] == s and r["flagged"] for r in m_rows))
        s_oracle = sum(1 for s in safe_ids if any(r["sample_id"] == s and r["oracle_reproduced"] for r in m_rows))
        s_validated = sum(
            1 for s in safe_ids
            if any(r["sample_id"] == s and r["ground_truth_validated"] for r in m_rows)
        )
        errs = sum(1 for r in m_rows if r["error"])
        summary_lines.append(
            f"| {mode} | {v_flag}/{len(vuln_ids)} | {v_oracle}/{len(vuln_ids)} | "
            f"{v_validated}/{len(vuln_ids)} | {s_flag}/{len(safe_ids)} | "
            f"{s_oracle}/{len(safe_ids)} | {s_validated}/{len(safe_ids)} | {errs} |"
        )

    out_md = RESULTS_V2_DIR / "summary_v2.md"
    out_md.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    return out_md


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modes", nargs="+", choices=["S", "D", "G"])
    parser.add_argument("--seeds", nargs="+", type=int)
    parser.add_argument("--budget", type=int, default=None)
    args = parser.parse_args()
    out = run_v2(modes=args.modes, seeds=args.seeds, budget=args.budget)
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
