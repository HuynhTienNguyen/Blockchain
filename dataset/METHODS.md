# Phương pháp xây dựng dataset

Tài liệu này ghi lại **mọi phương pháp** dùng để tạo `dataset/`: lấy mã gốc từ đâu, chọn ví dụ theo tiêu chí nào,
port ra sao, gán nhãn theo luật gì, kiểm chứng và kiểm định thế nào, đóng băng ra sao.
Mỗi bước có lệnh tự động kiểm tra kết quả, nên ai cũng chạy lại được và ra cùng một `dataset_version`.

## 1. Luồng tổng thể

```mermaid
flowchart LR
    S[sources.json<br/>commit ghim] -->|fetch| U[upstream/<br/>mã gốc]
    U -->|screen| C[catalog/candidates.csv<br/>cột tự động]
    C -->|đánh giá tay C1–C4| D{decision}
    D -->|reject + lý do| X[không dùng]
    D -->|dev / heldout| P[port / viết contract<br/>+ test tấn công]
    P --> L[labels.csv]
    L -->|validate K1–K11<br/>+ chạy test| R[reports/validation.*]
    R -->|coverage| V[reports/coverage.md]
    V -->|freeze| M[manifest.json]
    M -->|check_ready| Q[rq1 / rq2 / rq3]
```

| Bước | Lệnh | Đầu vào → đầu ra |
|---|---|---|
| 1. Thu thập | `python -m core.datapipe fetch` | `sources.json` → `upstream/<id>/` (không commit) |
| 2. Sàng lọc | `python -m core.datapipe screen` | `upstream/` → cột tự động của `catalog/candidates.csv` |
| 3. Xử lý + gán nhãn | làm tay theo mục 4–6 | contract trong `dev/`, `heldout/`; test trong `tests/`; `labels.csv` |
| 4. Kiểm định | `python -m core.datapipe validate --run-tests` | → `reports/validation.{md,json}` |
| 5. Độ phủ | `python -m core.datapipe coverage` | → `reports/coverage.md` |
| 6. Đóng băng | `python -m core.datapipe freeze` | → `manifest.json` |
| Tất cả 2, 4–6 | `python -m core.datapipe all` | |
| Kiểm tra trước khi dùng | `python -m core.datapipe check` / `Dataset().check_ready()` | dataset hiện tại phải khớp manifest |

## 2. Nguồn dữ liệu (`sources.json`)

| id | Kho | Commit ghim | Đơn vị ví dụ | Dùng cho |
|---|---|---|---|---|
| `defivulnlabs` | SunWeb3Sec/DeFiVulnLabs | `f61f6ee5c3f8…` | một file `src/test/*.sol` | dev |
| `dvdf` | theredguild/damn-vulnerable-defi (v4) | `64fddf9f96de…` | một thư mục thử thách `src/*/` | heldout |
| `designed` | tự thiết kế | – | một cặp | dev |

`fetch` clone thưa (sparse, `--filter=blob:none`) đúng commit ghim rồi kiểm tra lại `HEAD`, nên mã gốc không đổi theo thời gian.
Mã gốc chỉ để đối chiếu, không commit (`.gitignore`).

## 3. Sàng lọc (`catalog/candidates.csv`)

Mỗi dòng là **một ví dụ đã được xem xét**, kể cả ví dụ bị loại. Hiện có 79 dòng: 57 từ DeFiVulnLabs, 18 từ DVDF và 4 mẫu tự thiết kế.

- **Cột tự động** do `screen` sinh, chạy lại không ghi đè cột tay:
  - `source_id`, `path`, `lines`, `pragma`, `imports`;
  - `needs_fork` = có `createSelectFork` hoặc gọi RPC mạng chính.
- **Cột tay:**
  - `bug_summary`, `rq1_classes`;
  - tiêu chí `c1_logic` … `c4_fixable` (y/n);
  - `decision` (`dev` | `heldout` | `reject`) và `reason`;
  - `target_lang`, `port_kind`, `dataset_file`, `port_notes`.

Tiêu chí chọn (đủ cả 4 mới chọn):

