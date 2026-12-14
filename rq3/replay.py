"""Independent PoC replay runner and pytest exporter for RQ3."""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import boa

from core.dynamic.action_codec import decode_actions
from core.dynamic.fuzzer import Ctx, Executor, RunResult, baseline_check
from core.dynamic.world import E18, World
from rq3.poc_schema import validate_poc_artifact

DEFAULT_REPLAY_ATTEMPTS = 3


@dataclass
class ReplayAttempt:
    attempt: int
    setup_ok: bool = False
    actions_ok: bool = False
    oracle_reproduced: bool = False
    invariant_checked: bool = False
    invariant_confirmed: bool = False
    o1: bool = False
    o2: bool = False
    o3: bool = False
    availability_before: dict[str, bool] = field(default_factory=dict)
    availability_after: dict[str, bool] = field(default_factory=dict)
    availability_failures: list[str] = field(default_factory=list)
    profit_usd: float = 0.0
    victim_loss_usd: float = 0.0
    txs: int = 0
    trace: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class ReplayResult:
    sample_id: str
    replayed: bool
    attempts_passed: int
    oracle_attempts_passed: int
    attempts_total: int
    setup_ok: bool
    actions_ok: bool
    oracle_reproduced: bool
    invariant_checked: bool
    invariant_confirmed: bool
    ground_truth_validated: bool
    validation_status: str
    observed_effect: dict[str, Any] = field(default_factory=dict)
    attempts: list[ReplayAttempt] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _check_oracle(claim: str, res: RunResult) -> bool:
    need_o1 = "O1" in claim
    need_o2 = "O2" in claim
    need_o3 = "O3" in claim
    return (not need_o1 or res.o1) and (not need_o2 or res.o2) and (not need_o3 or res.o3)


def availability_loss_invariant(world: World, res: RunResult) -> bool:
    """Confirm O3 from the recorded before/after result, not from its oracle flag alone."""
    check_names = {check.name for check in world.availability_checks}
    failures = sorted(
        name
        for name, available in res.availability_before.items()
        if available and not res.availability_after.get(name, False)
    )
    return (
        bool(check_names)
        and set(res.availability_before) == check_names
        and set(res.availability_after) == check_names
        and bool(failures)
        and failures == sorted(res.availability_failures)
    )


