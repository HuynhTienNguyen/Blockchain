# Kế hoạch triển khai RQ3 khi RQ2 chưa hoàn tất

## 1. Mục tiêu và phạm vi

**Câu hỏi RQ3:** Phương pháp hybrid có phát hiện và xác nhận lỗ hổng logic kinh tế, liên contract hoặc liên protocol chưa xuất hiện trong tập phát triển, đồng thời tạo được exploit PoC chạy lại hay không?

Tài liệu này là kế hoạch kỹ thuật. Giai đoạn hiện tại chỉ chuẩn bị bộ đánh giá RQ3; chưa sửa mã nguồn và chưa tuyên bố kết quả của hybrid. Khi RQ2 hoàn tất, chạy bản công cụ đã chốt trên heldout với cấu hình đã định trước rồi mới viết kết luận.

**Thuật ngữ xuyên suốt đồ án:** RQ2 không phải một bộ phân tích tĩnh độc lập. RQ2 xây dựng và đo **static-guided dynamic analysis**: kết quả tĩnh hướng dẫn sinh thứ tự giao dịch, chọn seed/giá trị và khám phá trạng thái cho fuzzer động. Trong tài liệu này, **hybrid** chính là pipeline static-guided dynamic đó. RQ3 không xây một thuật toán hybrid khác; RQ3 đánh giá pipeline của RQ2 trên lỗi DeFi chưa dùng trong tập phát triển và kiểm tra PoC chạy lại được. Static-only và dynamic-only chỉ là baseline đối chứng.

Đầu ra dự kiến của RQ3 là `rq3/run_rq3.py`, phần harness/adapter thuộc `rq3/`, PoC có cấu trúc trong `rq3/poc/`, kết quả thô và bảng tổng hợp trong `rq3/results/`, cùng báo cáo giải thích phát hiện và bỏ sót. `rq3/demo.py` chỉ làm sau khi đã có ít nhất một PoC chạy lại thành công.

## 2. Hiện trạng đã đối chiếu

| Thành phần | Hiện trạng | Hệ quả cho RQ3 |
|---|---|---|
| `dataset/heldout/`, `dataset/labels.csv` | 6 mẫu có lỗi từ Damn Vulnerable DeFi, 3 Vyper và 3 Solidity; không có bản `Fixed_` | Đo recall và khả năng replay trên sáu mẫu; không suy ra được false-positive rate trên mẫu an toàn |
| `dataset/METHODS.md`, `dataset/manifest.json` | Có nguồn ghim commit, kiểm định nhãn, chống trùng dev/heldout và `dataset_version` | Mọi lần chạy phải gọi `Dataset().check_ready()` và ghi phiên bản dataset |
| `tests/heldout/` | Có test sử dụng bình thường và test khai thác viết tay để kiểm chứng nhãn | Dùng làm đáp án khi chấm; không dùng chuỗi tấn công để tạo seed, harness hay detector |
| `core/static/` | Trả `StaticReport`, `Finding` gồm lớp, hàm, độ tin cậy và `hints` | Có thể chạy baseline tĩnh ngay |
| `core/dynamic/fuzzer.py` | `fuzz(world, seed, budget, file)` trả `DynamicReport` với `found`, oracle, số chuỗi/giao dịch, thời gian, `trace` dạng chữ | Có thể chạy baseline động khi có harness; `trace` chưa đủ làm PoC máy chạy lại |
| `core/dynamic/harnesses.py` | `build_world(path)` chỉ có registry cho các cặp dev | RQ3 cần harness heldout riêng, không đặt tên mẫu heldout vào `core/` |
| `core/guide/`, `rq2/README.md` | Cơ chế định hướng và thí nghiệm RQ2 chưa hoàn tất | Chưa thể đo hiệu quả hybrid hoặc phát biểu hybrid tìm ra lỗi nào |
| `rq3/README.md` | Mới mô tả mục tiêu và các file dự kiến | Cần cài runner, replay, bảng kết quả và tài liệu phương pháp |

### Phạm vi mẫu hiện có

