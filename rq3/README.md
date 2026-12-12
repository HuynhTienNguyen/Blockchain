# RQ3. Công cụ có phát hiện được lỗi kinh tế / liên contract chưa thấy trước và sinh PoC chạy lại được không?

## Phạm vi dataset đã chốt

**Phạm vi dataset được tách theo câu hỏi nghiên cứu:** RQ1/RQ2 dùng split dev từ DeFiVulnLabs cùng các fixture `designed` được báo riêng; RQ3 chọn Damn Vulnerable DeFi v4 (DVDF) làm nguồn đánh giá heldout. Không đặt hai bản port cùng một ví dụ upstream ở hai split.

`rq3-heldout-v1` là cohort lịch sử gồm sáu mẫu DVDF; kết quả đã được xem nên không phải cohort blind mới. Giữ nguyên artifact v1, không gộp kết quả với protocol sau. `rq3-extended-v2` là thí nghiệm khám phá sau khi đã xem v1, không được gọi là blind heldout. Cohort DVDF blind tiếp theo đang chờ curator độc lập cung cấp và thẩm định danh sách; chưa có sample IDs được chấp nhận để khóa protocol mới.

Catalog có 15 ví dụ DeFiVulnLabs được chọn vào split dev (16 cặp do `Visibility.sol` có hai bản port), 42 ví dụ bị loại và 4 cặp `designed`; đây là phạm vi phát triển/đánh giá RQ1–RQ2, không phải nguồn heldout RQ3. Các mẫu DVDF của v1 cũng đã được dùng để phát triển và xem kết quả; không chuyển chúng thành “chưa thấy trước” bằng cách đổi protocol ID. Nếu curator không tìm được cohort DVDF đủ độc lập, phải thu hẹp phạm vi kết luận hoặc báo các nhóm lỗi chưa được đo. Engine follow-up sau v1 (token, action composition, O3 và xác nhận PoC) đã được regression-tested; chỉ khóa protocol mới sau khi danh sách cohort và ground truth được phê duyệt.

DVDF là bộ thử thách học tập; cohort RQ3 kiểm tra tổng quát hóa sang **thử thách chưa dùng trong phát triển**, không chứng minh phát hiện lỗ hổng mới trên giao thức mainnet.

**Lượt v1 đã thực hiện:** chạy công cụ trên sáu mẫu DVDF hiện có. Báo cáo giữ giá trị lịch sử; không dùng cohort này làm heldout blind cho lượt tiếp theo.

**Dùng lại:** toàn bộ `core/`. Đáp án để chấm: `labels.csv` (split heldout) và test tấn công trong `tests/heldout/`.

## Engine follow-up sau v1

Các thay đổi sau đây là cải tiến công cụ và regression test cục bộ; không sửa hay tái phân loại kết quả `rq3-heldout-v1`, và không tự tạo ra một heldout blind mới:

- Guided swap chọn token từ `World.tokens`, có regression trên cặp DVT/WETH.
- Các World RQ3 bật action composition ABI-derived: dynamic array, nested calldata tới ABI contract/token trong World, callback transaction qua các hàm flash-loan, nhiều actor, tua thời gian; `AttackerAgent` có ERC721 receiver tổng quát. Không có seed hay action đặc thù theo sample.
- Oracle `O3` so sánh availability probe được khai báo cho thao tác hợp lệ trước và sau chuỗi. Harness Unstoppable yêu cầu flash loan thành công trên setup sạch; PoC O3 được serialize và replay ba lần trên World mới.

## Xác nhận PoC

`oracle_reproduced` chỉ cho biết chuỗi đã lặp lại O1/O2/O3 trên World mới; riêng điều đó không xác nhận hậu quả đặc thù của mẫu. `replayed` và `ground_truth_validated` chỉ là true khi một `invariant_check` tường minh chạy thành công trên mọi lần replay. Nếu không truyền checker, kết quả có `validation_status="oracle_only"`, `invariant_checked=false` và không được tính là PoC đã xác nhận tự động. O3 dùng checker kiểm tra thao tác hợp lệ thành công trước chuỗi và thất bại sau chuỗi; O1/O2 cần checker hậu quả riêng để đạt `ground_truth_validated`.

Chỉ số chính `validated_poc` còn yêu cầu reviewer độc lập ghi `validated=true` sau khi đối chiếu bằng chứng với rubric ground truth đã khóa; xác nhận tự động không thay cho bước adjudication này. Do đó `oracle_reproduced`, `ground_truth_validated` tự động và `validated` thủ công là ba trạng thái riêng.

Các artifact replay cũ chỉ có `replayed`/`invariant_confirmed` theo logic trước khi siết này không được coi là ground-truth validated. Bộ tổng hợp chỉ tính replay được xác nhận nếu artifact ghi rõ `ground_truth_validated=true`; đồng thời báo riêng số lượt `oracle_reproduced`.

Rubric chấm candidate, oracle replay, ground-truth validation và chỉ số `validated_poc` cho protocol tiếp theo nằm trong [POC_SCORING_PROTOCOL.md](docs/POC_SCORING_PROTOCOL.md). Rubric chung đã định nghĩa; tiêu chí cụ thể từng sample vẫn phải được curator khóa cùng cohort mới.

Do action space và oracle đã đổi so với giao thức lịch sử, không dùng `rq3-heldout-v1` làm giao thức cho lượt đánh giá kế tiếp. Cần khóa protocol ID/configuration mới trước khi chạy cohort mới. Các test regression tập trung:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests\test_dynamic.py rq3\test_harnesses.py rq3\test_replay_dev.py rq3\test_runner_and_analyzer.py
```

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

## Kiểm thử PoC Replay & Runner của v1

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

## Tái lập lượt đánh giá ngoài tập v1 (đã hoàn thành)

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
