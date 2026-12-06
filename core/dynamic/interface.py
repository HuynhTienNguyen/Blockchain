"""
Định nghĩa giao diện thực thi (Execution Interface) cho `core.dynamic` và `core.guide`.

Cung cấp schema chuẩn cho `execution_results.jsonl`, protocol `ExecutionEngine`,
và hàm kiểm tra tính hợp lệ `validate_context` để đồng bộ với Module A (`core.static`)
và Module C (`validation`).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

SCHEMA_VERSION = "1.0"
MODES = ("dynamic", "hybrid")
EXECUTION_STATUS = ("completed", "error", "timeout")
STEP_STATUS = ("success", "reverted", "error")

_REQUIRED_CONTEXT_KEYS = (
    "schema_version",
    "case_id",
    "run_id",
    "sequence_id",
    "mode",
    "random_seed",
    "initial_state_id",
    "sequence_length",
    "execution_status",
    "successful_calls",
    "reverted_calls",
    "execution_time_ms",
    "trace_ref",
    "state_before",
    "step_results",
    "state_after",
)

_REQUIRED_STEP_KEYS = (
    "step_index",
    "function_id",
    "args",
    "sender",
    "value",
    "status",
    "state_before",
    "state_after",
    "trace_ref",
)


@dataclass
class StepResult:
    """Kết quả thực thi của một bước gọi hàm trong sequence."""

    step_index: int
    function_id: str
    args: list[Any]
    sender: str
    value: int
    status: str
    state_before: dict[str, Any]
    state_after: dict[str, Any]
    trace_ref: str | None = None


@dataclass
class ExecutionContext:
    """Ngữ cảnh thực thi của một sequence giao dịch, dùng chung cho dynamic và hybrid."""

    schema_version: str
    case_id: str
    run_id: str
    sequence_id: str
    mode: str
    random_seed: int
    initial_state_id: str
    sequence_length: int
    execution_status: str
    successful_calls: int
    reverted_calls: int
    execution_time_ms: float | int
    trace_ref: str | None
    state_before: dict[str, Any]
    step_results: list[StepResult] = field(default_factory=list)
    state_after: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Chuyển đổi sang dict chuẩn JSON để ghi JSONL hoặc truyền sang validator."""
        return asdict(self)


class ExecutionEngine(Protocol):
    """Giao diện chung cho các chiến lược thực thi (dynamic baseline và hybrid guided)."""

    def run(
        self,
        case_config: dict[str, Any],
        mode: str,
        run_config: dict[str, Any],
        validator: Any,
        static_result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ...


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_context(d: dict[str, Any]) -> list[str]:
    """Kiểm tra tính hợp lệ của ExecutionContext dict; trả về danh sách lỗi (rỗng nếu hợp lệ)."""
    errors: list[str] = []
    if not isinstance(d, dict):
        return ["Context phải là dict"]

    for key in _REQUIRED_CONTEXT_KEYS:
        if key not in d:
            errors.append(f"Thiếu trường bắt buộc: {key}")

    if "schema_version" in d and d["schema_version"] != SCHEMA_VERSION:
        errors.append(f"schema_version không hợp lệ: {d['schema_version']} (kỳ vọng {SCHEMA_VERSION})")

    if "mode" in d and d["mode"] not in MODES:
        errors.append(f"mode không hợp lệ: {d['mode']} (cho phép: {MODES})")

    if "execution_status" in d and d["execution_status"] not in EXECUTION_STATUS:
        errors.append(
            f"execution_status không hợp lệ: {d['execution_status']} (cho phép: {EXECUTION_STATUS})"
        )

    steps = d.get("step_results")
    if steps is not None:
        if not isinstance(steps, list):
            errors.append("step_results phải là list")
        else:
            if "sequence_length" in d and _is_int(d["sequence_length"]):
                if d["sequence_length"] != len(steps):
                    errors.append(
                        f"sequence_length ({d['sequence_length']}) != len(step_results) ({len(steps)})"
                    )
            for idx, step in enumerate(steps):
                if not isinstance(step, dict):
                    errors.append(f"step_results[{idx}] phải là dict")
                    continue
                for skey in _REQUIRED_STEP_KEYS:
                    if skey not in step:
                        errors.append(f"step_results[{idx}] thiếu trường: {skey}")
                if "status" in step and step["status"] not in STEP_STATUS:
                    errors.append(
                        f"step_results[{idx}].status không hợp lệ: {step['status']} (cho phép: {STEP_STATUS})"
                    )

    if all(k in d and _is_int(d[k]) for k in ("successful_calls", "reverted_calls", "sequence_length")):
        total = d["successful_calls"] + d["reverted_calls"]
        if total != d["sequence_length"]:
            errors.append(
                f"successful_calls + reverted_calls ({total}) != sequence_length ({d['sequence_length']})"
            )

    return errors