| Mẫu heldout | Cơ chế chính cần kiểm tra | Nhãn hiện có |
|---|---|---|
| `puppet/Vuln_PuppetPool.vy` | Giá thế chấp từ AMM mỏng bị thao túng | oracle; kinh tế |
| `selfie/Vuln_SimpleGovernance.vy` | Quyền biểu quyết mượn qua flash loan | governance; kinh tế; composability |
| `sideentrance/Vuln_SideEntrancePool.sol` | Gửi khoản vay vào pool để vượt kiểm tra hoàn trả | composability; trạng thái |
| `truster/Vuln_TrusterPool.sol` | Flash loan gọi tùy ý bằng quyền của pool | EVM; composability |
| `unstoppable/Vuln_UnstoppableVault.vy` | Chuyển token trực tiếp làm hỏng bất biến và gây DoS | trạng thái; số học |
| `freerider/Vuln_Marketplace.sol` | Lỗi thanh toán trong vòng lặp mua NFT | EVM; trạng thái; kinh tế |

Chỉ chọn các nhóm có mẫu và có cơ chế khác nhau để phân tích sâu: oracle/price manipulation, flash-loan-assisted composability, governance manipulation, accounting/state invariant và logic thanh toán kinh tế. Đây là nhóm phân tích, không thay thế nhãn gốc. Báo cáo độ phủ hiện ghi **0 mẫu heldout có nhãn `lien_contract`**; do đó không được công bố tỷ lệ phát hiện lỗi liên contract chưa thấy trước trên tập hiện tại. Nếu yêu cầu này là bắt buộc, phải bổ sung mẫu có nguồn, nhãn và test độc lập **trước khi chạy đánh giá cuối**, rồi đóng băng manifest mới. Tương tự, sáu mẫu tối giản không đủ để khái quát sang toàn bộ giao thức DeFi thực tế.

## 3. Ranh giới giữa RQ2 và RQ3

| Câu hỏi | Trọng tâm | Tập dữ liệu | Đầu ra cần chứng minh |
|---|---|---|---|
| RQ1 | Static và dynamic độc lập phát hiện lớp lỗi nào; ghép **kết quả** thay đổi recall/FP ra sao | Dev, các cặp Vuln/Fixed | Bảng độ phủ và báo nhầm theo lớp |
| RQ2 | Kết quả static **định hướng quá trình chạy dynamic** hiệu quả đến mức nào | Dev, cùng seed/ngân sách giữa các cấu hình | Hybrid tìm nhiều lỗi hơn hoặc nhanh hơn baseline đến mức nào; đóng góp của sequence/seed/state guidance |
| RQ3 | **Cùng pipeline hybrid từ RQ2** có phát hiện và xác nhận lỗi chưa thấy trước hay không | Heldout độc lập | Lỗi kinh tế/liên contract/liên protocol được xác nhận, PoC tự sinh chạy lại được, phân tích bỏ sót |

Việc `S∪D` trong RQ1 chỉ gộp hai đầu ra sau khi chạy; nó **không** thay thế hybrid của RQ2/RQ3. Vì vậy RQ3 có thể chuẩn bị baseline và hạ tầng trước, nhưng không thể trả lời câu hỏi chính chỉ bằng `S∪D` hoặc `S∩D`.

```mermaid
flowchart LR
    DS[Dataset heldout đã đóng băng] --> H[Harness RQ3]
    H --> B[Baseline tĩnh và động]
    H --> A[Adapter chung]
    RQ2[Engine hybrid của RQ2] --> A
    A --> O[Kết quả phát hiện có cấu trúc]
    B --> M[Chấm cùng tiêu chí]
    O --> P[Replay PoC trên môi trường mới]
    P --> M
```

| Có thể làm trước hoặc song song RQ2 | Phải chờ RQ2 |
|---|---|
| Kiểm định và đóng băng heldout; chốt nhóm lỗi, nhãn, bất biến; thiết kế harness và replay; định nghĩa schema; làm fixture giả từ dev; làm runner/aggregator; chạy baseline tĩnh và động | Cắm chính pipeline static-guided dynamic của RQ2; chạy hybrid trên heldout; so sánh hybrid với baseline; xác nhận các phát hiện mới của hybrid; viết kết luận RQ3 về phương pháp hybrid |

