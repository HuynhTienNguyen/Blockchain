# RQ1. Phân tích tĩnh và phân tích động phát hiện được những lớp lỗi nào?

**Câu hỏi:** Với từng lớp lỗi, phân tích tĩnh phát hiện được bao nhiêu (độ phủ) và báo nhầm bao nhiêu; phân tích động thì sao; lớp nào chỉ một phía thấy được.

**Dùng lại:** `core.dataset.Dataset` (nhãn; gọi `check_ready()` trước, ghi `dataset_version` vào kết quả), `core.static` (cảnh báo tĩnh), `core.dynamic` (fuzzer ngẫu nhiên).

**Sẽ có:**
- `run_rq1.py`: chạy analyzer tĩnh và fuzzer trên 40 contract mẫu của `dataset/dev` (20 cặp, cả `.vy` lẫn `.sol`), so với `labels.csv` (bỏ qua `role=support`).
- `results/`: bảng báo đúng / báo nhầm / bỏ sót theo lớp lỗi (CSV) + biểu đồ, tách thêm theo ngôn ngữ (Vyper / Solidity).
