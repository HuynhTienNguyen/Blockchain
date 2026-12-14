# Quyết định phạm vi dataset và nhóm lỗi cho RQ3

**Ngày chốt:** 2026-12-12
**Trạng thái:** Phạm vi đã chốt; cohort và ground truth mới đã đăng ký, nhưng chưa đủ điều kiện chạy.

## 1. Quyết định dataset

Chọn **Damn Vulnerable DeFi (DVDF)** làm nguồn đánh giá riêng cho RQ3. RQ1/RQ2 giữ nguyên phạm vi và kết quả hiện tại; không gộp kết quả RQ3 vào tập dev của hai câu hỏi đó.

Dataset DVDF trong repo được ghim tại commit `64fddf9f96de2782f8868898d68673acb295119c`. Tập hiện tại gồm sáu mẫu lỗi và hai contract support. Thông tin nguồn nằm trong [`dataset/sources.json`](../../dataset/sources.json), kiểm kê mẫu và các sai khác khi port nằm trong [`PHASE1_HELDOUT_INVENTORY.md`](PHASE1_HELDOUT_INVENTORY.md).

Để phù hợp quy mô bài tập, không yêu cầu curator độc lập bắt buộc. Nhóm sẽ tự chọn và đăng ký trước cohort challenge mới trước khi chạy engine đóng băng; phải công khai tiêu chí chọn và các giới hạn do đã xem kết quả v1. Cohort này không được gọi là blind đối với nhóm nghiên cứu.

RQ3 chỉ kết luận về các challenge DVDF được đánh giá, không về lỗi mới trên giao thức DeFi production. Nếu muốn giữ kết luận production/real-world, cần dữ liệu incident hoặc audit thực tế ngoài DVDF và một protocol nghiên cứu mở rộng.

## 2. Năm nhóm lỗi RQ3 tập trung đánh giá

| Nhóm phân tích RQ3 | Ví dụ trong cohort v1 (đã lộ; không dùng lại cho cohort kế tiếp) | Cơ chế cần xác nhận |
|---|---|---|
| Oracle và thao túng giá | `puppet/Vuln_PuppetPool.vy` | Giá spot AMM bị thao túng làm giảm yêu cầu thế chấp và cho phép vay quá mức. Đây là biến thể của họ lỗi oracle spot đã có trong dev, không phải một lớp lỗi hoàn toàn mới. |
| Flash loan và composability/callback | `sideentrance/Vuln_SideEntrancePool.sol`, `truster/Vuln_TrusterPool.sol` | Dùng callback/deposit để vượt kiểm tra hoàn trả; hoặc gọi tùy ý dưới danh tính pool để chiếm tài sản. |
| Governance bị thao túng bằng flash loan | `selfie/Vuln_SimpleGovernance.vy` | Quyền biểu quyết tạm thời từ flash loan cho phép xếp hàng hành động; cần xác nhận cả hoàn trả khoản vay và hậu quả sau timelock. |
| Accounting/state invariant và DoS | `unstoppable/Vuln_UnstoppableVault.vy` | Sai lệch giữa số dư thực và sổ cổ phần làm một flash loan hợp lệ bị từ chối. Đây là DoS, không yêu cầu attacker có lãi. |
| Logic thanh toán và chiếm đoạt tài sản | `freerider/Vuln_Marketplace.sol` | Thanh toán sai trong giao dịch mua nhiều NFT làm attacker nhận tài sản nhiều hơn giá trị đã trả. |

`selfie` có thể được phân tích ở cả nhóm flash loan và governance; một sample chỉ được tính **một lần** trong tổng số mẫu. Các nhóm trên là phân loại phân tích RQ3, không thay thế `rq1_classes` trong `labels.csv`.

### Giới hạn thuật ngữ liên contract

SideEntrance và Truster có tương tác giữa nhiều contract/callback, phù hợp để phân tích **cross-contract composability**. Tuy nhiên, không được suy rộng kết quả thành độ phủ của lớp `lien_contract` hoặc thành bằng chứng phát hiện **cross-contract reentrancy**: tập DVDF hiện tại có 0 sample mang nhãn `lien_contract`. Nếu kết luận RQ3 yêu cầu riêng hai loại lỗi đó, phải thêm sample có nguồn và ground truth phù hợp trước khi khóa protocol mới.

## 3. Cách xử lý kết quả `rq3-heldout-v1`

