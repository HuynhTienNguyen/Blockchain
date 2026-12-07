"""Smoke test luồng thực thi cục bộ trên EVM giả lập titanoboa với tests/fixtures/Counter.vy."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import boa

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.deploy import deploy
from core.dynamic.interface import (
    SCHEMA_VERSION,
    ExecutionContext,
    StepResult,
    validate_context,
)


def run_smoke() -> dict:
    """Triển khai Counter.vy, gọi increment() 1 lần và trả về ExecutionContext dạng dict."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    fixture_path = ROOT / "tests" / "fixtures" / "Counter.vy"
    sender = boa.env.generate_address("smoke_user")

    with boa.env.anchor():
        t0 = time.perf_counter()
        counter = deploy(fixture_path)
        initial_val = int(counter.value())
        state_before = {"Counter.value": initial_val}

        with boa.env.prank(sender):
            counter.increment()

        after_val = int(counter.value())
        state_after = {"Counter.value": after_val}
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)

        step = StepResult(
            step_index=1,
            function_id="Counter.increment()",
            args=[],
            sender=str(sender),
            value=0,
            status="success",
            state_before=state_before,
            state_after=state_after,
            trace_ref=None,
        )
        ctx = ExecutionContext(
            schema_version=SCHEMA_VERSION,
            case_id="DEMO01",
            run_id="SMOKE001",
            sequence_id="SEQ001",
            mode="dynamic",
            random_seed=42,
            initial_state_id="FIXTURE_COUNTER_V1",
            sequence_length=1,
            execution_status="completed",
            successful_calls=1,
            reverted_calls=0,
            execution_time_ms=elapsed_ms,
            trace_ref=None,
            state_before=state_before,
            step_results=[step],
            state_after=state_after,
        )
        payload = ctx.to_dict()

    errors = validate_context(payload)
    if errors:
        raise ValueError(f"ExecutionContext không hợp lệ: {errors}")

    out_path = ROOT / "rq2" / "results" / "tmp" / "smoke_execution_context.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    result = run_smoke()
    print(json.dumps(result, ensure_ascii=False, indent=2))