| Mã | Tiêu chí | Ý nghĩa |
|---|---|---|
| C1 | Lỗi logic của contract | Kẻ tấn công không đặc quyền khai thác được bằng giao dịch; không phải lừa đảo người dùng, lỗi compiler, cửa hậu cố ý, lỗi vận hành ngoài chuỗi |
| C2 | Làm tự chứa được | Chạy được trên EVM giả lập chỉ với hạ tầng `common/` (không cần fork mạng chính, Gnosis Safe, proxy, registry ERC1820, hạ tầng chữ ký) |
| C3 | Ngắn | Phần lõi viết lại được dưới ~150 dòng |
| C4 | Sửa được bằng thay đổi nhỏ | Có bản `Fixed_` khác bản lỗi ở vài dòng (để đo báo nhầm) |

Ngoài C1–C4 còn ba lý do loại:
- **Trùng cơ chế** với ví dụ đã chọn, ví dụ `Divmultiply` (gộp vào `Precision-loss`), `Overflow2`, `puppet-v2`.
- **Ngoài phạm vi DeFi**: NFT, trò chơi may rủi.
- **Tránh rò rỉ dev ↔ heldout** (mục 5).

Ràng buộc: mỗi file trong dataset nằm trong **đúng một** dòng catalog (cột `dataset_file`), và split của file khớp `decision`.

## 4. Xử lý (port / viết contract)

`port_kind`:
- `direct`: giữ gần như nguyên mã gốc, chỉ bỏ phần Foundry hoặc thư viện ngoài.
- `adapted`: giữ nguyên **gốc lỗi** nhưng đặt vào một contract tối giản dùng hạ tầng chung. Thay đổi so với bản gốc ghi ở `port_notes`.
- `designed`: tự thiết kế cho nhóm lỗi mà nguồn không có ví dụ tự chứa (flash loan kinh tế, governance, `raw_call` của Vyper).

Quy tắc:
1. **Thay hạ tầng ngoài bằng `dataset/common/`**:
   - pool Uniswap/Curve → `MiniAMM.vy`;
   - Chainlink → `MockPriceFeed.vy`;
   - ERC-3156 lender → `FlashLender.vy`;
   - token thu phí (STA) → `FeeERC20.vy`;
   - token chuẩn → `ERC20.vy`.

   Contract Solidity dùng hạ tầng Vyper qua `common/interfaces/*.sol`.
2. **Lỗi phải có hậu quả đo được**: kẻ tấn công có lãi, hoặc một bất biến bị phá (khoá thời gian, khả năng thanh toán, DoS).
   Nếu bản gốc chỉ minh hoạ cú pháp thì thêm token/quỹ, ví dụ `Struct-deletion` → ký quỹ có operator.
3. **Cặp tối thiểu (dev)**:
   - `Fixed_X` chỉ khác `Vuln_X` ở chỗ sửa và có chú thích `# FIX:` / `// FIX:` tại đó.
   - Hai bản cùng ngôn ngữ và **cùng tập chữ ký hàm + constructor**. Muốn thêm trạng thái thì dùng biến không public hoặc hằng số để ABI không đổi.
   - Bản lỗi đánh dấu dòng lỗi bằng `LỖI CỐ Ý`.
4. **Heldout chỉ có bản lỗi và không có chú thích chỉ ra lỗi**, để công cụ ở RQ3 không đọc được gợi ý.
5. **Ngôn ngữ**:
   - Lỗi logic/kinh tế viết bằng Vyper.
   - Lỗi chỉ có ở Solidity (`.call` không kiểm tra, `delete` struct chứa mapping, tràn số < 0.8, ép kiểu thu hẹp) viết bằng Solidity.
   - `access/Treasury` có cả hai bản để đối chiếu.
   - `pragma` quyết định phiên bản solc; `arith/TimeLock.sol` giữ 0.7.6.
6. **Contract support** (`role=support`) là contract cần cho kịch bản nhưng không phải mẫu: `VaultLender`, `SelfiePool`, `FreeRiderNFT`. Chúng có nhãn nhưng không được đếm là mẫu.

## 5. Chia dev / heldout

