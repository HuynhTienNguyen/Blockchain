# Giao thức đánh giá RQ3 — khóa trước lần chạy heldout

> **Phạm vi đã hòa giải:** RQ1/RQ2 dùng split dev từ DeFiVulnLabs; DVDF được chọn làm nguồn challenge cho RQ3. Tài liệu này chỉ ghi protocol lịch sử `rq3-heldout-v1` trên sáu mẫu DVDF đã chạy và xem kết quả. Cohort đó không đại diện cho mẫu chưa dùng; nhóm có thể chọn và đăng ký trước cohort mới, nhưng không gọi cohort đó là blind đối với nhóm nghiên cứu.
>
> Quy tắc chấm PoC dự kiến cho protocol tiếp theo được tách riêng tại [POC_SCORING_PROTOCOL.md](POC_SCORING_PROTOCOL.md); tài liệu đó chưa gắn sample IDs hay được đóng băng thành protocol mới.
>
> Runner chính thức từ chối protocol lịch sử này qua cổng `--require-frozen-cohort`. Không dùng lại sáu mẫu v1 cho cohort mới.

**Ngày chốt tham số:** 2026-12-07. **Mã giao thức:** `rq3-heldout-v1`. Tệp cấu hình máy đọc là [`../evaluation_protocol.json`](../evaluation_protocol.json). Tài liệu này chốt **cách chạy và cách chấm**, không công bố kết quả phát hiện. Không chạy fuzzer RQ3 trên heldout khi chuẩn bị giao thức này.

**Hash SHA-256 cấu hình đã chốt:** `9079799df9f1178ea3d89654068bc2bb1a595ce63a6b47507691e9be5fa5407c`. Chạy `PYTHONUTF8=1 .venv/Scripts/python.exe rq3/check_protocol.py` để kiểm tra phiên bản manifest, danh sách sáu mẫu, giới hạn action và in lại hash; thêm `--require-clean` trước lượt chạy chính để bắt buộc Git sạch. Trên Windows CMD, dùng `set PYTHONUTF8=1&& .venv\Scripts\python.exe rq3\check_protocol.py`.

## 1. Đối tượng và phiên bản

Chỉ đánh giá sáu contract `split=heldout`, `role=sample` trong cấu hình. Hai contract support (`freerider/FreeRiderNFT.sol`, `selfie/SelfiePool.vy`) chỉ dùng để triển khai hệ thống, không phải mẫu đánh giá. Mọi sample hiện đều là bản lỗi; không có bản `Fixed_`. Manifest bắt buộc là `dataset_version=961130b4b17c`. Trước khi chạy, gọi `Dataset().check_ready()` và so `dataset_version` với cấu hình; lệch thì dừng, không âm thầm đổi cấu hình.

Nguồn và cơ chế của sáu mẫu được kiểm định tại [PHASE1_HELDOUT_INVENTORY.md](PHASE1_HELDOUT_INVENTORY.md). Lệnh `PYTHONUTF8=1 .venv/Scripts/python.exe -m core.datapipe check` đã đạt ở thời điểm chốt; đây là kiểm tra manifest, không phải kết quả của engine. Khi thực thi chính thức phải kiểm tra lại.

**Phiên bản công cụ chưa đóng băng:** tại lúc viết, `HEAD=cb2e35a30d1116e78abd2d4a622acffbb987ff97` nhưng workspace có thay đổi RQ2 đã stage. Vì vậy không dùng riêng `HEAD` làm định danh engine. Sau khi hoàn thiện harness và codec PoC trên dev/mocks, trước lượt heldout đầu tiên phải tạo commit công cụ, ghi commit, trạng thái Git sạch, hash của cấu hình này, hash manifest và phiên bản Python/compiler/dependency vào `rq3/results/run_meta.json`. Nếu cần sửa engine sau lượt heldout đầu, đánh dấu đó là vòng phát triển tiếp theo; không trộn số liệu với lần chấm chính.

