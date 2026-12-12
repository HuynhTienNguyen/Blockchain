# RQ3 — Hiện trạng và việc cần làm tiếp

**Cập nhật:** 2026-12-07. **Căn cứ:** mã, dữ liệu và báo cáo trong workspace sau khi pull `main`; đây là kiểm kê tiến độ, chưa phải kết quả thực nghiệm RQ3. Giao thức đánh giá đã được chốt trong [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md) và `rq3/evaluation_protocol.json`.

> **Lưu ý:** Đây là ảnh chụp lịch sử ngày 2026-12-07, trước các thay đổi và kết quả được ghi trong [quyết định phạm vi mới](RQ3_SCOPE_DECISION.md). Không dùng các nhận định “chưa chạy” trong tài liệu này làm trạng thái hiện tại.

## Kết luận ngắn

RQ1 đã so sánh phân tích tĩnh và động độc lập; RQ2 đã hiện thực và đo pipeline định hướng tĩnh trên tập `dev`. RQ3 **đã hoàn thành chuẩn bị, kiểm định tập heldout và chốt giao thức đánh giá**, nhưng **chưa chạy pipeline RQ2 trên heldout, chưa tạo PoC tự sinh có thể replay, và chưa có số liệu để trả lời Câu hỏi 03**. `rq3/check_protocol.py` đã có và chạy được; `rq3/run_rq3.py`, harness, bộ replay, `rq3/demo.py` và báo cáo kết quả chưa có. `rq3/poc/` và `rq3/results/` hiện chỉ chứa `.gitkeep`.

## Những gì đã thực hiện

