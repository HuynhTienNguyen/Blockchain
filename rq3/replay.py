"""Independent PoC replay runner and pytest exporter for RQ3."""
from __future__ import annotations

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
    invariant_confirmed: bool = False
    o1: bool = False
    o2: bool = False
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
    attempts_total: int
    setup_ok: bool
    actions_ok: bool
    oracle_reproduced: bool
    invariant_confirmed: bool
    observed_effect: dict[str, Any] = field(default_factory=dict)
    attempts: list[ReplayAttempt] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _check_oracle(claim: str, res: RunResult) -> bool:
    need_o1 = "O1" in claim
    need_o2 = "O2" in claim
    return (not need_o1 or res.o1) and (not need_o2 or res.o2)


def replay_poc(
    poc: dict[str, Any],
    world_factory: Callable[[], World],
    *,
    attempts: int = DEFAULT_REPLAY_ATTEMPTS,
    invariant_check: Callable[[World, RunResult], bool] | None = None,
) -> ReplayResult:
    """Replay a structured PoC artifact on fresh isolated Worlds.

    All ``attempts`` runs must succeed (setup clean, actions decoded & executed,
    claimed oracle reproduced, and optional invariant confirmed) for
    ``replayed`` to be True.
    """
    sample_id = str(poc.get("sample_id", "<unknown>")) if isinstance(poc, dict) else "<unknown>"
    errors = validate_poc_artifact(poc)
    if errors:
        return ReplayResult(
            sample_id=sample_id,
            replayed=False,
            attempts_passed=0,
            attempts_total=attempts,
            setup_ok=False,
            actions_ok=False,
            oracle_reproduced=False,
            invariant_confirmed=False,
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
                if base.o1 or base.o2:
                    rec.error = "baseline_check triggered O1/O2 on fresh World"
                    attempt_records.append(rec)
                    continue
                rec.setup_ok = True

                seq = decode_actions(poc["actions"], world)
                ex = Executor(world, Ctx(world))
                res = ex.run(seq, trace=True)
                rec.actions_ok = True
                rec.o1 = bool(res.o1)
                rec.o2 = bool(res.o2)
                rec.profit_usd = res.profit / E18
                rec.victim_loss_usd = res.victim_loss / E18
                rec.txs = int(res.txs)
                rec.trace = list(res.trace)

                rec.oracle_reproduced = _check_oracle(claim, res)
                if not rec.oracle_reproduced:
                    rec.error = (
                        f"oracle mismatch: claimed={claim}, "
                        f"observed=(O1={res.o1}, O2={res.o2})"
                    )
                elif invariant_check is not None:
                    rec.invariant_confirmed = bool(invariant_check(world, res))
                    if not rec.invariant_confirmed:
                        rec.error = "invariant_check returned False"
                else:
                    rec.invariant_confirmed = True
        except Exception as exc:  # noqa: BLE001
            rec.error = f"{type(exc).__name__}: {exc}"

        attempt_records.append(rec)

    passed = sum(
        1
        for r in attempt_records
        if r.setup_ok and r.actions_ok and r.oracle_reproduced and r.invariant_confirmed
    )
    first_error = next((r.error for r in attempt_records if r.error), None)
    last = attempt_records[-1]

    return ReplayResult(
        sample_id=sample_id,
        replayed=(passed == attempts),
        attempts_passed=passed,
        attempts_total=attempts,
        setup_ok=all(r.setup_ok for r in attempt_records),
        actions_ok=all(r.actions_ok for r in attempt_records),
        oracle_reproduced=all(r.oracle_reproduced for r in attempt_records),
        invariant_confirmed=all(r.invariant_confirmed for r in attempt_records),
        observed_effect={
            "o1": last.o1,
            "o2": last.o2,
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
) -> Path:
    """Generate a standalone runnable pytest file that replays a saved PoC JSON."""
    poc_rel = Path(poc_path).as_posix()
    code = f'''"""Auto-generated replayable PoC test for {poc_rel}."""
from pathlib import Path

from {world_factory_module} import {world_factory_expr}
from rq3.poc_schema import load_poc_artifact
from rq3.replay import replay_poc

POC_PATH = Path(r"{Path(poc_path)}")


def test_replay_poc():
    poc = load_poc_artifact(POC_PATH)
    result = replay_poc(poc, lambda: {world_factory_expr}(poc["sample_id"]), attempts=3)
    assert result.replayed, result.error
'''
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(code, encoding="utf-8")
    return out
