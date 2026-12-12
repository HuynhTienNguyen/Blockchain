"""End-to-end RQ3 demo: static analysis -> guided fuzzing -> structured PoC -> 3x clean World replay."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from tempfile import gettempdir

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import boa
import boa.interpret

from core.guide import build_plan, fuzz_with_guide
from core.static import analyze
from rq3.extended.harnesses import build_extended_world, contract_path_for
from rq3.poc_schema import build_poc_from_report
from rq3.replay import replay_poc


def run_demo(sample_id: str = "liquidation/Vuln_LendingPool.vy", seed: int = 0, budget: int = 500) -> int:
    boa.interpret.set_cache_dir(str(Path(gettempdir()) / "blockchain-titanoboa-cache"))
    cpath = contract_path_for(sample_id)

    print(f"[1/4] Static analysis: {sample_id}")
    static_rep = analyze(cpath)
    print(f"      findings={len(static_rep.findings)}, elapsed={static_rep.elapsed_s:.3f}s")

    print("[2/4] Building guidance plan & running guided fuzzer (mode=G)...")
    plan = build_plan(static_rep)
    with boa.env.anchor():
        world = build_extended_world(sample_id)
        rep = fuzz_with_guide(world, plan, mode="G", seed=seed, budget=budget, file=str(cpath))

    print(
        f"      found={rep.found}, oracle={rep.oracle or '-'}, "
        f"profit_usd={rep.profit_usd:.2f}, sequences={rep.sequences}, txs={rep.txs}"
    )
    if not rep.found:
        print("      No candidate found within demo budget.")
        return 1

    print("[3/4] Building structured PoC artifact...")
    poc = build_poc_from_report(
        rep,
        sample_id=sample_id,
        dataset_version="rq3-extended-v2",
        engine_version="demo",
        mode="G",
    )
    print(f"      actions={len(poc['actions'])}, artifact_hash={poc['artifact_hash'][:16]}...")

    print("[4/4] Replaying PoC 3 times on fresh isolated Worlds...")
    res = replay_poc(poc, lambda: build_extended_world(sample_id), attempts=3)
    print(
        f"      oracle_reproduced={res.oracle_reproduced} "
        f"({res.oracle_attempts_passed}/{res.attempts_total}), "
        f"ground_truth_validated={res.ground_truth_validated}, "
        f"status={res.validation_status}"
    )
    for line in rep.trace:
        print(f"      trace: {line}")
    return 0 if res.oracle_reproduced else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", default="liquidation/Vuln_LendingPool.vy")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--budget", type=int, default=500)
    args = parser.parse_args()
    return run_demo(sample_id=args.sample, seed=args.seed, budget=args.budget)


if __name__ == "__main__":
    raise SystemExit(main())