| Hạng mục | Bằng chứng và trạng thái |
|---|---|
| Chọn và kiểm kê dữ liệu heldout | Có 6 contract lỗi từ Damn Vulnerable DeFi v4 (3 Vyper, 3 Solidity) và 2 contract support; sáu mẫu thuộc `freerider`, `puppet`, `selfie`, `sideentrance`, `truster`, `unstoppable`. Nguồn, khác biệt do port và nguy cơ trùng với dev được ghi tại [biên bản heldout](PHASE1_HELDOUT_INVENTORY.md). |
| Kiểm định nhãn và khai thác tham chiếu | Mỗi mẫu có test sử dụng bình thường và test khai thác viết tay trong `tests/heldout/`. Biên bản ghi `12 passed`, validation 0 lỗi/0 cảnh báo, 6/6 mẫu heldout được xác nhận. **Đó là ground truth để chấm, chưa phải phát hiện của công cụ.** |
| Đóng băng dữ liệu | `dataset/manifest.json` ghi `dataset_version=961130b4b17c`; kiểm tra lại trong phiên này bằng `PYTHONUTF8=1 python -m core.datapipe check` đã khớp manifest (46 mẫu toàn dataset). Biên bản nêu commit đóng băng `5cbf0d9db867a15679cf924ffc096ea46d49647e`. |
| Chốt điều kiện xác nhận lỗi | [Biên bản heldout](PHASE1_HELDOUT_INVENTORY.md#7-phase-2--rà-soát-nhãn-và-chốt-cách-xác-nhận-lỗi) mô tả hậu quả cần chứng minh riêng cho cả sáu mẫu; không tính một cảnh báo hoặc một lần revert là exploit thành công. |
| Lập thiết kế RQ3 | [Kế hoạch triển khai](IMPLEMENTATION_PLAN.md) đã nêu harness, runner, schema action/PoC, replay, cách đo và các phase. Phần mô tả “RQ2 chưa hoàn tất” trong kế hoạch là trạng thái cũ; hiện `core/guide/` và báo cáo RQ2 đã có. |
| Engine để tái sử dụng | RQ2 đã có `build_plan(StaticReport)` và `fuzz_with_guide(world, plan, mode="G", seed, budget, file)`; mode `D` dùng cùng entrypoint. Báo cáo RQ2 đo trên 40 contract `dev`, không có kết quả heldout. |
| Chốt giao thức đánh giá | [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md), `rq3/evaluation_protocol.json` và `rq3/check_protocol.py` đã có. Lần kiểm tra ngày 2026-12-07 đạt: `protocol_id=rq3-heldout-v1`, 6 mẫu, `dataset_version=961130b4b17c`, `protocol_sha256=9079799df9f1178ea3d89654068bc2bb1a595ce63a6b47507691e9be5fa5407c`. Preflight được chạy không có `--require-clean`; lúc đó Git đã dirty vì `.gitignore` có sửa đổi chưa commit, nên cổng Git sạch chưa được xác nhận. |

## Đối chiếu với ba câu hỏi của đề

| Câu hỏi | Bằng chứng đã có | Phần RQ3 còn thiếu |
|---|---|---|
| RQ1 — static và dynamic bổ sung nhau | `rq1/BaoCao_RQ1.md` và `rq1/results/` đã đo 8 nhóm lỗi trên 40 contract `dev` (20 bản lỗi, 20 bản sửa). Đây là kết quả cho Câu hỏi 01. | RQ3 chỉ cần dùng `S` làm đối chứng trên heldout; không lặp lại RQ1 hoặc coi việc hợp hai tập cảnh báo là hybrid. |
| RQ2 — guidance cải thiện hiệu quả | `core/guide/` và `rq2/results/summary.csv` có kết quả `dev`: `D` phát hiện 12/20 bản lỗi, `G` phát hiện 18/20; `G` có 1 FP trên 20 bản sửa, cũng như `D`. Đây là kết quả Câu hỏi 02, không phải phép đo trên heldout. | Chạy lại `S`, `D`, `G` trên sáu mẫu heldout với cùng giao thức; so `S` ở mức cảnh báo và so `D/G` ở mức **PoC đã xác nhận**, thời gian và chuỗi giao dịch. Tính cả chi phí static của `G`. `rq2/results/run_meta.json` dùng `dataset_version=1d836989070a` nên không ghép trực tiếp số liệu cũ. |
| RQ3 — lỗi kinh tế/liên contract chưa thấy và PoC chạy lại | Sáu mẫu heldout có nguồn, nhãn, test khai thác tham chiếu và tiêu chí hậu quả; 12 test heldout đã pass. | Chưa có candidate do engine sinh, replay trên World mới, exploit PoC tự sinh, số liệu `S/D/G`, phân tích bỏ sót hoặc chứng cứ cho lỗi liên contract thực tế. Vì vậy chưa thể trả lời “có” hay “không” cho Câu hỏi 03. |

`tests/heldout/` chứng minh **mẫu có thể bị khai thác**, không chứng minh **công cụ đã tìm ra khai thác**. Khi báo cáo RQ3, chỉ dùng test và nhãn làm đáp án chấm sau khi engine đã sinh candidate.

## Phạm vi RQ3 nên báo cáo

Tập hiện tại cho phép phân tích sâu **năm nhóm cơ chế**: (1) oracle/price manipulation (`puppet`), (2) flash-loan-assisted composability (`selfie`, `sideentrance`, `truster`), (3) governance manipulation (`selfie`), (4) sai lệch accounting/trạng thái (`unstoppable`, `sideentrance`), và (5) logic thanh toán kinh tế (`freerider`). Một mẫu có thể thuộc nhiều nhóm nhưng chỉ được tính một lần trong tổng **6 mẫu**. Việc gán nhóm chỉ dùng ở bước phân tích sau khi chạy, không đưa nhãn vào engine.

Trong danh sách gợi ý của đề, heldout hiện **chưa có ca riêng** cho share inflation/first depositor, cross-contract reentrancy, liquidation logic hoặc permissionless interaction được gắn nhãn như một nhóm độc lập. `truster` có lời gọi permissionless, nhưng tiêu chí xác nhận của nó là cấp quyền và rút tài sản khỏi pool. Không đổi nhãn chỉ để khớp danh sách gợi ý. `dataset/reports/coverage.md` cho thấy tám nhóm của Câu hỏi 01 đều có mẫu ở `dev`, nhưng heldout có `lien_contract=0`.

Giới hạn phải giữ nguyên khi kết luận: heldout **không có bản an toàn/Fixed** nên không đo được false-positive rate trên tập này; **không có mẫu gắn nhãn `lien_contract`** nên chưa chứng minh được recall riêng cho lỗi liên contract/cross-contract reentrancy; cũng chưa có mẫu liquidation. Sáu bản port tối giản chưa đủ để kết luận phương pháp tìm được lỗ hổng mới trên giao thức DeFi mainnet thực tế. `puppet` là biến thể heldout của lớp oracle spot đã có trong dev, không phải lớp lỗi hoàn toàn mới. `selfie` đã đơn giản hóa điều kiện quyền biểu quyết so với upstream.

## Những việc chưa thực hiện và thứ tự triển khai

| Ưu tiên | Việc cần làm | Tiêu chí hoàn thành |
|---|---|---|
| 1 — đã chốt tham số; còn khóa phiên bản công cụ trước run | [Giao thức RQ3](EVALUATION_PROTOCOL.md) và `rq3/evaluation_protocol.json` đã chốt 6 sample, seed `0..4`, 3.000 chuỗi, 10 action cấp cao, timeout 600 giây, 3 lần replay, cách chấm và `dataset_version=961130b4b17c`. `rq3/check_protocol.py` kiểm tra cấu hình/manifest. `rq2/results/run_meta.json` dùng phiên bản cũ `1d836989070a`, không ghép trực tiếp vào RQ3. | Sau khi harness/PoC codec sẵn sàng trên dev, commit công cụ và ghi commit/hash cấu hình/phụ thuộc vào metadata; preflight `--require-clean` đạt trước lượt heldout. |
| 2 | **Dựng harness heldout trong `rq3/`:** factory `World` sạch cho sáu mẫu, support/ABI/tài khoản/vốn/thanh khoản và hành động nạn nhân hợp lệ. `core/dynamic/harnesses.py::build_world` hiện chỉ đăng ký mẫu dev. Không đưa chuỗi exploit từ `tests/heldout/` hoặc nhãn vào harness/guidance. | Cả sáu World khởi tạo độc lập; `baseline_check(world)` với chuỗi rỗng không báo O1/O2; cùng setup cho D và G. |
| 3 | **Mở rộng đường xuất chứng cứ của fuzzer và làm replay:** `GuidedReport` hiện chỉ giữ `trace: list[str]`, không giữ chuỗi action sau `minimize`; trace chữ không thể tự động dựng PoC. Cần lưu action có cấu trúc (caller, contract, hàm, tham số, ETH, callback/reentrancy, thời gian và giá trị phụ thuộc trạng thái), serialize ổn định, rồi replay trên World mới. Kiểm tra oracle **và** hậu quả/bất biến riêng của mẫu. | PoC do công cụ sinh chạy lại ít nhất 3 lần trên trạng thái sạch; sửa tham số then chốt khiến kiểm tra thất bại; artifact có seed/hash/phiên bản. |
| 4 | **Viết `rq3/run_rq3.py` và bộ tổng hợp:** chạy static `S`, random dynamic `D`, guided dynamic `G` với cùng giới hạn; lưu artifact raw cho từng sample/mode/seed, thời gian static + dynamic, trạng thái `found/exhausted/timeout/error`, ứng viên và kết quả replay. Chấm bằng nhãn/test tham chiếu sau khi engine đã xuất candidate. | Có bảng theo từng mẫu và tổng `/6`, tách `flagged`, `candidate_found`, `replayed`, `validated`; không tính timeout/error là âm tính. Có phân tích bỏ sót dựa trên artifact. |
| 5 | **Chạy đánh giá heldout và viết báo cáo RQ3:** đóng băng commit công cụ, chạy các mode trên sáu mẫu, replay toàn bộ candidate, phân tích từng ca tìm được/bỏ sót và so sánh với baseline. Chỉ làm `demo.py` từ một PoC tự sinh đã xác nhận. | Mỗi kết luận “phát hiện” có run ID, action artifact và kết quả replay; báo cáo nêu rõ giới hạn dữ liệu. |
| 6, nếu muốn đáp ứng đầy đủ phát biểu của Câu hỏi 03 | **Mở rộng tập đánh giá trước lần chấm cuối hoặc trên một tập ngoài mới:** thêm mẫu cross-contract thật, mẫu an toàn để đo FP, và trường hợp giao thức thực tế ít tối giản hơn; chọn, gắn nhãn, kiểm định và đóng băng riêng trước khi chạy. | Có bằng chứng riêng cho liên contract/real-world và số liệu FP; nếu không bổ sung, thu hẹp kết luận đúng theo sáu mẫu hiện có. |

## Quy tắc diễn giải kết quả

- `S` báo vị trí nghi vấn; `D/G` báo candidate khi oracle kích hoạt; chỉ ghi **validated** khi replay từ trạng thái sạch chứng minh đúng hậu quả theo ground truth. Đặc biệt, lãi O1 trên AMM hoặc một giao dịch revert riêng lẻ chưa đủ xác nhận lỗi logic.
- Giữ `labels.csv`, `tests/heldout/` và bảng điều kiện xác nhận ngoài đường sinh seed, action, detector và harness. Nếu phải chỉnh engine sau khi xem heldout, ghi thành vòng phát triển mới và đánh giá trên tập chưa nhìn thấy khác.
- RQ3 dùng **chính pipeline static-guided dynamic của RQ2**, không thay bằng phép hợp `S∪D` của RQ1. Kết quả RQ2 trên `dev` chỉ là mốc tham chiếu, không được trình bày như kết quả RQ3.

**Lệnh kiểm tra dữ liệu trước khi chạy** (Windows CMD): `set PYTHONUTF8=1&& .venv\Scripts\python.exe -m core.datapipe check`. Sau khi có runner, thêm lệnh chạy và replay thực tế vào `rq3/README.md`.