**Điểm giao tiếp cần chốt với người làm RQ2 trước khi triển khai:** entrypoint gọi engine; `World`/harness có được truyền vào hay engine tự dựng; định dạng kế hoạch định hướng; API nhận seed/budget; cách xuất chuỗi hành động tối thiểu có thể replay; cách báo lỗi, timeout và thời gian; phiên bản công cụ. RQ3 không phụ thuộc vào thuật toán chọn seed hay thứ tự giao dịch bên trong RQ2.

## 4. Hợp đồng dữ liệu đề xuất giữa RQ2 và RQ3

### 4.1 Input chung cho mỗi lần chạy

Đề xuất adapter RQ3 có chữ ký logic `run_engine(mode, world_factory, target, seed, budget) -> RunArtifact`, trong đó `mode` là `static`, `dynamic` hoặc `hybrid`. Có thể đổi cách hiện thực khi API RQ2 được chốt nhưng không đổi ý nghĩa các trường:

| Trường | Kiểu | Quy tắc |
|---|---|---|
| `sample_id` | string | Đường dẫn tương đối trong split, ví dụ `puppet/Vuln_PuppetPool.vy` |
| `dataset_version` | string | Lấy từ `Dataset().check_ready()` |
| `mode` | enum | `static`, `dynamic`, `hybrid` |
| `seed` | integer hoặc null | Cố định trước khi chạy; static dùng null |
| `budget_sequences` | integer hoặc null | Cùng ngân sách chuỗi cho dynamic và hybrid |
| `max_actions`, `timeout_s` | integer | Cùng giới hạn cho dynamic và hybrid; ghi rõ trong metadata |
| `world_factory` | callable | Mỗi run/replay dựng một `World` sạch từ harness RQ3 |
| `target_path` | path | Chỉ để biên dịch/triển khai; không chứa nhãn hoặc test đáp án |

Phương pháp static cần lưu riêng `StaticReport` hiện có. `hybrid` có thể nhận `StaticReport` hoặc tự phân tích tĩnh; adapter phải ghi cả thời gian tĩnh để so tổng chi phí, tránh chỉ tính thời gian fuzz.

### 4.2 Output chuẩn để runner và bộ chấm cùng đọc

Một `RunArtifact` JSON cho mỗi `(sample_id, mode, seed)` gồm:

```json
{
  "schema_version": 1,
  "sample_id": "puppet/Vuln_PuppetPool.vy",
  "dataset_version": "<manifest version>",
  "mode": "hybrid",
  "seed": 0,
  "budget_sequences": 3000,
  "status": "found",
  "findings": [],
  "evidence": {
    "oracle_ids": ["O1"],
    "profit_wei_value": "0",
    "victim_loss_wei_value": "0",
    "target_functions": [],
    "actions": []
  },
  "cost": {
    "static_seconds": 0.0,
    "dynamic_seconds": 0.0,
    "sequences_executed": 0,
    "transactions_executed": 0
  },
  "error": null
}
```

`status` thuộc `found | exhausted | timeout | error`; timeout/error không tính là không có lỗi và phải báo riêng. Tiền và số nguyên lớn lưu dạng chuỗi thập phân để tránh mất độ chính xác JSON. `findings` dùng các trường của `Finding` hiện có; `evidence` có thể null nếu chưa có khai thác.

**PoC cần dữ liệu thực thi, không chỉ `trace` dạng chữ.** Mỗi action phải có loại (`call`, `swap`, `transfer`, `flash`, `reenter`, `advance_time`, `victim_action`), vai trò người gọi, contract theo tên biểu tượng, chữ ký hàm, đối số có kiểu, ETH gửi kèm, và action lồng nhau cho callback. Giá trị lấy từ trạng thái phải biểu diễn bằng biểu thức có cấu trúc hoặc bằng giá trị đã giải ra kèm kiểm tra trạng thái đầu vào. Không lưu địa chỉ triển khai ngẫu nhiên làm khóa replay. Cần quy định hành động thất bại/revert có được phép trong PoC và kỳ vọng của từng bước.

PoC artifact riêng nên có `schema_version`, `sample_id`, `dataset_version`, `engine_version`, `seed`, `setup_id`, `actions`, `oracle_claim`, `expected_invariant`, `expected_effect`, và hash của artifact. Không đưa `labels.csv` hay lời giải trong test đáp án vào `actions`. Bộ replay khởi tạo `world_factory` mới, chạy từng action và xuất `ReplayResult` gồm `setup_ok`, `actions_ok`, `oracle_reproduced`, `invariant_confirmed`, `observed_effect`, `error`. Một PoC chỉ được tính **xác nhận** khi tái hiện hậu quả đúng bản chất lỗi; riêng O1 có lãi chưa đủ vì lợi nhuận hợp lệ trên AMM vẫn có thể là báo nhầm.

