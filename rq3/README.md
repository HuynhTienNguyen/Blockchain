# RQ3. Công cụ có phát hiện được lỗi kinh tế / liên contract chưa thấy trước và sinh PoC chạy lại được không?

**Câu hỏi:** Chạy công cụ (không chỉnh sửa) trên `dataset/heldout/`; tìm được lỗi nào, sinh được chuỗi giao dịch tấn công chạy lại được không; bỏ sót vì sao.

**Dùng lại:** toàn bộ `core/`. Đáp án để chấm: `labels.csv` (split heldout) và test tấn công trong `tests/heldout/`.

**Sẽ có:**
- `run_rq3.py`: chạy trên tập held-out.
- `poc/`: PoC sinh tự động dưới dạng file pytest chạy lại được.
- `demo.py`: kịch bản demo (cảnh báo tĩnh → fuzzer tìm chuỗi giao dịch → PoC rút tiền).
- `results/`: bảng kết quả + phân tích bỏ sót.
