# Câu hỏi 2: Phân tích tĩnh định hướng thực thi động cải thiện hiệu quả đến mức nào?

> *To what extent does static-guided transaction-sequence generation, seed selection, and state exploration improve vulnerability detection compared with standalone static and dynamic analysis?*

Toàn bộ số liệu lấy từ `rq2/results/` (dataset đóng băng `1d836989070a`, 40 contract dev, ngân sách 3000 chuỗi/seed, 2 tiến trình, tổng thời gian chạy ≈ 8.836 giây).

## 1. Tóm tắt câu trả lời

- **Định hướng tĩnh làm fuzzer tìm nhanh hơn trên các lỗi có cấu trúc rõ** (giảm 1,7–8,5 lần số chuỗi), nhưng **không làm tăng tập lỗi phát hiện được**, và trên các lỗi vốn chỉ tìm thấy nhờ may rủi thì định hướng còn làm chậm lại hoặc giảm tỷ lệ tìm ra.
- Tính trên toàn bộ 20 bản Vuln, khác biệt giữa G (định hướng) và D (ngẫu nhiên) **không có ý nghĩa thống kê**: Â12 = 0,479, Mann–Whitney p = 0,82, Fisher p = 0,75.
- Ablation cho thấy **cơ chế giá trị seed (V) là phần có ích nhất** (bỏ V thì trung vị số chuỗi tới khi tìm ra tăng từ 15 lên 35), trong khi **cơ chế chọn hàm (F) và khám phá trạng thái (E) đánh đổi độ phủ lấy sự tập trung** và làm giảm nhẹ số lỗi tìm được.
- So ba cấu hình theo đúng yêu cầu đề: **S** phủ rộng nhất nhưng không có bằng chứng chạy được và báo nhầm nhiều; **D** và **G** đều cho exploit chạy lại được với rất ít báo nhầm; **G** không mở rộng độ phủ so với D mà cải thiện **chi phí tìm** trên lớp lỗi mà động vốn giải được.

Kết luận ngắn: trên tập và thiết lập này, định hướng tĩnh là một **bộ tăng tốc có điều kiện**, không phải bộ mở rộng độ phủ. Phần giá trị dữ liệu (từ điển hằng số + biên kiểu) đáng giữ; phần ép hướng mục tiêu cần thận trọng vì có thể làm hẹp không gian khám phá.

## 2. Phương pháp

### 2.1 Ba cấu hình so sánh

| Ký hiệu | Mô tả | Nguồn |
|---|---|---|
| S | Chỉ phân tích tĩnh: báo lỗi nếu có ≥ 1 cảnh báo. Không sinh exploit. | Lấy lại từ Câu hỏi 1 |
| D | Fuzzer chuỗi giao dịch ngẫu nhiên có agent tấn công, oracle chung O1/O2. | `core/dynamic` (`guide=None`) |
| G | Như D nhưng được `StaticReport` định hướng theo 4 cơ chế F/Q/V/E. | `core/guide` + `GuidedGenerator` |

Để D của RQ2 so được với RQ1, `fuzz(guide=None)` giữ nguyên luồng số ngẫu nhiên cũ; kết quả D seed 0–4 trùng từng bit với RQ1 (kiểm trong `tests/test_guide.py::test_guide_none_is_identical_to_rq1`), nên được dùng lại thay vì chạy lại.

### 2.2 Bốn cơ chế định hướng

Tất cả chỉ đọc các trường có sẵn của `StaticReport` (facts + `Finding.hints`), **không chứa kiến thức riêng cho từng contract** và không phụ thuộc ngôn ngữ nguồn.

| Mã | Cơ chế | Lấy từ tĩnh | Cơ sở tài liệu |
|---|---|---|---|
| **F** | *Function selection* — tăng trọng số chọn cho hàm bị cảnh báo (theo độ tin cậy low/medium/high = 2/5/10) và cho hàm ghi biến trạng thái mà hàm bị cảnh báo đọc | `hints.entrypoint`, `reads`, `writes` | Harvey (fuzzing có hướng), AFLGo; Sailfish dùng tĩnh khoanh vùng |
| **Q** | *Sequence ordering* — dựng đồ thị phụ thuộc đọc-sau-ghi giữa các hàm (hàm ghi `v` → hàm đọc `v`); một phần số chuỗi đi theo cạnh và kết thúc ở hàm mục tiêu; dịch `hints.seed_actions` thành hành động môi trường (swap, tua thời gian, tặng token, vay chớp nhoáng) | `writes.var`, `reads`, `hints.seed_actions` | ConFuzzius (phụ thuộc đọc-sau-ghi giữa giao dịch), Smartian (luồng dữ liệu tĩnh sinh chuỗi seed) |
| **V** | *Seed values* — bổ sung vào từ điển giá trị: hằng số nguyên trong mã nguồn và biên của phép ép kiểu hẹp (2^bits − 1, 2^bits, 2^bits + 1) | `FunctionFacts.constants`, `Arithmetic.bits` | Smartian, ConFuzzius (từ điển hằng + giải ràng buộc; ở đây xấp xỉ bằng hằng + biên); Harvey |
| **E** | *State exploration* — ưu tiên năng lượng (xác suất được đột biến) cho các seed trong corpus chạm tới hàm mục tiêu | findings, `_target_functions` | ItyFuzz (chọn trạng thái theo waypoint), Smartian (phản hồi luồng dữ liệu) |