### 4.3 Mock/stub để phát triển trước RQ2

- Viết `StubHybridEngine` ở phía RQ3, nhận cùng input và trả `RunArtifact` hợp lệ từ fixture **trên dev hoặc contract giả**, có ca `found`, `exhausted`, `timeout`, `error`. Stub chỉ kiểm tra luồng runner, không đóng góp số liệu nghiên cứu.
- Fixture PoC có một chuỗi thành công và một chuỗi sai tham số để xác nhận replay biết báo pass/fail. Lấy từ `tests/mocks` hoặc dev, không lấy chuỗi tấn công heldout.
- Adapter cho baseline gọi `core.static.analyze()` và `core.dynamic.fuzzer.fuzz()`; adapter hybrid gọi stub cho đến khi RQ2 có API thật. Đánh dấu kết quả stub bằng `mode=mock_hybrid` hoặc `is_mock=true` và không trộn với CSV kết quả chính.
- Dùng schema/version rõ ràng để RQ2 có thể thay stub mà không sửa bộ chấm hoặc PoC replay.

## 5. Các phase triển khai

### Phase 0 — Chốt giao thức đánh giá và khóa dữ liệu

**Việc làm:** kiểm tra `dataset/labels.csv`, `dataset/catalog/candidates.csv`, nguồn, test và độ phủ; chạy `python -m core.datapipe check` và `python -m pytest -q tests/heldout`; ghi `dataset_version`, phiên bản compiler và danh sách sáu sample. Viết bảng cơ chế, hậu quả, bất biến và cách chấm cho từng mẫu. Chốt trước seed, ngân sách, timeout, số lần replay và cách xử lý timeout. Chỉ dùng test đáp án để xác nhận nhãn, không đưa nội dung vào engine/harness.

**Deliverable:** `rq3/docs/DATASET_PROTOCOL.md` và cấu hình thí nghiệm được version hóa; danh sách mẫu cùng hash/manifest.

**Acceptance criteria:** mọi sample có nhãn và test đáp án pass; `check_ready()` thành công; sáu mẫu và giới hạn `lien_contract=0`, `Fixed=0` được ghi rõ; seed/budget/chỉ số được đóng băng trước khi xem kết quả hybrid.

### Phase 1 — Harness heldout và baseline an toàn

**Việc làm:** tạo harness trong phạm vi `rq3/` dùng `Builder`/`World`, đăng ký sáu mẫu qua adapter RQ3. Harness chỉ mô tả setup, vốn, thanh khoản, hành động hợp lệ của nạn nhân và thủ tục rút tiền; không mã hóa exploit. Đặt tên mẫu heldout trong `rq3/` để không vi phạm kiểm tra K9 của dataset. Mỗi sample chạy `baseline_check(world)` với chuỗi rỗng, rồi chạy static và dynamic với cùng cấu hình đã chốt.

**Deliverable:** harness RQ3, adapter `static`/`dynamic`, kết quả baseline thô và metadata môi trường.

**Acceptance criteria:** sáu World dựng được độc lập và giống nhau giữa các seed; chuỗi rỗng không báo O1/O2; run lỗi được ghi `error` chứ không tính là `exhausted`; không có logic chọn action dựa trên nhãn heldout.

### Phase 2 — PoC có cấu trúc và replay

**Việc làm:** thiết kế codec cho action của fuzzer, kể cả callback/reentrancy, giá trị động, người gọi và kết quả revert. Lưu chuỗi tối giản ở dạng máy đọc cùng `trace` để con người xem. Viết replay chạy trên World mới và kiểm tra oracle cộng với bất biến tương ứng; tạo file pytest PoC từ artifact hoặc một pytest parametrized nạp artifact. Kiểm tra lặp lại ít nhất ba lần trên cùng môi trường sạch.

**Deliverable:** schema PoC, codec, replay runner, mẫu PoC trên dev/mocks, báo cáo replay riêng.

