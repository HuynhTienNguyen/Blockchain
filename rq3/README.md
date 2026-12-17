# RQ3. Công cụ hybrid có phát hiện và tái hiện được lỗi kinh tế/liên contract trong các challenge DVDF chưa dùng cho phát triển không?

## Phạm vi dataset đã chốt

**Phạm vi dataset được tách theo câu hỏi nghiên cứu:** RQ1/RQ2 dùng split dev từ DeFiVulnLabs cùng các fixture `designed` được báo riêng; RQ3 chọn Damn Vulnerable DeFi v4 (DVDF) làm nguồn đánh giá heldout. Không đặt hai bản port cùng một ví dụ upstream ở hai split.

Phạm vi kết luận RQ3 được giới hạn ở khả năng của **engine đã đóng băng** trên một cohort challenge DVDF được nhóm chọn và đăng ký trước. “Chưa dùng” nghĩa là các contract trong cohort không được dùng làm đầu vào hay mục tiêu điều chỉnh engine trước lượt đánh giá; cohort này không được mô tả là blind đối với nhóm nghiên cứu.

`rq3-heldout-v1` là cohort lịch sử gồm sáu mẫu DVDF; kết quả đã được xem và một số miss reason đã dùng để phát triển engine. `rq3-extended-v2` cũng là thí nghiệm khám phá đã biết. Giữ nguyên artifact của cả hai; không đổi tên hoặc gộp chúng vào cohort mới.

DVDF là bộ thử thách học tập, không phải tập giao thức production. Kết quả trên DVDF **không chứng minh** phát hiện lỗ hổng mới trên mainnet hay tính đại diện cho toàn bộ DeFi. Nếu không đủ mẫu mới hỗ trợ một lớp lỗi, phải báo lớp đó là chưa được đánh giá. Cohort do nhóm chọn sau khi đã thấy v1 là một **cohort challenge đăng ký trước**, không phải holdout mù hay mẫu thống kê đại diện.

Để chuẩn bị kiểm tra riêng phần “real-world”, [phạm vi production đã khóa cục bộ](realworld/scope_v1.json) chọn bốn nhóm chính và bốn case Ethereum mainnet có postmortem từ chính dự án. [Registry và cổng nhận mẫu](realworld/README.md) yêu cầu source/deployment, snapshot trước incident, normal behavior và negative controls. Cả bốn vẫn là **candidate**, chưa vào dataset/protocol và chưa có kết quả đánh giá; không gộp với cohort DVDF.

Cohort kế tiếp được chọn và khóa digest là `rq3-dvdf-preregistered-v2`, gồm `the-rewarder`, `shards`, `climber`, `curvy-puppet` và `puppet-v3`: năm nhóm phân tích theo sample, thuộc bốn họ lỗi rộng (accounting, governance, oracle, read-only reentrancy). Xem [biên bản chọn cohort và ground truth](docs/COHORT_SELECTION_AND_GROUND_TRUTH_V2.md). Các họ lỗi rộng đã có trong dev hoặc cohort lịch sử; không tuyên bố lớp lỗi mới. Hai mẫu cuối cần mainnet fork ở block cố định và chưa được dựng offline. Snapshot nguồn/công cụ của giai đoạn 2 đã được commit; năm mẫu chưa được tích hợp đầy đủ vào manifest/harness nên chưa thể dùng làm kết quả đánh giá. Flash loan, share inflation và permissionless interaction chưa được đánh giá độc lập trong cohort này.

Snapshot nguồn và công cụ của giai đoạn 2 nằm trong [STAGE2_LOCK.md](cohort/STAGE2_LOCK.md). Bundle cục bộ, dependency, compiler và draft protocol đã có hash; `dataset/manifest.json` và protocol chạy chính vẫn phải chờ kiểm định harness/negative controls của giai đoạn 3. Có thể kiểm tra phần đã khóa bằng `python rq3/cohort/check_stage2_lock.py`.

Ba setup local và kết quả normal/negative controls của giai đoạn 3 được ghi tại [STAGE3_SETUP_STATUS.md](cohort/STAGE3_SETUP_STATUS.md). `curvy-puppet` và `puppet-v3` còn chờ snapshot fork offline đúng block; chưa có World v2 cho runner.

**Lượt v1 đã thực hiện:** chạy công cụ trên sáu mẫu DVDF hiện có. Báo cáo giữ giá trị lịch sử; không dùng cohort này để tuyên bố tổng quát hóa sang mẫu chưa dùng.

**Dùng lại:** toàn bộ `core/`. Đáp án để chấm: `labels.csv` (split heldout) và test tấn công trong `tests/heldout/`.

## Engine follow-up sau v1

Các thay đổi sau đây là cải tiến công cụ và regression test cục bộ; không sửa hay tái phân loại kết quả `rq3-heldout-v1`, và không tự tạo ra bằng chứng tổng quát hóa trên cohort mới:

- Guided swap chọn token từ `World.tokens`, có regression trên cặp DVT/WETH.
- Các World RQ3 bật action composition ABI-derived: dynamic array, nested calldata tới ABI contract/token trong World, callback transaction qua các hàm flash-loan, nhiều actor, tua thời gian; `AttackerAgent` có ERC721 receiver tổng quát. Không có seed hay action đặc thù theo sample.
- Oracle `O3` so sánh availability probe được khai báo cho thao tác hợp lệ trước và sau chuỗi. Harness Unstoppable yêu cầu flash loan thành công trên setup sạch; PoC O3 được serialize và replay ba lần trên World mới.