Giữ nguyên kết quả v1 như một lượt đánh giá lịch sử trên sáu mẫu DVDF; không sửa artifact cũ và không đổi nhãn lượt này thành một benchmark mới.

Kết quả hiện lưu trong [`rq3/results/summary.md`](../results/summary.md):

- `S` flagged 4/6 mẫu, nhưng không sinh candidate hay PoC.
- `D` và `G` đều có 0 candidate, 0 replay và 0 mẫu validated.
- Mỗi mode động có 25 lượt exhausted và 5 lượt error. Cả năm error ở Puppet do fuzzer chọn cứng token `USDC` trong khi pool dùng cặp DVT/WETH.
- O1/O2 hiện tại không quan sát được DoS của Unstoppable.

Đây là kết quả “chưa chứng minh được phát hiện/PoC” trên lượt v1; error và oracle gap phải được báo riêng, không tính là các lượt fuzz đã hoàn tất nhưng bỏ sót.

Vì kết quả và miss reason v1 đã được xem, mọi thay đổi công cụ sau đó rồi chạy lại cùng sáu mẫu chỉ được báo là **follow-up/regression**. Không gọi lượt chạy đó là đánh giá trên cohort mới. Không sửa `rq3-heldout-v1` để đưa kết quả sau sửa vào cùng bảng.

## 4. Cohort mới và điều kiện đánh giá tiếp theo

Nhóm đã chọn cohort `rq3-dvdf-preregistered-v2` với năm thử thách DVDF chưa dùng trong v1/v2:

- `the-rewarder`: claim-state và entitlement accounting;
- `shards`: arithmetic và marketplace settlement accounting;
- `climber`: governance và timelock access-control ordering;
- `curvy-puppet`: cross-contract read-only reentrancy gắn với định giá Curve LP và hậu quả liquidation;
- `puppet-v3`: phụ thuộc TWAP ngắn của Uniswap V3, khác giá spot của Puppet v1.

Biên bản lựa chọn và rubric ground truth theo sample nằm trong [`COHORT_SELECTION_AND_GROUND_TRUTH_V2.md`](COHORT_SELECTION_AND_GROUND_TRUTH_V2.md), cùng JSON chọn cohort và ground truth trong [`../cohort/`](../cohort/); các digest được ghi trong `cohort_lock_v2.json`. Snapshot nguồn/công cụ giai đoạn 2 đã commit; các `reject` cũ trong catalog phản ánh chi phí tích hợp, không hàm ý các harness đã sẵn sàng.

Các nhóm rộng có giao với dev (`RewardPool`, `RoundingVault`, `Council`, `EthVault/VaultLender`, `SpotLending`) hoặc lượt v1. Đặc biệt, read-only reentrancy và oracle manipulation không phải lớp lỗi mới của engine. Chỉ mô tả đây là generalization sang năm challenge implementation chưa dùng làm input đánh giá; không tuyên bố phát hiện lớp lỗ hổng mới.

Năm nhóm phân tích theo sample thuộc bốn họ lỗi rộng: accounting (hai cơ chế), governance, price-oracle dependency và cross-contract read-only reentrancy. `curvy-puppet` còn có hậu quả liquidation nhưng không đủ một mình để kết luận recall riêng cho họ liquidation. Cohort chưa đánh giá độc lập flash-loan-assisted attack, share inflation hoặc permissionless interaction. Hai mẫu thêm vào cần mainnet fork ở block cố định; nếu không dựng lại offline được, phải ghi phiên bản thay đổi lựa chọn trước khi đánh giá và báo khoảng trống độ phủ. Không dùng kết quả cohort mới để tiếp tục chỉnh engine rồi vẫn báo cùng lượt đánh giá.

Trước lượt đánh giá mới:

1. Engine follow-up cho token selection, ABI action composition và callback đã được implement/regression-tested; không mã hóa exploit theo tên mẫu.
2. O3 availability probe trước/sau can thiệp đã được implement; tiếp tục dùng thao tác hợp lệ được kiểm tra trước, không chỉ dựa vào O1/O2.
3. Replay hỗ trợ O3 và đã test ba lần trên World sạch; khi chấm mẫu mới vẫn cần xác nhận hậu quả theo ground truth.
4. Tích hợp năm challenge, dựng offline hai fork cố định và kiểm tra setup/negative control; sau đó tạo protocol mới, khóa manifest, danh sách sample, seed/budget/timeout, ground truth hashes và phiên bản compiler/dependencies **trước** khi chạy cohort.
5. Chạy `S`, `D`, `G` với cùng setup và ngân sách; báo riêng `flagged`, `candidate`, `replayed`, `validated`, `exhausted`, `timeout`, `error`. Không tính timeout/error là âm tính.

