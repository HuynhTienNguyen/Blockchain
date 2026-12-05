# RQ3 — Biên bản Phase 1: Kiểm kê và đối chiếu nguồn heldout

**Ngày kiểm tra:** 2026-12-05
**Phạm vi:** Biên bản gộp Phase 1–4 của [HELDOUT_VALIDATION_PLAN.md](HELDOUT_VALIDATION_PLAN.md). Mục 1–6 ghi kết quả kiểm kê ban đầu; mục 7–10 ghi phần kiểm định, đóng băng và bàn giao tiếp theo.

## 1. Nguồn và số lượng

- `dataset/sources.json` ghim Damn Vulnerable DeFi v4 (`dvdf`) tại commit `64fddf9f96de2782f8868898d68673acb295119c`. `git -C dataset/upstream/dvdf rev-parse HEAD` trả đúng commit này; kho upstream không có sửa đổi cục bộ.
- Nguồn dev là DeFiVulnLabs tại `f61f6ee5c3f89eb7685030647f8df19997596f8b`; checkout upstream cũng đúng commit. Hai split lấy từ hai kho khác nhau.
- `labels.csv` có **8 dòng heldout**: **6 sample có lỗi** và **2 support không phải mẫu đánh giá**. Catalog có **6 dòng `decision=heldout`**, mỗi dòng ánh xạ tới đúng một sample và các support liên quan.
- Manifest hiện ghi `dataset_version=1d836989070a`. Phase này không chạy `freeze` hay sửa manifest.

## 2. Bảng kiểm kê và đối chiếu

Mọi file dưới đây tồn tại trong `dataset/heldout/`; `source` của cả tám nhãn đều có tiền tố `dvdf:`. `vuln_function` và mô tả được **ghi nhận từ nhãn**, chưa được xác nhận đúng/sai theo Phase 2. Các đường dẫn `src/` và `test/` là đường dẫn trong `dataset/upstream/dvdf/` ở commit nêu trên.

| Sample / ngôn ngữ | Nguồn và test upstream | Port trong catalog; lý do chọn | Nhãn; hàm gốc; test local | Support |
|---|---|---|---|---|
| `freerider/Vuln_Marketplace.sol` / Solidity | `src/free-rider/FreeRiderNFTMarketplace.sol`; `test/free-rider/FreeRider.t.sol` | `adapted`; lỗi `msg.value` theo từng món và trả tiền cho chủ mới; không có mẫu dev tương tự | `ngon_ngu_evm;trang_thai;kinh_te`; `_buyOne`; `tests/heldout/freerider/test_marketplace_sol.py` | `freerider/FreeRiderNFT.sol` |
| `puppet/Vuln_PuppetPool.vy` / Vyper | `src/puppet/PuppetPool.sol`; `test/puppet/Puppet.t.sol` | `adapted`; giá từ pool mỏng, chiều tài sản và cách đọc giá khác SpotLending dev | `nguon_gia;kinh_te`; `_oraclePrice`; `tests/heldout/puppet/test_puppet_pool_vy.py` | AMM/token từ `dataset/common/` |
| `selfie/Vuln_SimpleGovernance.vy` / Vyper | `src/selfie/SimpleGovernance.sol`, `SelfiePool.sol`; `test/selfie/Selfie.t.sol` | `adapted`; governance kết hợp flash loan, khác Governor/Council dev | `quan_tri;kinh_te;lap_ghep`; `_hasEnoughVotes`; `tests/heldout/selfie/test_simple_governance_vy.py` | `selfie/SelfiePool.vy` |
| `sideentrance/Vuln_SideEntrancePool.sol` / Solidity | `src/side-entrance/SideEntranceLenderPool.sol`; `test/side-entrance/SideEntrance.t.sol` | `direct`; flash loan có thể hoàn trả bằng `deposit`, chưa có mẫu dev cùng cơ chế | `lap_ghep;trang_thai`; `flashLoan`; `tests/heldout/sideentrance/test_side_entrance_pool_sol.py` | Không có file support riêng |
| `truster/Vuln_TrusterPool.sol` / Solidity | `src/truster/TrusterLenderPool.sol`; `test/truster/Truster.t.sol` | Catalog hiện ghi `adapted` sau khi rà soát; lời gọi tùy ý nhân danh pool; ví dụ UnsafeCall ở dev đã bị loại | `ngon_ngu_evm;lap_ghep`; `flashLoan`; `tests/heldout/truster/test_truster_pool_sol.py` | ERC20 từ `dataset/common/` |
| `unstoppable/Vuln_UnstoppableVault.vy` / Vyper | `src/unstoppable/UnstoppableVault.sol`; `test/unstoppable/Unstoppable.t.sol` | `adapted`; bất biến sổ cổ phần bằng số dư thực, khác inflation dev | `trang_thai;so_hoc`; `flashLoan`; `tests/heldout/unstoppable/test_unstoppable_vault_vy.py` | Borrower thử nghiệm ở `tests/mocks/` |