**Acceptance criteria:** round-trip serialize/deserialize giữ nguyên action và tham số; PoC thành công tái hiện cùng hậu quả trên ba lần chạy mới; PoC bị sửa một tham số quan trọng bị từ chối; `trace` dạng chữ không được xem là bằng chứng replay.

### Phase 3 — Runner và bộ đo RQ3 dùng mock

**Việc làm:** viết `run_rq3.py` dùng chung cho các mode; lưu một artifact cho mỗi sample/mode/seed; thêm resume an toàn theo run ID, timeout và lỗi môi trường. Viết `analyze_rq3.py` đọc artifact và ReplayResult, đối chiếu nhãn sau khi chạy, xuất bảng theo sample và nhóm lỗi. Dùng stub hybrid để kiểm tra toàn bộ đường đi trước khi nối RQ2.

**Deliverable:** runner, aggregator, fixture stub, `results/` dạng mẫu, hướng dẫn chạy trong `rq3/README.md`.

**Acceptance criteria:** fixture mock tạo đúng số dòng dự kiến; tổng mẫu theo nhóm không bị đếm trùng trong tổng `/6`; lỗi/timeout có cột riêng; artifact mock không lọt vào bảng kết quả nghiên cứu; chạy lại aggregator từ kết quả thô cho cùng CSV.

### Phase 4 — Tích hợp RQ2 sau khi engine ổn định

**Việc làm:** thống nhất API với người làm RQ2 và thay stub bằng adapter gọi đúng pipeline static-guided dynamic mà RQ2 đã đánh giá; không tạo một engine hybrid riêng cho RQ3. Kiểm tra schema, action codec, thời gian static+dynamic và giới hạn ngân sách. Đóng băng commit công cụ trước lần chạy heldout chính. Chạy baseline và hybrid trên cùng phiên bản dataset, seed, số chuỗi tối đa, giới hạn hành động và timeout. Replay mọi candidate PoC trên môi trường sạch, sau đó mới mở nhãn/test đáp án để chấm.

**Deliverable:** kết quả raw của ba mode, PoC đã replay, bảng so sánh và nhật ký phiên bản/chi phí.

**Acceptance criteria:** adapter hybrid qua test hợp đồng trên dev/mocks; cùng input cho dynamic và hybrid; không sửa engine/harness/seed dựa vào kết quả heldout trong lần đánh giá chính; mọi phát hiện được lưu artifact và trạng thái replay.

### Phase 5 — Phân tích, demo và báo cáo

**Việc làm:** xem từng mẫu phát hiện/bỏ sót, phân biệt cảnh báo tĩnh, candidate động, PoC replay và khai thác đúng nhãn. Với mẫu bỏ sót, phân loại do không biểu diễn được action, không tới trạng thái, oracle không phù hợp, timeout hoặc engine không nhận ra. Làm demo từ một artifact đã xác nhận, không dùng test tấn công viết tay như PoC tự sinh.

**Deliverable:** báo cáo RQ3, bảng theo mẫu, PoC và lệnh replay, demo, mục hạn chế và nguồn dữ liệu.

**Acceptance criteria:** mỗi tuyên bố “phát hiện” trỏ đến artifact và ReplayResult; mỗi số liệu truy được về run ID/seed/commit/manifest; không tuyên bố false-positive rate hay độ phủ liên contract nếu chưa có mẫu tương ứng.

## 6. Quy tắc đo và chấm kết quả

**Đơn vị chính là sample** (sáu contract có lỗi), không phải số cảnh báo hoặc số seed. Một sample được tính `detected` khi công cụ báo ít nhất một candidate đúng cơ chế theo nhãn **và** PoC replay xác nhận hậu quả/bất biến. Báo riêng `flagged` (chỉ cảnh báo), `candidate_found` (oracle báo), `replayed` (chạy lại được) và `validated` (đúng lỗi). Việc phân loại đúng lỗi dùng nhãn/test đáp án ở bước chấm, sau khi engine chạy.

