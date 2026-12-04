# Execution Interface (`core.dynamic.interface`)

Tài liệu đặc tả hợp đồng giao tiếp cho Module B (**Dynamic & Hybrid Execution** — Khôi) và định dạng tệp `execution_results.jsonl`.

## 1. Môi trường thực thi

- **Backend chính:** EVM giả lập **titanoboa** (`core.deploy.deploy`, `core.env.DeFiEnv`) chạy trực tiếp trên Python 3.12, hỗ trợ cả contract Vyper (`.vy`) và Solidity (`.sol`) thông qua `core.compiler.Artifact`.
- **Foundry / Anvil (`127.0.0.1:8545`, `chain_id: 31337`):** chỉ dùng để đối chiếu cục bộ khi cần kiểm tra chéo RPC (`scripts/check_rpc.py`).

## 2. Nguyên tắc vận hành chung giữa Dynamic và Hybrid

1. Hai chế độ `dynamic` (baseline ngẫu nhiên) và `hybrid` (định hướng từ phân tích tĩnh) **dùng chung**:
   - Cùng executor (`ExecutionEngine.run`),
   - Cùng trạng thái khởi tạo (`initial_state_id` / fixture),
   - Cùng miền đầu vào, tài khoản thử nghiệm, tập bất biến (`validator`),
   - Cùng ngân sách thực thi (`configs/experiment.yaml`: tối đa 1.000 sequence hoặc 60 giây/lần, chiều dài sequence 1–5).
2. **Quản lý trạng thái:**
   - **Giữa các sequence:** khôi phục hoàn toàn trạng thái về fixture ban đầu (`boa.env.anchor()` / snapshot).
   - **Trong cùng một sequence:** giữ nguyên trạng thái nối tiếp qua từng bước (`step_index = 1..k`) và ghi lại `state_before`, `state_after` cho **từng bước** để Module C (`SecurityValidator`) kiểm tra bất biến.

## 3. Chữ ký API Python (`core.dynamic.interface.ExecutionEngine`)

```python
class ExecutionEngine(Protocol):
    def run(
        self,
        case_config: dict[str, Any],
        mode: str,                        # "dynamic" | "hybrid"
        run_config: dict[str, Any],
        validator: Any,                   # SecurityValidator
        static_result: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ...
```

## 4. Liên kết liên module

- **Đầu vào từ Module A (Tiến — `core.static.findings.StaticReport` / `static_analysis.json`):**
  - Chế độ `dynamic` **bỏ qua** `static_result` (chỉ dùng ABI để chọn hàm và sinh tham số ngẫu nhiên).
  - Chế độ `hybrid` (`core.guide`) đọc `StaticReport.findings` (đặc biệt `Finding.hints` như `call_sequence`, `values`) và `StaticReport.facts` (`ContractFacts`, `FunctionFacts.reads`, `FunctionFacts.writes`, `FunctionFacts.calls`) để ưu tiên thứ tự giao dịch và giá trị seed.
- **Đầu ra sang Module C (Tú — `SecurityValidator.validate(execution_context)` → `validation_results.json`):**
  - Mỗi sequence được biểu diễn bằng `ExecutionContext` (hoặc một dòng trong `execution_results.jsonl`) và kiểm tra hợp lệ qua `validate_context(d)`.
  - Liên kết chéo giữa các file kết quả qua `schema_version`, `case_id`, `run_id`, và `sequence_id`.

## 5. Schema `execution_results.jsonl` (mỗi dòng là một `ExecutionContext`)

| Trường | Kiểu | Bắt buộc | Mô tả / Giá trị hợp lệ |
|---|---|---|---|
| `schema_version` | `string` | Có | Hiện tại `"1.0"` (`SCHEMA_VERSION`) |
| `case_id` | `string` | Có | Mã mẫu test (vd. `"DEMO01"`) |
| `run_id` | `string` | Có | Mã lượt chạy (vd. `"RUN001"`) |
| `sequence_id` | `string` | Có | Mã chuỗi giao dịch (vd. `"SEQ001"`) |
| `mode` | `string` | Có | Enum `MODES`: `"dynamic"` \| `"hybrid"` |
| `random_seed` | `int` | Có | Seed ngẫu nhiên của lượt chạy |
| `initial_state_id` | `string` | Có | Định danh fixture khởi tạo |
| `sequence_length` | `int` | Có | Số bước trong sequence, khớp `len(step_results)` |
| `execution_status` | `string` | Có | Enum `EXECUTION_STATUS`: `"completed"` \| `"error"` \| `"timeout"` |
| `successful_calls` | `int` | Có | Số lời gọi thành công |
| `reverted_calls` | `int` | Có | Số lời gọi bị revert (`successful_calls + reverted_calls == sequence_length`) |
| `execution_time_ms` | `number` | Có | Thời gian thực thi sequence (ms) |
| `trace_ref` | `string \| null` | Có | Đường dẫn/tham chiếu trace nếu có |
| `state_before` | `object` | Có | Trạng thái trước khi chạy sequence |
| `step_results` | `array<StepResult>` | Có | Danh sách kết quả từng bước |
| `state_after` | `object` | Có | Trạng thái sau khi chạy sequence |

### Cấu trúc mỗi phần tử trong `step_results` (`StepResult`)

| Trường | Kiểu | Mô tả / Giá trị hợp lệ |
|---|---|---|
| `step_index` | `int` | Thứ tự bước (bắt đầu từ 1) |
| `function_id` | `string` | Signature hàm đầy đủ kèm contract (vd. `"Counter.increment()"`) |
| `args` | `array` | Danh sách đối số truyền vào |
| `sender` | `string` | Địa chỉ người gọi (`msg.sender`) |
| `value` | `int` | Giá trị ETH kèm theo (wei) |
| `status` | `string` | Enum `STEP_STATUS`: `"success"` \| `"reverted"` \| `"error"` |
| `state_before` | `object` | Trạng thái trước bước gọi |
| `state_after` | `object` | Trạng thái sau bước gọi |
| `trace_ref` | `string \| null` | Tham chiếu trace ở mức bước nếu có |
