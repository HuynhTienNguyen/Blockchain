# Tiến độ và bàn giao: Câu hỏi 2 (static-guided dynamic analysis)

Nhánh `rq2`, tách từ `main` tại commit `1f2ceb4`, sau khi RQ1 đã merge. Chưa commit gì cho RQ2.

> **TRẠNG THÁI: ĐÃ HOÀN THÀNH.** Cài đặt + thực nghiệm đầy đủ đã chạy xong (≈ 8.836 giây).
> Báo cáo trả lời câu hỏi: [`BaoCao_RQ2.md`](BaoCao_RQ2.md). 219 test pass; manifest khớp; K9 sạch.
> Kết quả chính: định hướng tĩnh **tăng tốc có điều kiện** (nhanh tới ×8,5 trên lỗi có cấu trúc rõ)
> nhưng **không tăng độ phủ**; khác biệt tổng thể không có ý nghĩa thống kê (Â12 0,479; MW p 0,82);
> cơ chế giá trị seed (V) là phần có ích nhất, còn F/E đổi độ phủ lấy sự tập trung.
> Chưa commit — chờ yêu cầu.

## Mục tiêu

So sánh 3 cấu hình trên 40 contract dev:
- **S**: chỉ phân tích tĩnh, dùng lại kết quả RQ1.
- **D**: fuzzer ngẫu nhiên của RQ1.
- **G**: fuzzer được kết quả tĩnh định hướng.

Các tiêu chí so sánh:
- số lỗi tìm được;
- số chuỗi, số giao dịch và thời gian tới lần đầu tìm ra;
- số báo nhầm trên các bản Fixed.

Ngoài ra cần đo đóng góp của từng cơ chế định hướng bằng ablation.

## Đã làm

- `core/static/facts.py`:
  - `FunctionFacts.constants`: các hằng số nguyên hàm dùng, kể cả hằng module và hàm internal đã trải phẳng;
  - `Arithmetic.bits`: số bit của kiểu đích khi ép kiểu xuống kiểu hẹp.
- `core/static/vyper_facts.py` và `core/static/solidity_facts.py` rút trích hai trường trên.
  - Vyper: gấp các biểu thức hằng đơn giản.
  - Solidity: đọc `int_const N` trong `typeDescriptions`.
  - Các JSON tĩnh của RQ1 vẫn đọc được, vì hai trường mới có giá trị mặc định.

## Thiết kế đã thống nhất: định hướng ở mức tổng quát

Chỉ dùng dữ kiện tĩnh và các gợi ý mà detector đã có sẵn (`hints`: `entrypoint`, `target_var`, `seed_actions`). Không viết thêm kiến thức riêng cho từng contract.

| Mã | Cơ chế | Lấy từ tĩnh | Tham khảo |
|---|---|---|---|
| F | Chọn hàm: tăng trọng số hàm bị cảnh báo (theo độ tin cậy) và hàm ghi biến mà hàm đó đọc | `Finding.hints.entrypoint`, `reads`/`writes` | Harvey, AFLGo (fuzzing có hướng), Sailfish |
| Q | Thứ tự giao dịch: đồ thị phụ thuộc đọc-sau-ghi giữa các hàm, sinh chuỗi đi theo cạnh và kết thúc ở hàm bị cảnh báo; chèn hành động môi trường có trong `seed_actions` | `writes.var`, `reads`, `hints.seed_actions` | ConFuzzius, Smartian |
| V | Giá trị seed: hằng số trong mã, biên của kiểu (2^bits, 2^bits ± 1) | `constants`, `Arithmetic.bits` | Smartian, ConFuzzius, Harvey |
| E | Khám phá trạng thái: chọn seed trong corpus theo năng lượng, ưu tiên seed chạm hàm bị cảnh báo; thêm khoá độ phủ def-use biến trạng thái | findings, facts | ItyFuzz, Smartian |

Khi contract không có cảnh báo nào, F và E không có mục tiêu; Q dùng toàn bộ đồ thị, V dùng hằng số trong mã.

## Việc còn lại

1. **`core/guide/__init__.py`**: viết `GuidePlan` và hàm `plan(report, mechanisms={"F","Q","V","E"})`.
2. **`core/dynamic/fuzzer.py`**:
   - thêm `GuidedGenerator(Generator)`;
   - thêm tham số `fuzz(..., guide=None)`;
   - `DynamicReport` thêm trường `config`.
   - Ràng buộc: khi `guide=None`, luồng số ngẫu nhiên phải giữ nguyên, để D trùng từng bit với `rq1/results/raw` và dùng lại được seed 0–4.
3. **`rq2/run_rq2.py`**: theo khuôn `rq1/run_rq1.py`.
   - Cấu hình D, G, G-F, G-Q, G-V, G-E.
   - D và G chạy 40 contract × seed 0–9; ablation chạy 20 bản Vuln × seed 0–4; ngân sách 3000 chuỗi.
   - Tiếp tục được: bỏ qua file raw đã có.
4. **`rq2/analyze_rq2.py`**: thống kê bằng Python thuần, vì không có scipy.
   - Tỷ lệ seed tìm ra.
   - Trung vị số chuỗi tới khi tìm ra, cắt ở ngân sách.
   - Vargha–Delaney Â12 và Mann–Whitney U; kiểm định chính xác Fisher trên tỷ lệ tìm ra (theo Klees et al. 2018).
   - Bảng ablation.
   - Biểu đồ số lỗi tích luỹ theo số chuỗi.
5. **`tests/test_guide.py`**:
   - `plan()` cho đúng hàm mục tiêu và cạnh đọc-sau-ghi;
   - `guide=None` cho kết quả trùng RQ1;
   - G tái lập được;
   - `constants` rút trích đúng cho cả `.vy` và `.sol`.
6. Chạy thực nghiệm trong nền, khoảng 2–3 giờ với 2 tiến trình:
   ```fish
   systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 .venv/bin/python rq2/run_rq2.py
   .venv/bin/python rq2/analyze_rq2.py
   ```
7. Viết `rq2/BaoCao_RQ2.md` với dàn ý:
   - phương pháp và cơ sở tài liệu;
   - thiết lập;
   - kết quả S/D/G;
   - ablation;
   - kiểm định thống kê;
   - thảo luận: định hướng giúp ở đâu, không giúp ở đâu và vì sao;
   - hạn chế: thiết kế trên dev, khả năng tổng quát hoá kiểm tra ở RQ3.

## Ràng buộc

- Chỉ dùng dev; không sửa dataset hay `tests/conftest.py`; `core/` không nhắc tên file heldout.
- Kiểm tra `free -m` trước khi chạy nặng, và chạy trong `systemd-run` có giới hạn RAM.
- `python -m core.datapipe validate` ghi đè `dataset/reports/validation.*`. Sau khi chạy, khôi phục bằng `git checkout -- dataset/reports`.