| Chỉ số | Định nghĩa | Cách báo cáo |
|---|---|---|
| Validated detection | Số sample có PoC replay đúng lỗi / 6 | Số đếm và tỷ lệ; kèm danh sách mẫu |
| Replay success | Số PoC candidate tái hiện trên World sạch / số PoC candidate | Báo cả mẫu số, lỗi replay và số lần thử |
| Seed success | Số seed tạo candidate/validated trên từng sample | Báo từng seed; không gộp số seed thành số lỗ hổng |
| Time/transactions to find | Thời gian wall-clock và số chuỗi/giao dịch tới candidate đầu tiên, cộng thời gian static cho hybrid | Trung vị trên seed thành công; seed thất bại/timeout báo riêng, không loại âm thầm |
| Coverage theo cơ chế | Số sample validated / số sample mang nhãn tương ứng | Mẫu đa nhãn xuất hiện trong nhiều hàng; tổng chung vẫn là `/6` |
| Localization | Hàm được báo/chạm trong PoC có khớp `vuln_function` không | Chỉ số phụ; không tự quyết định một exploit đúng hay sai |

**Không thể đo precision/false-positive rate đáng tin trên heldout chỉ gồm bản lỗi.** Có thể ghi “candidate sai cơ chế” hoặc “oracle báo nhưng replay không xác nhận” như lỗi xác nhận, nhưng không gọi đó là FP trên contract an toàn. Nếu cần đo FP, thêm tập benign hoặc bản sửa có nguồn và quy tắc chọn trước khi chạy hybrid; giữ chúng tách khỏi dev và đóng băng lại dataset.

Oracle O1 lợi nhuận và O2 nạn nhân mất trên `core.dynamic` là tín hiệu tìm kiếm, không phải ground truth. Các trường hợp DoS như `unstoppable` cần invariant riêng; trường hợp lợi nhuận hợp lệ từ AMM phải được bộ chấm loại. Bất biến dùng để **xác nhận sau khi sinh candidate**, không dùng làm gợi ý seed hoặc action cho engine. Ghi rõ khi một cơ chế không quan sát được bằng O1/O2 hiện tại.

## 7. Kiểm thử và kiểm soát rò rỉ

1. **Dataset:** `python -m core.datapipe check`; `python -m pytest -q tests/heldout`; kiểm tra hash manifest và nhãn trước mỗi lần chạy chính.
2. **Harness:** test dựng World hai lần, so cùng trạng thái ban đầu; `baseline_check` trên chuỗi rỗng; test hành vi bình thường của nạn nhân. Không sao chép các bước `test_exploit_vuln` vào harness.
3. **Schema/adapter:** contract tests cho `static`, `dynamic`, stub `hybrid` trên dev/mocks; validate enum, kiểu số lớn, trường bắt buộc, lỗi và timeout.
4. **Replay:** round-trip action, callback lồng nhau, state-derived value, action revert, PoC sai tham số, và ba replay độc lập. So kết quả hậu quả, không chỉ so text trace.
5. **Tổng hợp:** fixture có mẫu đa nhãn, nhiều seed, lỗi, timeout, candidate sai và replay thất bại; kiểm tra mẫu số và tính tái lập CSV.
6. **Tích hợp RQ2:** chạy smoke test trên dev/mocks trước; đóng băng commit của RQ2/RQ3; sau đó mới chạy heldout. Mọi chỉnh sửa sau khi xem heldout phải ghi thành vòng phát triển mới và đánh giá trên tập mới, không trình bày như kết quả heldout nguyên thủy.

## 8. Điều kiện bàn giao giữa hai nhóm

Trước Phase 4, người làm RQ2 cần cung cấp: entrypoint thực thi hybrid, phiên bản/commit, cách truyền `World` và `StaticReport`, cấu hình seed/budget/timeout, định dạng action có thể serialize, cơ chế ghi kết quả và thời gian, cùng test hợp đồng tối thiểu trên dev/mocks. RQ3 cung cấp schema, adapter stub, World factory và test hợp đồng; không yêu cầu RQ2 biết tên hoặc nội dung heldout.

**Mốc sẵn sàng tích hợp:** Phase 0–3 đạt acceptance criteria, dữ liệu và chỉ số đã khóa, replay hoạt động trên fixture không thuộc heldout. **Mốc hoàn thành RQ3:** Phase 4–5 xong, có bảng kết quả hybrid đối chiếu baseline, các PoC xác nhận được chạy lại, và báo cáo nêu rõ các giới hạn của tập sáu mẫu.