- `dev` dùng cho RQ1 và RQ2: các cặp Vuln/Fixed từ DeFiVulnLabs và mẫu tự thiết kế.
- `heldout` dùng cho RQ3: chỉ bản lỗi, **chỉ lấy từ DVDF**.

Hai nguồn tách biệt để công cụ được phát triển trên dev không "thuộc bài" heldout.

Chống rò rỉ:
- **Loại ở dev** ví dụ cùng gốc lỗi với một mẫu heldout: `UnsafeCall` ↔ `truster`.
- **Loại ở heldout** ví dụ cùng gốc lỗi với một mẫu dev: `naive-receiver` ↔ `composability/Leverage`.
- Kiểm tra tự động K9:
  - không file dev nào trùng sha256 với file heldout;
  - không cặp dev–heldout nào giống nhau quá 90% (difflib);
  - mã trong `core/` không được nhắc tên file heldout.

## 6. Gán nhãn (`labels.csv`)

Cột: `file, group, rq1_classes, vulnerable, vuln_function, description, source, split, role`.

- **`vulnerable = 1`** khi tồn tại chuỗi giao dịch của một tài khoản **không đặc quyền** làm kẻ tấn công có lãi hoặc phá bất biến ghi trong `description`, và test `test_exploit_vuln` chứng minh điều đó. Bản `Fixed_` có `vulnerable = 0` khi chính kịch bản đó thất bại (test `test_exploit_fixed`).
- **`vuln_function`** là hàm chứa dòng `LỖI CỐ Ý`. Nếu dấu nằm trong NatSpec (`///`) thì lấy hàm ngay sau.
  - Ngoại lệ: `inflation/Vuln_Vault.vy` có hai dấu, chọn `deposit` (hàm thiếu `assert shares > 0`).
  - Heldout không có dấu nên ghi tay là hàm chứa gốc lỗi.
- **`rq1_classes`** là đa nhãn, ngăn bằng `;`. Gán mọi lớp mà gốc lỗi thuộc về theo luật dưới đây (lớp đầu là lớp chính):

| Lớp | Gán khi gốc lỗi là… | Ví dụ |
|---|---|---|
| `ngon_ngu_evm` | Thiếu kiểm soát truy cập; gọi ngoài không kiểm tra kết quả; reentrancy cổ điển; ngữ nghĩa EVM (`msg.value` trong vòng lặp, giá trị mặc định 0) | Treasury, Exchange, Bank, Marketplace |
| `trang_thai` | Thứ tự đọc/ghi trạng thái sai; trạng thái cũ còn sót; bất biến trạng thái bị phá từ bên ngoài | SelfTransferBank, Escrow, UnstoppableVault |
| `so_hoc` | Tràn số, ép kiểu, làm tròn, tỷ giá share | TimeLock, CreditLine, RoundingVault, Vault |
| `lien_contract` | Contract khác đọc hoặc dùng trạng thái sai của contract này | EthVault (+VaultLender), Leverage |
| `nguon_gia` | Giá lấy từ nguồn thao túng được hoặc không kiểm tra độ mới | SpotLending, FeedLending, PuppetPool |
| `kinh_te` | Kẻ tấn công lợi dụng vốn lớn tạm thời, thứ tự giao dịch hoặc ưu đãi kinh tế | RewardPool, Zapper, Vault |
| `lap_ghep` | Lỗi chỉ xuất hiện khi ghép với giao thức hay token khác (flash loan, AMM, token không chuẩn, callback) | FeeVault, Leverage, TokenVault |
| `quan_tri` | Quy trình bỏ phiếu, đề xuất hoặc timelock bị vượt qua | Governor, Council, SimpleGovernance |

- **`source`** có dạng `<source_id>:<path>` hoặc `designed`. Chi tiết port nằm ở dòng catalog tương ứng.
- **`description`** mô tả gốc lỗi và **bất biến bị phá**. Bản Fixed ghi "bản đã sửa: …".

## 7. Kiểm chứng nhãn bằng test tấn công

