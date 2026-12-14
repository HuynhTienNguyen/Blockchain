# Kế hoạch kiểm định và chốt sáu mẫu heldout cho RQ3

## Mục tiêu

Xác nhận rằng sáu mẫu trong `dataset/heldout/` có nguồn gốc, nhãn và bằng chứng khai thác đáng tin; mỗi mẫu chạy được trên môi trường hiện tại; và tập đánh giá được đóng băng **trước** khi chạy pipeline hybrid của RQ2. Đây là kế hoạch kiểm định dataset và ground truth, chưa phải kế hoạch tạo harness, sinh PoC hay đo hiệu quả công cụ.

**Đơn vị đánh giá:** sáu contract `role=sample`, `split=heldout`, `vulnerable=1` trong `dataset/labels.csv`. `selfie/SelfiePool.vy` và `freerider/FreeRiderNFT.sol` là contract phụ trợ, phải kiểm định nhưng không tính thành mẫu thứ bảy hoặc thứ tám. Heldout hiện không có bản `Fixed_`.

## Hiện trạng và điều kiện bắt đầu

- Nguồn heldout là Damn Vulnerable DeFi v4 tại commit ghim trong `dataset/sources.json`; quá trình chọn và port được mô tả trong `dataset/METHODS.md` và `dataset/catalog/candidates.csv`.
- `dataset/manifest.json` hiện ghi `dataset_version` là `1d836989070a`. Giá trị này chỉ dùng làm mốc đối chiếu; sau mọi thay đổi hợp lệ phải ghi lại phiên bản mới.
- **Cập nhật sau khi thực hiện:** báo cáo cũ từng không đạt vì môi trường thiếu `boa` và `solcx`. Kết quả kiểm định và phiên bản dataset mới được ghi tại [PHASE1_HELDOUT_INVENTORY.md](PHASE1_HELDOUT_INVENTORY.md); đọc biên bản đó để biết trạng thái hiện hành.
- Cần Python 3.12, dependencies trong `requirements.txt`, solc qua `core.compiler install`, rồi chạy kiểm định bằng đúng Python trong `.venv`. Trên PowerShell dùng `.venv\Scripts\python.exe`; không dùng `source` hoặc đường dẫn `.venv/bin/`.

## Bảng kiểm chứng phải chốt cho từng mẫu

Các điều kiện dưới đây được rút từ `labels.csv` và `tests/heldout/`. Đây là **ground truth dành cho người chấm sau khi công cụ chạy**, không được chuyển thành seed, chuỗi giao dịch mẫu, detector, hint hay harness của RQ2/RQ3.

| Mẫu | Nhãn RQ1 hiện tại | Chứng cứ khai thác cần xác nhận | Điều kiện sử dụng bình thường cần giữ |
|---|---|---|---|
| `puppet/Vuln_PuppetPool.vy` | `nguon_gia;kinh_te` | Thao túng giá spot ở AMM làm yêu cầu thế chấp giảm; kẻ tấn công vay được toàn bộ token trong lending pool với vốn thế chấp thấp bất thường. Kiểm tra cả giá trước/sau, lượng thế chấp yêu cầu và số dư pool sau cùng. | Ở giá không bị thao túng, vay thiếu thế chấp phải revert; vay đủ thế chấp hoạt động. |
| `selfie/Vuln_SimpleGovernance.vy` | `quan_tri;kinh_te;lap_ghep` | Sức phiếu tạm thời từ flash loan đủ để xếp hàng hành động; khoản vay được trả; sau timelock hành động rút sạch pool thực thi và tài sản về kẻ tấn công. Kiểm tra cả việc trả khoản vay và mốc thời gian. | Người không đủ phiếu không xếp hàng được; gọi thẳng pool bị chặn; hành động hợp lệ chỉ thực thi sau timelock. |
| `sideentrance/Vuln_SideEntrancePool.sol` | `lap_ghep;trang_thai` | Kẻ tấn công đưa tiền vay trở lại pool qua `deposit`, khiến kiểm tra hoàn trả đi qua nhưng vẫn có quyền `withdraw` số tiền đó; pool mất tiền và kẻ tấn công tăng số dư ETH tương ứng. | Người gửi tiền hợp lệ rút được vốn; lời gọi flash loan từ EOA không có callback phải revert. |
| `truster/Vuln_TrusterPool.sol` | `ngon_ngu_evm;lap_ghep` | Lời gọi tùy ý trong `flashLoan` cấp quyền `approve` bằng danh tính pool; sau đó kẻ tấn công chuyển token từ pool về mình. Kiểm tra allowance, số dư pool và số dư attacker. | Khoản vay không hoàn trả phải revert; lời gọi đọc qua flash loan 0 token không làm thay đổi số dư. |
| `unstoppable/Vuln_UnstoppableVault.vy` | `trang_thai;so_hoc` | Chuyển token trực tiếp làm số dư thực lệch sổ cổ phần; sau đó khoản flash loan **hợp lệ** của borrower trung thực bị revert. Đây là DoS/bất biến trạng thái bị phá, không yêu cầu attacker có lãi. | Trước khi bị can thiệp, flash loan đúng phí chạy được liên tiếp; trả thiếu phí phải revert; người gửi rút được vốn. |
| `freerider/Vuln_Marketplace.sol` | `ngon_ngu_evm;trang_thai;kinh_te` | Một lời gọi mua nhiều NFT chỉ trả giá của một món nhưng nhận đủ sáu NFT và nhận tiền từ market. Kiểm tra quyền sở hữu NFT, số ETH attacker nhận và số dư market. | Người không sở hữu không rao bán được; thanh toán thiếu cho một món phải revert; mua đúng giá một món thành công. |

