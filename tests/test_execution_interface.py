"""Kiểm thử giao diện thực thi (ExecutionContext, validate_context) và smoke flow với Counter.vy."""
import json
from pathlib import Path

from core.dynamic.interface import validate_context
from scripts.smoke_execution import run_smoke

ROOT = Path(__file__).resolve().parents[1]
MOCK_PATH = ROOT / "shared" / "mock_data" / "execution_context.json"


def test_mock_execution_context_is_valid():
    data = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
    assert validate_context(data) == []


def test_validate_context_catches_missing_and_invalid_fields():
    base = json.loads(MOCK_PATH.read_text(encoding="utf-8"))

    missing = dict(base)
    del missing["case_id"]
    assert any("case_id" in err for err in validate_context(missing))

    bad_mode = dict(base)
    bad_mode["mode"] = "static"
    assert any("mode" in err for err in validate_context(bad_mode))

    bad_status = dict(base)
    bad_status["execution_status"] = "unknown"
    assert any("execution_status" in err for err in validate_context(bad_status))

    bad_len = dict(base)
    bad_len["sequence_length"] = 2
    assert validate_context(bad_len)

    bad_step = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
    bad_step["step_results"][0]["status"] = "invalid"
    assert any("status" in err for err in validate_context(bad_step))


def test_smoke_execution_counter_state_transition():
    payload = run_smoke()
    assert payload["execution_status"] == "completed"
    assert payload["state_before"] == {"Counter.value": 0}
    assert payload["state_after"] == {"Counter.value": 1}
    assert payload["successful_calls"] == 1
    assert payload["reverted_calls"] == 0
    assert validate_context(payload) == []
