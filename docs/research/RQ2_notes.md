# Ghi chú nghiên cứu RQ2: Static-Guided Dynamic Analysis

**Câu hỏi nghiên cứu (RQ2):** Việc sử dụng kết quả phân tích tĩnh để định hướng sinh chuỗi giao dịch (transaction sequence), lựa chọn hạt giống (seed selection) và khám phá trạng thái có cải thiện hiệu quả phát hiện lỗ hổng so với phân tích tĩnh hoặc động độc lập hay không?

> **Nguyên tắc thực nghiệm:** **Không giả định hybrid luôn tốt hơn.** Cần đo và báo cáo cả chi phí thời gian của bước phân tích tĩnh (`static_time_s`), các trường hợp dynamic ngẫu nhiên hoặc static độc lập đạt kết quả tương đương, cũng như độ phân tán qua nhiều seed.

---

## 1. Tổng hợp các công trình liên quan

### 1.1 SMARTIAN (Choi et al., ASE 2021)
- **Vấn đề:** Greybox fuzzer thuần túy gặp khó khăn khi các nhánh có lỗi nằm sau chuỗi giao dịch phụ thuộc trạng thái (stateful dependencies) và các điều kiện rẽ nhánh hẹp trên EVM bytecode.
- **Phương pháp:** Kết hợp **Static Data-Flow Analysis (SDFA)** và **Dynamic Data-Flow Analysis (DDFA)**:
  - SDFA xác định quan hệ *def-use* trên biến trạng thái giữa các hàm để tạo hạt giống chuỗi giao dịch hợp lý ngay từ đầu (static seed / sequence initialization).
  - DDFA theo dõi luồng dữ liệu khi chạy để đột biến đối số và thứ tự gọi có hiệu quả hơn.
- **Dataset:** Tập contract thực tế kèm CVE đã biết, tập hợp đồng chuẩn hóa từ SmartBugs và tập quy mô lớn trên Ethereum.
- **Metric:** Số lượng CVE/lỗi phát hiện đúng theo thời gian, độ bao phủ lệnh/nhánh (instruction/branch coverage), thời gian phát hiện lỗi đầu tiên, và đánh giá từng thành phần (ablation: có/không SDFA, có/không DDFA).
- **Hạn chế:** Phụ thuộc chất lượng đặc trưng tĩnh ở mức bytecode và oracle cài đặt sẵn; dễ bỏ sót lỗi logic kinh tế phức tạp cần ngữ cảnh đa contract hoặc bất biến đặc thù DeFi.

### 1.2 ConFuzzius (Torres et al., IEEE EuroS&P 2021)
- **Vấn đề:** Fuzzing ngẫu nhiên ít tạo được chuỗi giao dịch theo đúng phụ thuộc đọc/ghi giữa các hàm và khó thỏa mãn điều kiện nhánh phức tạp (ví dụ so sánh hằng số/giá trị cụ thể).
- **Phương pháp:** Hybrid fuzzing kết hợp:
  - Phân tích phụ thuộc dữ liệu (READ/WRITE trên biến lưu trữ) để xếp thứ tự các giao dịch trong chuỗi.
  - **Lightweight Symbolic Execution / Taint + Constraint Solving** để sinh đầu vào vượt qua điều kiện rẽ nhánh hẹp, bổ sung vào pool hạt giống cho bộ fuzz tiến hóa.
- **Dataset:** Các hợp đồng có lỗi chuẩn hóa (SmartBugs / tự tổng hợp) và tập contract thực tế.
- **Metric:** Độ phủ mã nguồn, số lỗ hổng phát hiện được, thời gian phát hiện và tỷ lệ thành công của chuỗi giao dịch.
- **Hạn chế:** Chi phí giải ràng buộc (constraint solving) làm chậm thông lượng fuzzing; chưa giải quyết tốt logic tài chính nhiều bước liên giao thức.