`vuln_function` trong nhãn là vị trí gốc lỗi để kiểm tra khả năng định vị, **không** thay cho điều kiện hậu quả ở bảng trên. Một PoC chạm đúng hàm nhưng không phá bất biến không được tính là xác nhận lỗi. Một sample có nhiều nhãn được đếm một lần trong tổng `/6`, dù có thể xuất hiện ở nhiều hàng phân tích theo lớp.

## Các phase thực hiện

### Phase 1 — Kiểm kê và đối chiếu nguồn

**Việc làm**

1. Trích đúng sáu dòng `role=sample` của split heldout trong `labels.csv`, kiểm tra đường dẫn file, `source`, `rq1_classes`, `vuln_function`, `description` và ngôn ngữ.
2. Đối chiếu mỗi file với một dòng `catalog/candidates.csv`: commit nguồn, ví dụ gốc, `decision=heldout`, `port_kind`, `port_notes` và lý do chọn. Kiểm tra hai contract support có nhãn/nguồn riêng nhưng không được cộng vào mẫu số.
3. Đối chiếu phần lõi lỗi sau khi port với mô tả gốc: nếu logic đã đổi, ghi rõ khác biệt và ảnh hưởng đến tính đại diện. Mã upstream chỉ cần tải theo commit ghim khi cần kiểm tra nguồn; không lấy thêm ví dụ vào heldout trong bước này.
4. Soát nguy cơ rò rỉ với dev: cùng cơ chế, mã gần trùng, tên mẫu hoặc dữ liệu đáp án xuất hiện trong `core/`. Kiểm tra K9 của datapipe và ghi ngoại lệ nếu có.

**Deliverable:** bảng kiểm kê `sample_id → nguồn → commit → port → nhãn → test → support`; nhật ký các chênh lệch cần xử lý.

**Acceptance criteria:** sáu sample và hai support được nhận diện đúng; mỗi file có nhãn và dòng catalog tương ứng; không có sai khác nguồn/port chưa giải thích; không thấy rò rỉ dev–heldout theo K9.

### Phase 2 — Rà soát nhãn và tiêu chí xác nhận

**Việc làm**

1. Với từng mẫu, đối chiếu `rq1_classes` và `vuln_function` với mã nguồn, quy tắc gán nhãn trong `dataset/METHODS.md` và hành vi trong test. Không thêm nhãn chỉ vì contract gọi sang contract khác: `lien_contract` phải thỏa đúng định nghĩa gốc lỗi của dataset.
2. Chốt riêng hai loại bằng chứng: **khả năng khai thác** (điều kiện ban đầu, người gọi không đặc quyền, chuỗi giao dịch) và **hậu quả** (tài sản chuyển, bất biến bị phá hoặc dịch vụ ngừng hoạt động). Ghi rõ điều kiện âm để loại lợi nhuận hợp lệ hoặc revert không liên quan.
3. Rà soát test `test_normal_usage` và `test_exploit_vuln` cho cả sáu mẫu: assertion phải kiểm tra hậu quả cuối, không chỉ “không revert”; test DoS `unstoppable` phải chứng minh cùng thao tác hợp lệ chạy trước khi bị can thiệp và hỏng sau đó.
4. Đóng băng bảng tiêu chí xác nhận **trước** khi xem phát hiện của hybrid. Nếu phát hiện cho thấy nhãn sai, ghi issue và sửa dataset có version mới; không âm thầm đổi tiêu chí chấm trên cùng lần chạy.