## Xác nhận PoC

`oracle_reproduced` chỉ cho biết chuỗi đã lặp lại O1/O2/O3 trên World mới; riêng điều đó không xác nhận hậu quả đặc thù của mẫu. `replayed` và `ground_truth_validated` chỉ là true khi một `invariant_check` tường minh chạy thành công trên mọi lần replay. Nếu không truyền checker, kết quả có `validation_status="oracle_only"`, `invariant_checked=false` và không được tính là PoC đã xác nhận tự động. O3 dùng checker kiểm tra thao tác hợp lệ thành công trước chuỗi và thất bại sau chuỗi; O1/O2 cần checker hậu quả riêng để đạt `ground_truth_validated`.

Chỉ số chính `validated_poc` còn yêu cầu reviewer ghi `validated=true` sau khi đối chiếu bằng chứng với rubric ground truth đã khóa; xác nhận tự động không thay cho adjudication. Nếu người chấm thuộc nhóm phát triển, báo cáo phải khai báo rõ và lưu đủ bằng chứng để có thể kiểm tra lại. Do đó `oracle_reproduced`, `ground_truth_validated` tự động và `validated` thủ công là ba trạng thái riêng.

Các artifact replay cũ chỉ có `replayed`/`invariant_confirmed` theo logic trước khi siết này không được coi là ground-truth validated. Bộ tổng hợp chỉ tính replay được xác nhận nếu artifact ghi rõ `ground_truth_validated=true`; đồng thời báo riêng số lượt `oracle_reproduced`.

Rubric chấm candidate, oracle replay, ground-truth validation và chỉ số `validated_poc` cho protocol tiếp theo nằm trong [POC_SCORING_PROTOCOL.md](docs/POC_SCORING_PROTOCOL.md). Tiêu chí ground truth theo sample đã được ghi riêng trong [ground_truth_v2.json](cohort/ground_truth_v2.json); vẫn cần tích hợp và khóa hash trong protocol mới trước khi chạy.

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
- `results_v1_sync/`, `results_v2_sync/`: Tầng 1 và Tầng 2 chạy lại trên engine đồng bộ RQ2 (xem `BaoCao_RQ3.md` mục 10); là mốc so sánh của `bash reproduce.sh rq3`.
- `extended/`: tập mở rộng Ưu tiên 6 (`rq3-extended-v2`) gồm mẫu `lien_contract`, `liquidation` và bản `Fixed_` đo FPR.

Chạy demo và bộ mở rộng Ưu tiên 6 trên PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pytest -q rq3\extended\test_extended.py
.\.venv\Scripts\python.exe -m rq3.extended.run_v2
.\.venv\Scripts\python.exe -m rq3.demo --sample cream-amp-2021-08
```

## Tái lập toàn bộ trên máy sạch (Linux / macOS / Windows)

### 1. Cài đặt & tải mã nguồn upstream (không cần API key)
```bash
export PYTHONUTF8=1
python -m core.datapipe fetch
python -m rq3.realworld.fetch_upstream
```
*(Trên Windows PowerShell, thay `export PYTHONUTF8=1` bằng `$env:PYTHONUTF8=1` và `python` bằng `.\.venv\Scripts\python.exe`; script `run_heldout.sh` là bản bash tương đương `run_heldout.ps1` cho Linux/macOS).*

### 2. Chạy kiểm tra & replay PoC (100% offline — KHÔNG cần API key)
Tất cả các bước dưới đây chạy hoàn toàn từ snapshot lịch sử và evidence đã commit trong repo (`rq3/realworld/snapshots/`, `rq3/realworld/evidence/`):
```bash
python rq3/realworld/check_scope.py
python rq3/realworld/check_admission.py
python rq3/realworld/check_production_protocol.py --protocol rq3/realworld/production_protocol_v2.json --scope rq3/realworld/scope_v1.json
python -m pytest -q rq3/realworld/test_step3_realworld.py rq3/realworld/test_step4_realworld.py rq3/realworld/results_production_v2/poc
python -m rq3.demo --sample cream-amp-2021-08
```

### 3. Các script cần API key (CHỈ dùng nếu muốn tự lấy lại dữ liệu on-chain)
Không commit API key vào repo. Chỉ cần đặt biến môi trường nếu muốn tự kiểm chứng lại dữ liệu gốc từ Ethereum Mainnet:
- `ETH_RPC_URL` (Ethereum Mainnet Archive RPC): dùng cho `rq3/realworld/admit_step2.py`, `verify_bytecode.py`, `snapshot_step3.py`, `verify_etherscan.py`.
- `ETHERSCAN_API_KEY`: chỉ dùng cho `rq3/realworld/verify_etherscan.py` (tải Standard JSON của Beanstalk & Euler).
- Người clone về để kiểm định `check_admission.py`, chạy lại `rq3.demo`, hoặc replay `9` PoC production **không cần** bất kỳ API key nào.