Mỗi cặp có một file `tests/{dataset|heldout}/<nhóm>/test_<tên_snake>_<vy|sol>.py`. Đường dẫn suy ra từ khoá cặp.
Contract tấn công nằm ở `tests/{dataset|heldout}/attackers/`.

| Test | Yêu cầu | Áp dụng |
|---|---|---|
| `test_normal_usage[<Tên contract>]` | Luồng dùng bình thường đúng trên **cả hai** bản (bản sửa không làm hỏng chức năng) | dev, heldout |
| `test_exploit_vuln` | Kịch bản tấn công thành công trên bản lỗi (có lãi / phá bất biến) | dev, heldout |
| `test_exploit_fixed` | Cùng kịch bản thất bại trên bản sửa (revert hoặc không có lãi) | dev |

`validate --run-tests` chạy pytest với `--junitxml` rồi ánh xạ từng test về nhãn.
Một nhãn được coi là **đã kiểm chứng** khi mọi test bắt buộc của nó có mặt và pass.

## 8. Kiểm định tự động (`validate`)

| Mã | Kiểm tra |
|---|---|
| K1 | Lược đồ `labels.csv`: đủ cột; `group` là thư mục đầu của `file`; lớp ∈ 8 lớp RQ1; `vulnerable`/`split`/`role` hợp lệ; file tồn tại |
| K2 | Mọi file `.vy`/`.sol` trong `dev/` và `heldout/` đều có nhãn |
| K3 | Ở dev, mỗi `Vuln_` có `Fixed_` cùng ngôn ngữ; nhãn hai bản nhất quán (cùng lớp, `vulnerable` 1/0) |
| K4 | Biên dịch được, kể cả `common/`; ghi lại phiên bản compiler |
| K5 | Vuln và Fixed cùng tập chữ ký hàm + constructor |
| K6 | Fixed có `# FIX:` / `// FIX:`; cảnh báo nếu hai bản khác nhau quá 15 dòng mã |
| K7 | `vuln_function` có trong mã nguồn khi `vulnerable=1`, và rỗng khi `vulnerable=0` |
| K8 | Catalog đầy đủ và khớp nhãn (mục 3) |
| K9 | Không rò rỉ dev ↔ heldout (mục 5) |
| K10 | Không còn `TODO` / `NotImplementedError` trong dataset và test |
| K11 | Có file test; với `--run-tests`: các test bắt buộc pass (mục 7) |

Kết quả nằm ở `reports/validation.md` (dạng đọc) và `reports/validation.json` (dạng máy đọc). Các bước đầu được kiểm thử bằng `tests/test_datapipe.py`: mỗi kiểm tra có một ca đúng và một ca sai trên dataset thu nhỏ.

## 9. Độ phủ (`coverage`)

Bảng lớp × split × ngôn ngữ × có/không lỗi được ghi ở `reports/coverage.md`.
Ngưỡng: mỗi lớp cần **≥ 2 mẫu có lỗi trong dev**; thiếu thì có cảnh báo.

Hiện trạng:
- dev có 20 cặp (14 Vyper, 6 Solidity); heldout có 6 mẫu có lỗi (3 Vyper, 3 Solidity).
- Cả 8 lớp đều đạt ngưỡng.

## 10. Đóng băng (`freeze`) và dùng dataset

`freeze` chỉ chạy khi kiểm định không có lỗi và mọi nhãn đã kiểm chứng. Nó ghi `manifest.json` gồm:
- sha256 của mọi file ảnh hưởng tới nhãn: contract, `labels.csv`, catalog, `sources.json`, `tests/conftest.py`, test và attacker; trước khi băm, CRLF được chuẩn hoá thành LF để cùng dữ liệu cho cùng hash trên Windows và Unix;
- thông tin từng mẫu: ngôn ngữ, compiler, chữ ký hàm, lớp, đã kiểm chứng hay chưa;
- `dataset_version` = 12 ký tự đầu sha256 của danh sách hash.

Manifest không chứa thời điểm tạo, nên cùng dữ liệu luôn cho cùng manifest. Chỉ khác kiểu xuống dòng LF/CRLF không được tính là sửa nội dung.