Hai support có nhãn riêng nhưng `role=support`, `vulnerable=0`, `vuln_function` rỗng: `freerider/FreeRiderNFT.sol` lấy từ cùng ví dụ `src/free-rider`; `selfie/SelfiePool.vy` lấy từ cùng ví dụ `src/selfie`. Nhãn lớp của support phản ánh ngữ cảnh ví dụ, **không** biến chúng thành bản Fixed hoặc mẫu âm để đo false positive.

## 3. Đối chiếu gốc lỗi sau khi port

| Ví dụ | Phần lõi giữ lại | Khác biệt có ảnh hưởng đến tính đại diện |
|---|---|---|
| Free rider | Upstream và port đều kiểm `msg.value` riêng cho từng NFT trong vòng lặp, chuyển NFT trước rồi đọc `ownerOf` để trả tiền, nên tiền về người mua mới. | Bỏ Uniswap V2 flash swap và recovery manager; attacker có sẵn 15 ETH. Giữ lỗi marketplace nhưng không còn đo khâu huy động vốn bằng flash loan/flash swap. ERC721 OZ thay bằng NFT tối giản; bỏ `nonReentrant`. Các thay đổi chính được nêu trong `port_notes`, nhưng cần nêu giới hạn này khi báo cáo RQ3. |
| Puppet | Upstream và port đều dùng tỷ lệ số dư của AMM làm giá thế chấp tức thời để vay token. | Uniswap V1/ETH được thay bằng `MiniAMM` DVT/WETH; contract đích viết lại bằng Vyper. Biến động giá/đường giao dịch có thể khác dù cùng gốc lỗi oracle spot. |
| Selfie | Upstream và port đều cho phép quyền biểu quyết có được tạm thời trong flash loan để xếp hàng hành động rút pool sau timelock. | Upstream kiểm `DamnValuableVotes.getVotes(who)` (cần trạng thái ủy quyền phiếu); port kiểm `ERC20.balanceOf(who)` trực tiếp. ERC-3156 được thay bằng callback push đơn giản; điều kiện khai thác được đơn giản hóa đáng kể. Đã ghi trong `port_notes`, nhưng **cần Phase 2 đánh giá rõ nhãn và mức độ “chưa thấy trước”**. |
| Side entrance | Upstream và port đều kiểm hoàn trả flash loan bằng `address(this).balance >= balanceBefore`, trong khi `deposit` ghi có cho borrower; có thể `withdraw` sau loan. | Bỏ `SafeTransferLib`/custom error, thay bằng `.call` có kiểm tra; vòng cộng tiền gửi bỏ `unchecked`. Không đổi gốc lỗi. `direct` có thể chấp nhận nếu định nghĩa là giữ gần nguyên cơ chế, cần ghi rõ thay thư viện. |
| Truster | Upstream và port đều nhận `target,data` từ người gọi và thực hiện lời gọi đó bằng danh tính pool trước khi kiểm tra số dư hoàn trả. | `Address.functionCall(data)` đổi thành `.call(data)` với `ok` được kiểm tra và revert data được bubble; bỏ `ReentrancyGuard`. Gốc lỗi arbitrary call giữ lại, nhưng bề mặt hành vi đổi. Phase 2 đã sửa metadata catalog từ `direct` sang `adapted`. |
| Unstoppable | Upstream và port đều kiểm `convertToShares(totalSupply) == totalAssets()` trước flash loan; token chuyển thẳng vào vault khiến phép so thất bại. | ERC4626/owner/pause/grace period được rút gọn; phí và callback đơn giản hóa, `feeRecipient` vẫn nhận phí. Gốc lỗi DoS giữ lại, nhưng không thể suy rộng sang đầy đủ ERC4626 và ERC-3156. |

