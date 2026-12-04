# RQ2. Dùng kết quả tĩnh để định hướng thực thi động có hiệu quả hơn không?

**Câu hỏi:** So sánh 3 cấu hình (chỉ tĩnh, chỉ fuzzer ngẫu nhiên, tĩnh định hướng fuzzer) về số lỗi tìm được, số giao dịch và thời gian tới khi tìm ra lỗi; cơ chế định hướng nào (chọn hàm, thứ tự giao dịch, giá trị seed) đóng góp nhiều nhất.

**Dùng lại:** `core.dataset`, `core.static`, `core.dynamic`, `core.guide`.

**Sẽ có:**
- `run_rq2.py`: 3 cấu hình × 20 cặp dev × nhiều seed ngẫu nhiên (sau `Dataset().check_ready()`).
- `results/`: CSV từng lần chạy + biểu đồ so sánh.
