# RQ3. Công cụ có phát hiện được lỗi kinh tế / liên contract chưa thấy trước và sinh PoC chạy lại được không?

**Câu hỏi:** Chạy công cụ (không chỉnh sửa) trên `dataset/heldout/`; tìm được lỗi nào, sinh được chuỗi giao dịch tấn công chạy lại được không; bỏ sót vì sao.

**Dùng lại:** toàn bộ `core/`. Đáp án để chấm: `labels.csv` (split heldout) và test tấn công trong `tests/heldout/`.

## Harness heldout

`rq3.harnesses.build_world(sample_id)` dựng một `World` mới cho mỗi trong sáu `sample_id` của
`evaluation_protocol.json`. Factory dùng cùng setup khi runner gọi chế độ D hoặc G;
người gọi dùng `boa.env.anchor()` để cô lập trạng thái giữa các lượt chạy. Support
contract, ABI, tài khoản, vốn, thanh khoản và hành động sử dụng bình thường nằm
trong `rq3/harnesses.py` và `rq3/HonestFlashBorrower.vy`. Harness không nạp nhãn
hoặc chuỗi khai thác tham chiếu.

Kiểm tra dựng lại độc lập và oracle chuỗi rỗng trên cả sáu mẫu:

```cmd
set PYTHONUTF8=1&& .venv\Scripts\python.exe -m pytest -q rq3\test_harnesses.py
```

**Sẽ có:**
- `run_rq3.py`: chạy trên tập held-out.
- `poc/`: PoC sinh tự động dưới dạng file pytest chạy lại được.
- `demo.py`: kịch bản demo (cảnh báo tĩnh → fuzzer tìm chuỗi giao dịch → PoC rút tiền).
- `results/`: bảng kết quả + phân tích bỏ sót.