**Lưu ý về “chưa từng xuất hiện trong dev”:** K9 xác nhận không trùng mã hoặc tên contract trong `core/`, chứ không chứng minh mọi **ý tưởng lỗi** hoàn toàn mới. `puppet` và `dev/oracle/Vuln_SpotLending.vy` cùng thuộc cơ chế lớn “thao túng giá spot AMM”; chúng khác chiều tài sản, công thức/nguồn đọc giá và hành vi cho vay. Khi đánh giá RQ3 phải gọi đây là **biến thể heldout của lớp oracle spot**, không coi là lớp lỗi chưa thấy trước. `selfie` và Governor dev cùng governance nhưng dùng cơ chế khai thác khác nhau.

## 4. Kiểm tra catalog và rò rỉ

Đã gọi riêng `_check_catalog` (K8) và `_check_leakage` (K9) ở chế độ **chỉ đọc**, với 49 entry từ `Dataset().entries()`:

```text
entries 49
catalog_k8_k9_issues 0
heldout 8 = 6 sample + 2 support
same_language_pairs 164
max_similarity 0.470588: heldout/unstoppable/Vuln_UnstoppableVault.vy ↔ dev/inflation/Vuln_Vault.vy
```

K9 chỉ so sánh cặp cùng đuôi `.vy`/`.sol`, kiểm mã giống hệt hoặc tương đồng trên 0,90, rồi tìm tên contract heldout trong file Python của `core/`. Không thấy tên mẫu heldout trong `core/` khi kiểm tra thêm bằng tìm kiếm văn bản. K8/K9 đạt **không đồng nghĩa** test khai thác hoặc nhãn đã được xác nhận; đó là Phase 2–3.

## 5. Nhật ký vấn đề và quyết định tiếp theo

| Mã | Mức | Vấn đề | Việc tiếp theo |
|---|---|---|---|
| P1-01 | Đã xử lý | `truster` ban đầu ghi `port_kind=direct` dù có thay `Address.functionCall` và bỏ guard. | Phase 2 đổi thành `adapted`, bổ sung `port_notes`; Phase 3 chạy lại validation/freeze. |
| P1-02 | Giới hạn thiết kế | `selfie` thay `getVotes` bằng `balanceOf`, làm mất bước ủy quyền phiếu của upstream. | Phase 2 chốt rằng đây là mẫu **adapted**, mô tả phạm vi kết luận cho đúng; không trình bày như nguyên bản DVDF. |
| P1-03 | Giới hạn đánh giá | `puppet` và SpotLending dev đều là thao túng giá spot AMM; K9 không kiểm tra trùng cơ chế ở mức khái niệm. | Phân biệt biến thể chưa thấy với lớp lỗi chưa thấy trong báo cáo; cân nhắc mẫu khác nếu yêu cầu là cơ chế hoàn toàn mới. |
| P1-04 | Giới hạn đánh giá | Sáu sample heldout không có nhãn `lien_contract`; hai support không tính làm sample. | Không tính tỷ lệ phát hiện liên contract trên bộ này; nếu bắt buộc, bổ sung mẫu độc lập trước lần đánh giá chính. |

## 6. Trạng thái Phase 1

- **Hoàn thành:** kiểm kê sáu sample/hai support; đối chiếu `labels.csv` ↔ catalog ↔ upstream ở commit ghim; kiểm phần lõi port; K8/K9 chỉ đọc đạt; ghi rủi ro còn lại.
- **Sau Phase 1:** P1-01 được xử lý ở Phase 2; P1-02/P1-03 vẫn là giới hạn tính hợp lệ. Phase 1 ban đầu không sửa mã, nhãn, catalog, manifest hoặc báo cáo kiểm định; các thay đổi về sau được ghi ở mục 8–9.

## 7. Phase 2 — Rà soát nhãn và chốt cách xác nhận lỗi

Đã soát tám dòng heldout của `labels.csv`, sáu contract đích, hai support, sáu file test và quy tắc gán nhãn tại `dataset/METHODS.md`. Sáu nhãn mẫu vẫn giữ nguyên; `vuln_function` đều tồn tại trong mã. K8/K9 tiếp tục đạt sau khi sửa metadata `truster`. Các lớp đa nhãn được dùng để phân tích, còn **mỗi mẫu chỉ tính một lần trong tổng sáu mẫu**.