Khi contract không có cảnh báo tĩnh nào (ví dụ Council), F và E không có mục tiêu; Q vẫn dùng toàn bộ đồ thị đọc-sau-ghi và V vẫn dùng hằng số trong mã. Đây là cách định hướng giảm dần một cách hợp lý.

### 2.3 Thiết lập thực nghiệm

- D và G: 40 contract × 10 seed. Bốn ablation (G−F, G−Q, G−V, G−E, mỗi cái bỏ đúng một cơ chế): 20 bản Vuln × 5 seed.
- Ngân sách 3000 chuỗi/seed. Một lỗi coi là **phát hiện** khi **đa số seed** tìm ra (> 50%).
- Phương pháp đánh giá fuzzer theo Klees et al. 2018 ("Evaluating Fuzz Testing"): chạy nhiều seed, so bằng kiểm định phi tham số **Mann–Whitney U** và độ lớn hiệu ứng **Vargha–Delaney Â12**, cùng **Fisher exact** cho tỷ lệ phát hiện. Các hàm kiểm định viết thuần Python trong `rq2/stats.py` (máy không có scipy), đã đối chiếu giá trị chuẩn trong `tests/test_rq2_stats.py`.

## 3. Kết quả

### 3.1 Tổng hợp theo cấu hình (trên 20 bản Vuln)

| Cấu hình | Số lỗi phát hiện | Tỷ lệ seed tìm ra | Báo nhầm (Fixed) | Trung vị số chuỗi tới khi tìm ra* |
|---|---:|---:|---:|---:|
| D | **12**/20 | 0,57 | 1/20 | 66 |
| G | 10/20 | 0,53 | 1/20 | **15** |
| G−F | 11/20 | 0,54 | – | 23 |
| G−Q | 10/20 | 0,52 | – | 16 |
| G−V | 10/20 | 0,52 | – | 35 |
| G−E | 12/20 | 0,57 | – | 52 |

*Trung vị tính trên các lần chạy có tìm ra.

So với Câu hỏi 1: **S** báo 19/20 bản Vuln nhưng báo nhầm 11/20 bản Fixed (precision 0,63) và không kèm exploit; **D/G** chỉ báo nhầm 1/20 (Fixed_Zapper, một chênh lệch giá hợp lệ) và mọi phát hiện đều có chuỗi giao dịch chạy lại được.

### 3.2 So sánh ghép cặp từng contract (D vs G)

Trên 10 contract mà **cả D và G** đều tìm ra ổn định (≥ 5/10 seed), tỷ lệ tăng tốc = (trung vị số chuỗi của D) / (của G):

| Contract | D | G | Tăng tốc |
|---|---:|---:|---:|
| RoundingVault | 264,5 | 31,0 | **×8,5** |
| Exchange | 13,5 | 2,5 | ×5,4 |
| Leverage | 14,5 | 3,5 | ×4,1 |
| Council | 168,5 | 97,0 | ×1,7 |
| Treasury (.sol/.vy), FeeVault | 1,0 | 1,0 | ×1,0 |
| RewardPool | 1000 | 1178 | ×0,8 |
| Bank | 325 | 678 | ×0,5 |
| TokenVault | 88,5 | 265,5 | ×0,3 |

**Trung vị tăng tốc = ×1,0.** Định hướng tăng tốc mạnh ở nhóm lỗi có cấu trúc giá trị/thứ tự rõ (làm tròn, slippage, đòn bẩy, quản trị), nhưng làm chậm ở nhóm reentrancy / unchecked-call (Bank, TokenVault, RewardPool) — nơi lời giải không nằm ở giá trị tham số mà ở một mẫu gọi lại mà việc ép theo template lại làm giảm tính đa dạng ngẫu nhiên vốn hay tình cờ chạm trúng.

Bảy lỗi **không cấu hình nào tìm ra** (CreditLine, TimeLock, Governor, Vault, SpotLending, EthVault, Escrow): cần ràng buộc giá trị **và** chuỗi đồng thời, vượt quá mức mà định hướng tổng quát (không gắn kịch bản theo contract) đạt tới. Đây là ranh giới để Câu hỏi 3 bàn tiếp.

### 3.3 Kiểm định thống kê (G vs D)

Trên phân phối trung vị số chuỗi tới khi tìm ra (kiểm duyệt ở ngân sách cho lần không tìm ra) của 20 bản Vuln:

| Chỉ số | Giá trị | Diễn giải |
|---|---|---|
| Vargha–Delaney Â12 (D vs G) | 0,479 | ≈ 0,5: gần như không phân biệt |
| Mann–Whitney U, p | 0,82 | Không bác bỏ giả thuyết "như nhau" |
| Fisher exact (tỷ lệ phát hiện) | 0,75 | Số lỗi G=10 vs D=12 không khác có ý nghĩa |