def replay_poc(
    poc: dict[str, Any],
    world_factory: Callable[[], World],
    *,
    attempts: int = DEFAULT_REPLAY_ATTEMPTS,
    invariant_check: Callable[[World, RunResult], bool] | None = None,
) -> ReplayResult:
    """Replay a structured PoC artifact on fresh isolated Worlds.

    All ``attempts`` runs must succeed (setup clean, actions decoded & executed,
    claimed oracle reproduced, and an explicit invariant check confirmed) for
    ``replayed`` to be True. Oracle reproduction without an invariant check is
    reported as ``oracle_only`` and is not ground-truth validation.
    """
    sample_id = str(poc.get("sample_id", "<unknown>")) if isinstance(poc, dict) else "<unknown>"
    errors = validate_poc_artifact(poc)
    if errors:
        return ReplayResult(
            sample_id=sample_id,
            replayed=False,
            attempts_passed=0,
            oracle_attempts_passed=0,
            attempts_total=attempts,
            setup_ok=False,
            actions_ok=False,
            oracle_reproduced=False,
            invariant_checked=False,
            invariant_confirmed=False,
            ground_truth_validated=False,
            validation_status="invalid_artifact",
            error="; ".join(errors),
        )

    if attempts < 1:
        raise ValueError("attempts must be >= 1")

    claim = poc["oracle_claim"]["oracle"]
    attempt_records: list[ReplayAttempt] = []

    for idx in range(1, attempts + 1):
        rec = ReplayAttempt(attempt=idx)
        try:
            with boa.env.anchor():
                world = world_factory()
                base = baseline_check(world)
                if base.o1 or base.o2 or base.o3:
                    rec.error = "baseline_check triggered an oracle on fresh World"
                    attempt_records.append(rec)
                    continue
                rec.setup_ok = True

                seq = decode_actions(poc["actions"], world)
                ex = Executor(world, Ctx(world))
                res = ex.run(seq, trace=True, preserve_state=True)
                rec.actions_ok = True
                rec.o1 = bool(res.o1)
                rec.o2 = bool(res.o2)
                rec.o3 = bool(res.o3)
                rec.availability_before = dict(res.availability_before)
                rec.availability_after = dict(res.availability_after)
                rec.availability_failures = list(res.availability_failures)
                rec.profit_usd = res.profit / E18
                rec.victim_loss_usd = res.victim_loss / E18
                rec.txs = int(res.txs)
                rec.trace = list(res.trace)

                rec.oracle_reproduced = _check_oracle(claim, res)
                if not rec.oracle_reproduced:
                    rec.error = (
                        f"oracle mismatch: claimed={claim}, "
                        f"observed=(O1={res.o1}, O2={res.o2}, O3={res.o3})"
                    )
                elif invariant_check is not None:
                    rec.invariant_checked = True
                    rec.invariant_confirmed = bool(invariant_check(world, res))
                    if not rec.invariant_confirmed:
                        rec.error = "invariant_check returned False"
        except Exception as exc:  # noqa: BLE001
            rec.error = f"{type(exc).__name__}: {exc}"

        attempt_records.append(rec)

    oracle_passed = sum(
        1 for r in attempt_records if r.setup_ok and r.actions_ok and r.oracle_reproduced
    )
    passed = sum(
        1
        for r in attempt_records
        if (
            r.setup_ok
            and r.actions_ok
            and r.oracle_reproduced
            and r.invariant_checked
            and r.invariant_confirmed
        )
    )
    first_error = next((r.error for r in attempt_records if r.error), None)
    oracle_reproduced = all(r.oracle_reproduced for r in attempt_records)
    invariant_checked = all(r.invariant_checked for r in attempt_records)
    ground_truth_validated = passed == attempts
    if ground_truth_validated:
        validation_status = "ground_truth_validated"
    elif oracle_reproduced and not any(r.invariant_checked for r in attempt_records):
        validation_status = "oracle_only"
        first_error = first_error or "ground-truth invariant checker was not provided"
    elif oracle_reproduced:
        validation_status = "invariant_failed"
    elif any(r.setup_ok and r.actions_ok for r in attempt_records):
        validation_status = "oracle_mismatch"
    else:
        validation_status = "execution_failed"
    last = attempt_records[-1]

    return ReplayResult(
        sample_id=sample_id,
        replayed=ground_truth_validated,
        attempts_passed=passed,
        oracle_attempts_passed=oracle_passed,
        attempts_total=attempts,
        setup_ok=all(r.setup_ok for r in attempt_records),
        actions_ok=all(r.actions_ok for r in attempt_records),
        oracle_reproduced=oracle_reproduced,
        invariant_checked=invariant_checked,
        invariant_confirmed=all(r.invariant_confirmed for r in attempt_records),
        ground_truth_validated=ground_truth_validated,
        validation_status=validation_status,
        observed_effect={
            "o1": last.o1,
            "o2": last.o2,
            "o3": last.o3,
            "availability_before": last.availability_before,
            "availability_after": last.availability_after,
            "availability_failures": last.availability_failures,
            "profit_usd": last.profit_usd,
            "victim_loss_usd": last.victim_loss_usd,
            "txs": last.txs,
        },
        attempts=attempt_records,
        error=first_error,
    )


def render_pytest_poc(
    poc_path: str | Path,
    out_path: str | Path,
    *,
    world_factory_expr: str = "build_world",
    world_factory_module: str = "rq3.harnesses",
    invariant_check_expr: str | None = None,
) -> Path:
    """Generate a standalone runnable pytest file that replays a saved PoC JSON."""
    out = Path(out_path)
    rel_to_poc = Path(os.path.relpath(Path(poc_path).resolve(), out.resolve().parent)).as_posix()
    poc_rel = Path(poc_path).as_posix()
    invariant_arg = (
        f", invariant_check={invariant_check_expr}" if invariant_check_expr is not None else ""
    )
    invariant_import = (
        f"from rq3.replay import {invariant_check_expr}, replay_poc"
        if invariant_check_expr is not None
        else "from rq3.replay import replay_poc"
    )
    code = f'''"""Auto-generated replayable PoC test for {poc_rel}."""
from pathlib import Path

from {world_factory_module} import {world_factory_expr}
from rq3.poc_schema import load_poc_artifact
{invariant_import}

POC_PATH = Path(__file__).resolve().parent / "{rel_to_poc}"


def test_replay_poc():
    poc = load_poc_artifact(POC_PATH)
    result = replay_poc(
        poc,
        lambda: {world_factory_expr}(poc["sample_id"]),
        attempts=3{invariant_arg},
    )
    assert result.replayed, result.error
'''
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(code, encoding="utf-8")
    return out