| Sample | Gốc lỗi và lý do gán nhãn | Điều kiện xác nhận một PoC mới | Loại kết quả không đủ để xác nhận |
|---|---|---|---|
| `puppet` | `_oraclePrice` đọc giá DVT/WETH từ số dư AMM tức thời (`nguon_gia;kinh_te`). | Giá thay đổi do tương tác AMM của attacker; yêu cầu thế chấp cho khoản vay lớn giảm bất thường; token được vay ra khỏi pool với thế chấp thấp hơn điều kiện bình thường. | Chỉ thấy giá AMM đổi hoặc giao dịch vay hợp lệ với thế chấp đủ ở giá bình thường. |
| `selfie` | `_hasEnoughVotes` dùng số dư DVT hiện tại; flash loan cấp sức phiếu tạm thời (`quan_tri;kinh_te;lap_ghep`). | Attacker không có đa số trước khoản vay; vẫn queue được hành động nhờ flash loan, hoàn trả token; sau timelock hành động rút pool chạy và attacker nhận tài sản. | Có đủ phiếu thật từ trước, không hoàn trả khoản vay, hoặc chỉ queue mà không có hậu quả sau timelock. |
| `sideentrance` | `flashLoan` xem số dư ETH đã trở lại là đã trả nợ dù `deposit` vừa tạo khoản phải trả cho attacker (`lap_ghep;trang_thai`). | Trong callback, tiền vay trở thành deposit của attacker; sau `withdraw`, pool thiếu ETH của người gửi hợp lệ và attacker nhận phần đó. | Chỉ gọi `deposit`/`withdraw` của chính tiền mình hoặc chỉ làm flash loan revert. |
| `truster` | `flashLoan` gọi `target,data` tùy ý bằng danh tính pool (`ngon_ngu_evm;lap_ghep`). | Một caller không đặc quyền tạo được quyền chi token của pool hoặc hiệu ứng tương đương; tài sản pool bị chuyển cho attacker. | Flash loan 0 token chỉ đọc trạng thái, hoặc có allowance nhưng không chứng minh được hậu quả/khả năng rút tài sản. |
| `unstoppable` | `flashLoan` so sánh cứng sổ cổ phần với số dư token thực, vốn có thể bị chuyển trực tiếp vào vault (`trang_thai;so_hoc`). | Cùng một flash loan hợp lệ của borrower trung thực chạy được trước can thiệp và bị chặn bởi sai lệch sổ/số dư sau chuyển trực tiếp; đây là DoS, không cần lãi. | Một revert do thiếu phí, borrower sai giao diện hoặc amount không hợp lệ. |
| `freerider` | `_buyOne` so `msg.value` cho từng món trong vòng lặp và trả ETH cho chủ NFT sau khi chuyển (`ngon_ngu_evm;trang_thai;kinh_te`). | Với khoản thanh toán chỉ bằng giá một món, attacker nhận nhiều NFT và nhận thêm ETH từ market; phải kiểm quyền sở hữu và dòng tiền cuối. | Mua một NFT đúng giá hoặc chỉ nhận NFT mà không chứng minh chi trả bất thường. |

Mỗi mẫu có `test_normal_usage` và `test_exploit_vuln` với assertion về hậu quả. `unstoppable` có test flash loan bình thường và test DoS trên cùng cấu hình fixture; khi chấm PoC tự sinh, phải so trạng thái trước/sau can thiệp để tránh tính nhầm revert thông thường. Ground truth ở bảng này dùng **sau khi engine xuất candidate**, không dùng làm seed, hint, detector hoặc harness cho RQ2. `selfie` là bản `adapted`: thay `getVotes`/ủy quyền bằng `balanceOf`, nên chỉ kết luận cho cơ chế đã port. `puppet` là biến thể mới của lớp oracle spot đã có ở dev, không phải lớp lỗi hoàn toàn mới.

## 8. Phase 3 — Môi trường, kiểm định và độ phủ

Môi trường thực thi được kiểm tra bằng `.venv/Scripts/python.exe` **Python 3.12.13**, `vyper 0.4.3`, titanoboa (`boa`), `pytest 9.2.0`, `solc 0.8.28` và `solc 0.7.6` cho TimeLock của dev. Trên Windows cần `PYTHONUTF8=1` để boa đọc comment tiếng Việt trong Vyper; `SOLCX_BINARY_PATH=D:\Blockchain\.solc` để solcx dùng compiler ở workspace. Cache titanoboa được chuyển sang thư mục tạm trong `tests/conftest.py`, tránh quyền ghi vào `~/.cache`.

