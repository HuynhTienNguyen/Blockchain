# RQ3. Công cụ có phát hiện được lỗi kinh tế / liên contract chưa thấy trước và sinh PoC chạy lại được không?

**Câu hỏi:** Chạy công cụ (không chỉnh sửa) trên `dataset/heldout/`; tìm được lỗi nào, sinh được chuỗi giao dịch tấn công chạy lại được không; bỏ sót vì sao.

**Dùng lại:** toàn bộ `core/`. Đáp án để chấm: `labels.csv` (split heldout) và test tấn công trong `tests/heldout/`.

## Harness heldout

`rq3.harnesses.build_world(sample_id)` dựng một `World` mới cho mỗi trong sáu `sample_id` của
`evaluation_protocol.json`. Factory dùng cùng setup khi runner gọi chế độ D hoặc G;
người gọi dùng `boa.env.anchor()` để cô lập trạng thái giữa các lượt chạy. Support
contract, ABI, tài khoản, vốn, thanh khoản và hành động sử dụng bình thường nằm
trong `rq3/harnesses.py` và `rq3/HonestFlashBorrower.vy`. Harness không nạp nhãn
hoặc chuỗi khai thác tham chiếu.

Kiểm tra dựng lại độc lập và oracle chuỗi rỗng trên cả sáu mẫu:

```cmd
set PYTHONUTF8=1&& .venv\Scripts\python.exe -m pytest -q rq3\test_harnesses.py
```

**Đã có:**
- `poc_schema.py`, `replay.py`, `test_replay_dev.py`: schema PoC có cấu trúc, bộ replay 3 lần trên `World` sạch và bộ test Cổng 2 trên `dev`.
- `run_rq3.py`, `analyze_rq3.py`, `test_runner_and_analyzer.py`: runner chạy 3 chế độ (`S`, `D`, `G`) với timeout `600s`/run, replay tự động, tổng hợp `/6` và kiểm thử end-to-end dùng mock.

## Kiểm thử PoC Replay & Runner (chưa chạy heldout chính thức)

Trên PowerShell:

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe rq3\check_protocol.py
.\.venv\Scripts\python.exe -m pytest -q rq3\test_harnesses.py rq3\test_replay_dev.py rq3\test_runner_and_analyzer.py
```

Chạy thử toàn bộ luồng runner + aggregator bằng mock (lưu vào `rq3/results_mock/`):

```powershell
.\.venv\Scripts\python.exe -m rq3.run_rq3 --mock
.\.venv\Scripts\python.exe -m rq3.analyze_rq3 --results-dir rq3\results_mock --include-mock
```

## Chạy đánh giá chính thức trên heldout (Ưu tiên 5)

Trước khi chạy thật, commit toàn bộ thay đổi và xác nhận Git sạch:

```powershell
.\.venv\Scripts\python.exe rq3\check_protocol.py --require-clean
.\.venv\Scripts\python.exe -m rq3.run_rq3
.\.venv\Scripts\python.exe -m rq3.analyze_rq3
```

**Đã hoàn thành:**
- `BaoCao_RQ3.md`: báo cáo tổng hợp kết quả `rq3-heldout-v1` (`S`: `4/6`, `D/G`: `0/6`), phân tích bỏ sót và mở rộng Ưu tiên 6.
- `demo.py`: kịch bản demo luồng `static → guided fuzzing → PoC → replay 3x`.
- `results/`: kết quả chính thức `rq3-heldout-v1` (`run_meta.json`, `raw/`, `validation.json`, `summary.md`).
- `extended/`: tập mở rộng Ưu tiên 6 (`rq3-extended-v2`) gồm mẫu `lien_contract`, `liquidation` và bản `Fixed_` đo FPR.

Chạy demo và bộ mở rộng Ưu tiên 6 trên PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q rq3\extended\test_extended.py
.\.venv\Scripts\python.exe -m rq3.extended.run_v2
.\.venv\Scripts\python.exe -m rq3.demo
```