### 1.3 ItyFuzz (Shou, Tan, and Sen, ISSTA 2023)
- **Vấn đề:** Các fuzzer truyền thống phải chạy lại toàn bộ tiền tố giao dịch từ trạng thái gốc (genesis) mỗi lần thử một chuỗi dài, gây lãng phí lớn cho các bài toán DeFi đa bước / flash loan.
- **Phương pháp:** **Snapshot-based fuzzing** kết hợp định hướng luồng dữ liệu (dataflow waypoints) và thuật toán chọn snapshot ưu tiên những trạng thái "hứa hẹn" (ít tốn công lặp lại các bước chuẩn bị ban đầu).
- **Dataset:** Các giao thức và sự cố DeFi thực tế (on-chain exploits / benchmarks).
- **Metric:** Thời gian tìm thấy chuỗi tấn công (time-to-exploit), tỷ lệ phát hiện trên các kịch bản DeFi thực tế và thông lượng thực thi.
- **Hạn chế:** Quản lý bộ nhớ snapshot và chi phí định giá trạng thái hứa hẹn có thể tăng nhanh nếu không gian trạng thái phình to hoặc phụ thuộc oracle ngoài.

### 1.4 Công trình bổ trợ: Harvey (Wüstholz & Christakis, ESEC/FSE 2020) & SAILFISH (Bose et al., IEEE S&P 2022)
- **Harvey:** Áp dụng *demand-driven sequence fuzzing* và *input prediction* (dự đoán đầu vào làm đổi hướng nhánh mà không cần symbolic execution nặng), cho thấy việc dự đoán giá trị đầu vào dựa trên phản hồi thực thi giúp tăng nhanh độ phủ mà vẫn giữ tốc độ fuzzing cao.
- **SAILFISH:** Xây dựng *Value-Flow Graph* và *Hybrid Approach* (tĩnh kết hợp symbolic execution theo yêu cầu) để phát hiện lỗi bất nhất trạng thái (state-inconsistency, gồm reentrancy/TOD) trên quy mô lớn trong thời gian ngắn — minh họa cách khoanh vùng tĩnh giúp thu hẹp không gian tìm kiếm động.

---

## 2. Ý tưởng áp dụng cho `core/guide` và `core/dynamic` trong đồ án

Từ `StaticReport` (`core/static/findings.py`) và `ContractFacts` (`core/static/facts.py`), có thể thiết kế chiến lược định hướng ở `core/guide` theo 4 trụ cột phù hợp với hạ tầng **titanoboa** của nhóm:

1. **Sắp xếp thứ tự giao dịch theo đồ thị phụ thuộc đọc/ghi (`reads`/`writes`):**
   - Với mỗi biến trạng thái `v`: nối cạnh `fn_writer -> fn_reader` nếu `v` nằm trong `fn_writer.writes` và `fn_reader.reads` (hoặc được kiểm tra trong điều kiện trước khi gọi ra ngoài).
   - Khi sinh sequence dài 1–5 bước, ưu tiên đặt hàm ghi (`writes`) trước hàm đọc (`reads`) hoặc theo `Finding.hints.get("call_sequence")` thay vì chọn đồng đều ngẫu nhiên.
2. **Chọn hàm ưu tiên (Function Prioritization):**
   - Tăng trọng số cho các entrypoint (`FunctionFacts.is_entrypoint`) xuất hiện trong `StaticReport.findings` (theo `confidence`: `high` > `medium` > `low`) và các hàm có `ExternalCall` hoặc `Arithmetic` rủi ro.
3. **Chọn hạt giống đầu vào (`Seed Selection`):**
   - Khai thác `Finding.hints.get("values")` và các hằng số biên phù hợp kiểu tham số ABI (`0`, `1`, `E18`, `MAX_UINT`, địa chỉ người dùng/attacker, địa chỉ token/pool trong `DeFiEnv`) để tránh các giao dịch bị revert vô ích ở bước đầu.
4. **Tận dụng cơ chế snapshot của `titanoboa` (`boa.env.anchor()`):**
   - Giữ trạng thái nhất quán trong từng sequence và reset sạch giữa các sequence; về sau có thể mở rộng lưu snapshot tại bước trung gian có trạng thái thay đổi (`state_after != state_before`) lấy cảm hứng từ ItyFuzz.