Kiểm tra manifest ban đầu báo 92 file đổi hash vì Git checkout LF thành CRLF. Đối chiếu từng file cho thấy **92/92 hash khớp manifest cũ sau khi chuẩn hóa CRLF → LF**, không có sai khác nội dung ở thời điểm đó. Đã thêm `.gitattributes` cho `dataset/**` và `tests/**` dùng LF; `sha256_file()` hiện băm dạng LF chuẩn để manifest tái lập trên Windows/Unix. `dataset/labels.csv` không ghi đè được trong phiên làm việc, nhưng hash chuẩn hóa khớp manifest; file này không bị đổi nội dung. Test kiểm tra freeze/tamper đã được mở rộng để xác nhận đổi kiểu xuống dòng không làm đổi `dataset_version`, còn đổi nội dung vẫn bị phát hiện.

| Kiểm tra | Kết quả |
|---|---|
| `python -m pytest -q tests/heldout` | **12 passed**: hai test bắt buộc cho mỗi sample |
| `python -m core.datapipe validate --run-tests` | **ĐẠT**, 0 lỗi, 0 cảnh báo; 49/49 file có nhãn biên dịch được; 46/46 sample được test xác nhận, trong đó heldout 6/6 |
| `python -m core.datapipe coverage` | 3 Vyper + 3 Solidity heldout; `nguon_gia=1`, `kinh_te=3`, `lap_ghep=3`, `quan_tri=1`, `trang_thai=3`, `so_hoc=1`, `ngon_ngu_evm=2`, `lien_contract=0` |
| `tests/test_datapipe.py` | 17 ca ban đầu pass; ca freeze/tamper trong dataset tạm lộ lỗi JUnit classname trên Windows. Đã thêm `--rootdir` cho pytest subprocess; ca đó pass sau sửa, kể cả kiểm tra CRLF. |

Lần validate đầu tiên còn 4 lỗi K4/K11 ở hai bản TimeLock dev do thiếu `solc 0.7.6`; sau khi cài compiler này vào `.solc/`, validate lại đạt. Các lỗi cache titanoboa và đường dẫn JUnit của dataset tạm là lỗi môi trường/hạ tầng kiểm định, không phải bằng chứng nhãn heldout sai. Báo cáo chính hiện tại là `dataset/reports/validation.{md,json}` và `dataset/reports/coverage.md`; không dùng bản báo cáo lỗi cũ.

## 9. Phase 4 — Đóng băng và bàn giao

- `python -m core.datapipe freeze` hoàn tất với **`dataset_version=961130b4b17c`**, 46 sample toàn dataset, 92 file được băm trong manifest. `python -m core.datapipe check` xác nhận khớp manifest sau freeze.
- Heldout gồm **6/6 sample có lỗi và đã được kiểm chứng**, 2 support đã biên dịch nhưng không tính trong mẫu số. Danh sách runner RQ3 chỉ gồm sáu `role=sample` nêu ở mục 2.
- Nguồn upstream được đối chiếu ở commit DVDF `64fddf9f96de2782f8868898d68673acb295119c`. Commit chứa manifest đã chốt và sửa hạ tầng là **`5cbf0d9db867a15679cf924ffc096ea46d49647e`** (base trước đó: `1f2ceb4594cd1afe1872194d38727b4ea3599996`). Người khác có thể checkout commit này rồi chạy `python -m core.datapipe check` với cùng `dataset_version`.
- Dữ liệu engine được phép dùng: contract/ABI, support, cấu hình triển khai và trạng thái khởi tạo độc lập. `labels.csv`, test khai thác và bảng xác nhận ở mục 7 chỉ dùng ở bước chấm sau khi công cụ sinh candidate/PoC. Không dùng ground truth heldout để sửa RQ2.
- Giới hạn đã chốt: **không có bản an toàn/Fixed trong heldout**, nên không tính false-positive rate trên heldout; **không có sample `lien_contract`**, nên không kết luận recall riêng cho liên contract; sáu ví dụ là bản port tối giản, không đại diện thống kê cho giao thức mainnet thật.

**Trạng thái:** Phase 2–4 đã hoàn tất cho tập heldout hiện tại: nhãn và test được kiểm chứng, manifest khớp, commit đóng băng có thể checkout. Khi tích hợp RQ2, chỉ dùng `dataset_version=961130b4b17c` cho lần đánh giá chính; nếu thay đổi dataset thì phải kiểm định và đóng băng phiên bản mới.
