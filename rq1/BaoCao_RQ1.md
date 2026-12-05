# Báo cáo RQ1: Phân tích tĩnh và phân tích động bổ sung cho nhau như thế nào?

> **Câu hỏi 01.** Phân tích tĩnh và phân tích động có khả năng phát hiện những nhóm lỗ hổng smart contract DeFi nào, và sự kết hợp của chúng cải thiện độ bao phủ cũng như giảm cảnh báo sai ra sao?

Số liệu trong báo cáo lấy từ `rq1/results/`. Lần chạy dùng `dataset_version 1d836989070a`, 40 contract của `dataset/dev`, 5 seed × 3.000 chuỗi giao dịch mỗi contract. Cách chạy lại có ở [mục 2.5](#25-tái-lập).

## Tóm tắt câu trả lời

- **Phân tích tĩnh phủ rộng nhưng báo nhầm nhiều.**
  - Có cảnh báo trên 19/20 bản lỗi, chỉ trượt Council: lỗi logic kiểu "giá trị mặc định 0 lọt qua kiểm tra thời gian".
  - Nhưng cũng báo trên 11/20 bản đã sửa (precision 0,63).
  - Cảnh báo nhầm đến từ hai nguồn: detector độ tin cậy thấp quá nhạy, và mẫu cú pháp không thấy được phần đã sửa (một `require` chặn tràn số, một vòng lặp dọn mapping).
  - Chỉ giữ cảnh báo từ mức medium trở lên thì còn 2 báo nhầm và 16/20 báo đúng.
- **Phân tích động gần như không báo nhầm nhưng phủ hẹp.**
  - Fuzzer có agent tấn công và oracle chung tìm ra khai thác cụ thể cho 12/20 bản lỗi, chỉ báo nhầm 1/20 (precision 0,92).
  - Nó mạnh ở các lỗi có **hậu quả tiền bạc thấy được** qua chuỗi ngắn: access control, unchecked call, reentrancy trong một contract, composability/callback, chia thưởng tức thời bằng vay chớp nhoáng, kẹp lệnh (sandwich).
  - Nó yếu ở lỗi cần chuỗi sâu và giá trị khớp chính xác (thao túng giá spot, reentrancy xuyên contract, struct chứa mapping, lạm phát cổ phần), lỗi cần nhiều block (governance bỏ phiếu) và lỗi không làm ai mất tiền (khoá thời gian bị tràn số).
- **Hai phía bổ sung cho nhau.**
  - 11 bản lỗi cả hai cùng bắt, 8 bản chỉ tĩnh bắt, 1 bản chỉ động bắt (Council), không bản nào bị cả hai bỏ sót.
  - S∪D phủ **20/20**, nhưng cộng dồn báo nhầm (12/20).
  - S∩D **không còn báo nhầm nào** (0/20, precision 1,0), nhưng chỉ giữ được 11/20.
- **Kết hợp tốt nhất là phân tầng.**
  - Báo ngay cảnh báo tĩnh từ mức medium trở lên.
  - Cảnh báo tĩnh mức low chỉ báo khi động xác nhận.
  - Mọi khai thác do động tìm ra đều báo, vì có chuỗi giao dịch làm bằng chứng.
  - Cấu hình này (S≥med∪D) cho **19/20 báo đúng, 3/20 báo nhầm, F1 0,905**, cao nhất trong mọi cấu hình. Nó vượt tĩnh đơn lẻ (F1 0,760) và động đơn lẻ (F1 0,727).

## 1. Cách trả lời câu hỏi

Câu hỏi được tách thành ba ý đo được:

1. **Mỗi phía phát hiện được nhóm lỗi nào.** Đo độ phủ (recall) trên các bản `Vuln_` theo từng lớp trong 8 lớp của đề.
2. **Mỗi phía báo nhầm bao nhiêu.** Mỗi bản `Vuln_` có một bản `Fixed_` cùng chức năng, đã sửa đúng lỗi đó, nên mọi cảnh báo trên bản `Fixed_` đều là báo nhầm.
3. **Kết hợp thay đổi hai con số trên ra sao.** So 4 cách kết hợp: hợp, giao, và hai biến thể theo độ tin cậy của cảnh báo tĩnh.

## 2. Thiết lập thí nghiệm

```mermaid
flowchart LR
    DS[dataset/dev<br/>20 cặp Vuln/Fixed<br/>14 .vy + 6 .sol] --> ST[Phân tích tĩnh<br/>AST → dữ kiện → 15 detector]
    DS --> HN[Harness triển khai<br/>+ nạn nhân + vốn kẻ tấn công]
    HN --> FZ[Fuzzer chuỗi giao dịch<br/>+ AttackerAgent<br/>oracle O1/O2, 5 seed]
    ST --> RS[(results/raw/static)]
    FZ --> RD[(results/raw/dynamic)]
    RS --> AN[analyze_rq1.py<br/>so với labels.csv]
    RD --> AN
    AN --> OUT[per_sample / per_class / summary.csv<br/>+ 3 biểu đồ]
```

### 2.1 Dữ liệu

- **Mẫu:** 20 cặp `Vuln_`/`Fixed_` trong `dataset/dev`, tổng 40 contract (28 Vyper, 12 Solidity). Contract phụ trợ (`role=support`, ví dụ `VaultLender`) không tính.
- **Nhãn:** lấy từ `labels.csv`. Một mẫu có thể thuộc nhiều lớp, ví dụ `Vuln_Leverage` thuộc composability, liên contract và EVM. Số bản lỗi theo lớp: EVM/ngôn ngữ 7, trạng thái 5, số học 6, liên contract 2, oracle 2, kinh tế 4, composability 5, governance 2.
- **Kiểm chứng nhãn:** mọi nhãn đã được xác nhận bằng test tấn công viết tay, nên đáp án đáng tin.
- **Phạm vi:** chỉ chạy trên dev. Tập heldout dành cho câu hỏi 3 (khả năng tổng quát hoá) và không được dùng khi thiết kế detector hay fuzzer.

### 2.2 Phân tích tĩnh (`core/static/`)

Phân tích tĩnh làm theo hướng của Slither và Securify:

1. **Rút trích dữ kiện ngữ nghĩa.** Đọc AST của trình biên dịch (Vyper 0.4.3 annotated AST, solc compact AST) và rút ra dữ kiện cho từng hàm: biến trạng thái được ghi (kèm phép toán `=`, `+=`, `-=`, `delete`); lời gọi ra ngoài (có gửi ETH không, cấp thấp không, kết quả có được kiểm tra không); điều kiện trên `msg.sender`; phép toán số học (chia, ép kiểu thu hẹp, `unchecked`, solc < 0.8); giá trị suy ra từ tham số. Mỗi câu lệnh có số thứ tự, nên biết được "gọi ra ngoài trước khi ghi trạng thái". Hàm internal và modifier được trải phẳng vào hàm gọi.
2. **Chạy 15 detector theo mẫu trên dữ kiện đó.** Mỗi detector gán cảnh báo vào một lớp RQ1 kèm độ tin cậy:

| Detector | Lớp | Tin cậy | Ý chính |
|---|---|---|---|
| missing_access_control | EVM | high | entrypoint ghi biến đặc quyền (biến được so với `msg.sender` ở hàm khác) mà không kiểm tra người gọi |
| unchecked_call | EVM | high | lời gọi cấp thấp mà kết quả không được kiểm tra |
| reentrancy_cei | EVM / liên contract | high / low | gửi ETH hoặc gọi ra ngoài trước khi ghi trạng thái; có `@nonreentrant` thì hạ xuống low (vẫn có thể bị gọi lại xuyên contract) |
| spot_price_oracle | oracle | medium | giá lấy từ reserve / `getSpotPrice` / `getAmountOut` rồi dùng trong phép chia |
| stale_oracle | oracle | medium | gọi `latestRoundData` mà không đọc `block.timestamp` |
| balance_as_accounting | số học | medium | `balanceOf(self)` dùng trong quy đổi cổ phần |
| rounding_down_debit | số học | medium | kết quả chia làm tròn xuống được trừ vào số dư người dùng |
| integer_overflow | số học | medium / low | phép toán không kiểm tra (solc < 0.8 thì medium; `unchecked` hoặc `unsafe_*` thì low) |
| unsafe_downcast | số học | medium | ép kiểu `uintN` với N < 256 |
| instant_share_payout | kinh tế | medium | chi thưởng theo tỉ lệ số dư tức thời, không phụ thuộc thời gian |
| missing_slippage | kinh tế | high | gọi `swap` với `minOut` là hằng 0 |
| fee_on_transfer_credit | composability | low | `transferFrom(..., self, x)` rồi ghi có đúng `x`, không đo chênh lệch số dư |
| unprotected_payout | composability | medium | callback không kiểm tra người gọi, chuyển token tới địa chỉ / số lượng lấy từ calldata |
| mapping_struct_delete | trạng thái | medium | `delete` một struct có chứa mapping |
| movable_vote_weight | governance | medium | sức phiếu bằng số dư gửi hiện tại, trong khi rút ra được ngay |

### 2.3 Phân tích động (`core/dynamic/`)

Đây là fuzzer chuỗi giao dịch, không biết gì về lỗi cụ thể. Theo lựa chọn đã thống nhất, nó có agent tấn công và dùng oracle chung.

- **Harness (`harnesses.py`)** chỉ mô tả cách triển khai, giống file cấu hình của Echidna: tham số constructor, ai nạp thanh khoản, người dùng bình thường (nạn nhân) gửi gì, nạn nhân có thể làm gì trong lúc fuzz, và thủ tục rút ra cuối cùng (`victim_exit`). Bản Vuln và bản Fixed dùng chung một harness.
- **Ba tài khoản của kẻ tấn công:**
  - `attacker`: EOA có 1.000.000 USDC + 1.000 ETH, đã approve sẵn.
  - `sybil`: EOA trống, chưa approve gì.
  - `agent`: contract `AttackerAgent.vy`. Agent gọi lại một hàm khi nhận ETH (reentrancy), làm người vay chớp nhoáng và chạy 1–3 lời gọi trong callback, hoặc gọi nhân danh chính nó.
- **Hành động:**
  - gọi mọi hàm không-view của contract đích, contract phụ và flash lender;
  - gọi có reentry;
  - vay chớp nhoáng;
  - swap trên AMM;
  - chuyển hoặc tặng token/ETH;
  - sybil approve;
  - tua thời gian;
  - sự kiện "oracle ngừng cập nhật rồi giá sập" (chỉ ở môi trường có price feed);
  - thao tác của nạn nhân.
- **Giá trị tham số:** từ điển hằng số (0, 1, 1e18, 2^64, MAX…), số dư của bên gọi, kết quả các hàm view của contract đích (ví dụ `maxBorrow(self)`) và số lượng vừa dùng ở bước trước.
- **Corpus:** chuỗi nào mở độ phủ mới thì được giữ lại để đột biến (chèn, xoá, thay, đổi tham số, ghép, nhân đôi bước). Độ phủ tính theo (hàm, người gọi, thành công) và cặp (hàm trước → hàm sau). Chuỗi làm tăng lãi hoặc thiệt hại cũng được giữ. Khi tìm ra khai thác, chuỗi được rút gọn như *shrinking* của Echidna.
- **Oracle chung:**
  - **O1 – kẻ tấn công có lãi trong cùng một block.** Lãi là tổng giá trị ba tài khoản tăng, tính theo giá tham chiếu ở cuối chuỗi. Không tính lãi khi chuỗi có tua thời gian, vì đó có thể là lợi suất hợp lệ (staking, thưởng). Lãi loại này được ghi riêng là `o1_time`.
  - **O2 – nạn nhân mất tiền.** Nạn nhân làm thủ tục rút ra mà thu về dưới 95% giá trị ví ban đầu: bị lấy tiền hoặc tiền bị kẹt.
- **Ngân sách:** 3.000 chuỗi (tối đa 10 hành động mỗi chuỗi) cho mỗi seed, 5 seed. Fuzzer dừng ở khai thác đầu tiên.

### 2.4 Cấu hình so sánh và chỉ số

| Cấu hình | Contract bị coi là "có lỗi" khi |
|---|---|
| **S** | có ≥ 1 cảnh báo tĩnh (mọi độ tin cậy) |
| **S≥med** | có ≥ 1 cảnh báo tĩnh mức medium hoặc high |
| **D** | fuzzer tìm ra khai thác ở đa số seed (≥ 3/5) |
| **S∪D**, **S≥med∪D** | một trong hai phía báo |
| **S∩D**, **S≥med∩D** | cả hai phía cùng báo (cảnh báo tĩnh được động xác nhận) |

Các chỉ số:

- **Độ phủ:** recall trên 20 bản Vuln.
- **Báo nhầm:** FP trên 20 bản Fixed.
- **Precision, F1.**
- **Khớp hàm lỗi:** cảnh báo hoặc chuỗi khai thác có chạm đúng cột `vuln_function` hay không.
- Kết quả được tách theo lớp và theo ngôn ngữ.

### 2.5 Tái lập

```bash
python rq1/run_rq1.py       # ~35 phút, 2 tiến trình
python rq1/analyze_rq1.py   # CSV + 3 biểu đồ
```

Đã kiểm tra:

- Toàn bộ test (206) đều pass, trong đó `tests/test_static.py` kiểm tra mỗi detector có một ca phải báo và một ca không được báo, còn `tests/test_dynamic.py` kiểm tra harness, agent, oracle và tính tái lập.
- `python -m core.datapipe check` khớp manifest.
- `python -m core.datapipe validate` đạt: `core/` không nhắc tên file heldout.
- Chạy lại hai contract với cùng seed cho 12/12 file kết quả thô giống hệt (trừ thời gian) và `per_sample.csv` giống hệt.
- Mọi chuỗi khai thác trong `raw/dynamic/*.json` được ghi lại bằng cách chạy lại chuỗi đã rút gọn, nên chạy lại được.

## 3. Kết quả

### 3.1 Tổng quan

| Cấu hình | TP | FN | FP | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| S (tĩnh, mọi mức) | 19 | 1 | 11 | 9 | 0,633 | 0,950 | 0,760 |
| S≥med (tĩnh, ≥ medium) | 16 | 4 | 2 | 18 | 0,889 | 0,800 | 0,842 |
| D (động) | 12 | 8 | 1 | 19 | 0,923 | 0,600 | 0,727 |
| S∪D | **20** | 0 | 12 | 8 | 0,625 | **1,000** | 0,769 |
| S∩D | 11 | 9 | **0** | 20 | **1,000** | 0,550 | 0,710 |
| **S≥med∪D** | 19 | 1 | 3 | 17 | 0,864 | 0,950 | **0,905** |
| S≥med∩D | 9 | 11 | 0 | 20 | 1,000 | 0,450 | 0,621 |

![Báo đúng và báo nhầm theo cấu hình](results/fig_false_positives.png)

### 3.2 Theo lớp lỗi

Độ phủ (%) trên các bản Vuln, kèm số báo nhầm trên các bản Fixed cùng lớp. "Tĩnh đúng lớp" là tỉ lệ bản Vuln có cảnh báo tĩnh gán **đúng** lớp đó.

| Lớp (số bản Vuln) | S | S≥med | Tĩnh đúng lớp | D | S∪D | S∩D | FP của S | FP của D |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EVM/ngôn ngữ (7) | 86 | 86 | 71 | **100** | 100 | 86 | 1 | 0 |
| Trạng thái (5) | 100 | 60 | 20 | 40 | 100 | 40 | 3 | 0 |
| Số học (6) | 100 | 67 | 83 | 50 | 100 | 50 | 5 | 0 |
| Liên contract (2) | 100 | 50 | 50 | 50 | 100 | 50 | 0 | 0 |
| Oracle (2) | 100 | 100 | 100 | **0** | 100 | 0 | 2 | 0 |
| Kinh tế (4) | 100 | 100 | 50 | 50 | 100 | 50 | 3 | 1 |
| Composability (5) | 100 | 80 | 80 | **100** | 100 | 100 | 2 | 1 |
| Governance (2) | 50 | 50 | 50 | 50 | **100** | 0 | 1 | 0 |

![Độ phủ theo lớp lỗi](results/fig_coverage_by_class.png)

### 3.3 Ai bắt được bản lỗi nào

![Biểu đồ Venn](results/fig_venn.png)

| Bản lỗi | Lớp | Cảnh báo tĩnh | Động (số seed tìm ra / 5) |
|---|---|---|---|
| Treasury (.vy, .sol) | EVM | missing_access_control (high) | 5, 5 |
| Exchange | EVM | unchecked_call (high) | 5 |
| TokenVault (.sol) | EVM, composability | unchecked_call (high) | 5 |
| Bank | EVM, trạng thái | reentrancy_cei (high) | 5 |
| Leverage | composability, liên contract, EVM | unprotected_payout (medium) | 5 |
| RoundingVault | số học | rounding_down_debit (medium) | 5 |
| RewardPool | kinh tế, composability | instant_share_payout (medium) | 4 |
| Zapper | kinh tế, composability | missing_slippage (high) | 4 |
| FeeVault | composability, số học | fee_on_transfer_credit (**low**) | 5 |
| SelfTransferBank (.sol) | trạng thái, số học | integer_overflow (**low**, khối `unchecked`) | 4 |
| *Chỉ tĩnh:* SpotLending | oracle, kinh tế | spot_price_oracle (medium) | 0 |
| *Chỉ tĩnh:* FeedLending | oracle | stale_oracle (medium) | 1 |
| *Chỉ tĩnh:* Vault | số học, kinh tế | balance_as_accounting (medium) | 0 |
| *Chỉ tĩnh:* CreditLine (.sol) | số học | unsafe_downcast (medium) | 0 |
| *Chỉ tĩnh:* TimeLock (.sol) | số học | integer_overflow (medium) | 0 |
| *Chỉ tĩnh:* Escrow (.sol) | trạng thái | mapping_struct_delete (medium) | 0 |
| *Chỉ tĩnh:* Governor | governance, trạng thái | movable_vote_weight (medium) | 0 |
| *Chỉ tĩnh:* EthVault | trạng thái, liên contract | reentrancy_cei (**low**, vì có `@nonreentrant`) | 0 |
| *Chỉ động:* Council | governance, EVM | — | 5 |

### 3.4 Theo ngôn ngữ

| | Vyper (14 cặp) | Solidity (6 cặp) |
|---|---|---|
| S: recall / precision | 0,93 / 0,68 | 1,00 / 0,55 |
| S≥med: recall / precision | 0,79 / **1,00** | 0,83 / 0,71 |
| D: recall / precision | 0,64 / 0,90 | 0,50 / 1,00 |
| S≥med∪D: recall / precision | 0,93 / 0,93 | 1,00 / 0,75 |

Cả hai phía hoạt động trên cả hai ngôn ngữ, vì dữ kiện tĩnh có cùng định dạng và động chạy trên cùng một EVM giả lập. Hai báo nhầm mức medium của tĩnh đều rơi vào Solidity (TimeLock, Escrow), giải thích ở mục 4.1. Với 6 cặp Solidity, mỗi mẫu chiếm gần 17 điểm phần trăm, nên chênh lệch giữa hai ngôn ngữ chưa đủ để kết luận.

### 3.5 Định vị hàm lỗi và chi phí

- **Khớp hàm lỗi:**
  - Tĩnh chỉ đúng hàm lỗi ở 18/20 bản Vuln. Không khớp: Council (không có cảnh báo) và Governor (cảnh báo nằm ở `vote`, nhãn là `withdraw`; hai hàm này cùng tạo nên lỗi).
  - Động: 12/12 chuỗi khai thác đều có gọi hàm lỗi.
- **Chi phí:**
  - Tĩnh mất trung bình 0,1 giây cho mỗi contract (tối đa 0,24 giây).
  - Động mất trung bình 13,9 giây cho mỗi seed trên bản Vuln (dừng sớm khi tìm ra, khoảng 6.900 giao dịch) và 26,9 giây trên bản Fixed (chạy hết ngân sách, khoảng 13.500 giao dịch).
  - Cả thí nghiệm chạy 35 phút với 2 tiến trình.
  - Động chậm hơn tĩnh khoảng 2 bậc độ lớn, nhưng mỗi kết quả của nó là một chuỗi giao dịch khai thác được.

## 4. Phân tích

### 4.1 Phân tích tĩnh: phát hiện được gì và vì sao báo nhầm

**Bắt được:** những lỗi có **dấu hiệu cú pháp/luồng dữ liệu cục bộ** trong một hàm:

- thứ tự gọi-trước-ghi (reentrancy);
- lời gọi không kiểm tra kết quả;
- ghi biến đặc quyền mà không kiểm tra người gọi;
- `minOut = 0`;
- ép kiểu thu hẹp;
- `latestRoundData` không kiểm tra thời gian.

Vì vậy tĩnh phủ được cả các lớp mà động bỏ sót, như oracle (2/2), CreditLine, Escrow, Vault. Lý do: tĩnh nhìn vào *khả năng* xảy ra lỗi, không cần dựng được trạng thái tấn công.

**Không bắt được** lỗi nằm ở **ngữ nghĩa giá trị**. Ở Council, `execute` có kiểm tra `block.timestamp >= p.eta`; về cú pháp đây là một kiểm tra hợp lệ. Lỗi chỉ lộ ra khi biết `eta = 0` với đề xuất chưa được queue. Không detector theo mẫu nào phân biệt được "kiểm tra đúng" với "kiểm tra đúng nhưng giá trị mặc định làm nó vô dụng".

**Báo nhầm (11/20 bản Fixed) có hai nguồn:**

1. **Detector mức low quá nhạy.** `fee_on_transfer_credit` báo trên 9 bản Vuln *và* 9 bản Fixed: mọi contract nhận token bằng `transferFrom` vào chính nó. Mẫu "ghi có đúng số lượng đã chuyển" có ở hầu hết vault, vì nó chỉ sai khi token thu phí. Detector này gần như không phân biệt được gì, nên mới để ở mức low. Bỏ các cảnh báo mức low (S≥med) loại được 9/11 báo nhầm, đổi lại mất 3 báo đúng: FeeVault, SelfTransferBank, EthVault.
2. **Mẫu cú pháp không thấy phần đã sửa.**
   - `Fixed_TimeLock` (solc 0.7) vẫn có phép cộng không kiểm tra, nhưng có `require(newLock >= lockTime[msg.sender])` chặn tràn số ngay sau đó.
   - `Fixed_Escrow` vẫn `delete` struct chứa mapping, nhưng đã dọn từng phần tử mapping trước.

   Muốn hiểu những phần sửa này cần suy luận về giá trị (khoảng giá trị, bất biến). Đây chính là khoảng cách giữa detector theo mẫu kiểu Slither và các kiểm chứng nặng hơn.

Ngoài ra, **"đúng lớp" thấp hơn nhiều so với "có cảnh báo"**: ở lớp trạng thái chỉ 20%. Một lỗi DeFi thường thuộc nhiều lớp cùng lúc; ví dụ reentrancy vừa là lỗi EVM vừa là lỗi trạng thái. Detector chỉ gán một lớp theo *triệu chứng* nó thấy, nên tĩnh trả lời tốt câu "có lỗi không" nhưng chưa trả lời tốt câu "lỗi thuộc nhóm nào". Con số 80% đúng lớp của composability cũng bị thổi phồng bởi detector nhiễu ở trên.

### 4.2 Phân tích động: phát hiện được gì và vì sao bỏ sót

**Bắt được:** lỗi có **hậu quả kinh tế** quan sát được qua một chuỗi ngắn. Ví dụ các chuỗi fuzzer tự tìm ra (đã rút gọn):

- **Access control** (Treasury): `setOwner(attacker)` → `withdrawAll(attacker)`, lãi 100.000 USD.
- **Unchecked call** (Exchange): `sybil` không có USDC gọi `buy(10e18)`. `transferFrom` thất bại nhưng lỗi bị nuốt, quầy vẫn giao 10 WETH. Chỉ tài khoản *trống* mới kích hoạt được lỗi này, nên fuzzer cần tài khoản sybil.
- **Reentrancy** (Bank): agent gửi 50 ETH rồi `withdraw(x)`; khi nhận ETH, agent gọi lại `withdraw(x)` 3 lần.
- **Chia thưởng tức thời** (RewardPool): `deposit(1e18)` → `claim()` → `withdraw(1e18)` trong cùng block (seed 1). Ở seed 0, fuzzer tự bọc bước `claim()` + `withdraw` vào callback của một khoản vay chớp nhoáng, gần đúng hình dạng tấn công thật. Fuzzer ghép ra các chuỗi này từ những hành động chung.
- **Kẹp lệnh** (Zapper): attacker tự gọi `zap` lượng lớn để đẩy giá → nạn nhân `zap` (bản lỗi bỏ qua `minOut`) → attacker bán WETH, lãi khoảng 18.400 USD.
- **Lỗi logic Council**, mà tĩnh bỏ sót: `propose(agent, 50.000)` → `execute(pid)` ngay lập tức.

Động không cần biết lỗi trông như thế nào, chỉ cần thấy ai đó có lãi hoặc bị mất tiền. Nhờ đó nó bắt được lỗi logic mà mẫu tĩnh không mô tả được, và **mỗi kết quả kèm một chuỗi giao dịch làm bằng chứng**. Đây là lý do động gần như không báo nhầm.

**Bỏ sót (8/20) vì ba nguyên nhân:**

1. **Chuỗi sâu với giá trị phải khớp chính xác** (SpotLending, EthVault, Escrow, Vault, CreditLine; FeedLending chỉ 1/5 seed). Phép thử bằng tay (`AttackerAgent` + harness) xác nhận tập hành động *diễn đạt được* mọi khai thác này. Ví dụ với SpotLending: `swap(USDC, 100.000)` → `depositCollateral(số WETH vừa mua)` → `borrow(maxBorrow(self))`, lãi khoảng 19.600 USD. Nhưng xác suất fuzzer ngẫu nhiên ghép đúng 3–5 bước với đúng tham số trong 3.000 chuỗi là rất thấp. Đây đúng là vấn đề mà Smartian và ConFuzzius nhắm tới: dùng phụ thuộc dữ liệu (hàm nào ghi biến mà hàm khác đọc) để sắp thứ tự giao dịch và chọn giá trị. Nó cũng là động lực cho câu hỏi 2: dùng cảnh báo tĩnh (hàm nghi vấn, gợi ý giá trị) để định hướng fuzzer.
2. **Lỗi cần nhiều block** (Governor): bỏ phiếu, rút, chuyển token, gửi lại, bỏ phiếu lần nữa, chờ 3 ngày rồi thực thi. Chuỗi này dài 9 bước. Hơn nữa, lãi chỉ xuất hiện sau khi tua thời gian, nên nếu tìm ra thì nó cũng chỉ được ghi là `o1_time`.
3. **Lỗi không làm ai mất tiền** (TimeLock): tràn số `lockTime` giúp *tự rút sớm* tiền của chính mình. Bất biến "khoá 1 tuần" bị phá nhưng không ai mất tài sản, nên oracle kinh tế chung không có gì để quan sát. Muốn bắt lỗi này cần bất biến riêng kiểu property của Echidna. Đó là cái giá của việc chọn oracle chung.

**Báo nhầm duy nhất (Fixed_Zapper, 4/5 seed)** là một giới hạn có thật của oracle "kẻ tấn công có lãi". Lệnh `zap` hợp lệ của nạn nhân (20.000 USDC, trượt giá ≤ 1%) đẩy giá pool lệch khỏi giá thị trường. Chuỗi tìm ra chỉ có 2 bước: nạn nhân `zap`, rồi agent bán WETH vào pool để kiếm chênh lệch (back-run); bán 10 WETH lãi khoảng 1.737 USD. Đó là chênh lệch giá hợp lệ (MEV trong biên trượt giá mà người dùng chấp nhận), không phải lỗi của contract. Nhưng một oracle chỉ nhìn lợi nhuận không phân biệt được.

Quy tắc "chỉ tính lãi trong cùng block" cũng là đánh đổi. Trên `Fixed_RewardPool`, gửi tiền, chờ 1 block rồi claim là lợi suất hợp lệ. Fuzzer gặp trường hợp này (1/5 seed có `o1_time`) và đúng là không báo. Nếu bỏ quy tắc thì bản sửa này cũng sẽ bị báo nhầm.

**Lãi "bụi":** RoundingVault bị khai thác thật, nhưng mỗi lần chỉ lấy được 1–2 wei (`withdraw(2)` đốt 0 cổ phần). Ngưỡng lãi > 0 bắt được lỗi này. Nếu đặt ngưỡng ý nghĩa kinh tế, ví dụ phải bù được phí gas, thì động sẽ bỏ sót lỗi làm tròn cho tới khi có cơ chế khuếch đại (lặp lại nhiều lần, cổ phần rất đắt).

### 4.3 Kết hợp: cải thiện độ phủ và giảm báo nhầm như thế nào

```mermaid
flowchart TD
    C[Contract] --> S{Cảnh báo tĩnh?}
    S -- high / medium --> R1[Báo lỗi<br/>kèm dòng + lớp lỗi]
    S -- chỉ low --> V{Động tìm ra<br/>khai thác?}
    S -- không có --> V2{Động tìm ra<br/>khai thác?}
    V -- có --> R2[Báo lỗi<br/>kèm chuỗi giao dịch]
    V -- không --> X[Bỏ qua]
    V2 -- có --> R2
    V2 -- không --> X
```

1. **Hợp (S∪D) tăng độ phủ lên tối đa.** Hai phía bắt các lỗi gần như rời nhau ở phần khó:
   - tĩnh bù cho động ở lỗi cần chuỗi sâu hoặc nhiều block (oracle, Escrow, Vault, CreditLine, Governor);
   - động bù cho tĩnh ở lỗi logic không có mẫu (Council).

   Kết quả là 20/20, không bản lỗi nào bị cả hai bỏ sót. Governance là ví dụ rõ nhất: mỗi phía chỉ đạt 50%, hợp lại được 100%. Cái giá là báo nhầm cộng dồn (12/20).
2. **Giao (S∩D) loại hết báo nhầm.** Không bản Fixed nào bị cả hai phía cùng báo: 11 báo nhầm của tĩnh và 1 của động rơi vào các contract khác nhau. Ví dụ:
   - cảnh báo `integer_overflow` trên `Fixed_TimeLock` và `mapping_struct_delete` trên `Fixed_Escrow` đều bị động "bác bỏ" (không tìm ra khai thác);
   - báo nhầm của động trên `Fixed_Zapper` không có cảnh báo tĩnh đi kèm (`minOut` được dùng đúng).

   Nhưng giao chỉ giữ được 11/20 bản lỗi, vì mọi giới hạn độ phủ của động đều chuyển sang. Kết hợp kiểu "động xác nhận cảnh báo tĩnh" chỉ phù hợp khi cần danh sách cực sạch, ví dụ báo cáo audit không được phép sai.
3. **Kết hợp phân tầng (S≥med∪D) cân bằng tốt nhất (F1 0,905).** Cảnh báo tĩnh mức low chỉ được báo khi động xác nhận; cảnh báo mức medium trở lên và mọi khai thác động đều được báo.
   - Các cảnh báo low được động "cứu":
     - FeeVault: nạn nhân không rút được tiền ngay cả khi không có tấn công, vì vault ghi có nhiều hơn số tiền thực nhận.
     - SelfTransferBank: `transfer(self, x)` nhân đôi số dư rồi rút sạch.
   - 9 cảnh báo nhầm của `fee_on_transfer_credit` bị loại.
   - Phần còn lại:
     - 1 bỏ sót: EthVault. Cảnh báo low "reentrancy xuyên contract dù có `@nonreentrant`" là đúng, nhưng động không dựng được chuỗi.
     - 3 báo nhầm: TimeLock và Escrow do tĩnh mức medium, Zapper do động.

   So với từng phía đơn lẻ, cấu hình này giữ recall của tĩnh (0,95) và đưa precision từ 0,63 lên 0,86.

Tóm lại, độ tin cậy của cảnh báo tĩnh là nơi đặt ranh giới tự nhiên. Cảnh báo tĩnh chắc chắn thì không cần chờ xác nhận. Cảnh báo tĩnh mơ hồ là ứng viên để động kiểm chứng. Phần động tìm được ngoài tĩnh (lỗi logic) là phần tĩnh không bao giờ tự thấy.

### 4.4 Đối chiếu tài liệu

- **Slither (Feist et al., 2019)** và **Securify (Tsankov et al., 2018)** đều theo hướng "rút dữ kiện ngữ nghĩa rồi khớp mẫu", có phân mức độ tin cậy. Kết quả ở đây cho thấy đúng ưu và nhược của hướng đó:
  - rất nhanh (0,1 giây cho mỗi contract), bắt tốt lỗi mức ngôn ngữ/EVM và cả lỗi DeFi khi mẫu được viết riêng;
  - nhưng báo nhầm khi phần sửa nằm ở giá trị chứ không ở cấu trúc, và không thấy lỗi logic không có mẫu.
- **SmartBugs (Ferreira et al., 2020)** là khung chạy nhiều công cụ trên tập có nhãn. Các đánh giá trên khung này thường thấy: mỗi công cụ đơn lẻ bỏ sót nhiều, gộp nhiều công cụ thì độ phủ tăng nhưng cảnh báo sai cũng tăng. Bảng S∪D ở mục 3.1 tái hiện đúng hiện tượng đó với hai phía tĩnh và động. Cách đo ở đây theo cùng tinh thần (tập có nhãn, đo theo lớp) và thêm bản Fixed để đo báo nhầm một cách có kiểm soát.
- **Smartian (Choi et al., 2021)** và **ConFuzzius (Torres et al., 2021)** cho thấy fuzzer cần phân tích phụ thuộc dữ liệu (tĩnh và/hoặc động) để sinh đúng *thứ tự* giao dịch. Nhóm lỗi động bỏ sót ở đây (SpotLending, Escrow, EthVault, Vault: đều cần 3–5 bước theo đúng thứ tự, với giá trị lấy từ trạng thái) chính là loại mà các công cụ đó giải quyết. Đây là cơ sở để câu hỏi 2 thử nghiệm việc dùng cảnh báo tĩnh định hướng fuzzer.
- **Chaliasos et al. (2024)** chỉ ra các công cụ hiện có chủ yếu nhắm lỗi mức ngôn ngữ/EVM, trong khi phần lớn thiệt hại DeFi thực tế đến từ lỗi logic, kinh tế và oracle mà công cụ khó phát hiện. Kết quả ở đây phù hợp với nhận định đó:
  - detector tĩnh cho lớp kinh tế và oracle chỉ bắt được vì được viết cho đúng các mẫu đã thấy ở dev; câu hỏi 3 sẽ kiểm tra chúng có tổng quát hoá được không;
  - phía động với oracle kinh tế chung là cách tiếp cận không phụ thuộc mẫu, nên bắt được lỗi logic như Council.

## 5. Trả lời câu hỏi 1

**Phân tích tĩnh** phát hiện được cả 8 nhóm lỗi, với điều kiện có detector cho mẫu tương ứng:

- 100% các lớp trạng thái, số học, liên contract, oracle, kinh tế, composability;
- 86% lớp EVM;
- 50% governance.

Nó phát hiện dựa trên dấu hiệu cú pháp và luồng dữ liệu, nên không thấy lỗi logic nằm ở giá trị (Council) và báo nhầm khi phần sửa không thay đổi cấu trúc. Độ tin cậy của cảnh báo quyết định chất lượng: cảnh báo mức medium trở lên có precision 0,89, còn tính cả mức low thì chỉ 0,63.

**Phân tích động** (fuzzer + agent tấn công + oracle kinh tế chung):

- mạnh ở EVM (100%) và composability (100%), trung bình ở số học, kinh tế, liên contract, governance (50%), yếu ở trạng thái (40%) và oracle (0%);
- phát hiện được những gì có hậu quả tài sản qua chuỗi ngắn, kể cả lỗi logic không có mẫu, và gần như không báo nhầm (precision 0,92), vì mỗi kết quả là một khai thác chạy được;
- bỏ sót lỗi cần chuỗi sâu với giá trị chính xác, lỗi cần nhiều block, và lỗi không gây mất tài sản;
- báo nhầm khi lợi nhuận hợp lệ (chênh lệch giá trên AMM) trông giống khai thác.

**Kết hợp:**

- **Độ phủ:** hợp hai phía đạt 20/20, vì phần mỗi phía bỏ sót gần như rời nhau. Tĩnh bù cho chuỗi sâu, động bù cho lỗi logic.
- **Cảnh báo sai:** giao hai phía còn 0/20 báo nhầm, vì báo nhầm của hai phía không trùng nhau. Đổi lại độ phủ giảm còn 55%.
- **Cách kết hợp tốt nhất:** phân tầng theo độ tin cậy (S≥med∪D): cảnh báo tĩnh chắc chắn thì báo luôn, cảnh báo tĩnh mơ hồ để động xác nhận, khai thác động thì luôn báo. Cách này giữ recall 0,95, đưa precision từ 0,63 lên 0,86 và F1 từ 0,76 lên 0,905.

## 6. Hạn chế và mối đe doạ tính hợp lệ

- **Tập nhỏ:** 20 cặp, mỗi bản lỗi chiếm 5 điểm phần trăm recall. Các lớp liên contract, oracle, governance chỉ có 2 mẫu. Kết luận theo lớp nên đọc như xu hướng, không phải ước lượng chính xác.
- **Công cụ được phát triển trên chính tập dev.** Detector tĩnh được viết và chỉnh trên 20 cặp này nên recall của tĩnh là **lạc quan**. Fuzzer cũng được kiểm tra trên dev (vốn tấn công, cỡ lệnh nạn nhân, chiến lược giữ người gọi liên tục), nhưng không có hành động hay giá trị nào dành riêng cho một lỗi. Tập heldout (câu hỏi 3) là nơi đo khả năng tổng quát hoá.
- **Harness viết tay cho từng cặp**, giống file cấu hình của Echidna. Harness mô tả cách dùng bình thường, không mô tả lỗi, nhưng các lựa chọn của nó (ai là nạn nhân, nạn nhân gửi bao nhiêu, thủ tục rút ra) ảnh hưởng tới việc O2 có thấy được thiệt hại hay không.
- **Oracle chung.** Quy tắc "lãi trong cùng block" và ngưỡng thiệt hại 5% là lựa chọn thiết kế, đã phân tích ở 4.2: nới ra thì báo nhầm lợi suất hợp lệ, siết lại thì bỏ sót lỗi "bụi" hoặc lỗi nhiều block. Lỗi không gây mất tài sản (TimeLock) nằm ngoài tầm của oracle kinh tế.
- **Ngưỡng "đa số seed" cho D** (≥ 3/5). FeedLending (1/5) cho thấy với ngân sách lớn hơn, động có thể phủ thêm. Kết quả phụ thuộc ngân sách 3.000 chuỗi mỗi seed.
- **Môi trường giả lập:** giá tham chiếu cố định, một pool AMM, một flash lender, không có MEV từ bên thứ ba. Sự kiện "oracle ngừng cập nhật và giá sập" là một mô hình môi trường cố ý thêm vào, chỉ có ở môi trường có price feed.

## Phụ lục: file kết quả

| File | Nội dung |
|---|---|
| `results/per_sample.csv` | 40 dòng: cảnh báo tĩnh (detector, mức), số seed tìm ra, oracle, hàm trong chuỗi khai thác, các cấu hình |
| `results/per_class.csv` | recall và FP theo 8 lớp cho mọi cấu hình, kèm danh sách bản Vuln của lớp |
| `results/summary.csv` | TP/FN/FP/TN/precision/recall/F1 cho mọi cấu hình, tách `.vy` / `.sol`, kèm khớp hàm lỗi |
| `results/timing.csv` | thời gian tĩnh; thời gian, số chuỗi và số giao dịch trung bình của động |
| `results/raw/dynamic/*__s<seed>.json` | chuỗi khai thác đã rút gọn (`trace`) cho mỗi seed tìm ra |
| `results/run_meta.json` | dataset_version, seed, ngân sách, phiên bản công cụ |