Kết luận thống kê: **không có bằng chứng** rằng định hướng (dạng đầy đủ G) cải thiện số lỗi hay chi phí tìm trên **toàn bộ** tập; cải thiện chỉ cục bộ theo lớp lỗi.

### 3.4 Đóng góp của từng cơ chế (ablation)

| Bỏ cơ chế | Số lỗi | Trung vị số chuỗi | Nhận xét |
|---|---:|---:|---|
| (G đầy đủ) | 10 | 15 | mốc |
| −F chọn hàm | 11 | 23 | bỏ F **tăng** 1 lỗi: ép chọn hàm làm hẹp khám phá |
| −Q thứ tự | 10 | 16 | gần như trung tính |
| −V giá trị | 10 | 35 | bỏ V làm **chậm hơn 2,3 lần**: V là phần tăng tốc chính |
| −E khám phá | 12 | 52 | bỏ E **tăng** 2 lỗi: ưu tiên năng lượng theo mục tiêu làm giảm độ phủ |

Diễn giải: **V (giá trị seed từ hằng số + biên kiểu) là cơ chế duy nhất có lợi rõ** — đúng với trọng tâm của Smartian và ConFuzzius rằng phần luồng dữ liệu / từ điển giá trị mới là nguồn cải thiện chính của fuzzer hybrid. Hai cơ chế ép hướng mục tiêu (F và E) đổi độ phủ lấy sự tập trung và ở tập này gây hại nhẹ; Q trung tính.

## 4. Thảo luận

**Vì sao định hướng tăng tốc mà không tăng độ phủ.** Oracle và harness của D vốn đã đủ mạnh để giải lớp lỗi "nông" (access control, làm tròn, slippage, đòn bẩy). Với các lỗi này, nút thắt là **đoán trúng giá trị tham số**, nên bổ sung hằng số và biên kiểu (V) cho hiệu quả tức thì. Với các lỗi "sâu" cần chuỗi dài kèm giá trị chính xác, định hướng tổng quát không đủ khoanh vùng, mà việc ép template lại cắt mất tính ngẫu nhiên đa dạng — nên không mở thêm lỗi nào.

**Đối chiếu tài liệu.** Smartian và ConFuzzius báo cáo cải thiện nhờ phân tích luồng dữ liệu; kết quả ở đây **nhất quán một phần**: phần giá trị dữ liệu (V) có lợi, nhưng phần hướng mục tiêu theo cảnh báo (F/E) không — khác với kỳ vọng của fuzzing-có-hướng kiểu Harvey/AFLGo. Khác biệt có thể do: (i) tập nhỏ 20 lỗi, nhiều lỗi quá dễ (bão hoà, không còn chỗ để tăng tốc) hoặc quá khó (không cơ chế nào chạm tới); (ii) oracle lợi nhuận nguyên tử đã làm sẵn phần lớn việc khoanh vùng mà F/E định làm; (iii) định hướng giữ ở mức tổng quát, cố ý không gắn kịch bản khai thác theo từng contract.

**Hệ quả thiết kế.** Nếu phải chọn, nên **giữ V, cân nhắc bỏ hoặc làm mềm F/E**: ví dụ chỉ dùng trọng số hàm như một thiên lệch nhẹ thay vì ép template, để không đánh mất khám phá ngẫu nhiên.

## 5. Hạn chế

- Tập nhỏ (20 cặp), thiết kế detector và harness trên chính tập dev, nên kết quả **lạc quan** và chỉ nói về *hiệu quả tương đối* giữa các cấu hình, không phải năng lực tuyệt đối. Khả năng tổng quát hoá đo ở Câu hỏi 3 (heldout).
- Định hướng giữ ở mức tổng quát theo chủ trương đã thống nhất; một hệ gắn ràng buộc giá trị + chuỗi theo từng lỗi (kiểu giải ràng buộc của ConFuzzius hay symbolic của Harvey) có thể mở thêm các lỗi sâu, nhưng nằm ngoài phạm vi bài này.
- "Trung vị số chuỗi" đo chi phí tìm, không đo thời gian tuyệt đối; thời gian mỗi chuỗi giữa D và G gần như nhau (mean_seconds ≈ 13,8 giây/seed cho cả hai).
- Ngưỡng "đa số seed" và ngân sách 3000 là lựa chọn; đường cong tích luỹ (`fig_cumulative.png`) cho thấy bức tranh ít phụ thuộc ngưỡng.

## 6. Tái lập

```bash
source .venv/bin/activate
python rq2/run_rq2.py            # D,G × 40 × 10 seed; ablation × 20 Vuln × 5 seed; ngân sách 3000
python rq2/analyze_rq2.py        # sinh CSV + biểu đồ trong rq2/results/
```

`run_rq2.py` gọi `Dataset().check_ready()` trước; mỗi (config, contract) chạy trong tiến trình riêng (`maxtasksperchild=1`) nên chạy lại cho cùng kết quả; file raw đã có được bỏ qua để tiếp tục được khi bị ngắt. Kiểm định đối chiếu trong `tests/test_rq2_stats.py`; tính nhất quán của định hướng trong `tests/test_guide.py`.