## 2. Cấu hình cố định và tính công bằng

| Tham số | Giá trị chốt | Quy tắc |
|---|---:|---|
| Mode | `S`, `D`, `G` | `S=core.static.analyze`; `D=fuzz_with_guide(world, None, mode="D")`; `G=build_plan(StaticReport)` rồi `fuzz_with_guide(world, plan, mode="G")`. `S∪D` không thay cho `G`. |
| Seed cho D/G | `[0,1,2,3,4]` | Cùng seed cho mỗi cặp D/G trên mỗi sample; static chạy một lần/sample, không có seed. |
| Ngân sách | 3.000 chuỗi/mode/seed/sample | D và G cùng ngân sách; kết thúc ở candidate O1/O2 đầu tiên, hết ngân sách hoặc timeout. Không cộng dồn ngân sách giữa các seed. |
| Độ dài chuỗi | Tối đa 10 action cấp cao | Khớp `core.dynamic.fuzzer.MAX_LEN=10`; action lồng trong flash/callback phải được lưu đầy đủ. Nếu engine mới vi phạm giới hạn, dừng và sửa trên dev/mocks trước khi chạy chính. |
| Timeout | 600 giây wall-clock/run | Áp dụng cho toàn bộ phân tích tĩnh + fuzz của G; D tính cả khởi tạo World, S tính cả phân tích. Giới hạn này là trần bảo vệ, không phải mục tiêu thời gian. Khi timeout, dừng tiến trình riêng và lưu `timeout`, không tính là `exhausted` hay `FN` chắc chắn. |
| Replay | 3 lần/PoC candidate | Mỗi lần dựng World sạch từ cùng setup. Cả ba lần phải tái hiện hành động và hậu quả để ghi `replayed`; thất bại một lần phải ghi nguyên nhân. |
| Backend | titanoboa | Cùng World/setup/ABI/actor/vốn/thanh khoản/oracle cho D và G, state reset cho từng chuỗi. Không thêm action theo tên mẫu hoặc lời giải. |

Seed và ngân sách theo lần chạy RQ2 thực tế trong `rq2/results/run_meta.json`. `configs/experiment.yaml` ghi cấu hình **dự kiến cũ** (seed khác, 1.000 chuỗi, 5 action, 60 giây) và không điều khiển RQ3. `G_prio/G_seq/G_seed` chỉ là ablation RQ2, không chạy trong đánh giá chính RQ3. Không chọn tham số sau khi xem hit rate heldout.

Với mỗi sample, chạy S một lần và D/G năm seed: dự kiến **6 static report + 30 D run + 30 G run**. Mỗi `(sample_id, mode, seed)` có artifact riêng; chạy S với `seed=null`. Ghép D/G theo seed và phiên bản cho so sánh thời gian, số chuỗi, số giao dịch. Không để kết quả mode trước thay đổi World đầu vào mode sau.

## 3. Cổng trước khi mở heldout cho engine

1. Harness cho sáu mẫu dựng World sạch độc lập; chuỗi rỗng không kích hoạt O1/O2; cùng trạng thái đầu cho D/G. Chỉ dùng mã contract, ABI, support và setup trung tính. Test khai thác/nhãn/bảng đáp án không được dùng tạo seed, hint, action, detector hay callback khai thác.
2. Adapter giữ đúng engine RQ2; codec lưu chuỗi action sau `minimize`, gồm caller, contract biểu tượng, hàm, đối số có kiểu, ETH, callback, thời gian và kỳ vọng revert. Chứng minh replay trên dev/mocks, gồm 3 lần World mới và một PoC bị sửa tham số phải thất bại. `trace: list[str]` hiện tại chưa đủ điều kiện này.
3. Runner ghi thông tin phiên bản ở mục 1, kiểm manifest, xác nhận danh sách sample đúng cấu hình và log đủ mọi run. Timeout/error không được làm mất artifact. Nếu một cổng chưa đạt, chưa chạy heldout chính thức.