RQ1–RQ3 gọi `Dataset().check_ready()` trước khi chạy. Nếu có file bị sửa, thêm hay mất so với manifest thì hàm này báo `DatasetNotReady`.
Kết quả của RQ nên ghi kèm `dataset_version`.

## 11. Thêm một mẫu mới

1. Thêm dòng catalog: `fetch` + `screen` nếu từ nguồn upstream, hoặc dòng `designed`. Đánh giá C1–C4, `decision`, `reason`.
2. Viết `Vuln_X` (và `Fixed_X` ở dev) theo mục 4; ghi `dataset_file`, `port_kind`, `port_notes` vào catalog.
3. Viết file test theo mục 7 (và attacker nếu cần).
4. Thêm nhãn theo mục 6.
5. Chạy `python -m core.datapipe all`. Kết quả phải là 0 lỗi, mọi nhãn kiểm chứng, và có `dataset_version` mới.

## 12. Nhật ký quyết định

| Quyết định | Lý do |
|---|---|
| Dev lấy từ DeFiVulnLabs, heldout lấy từ DVDF | Hai nguồn tách biệt, tránh rò rỉ; DVDF là bộ thử thách kinh tế và liên contract, đúng mục tiêu RQ3 |
| Mở rộng từ 6 lên 20 cặp dev | Mỗi lớp RQ1 cần ≥ 2 mẫu có lỗi thì mới so sánh được tĩnh và động theo lớp |
| `Divmultiply` gộp vào `Precision-loss` | Cùng cơ chế làm tròn |
| `Flashloan-flaw` → `composability/Leverage` (không dùng cho nhóm `flashloan`) | Gốc lỗi là callback không kiểm tra initiator, tức lỗi ghép nối; nhóm `flashloan` được thiết kế riêng thành lỗi kinh tế thuần (`RewardPool`) |
| Loại `UnsafeCall` (dev) và `naive-receiver` (heldout) | Mỗi cái trùng gốc lỗi với một mẫu ở split kia |
| Governance (`Governor`, `Council`) tự thiết kế | Nguồn dev không có mẫu governance tự chứa; cơ chế khác `selfie` ở heldout |
| `unchecked/Exchange` tự thiết kế bằng Vyper | `raw_call(revert_on_failure=False)` là cách unchecked call riêng của Vyper |
| `Oracle-stale`, `Returnvalue`, `Slippage-deadline`, `ReadOnlyReentrancy` cần fork nhưng vẫn chọn | Gốc lỗi không phụ thuộc mạng chính; thay bằng hạ tầng `common/` thì vẫn tự chứa (C2 đánh giá sau khi port) |
| `unstoppable`: phí chuyển cho `feeRecipient` | Giữ đúng bản gốc; nếu giữ phí trong vault thì chính khoản vay hợp lệ đầu tiên đã phá bất biến |
| `unstoppable` có lớp `trang_thai;so_hoc` | Gốc lỗi là phép so bằng nhau chặt giữa sổ cổ phần và số dư thực, tức bất biến trạng thái bị phá từ bên ngoài |
| `free-rider` bỏ flash swap | Kẻ tấn công có sẵn 15 ETH; flash swap chỉ là cách huy động vốn, không phải gốc lỗi |
| Xoá `sha3_trace`/`sstore_trace` của boa đầu mỗi test | Dấu vết tích luỹ qua nhiều test làm boa giải mã nhầm khoá mapping khi dựng thông báo revert (lỗi của titanoboa, không phải của contract) |

## 13. Hạn chế

- Mẫu là contract tối giản, nhỏ hơn giao thức thật nhiều; kết quả RQ phản ánh khả năng trên ví dụ có kiểm soát.
- Một người gán nhãn; luật xếp lớp ở mục 6 giúp nhất quán nhưng vẫn có phần chủ quan khi một lỗi thuộc nhiều lớp.
- 4 cặp tự thiết kế có thể mang thiên kiến của người viết. Chúng được ghi rõ `designed` để tách ra khi phân tích.
- Heldout ít (6 mẫu): đủ để minh hoạ RQ3, chưa đủ để rút kết luận thống kê.