Protocol v1 chỉ là tham chiếu lịch sử; lượt đánh giá mới phải có protocol ID/hash mới. Đây là cohort challenge được nhóm chọn và đăng ký trước, không phải mẫu ngẫu nhiên/holdout mù. Không tính FPR trên cohort chỉ có mẫu lỗi; muốn đo FPR cần thêm mẫu an toàn/bản sửa độc lập và chốt chúng trước khi chạy.

## 5. Follow-up công cụ sau lượt v1

Đã triển khai trong nhánh làm việc, nhưng chưa chạy lượt heldout mới:

- Swap trong guided fuzzer chọn từ token hiện có trong `World`; có regression DVT/WETH.
- RQ3 bật action composition lấy từ ABI cục bộ: dynamic array, calldata lồng nhau, token call, callback flash-loan, nhiều actor và tua thời gian. `AttackerAgent` nhận ERC721 callback. Không thêm seed hoặc exploit theo tên mẫu.
- Oracle `O3` ghi nhận một thao tác availability đã thành công trên World sạch nhưng thất bại sau chuỗi fuzz. Probe chạy trong anchor để không làm thay đổi trạng thái; Unstoppable cấu hình flash loan hợp lệ trước can thiệp.
- Schema/replay nhận O3 và test xác nhận PoC chạy lại đủ ba lần trên World mới.

Regression đã chạy trên `tests/test_dynamic.py` và `rq3/test_harnesses.py`: 63 passed. Đây là kiểm tra kỹ thuật trên fixture/local World, không phải kết quả đánh giá heldout mới. `rq3-heldout-v1` và các artifact lịch sử vẫn giữ nguyên; do action space/oracle đã thay đổi, lượt đánh giá kế tiếp phải khóa protocol mới trước khi mở cohort.

## 6. Tài liệu liên quan

- [RQ3 README](../README.md)
- [Protocol RQ3 v1](../EVALUATION_PROTOCOL.md)
- [Biên bản kiểm kê heldout DVDF](PHASE1_HELDOUT_INVENTORY.md)
- [Kế hoạch kiểm định heldout](HELDOUT_VALIDATION_PLAN.md)
- [Kế hoạch triển khai RQ3](IMPLEMENTATION_PLAN.md)
- [Kết quả heldout v1](../results/summary.md)
- [Kết quả mở rộng v2 — exploratory, không phải blind heldout](../results_v2/summary_v2.md)

## 7. Trạng thái khóa protocol/môi trường

Kiểm tra ngày 2026-12-12:

- Python 3.12.13 và toàn bộ 96 gói trong `configs/requirements-lock.txt` khớp pin; lock SHA-256 là `7d4c1c108f05dc41de5af8d068c5464162fba5658fd53f61ab689f161a84d03e`.
- Solidity compiler cục bộ: 0.8.28 (`76a71001309810aafd0462d9b2f2612bf19b89550c866140edca26e533de06bc`) và 0.7.6 (`9214e06741c5cb51a61d745697c905f37480c0c8da1d5ac69e`), các giá trị là SHA-256 của binary Windows hiện tại.
- Preflight được cập nhật để đối chiếu sample list theo manifest thay vì giả định đúng sáu mẫu. `check_protocol.py --require-frozen-cohort` từ chối protocol lịch sử và yêu cầu cohort selection reference, hash cohort/ground truth/manifest cùng environment lock khớp máy chạy; runner hiện chưa tự gọi cổng này, nên phải nối vào đường chạy mới trước đánh giá.
- Cohort `rq3-dvdf-preregistered-v2` và rubric ground truth đã được chọn/đăng ký trong `rq3/cohort/`; hash của danh sách, rubric và 26 tệp upstream được ghi trong lock. Tuy nhiên năm challenge chưa được tích hợp đầy đủ vào manifest/harness. `rq3/evaluation_protocol.json` vẫn giữ nguyên v1; cổng frozen-cohort phải từ chối và không được chạy đánh giá mới cho đến khi protocol mới được tạo và khóa.