**Deliverable:** bảng ground truth được chốt, gồm `sample_id`, lớp lỗi, hàm gốc, setup, hành vi hợp lệ, điều kiện khai thác, hậu quả, điều kiện bác bỏ và đường dẫn test xác nhận.

**Acceptance criteria:** mỗi mẫu có ít nhất một test bình thường và một test khai thác; nhãn đa lớp có giải thích; điều kiện xác nhận đủ cụ thể để chấm một PoC mới mà không cần nhìn tên hàm đơn thuần.

### Phase 3 — Khôi phục môi trường và chạy kiểm định

**Việc làm**

1. Hoàn tất Python 3.12 và dependency/solc theo README, kiểm tra phiên bản bằng `.venv\Scripts\python.exe --version` và lệnh kiểm tra compiler. Không dùng Python 3.10 mặc định.
2. Chạy lần lượt:

   ```powershell
   .\.venv\Scripts\python.exe -m core.datapipe check
   .\.venv\Scripts\python.exe -m pytest -q tests/heldout
   .\.venv\Scripts\python.exe -m core.datapipe validate --run-tests
   .\.venv\Scripts\python.exe -m core.datapipe coverage
   ```

3. Đọc báo cáo kiểm định mới, phân biệt lỗi môi trường, lỗi biên dịch, test thất bại và nhãn sai. Không coi việc chỉ pass ba test Vyper là đã xác nhận cả sáu mẫu; ba sample Solidity cũng phải biên dịch và pass.
4. Nếu chỉ sửa môi trường, giữ nguyên dataset/manifest. Nếu sửa contract, test, nhãn hoặc catalog, chạy lại toàn bộ kiểm định và `freeze` sau khi đạt; ghi `dataset_version` mới và lý do đổi.

**Deliverable:** log lệnh và phiên bản công cụ; báo cáo validation/coverage đạt; danh sách lỗi còn mở hoặc biên bản không có lỗi.

**Acceptance criteria:** `check` đạt, K1–K11 không có lỗi, mọi test bắt buộc của sáu sample pass, cả contract support biên dịch được, validation ghi nhãn đã kiểm chứng. Nếu bất kỳ điều kiện nào chưa đạt, trạng thái là **chưa chốt**, không dùng tập này để kết luận RQ3.

### Phase 4 — Đóng băng và bàn giao cho đánh giá RQ3

**Việc làm**

1. Ghi `dataset_version`, commit Git, hash các file theo manifest, compiler versions, ngày chạy, sáu sample và hai support. Đánh dấu phiên bản ground truth dùng để chấm.
2. Tách vai trò dữ liệu: công cụ/harness chỉ nhận ABI, bytecode, trạng thái khởi tạo và contract phụ; nhãn, mô tả lỗi và test khai thác chỉ được đọc ở bước chấm **sau** khi engine đã xuất candidate/PoC. Lưu kiểm tra này như điều kiện review của RQ3.
3. Chốt các giới hạn: heldout có sáu bản lỗi, không có bản an toàn để đo false-positive rate; hiện có **0 mẫu mang nhãn `lien_contract`**, nên không đo được recall riêng cho nhóm liên contract; mẫu đã port/tối giản không đại diện đầy đủ cho giao thức DeFi triển khai thật.
4. Nếu yêu cầu nghiên cứu bắt buộc đo lỗ hổng liên contract hoặc FP, quyết định bổ sung mẫu **trước** lần chạy chính, kiểm định nguồn/nhãn/test theo đúng Phase 1–3 và đóng băng phiên bản dataset mới. Không sửa nhãn hiện tại để tạo độ phủ giả.

**Deliverable:** bản ghi “heldout frozen” với phiên bản dataset, commit, bảng ground truth, kết quả test và giới hạn nghiên cứu; đầu vào danh sách mẫu cho runner RQ3.

**Acceptance criteria:** một người khác có thể checkout đúng commit, cài đúng phiên bản, chạy lại kiểm định và nhận cùng số mẫu/nhãn/kết quả test; người làm RQ2 không cần đọc ground truth heldout để tích hợp engine.

## Thứ tự triển khai ngắn gọn

`Kiểm kê nguồn → rà soát nhãn và bất biến → sửa môi trường → chạy K1–K11 và tests/heldout → đóng băng manifest/commit → bàn giao danh sách sample cho runner RQ3`.

Không tuyên bố “sáu mẫu đã được xác nhận” cho đến khi môi trường Python 3.12 hoạt động và kiểm định mới đạt. Báo cáo validation đang có cần được tạo lại bằng môi trường đúng trước khi sử dụng làm chứng cứ.