## 4. Chấm phát hiện và xuất số liệu

**Đơn vị chính là sample `/6`**, không phải số cảnh báo, seed hoặc nhãn lớp. Bốn mức bằng chứng phải tách riêng:

| Mức | Điều kiện |
|---|---|
| `flagged` | Static finding liên quan contract; chỉ là nghi vấn. |
| `candidate_found` | D/G kích hoạt O1 hoặc O2 và lưu action artifact; chưa phải lỗi đúng nhãn. |
| `replayed` | Cùng PoC chạy đủ ba lần trên World mới, hành động thực thi đúng và hiệu ứng được tái hiện. |
| `validated` | Sau replay, người chấm dùng ground truth kiểm đúng gốc lỗi và hậu quả/bất biến của mẫu; chỉ mức này tính là phát hiện RQ3. |

Điều kiện hậu quả từng mẫu đã chốt trong mục 7 [PHASE1_HELDOUT_INVENTORY.md](PHASE1_HELDOUT_INVENTORY.md). Với `unstoppable`, hậu quả là DoS của khoản vay hợp lệ trước/sau can thiệp nên O1/O2 hiện tại có thể không quan sát được; phải báo riêng `oracle_gap`, không âm thầm đổi oracle trong lần chấm. Lãi hợp lệ trên AMM, chỉ queue governance mà không rút tài sản, chỉ có allowance mà chưa chuyển tài sản, hoặc một revert do tham số sai không được tính `validated`.

Chỉ mở `labels.csv`, `tests/heldout/` và bảng xác nhận cho **bước chấm sau khi engine đã xuất candidate và action artifact**. Lưu đủ `found`, `exhausted`, `timeout`, `error`; `error/timeout` không tính là bỏ sót chức năng. Báo số sample validated ít nhất một seed, tỷ lệ `/6`, và số seed validated trên từng sample. Có thể báo thêm số candidate/replay lỗi, trung vị thời gian/số chuỗi/số giao dịch của seed thành công, nhưng phải hiện số seed thất bại/timeout cạnh đó. Thời gian G gồm phân tích tĩnh + dựng plan + fuzz; cả D/G ghi cả thời gian setup để so tổng wall-clock. Nhiều nhãn của một mẫu không làm tăng mẫu số.

Không tính precision, FPR hay FP trên contract an toàn từ sáu mẫu toàn lỗi. Không công bố recall riêng `lien_contract` vì tập hiện có 0 mẫu lớp đó, và không khái quát thành hiệu năng trên giao thức mainnet. Các mẫu là bản port; `puppet` là biến thể của oracle spot đã thấy ở dev.

## 5. Đối chiếu phiên bản RQ2

`rq2/results/run_meta.json` ghi `dataset_version=1d836989070a`, còn manifest hiện tại là `961130b4b17c`. Kết quả RQ2 cũ chỉ dùng làm bối cảnh nghiên cứu, **không ghép trực tiếp** với số liệu RQ3 hoặc coi là baseline cùng phiên bản. Baseline D/S của RQ3 phải chạy lại trên chính sáu heldout, cùng manifest và commit engine với G. Nếu cần đối chiếu RQ2 dev theo cùng phiên bản, phải tái lập hoặc chứng minh hash dữ liệu/công cụ liên quan tương đương, ghi bằng chứng riêng. Không thay đổi dataset RQ3 để khớp số liệu cũ.

## 6. Quy tắc thay đổi giao thức

Từ lúc bắt đầu lượt heldout chính, mọi thay đổi danh sách mẫu, setup, action space, seed, budget, timeout, oracle hoặc cách chấm làm thành **phiên bản giao thức mới** với lý do và timestamp. Kết quả của các phiên bản không gộp vào một tỷ lệ `/6`. Mở rộng thêm mẫu cross-contract hoặc mẫu Fixed phải kiểm định/đóng băng dataset mới trước lượt đánh giá riêng; giữ nguyên báo cáo `rq3-heldout-v1` để có thể tái lập.
