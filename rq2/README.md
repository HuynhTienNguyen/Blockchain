# RQ2. Dùng kết quả tĩnh để định hướng thực thi động có hiệu quả hơn không?

**Câu hỏi:** So sánh 3 cấu hình (chỉ tĩnh, chỉ fuzzer ngẫu nhiên, tĩnh định hướng fuzzer) về số lỗi tìm được, số giao dịch và thời gian tới khi tìm ra lỗi; cơ chế định hướng nào (chọn hàm, thứ tự giao dịch, giá trị seed, khám phá trạng thái) đóng góp nhiều nhất.

**Báo cáo trả lời câu hỏi:** [`BaoCao_RQ2.md`](BaoCao_RQ2.md) *(viết sau khi có số liệu)*. Tiến độ: [`TienDo_RQ2.md`](TienDo_RQ2.md).

## Bốn cơ chế định hướng (`core/guide`)

Tất cả chỉ đọc `StaticReport` (facts + findings) của RQ1, không chứa kiến thức riêng cho từng contract.

| Mã | Cơ chế | Lấy từ tĩnh |
|---|---|---|
| F | Chọn hàm: tăng trọng số hàm bị cảnh báo (theo độ tin cậy) và hàm ghi biến mà hàm đó đọc | `Finding.hints.entrypoint`, `reads`/`writes` |
| Q | Thứ tự giao dịch: đồ thị đọc-sau-ghi giữa hàm; dịch `hints.seed_actions` thành hành động môi trường | `writes.var`, `reads`, `hints.seed_actions` |
| V | Giá trị seed: hằng số trong mã + biên của phép ép kiểu hẹp | `FunctionFacts.constants`, `Arithmetic.bits` |
| E | Khám phá trạng thái: ưu tiên năng lượng cho seed trong corpus chạm tới hàm bị cảnh báo | findings, facts |

Tham khảo: Smartian (Choi et al. 2021), ConFuzzius (Torres et al. 2021), Harvey (Wüstholz & Christakis 2020), ItyFuzz (Shou et al. 2023), Sailfish (Bose et al. 2022).

## Chạy lại

```bash
source .venv/bin/activate              # Python 3.12
python rq2/run_rq2.py                   # D, G trên 40 contract × 10 seed; 4 ablation trên 20 Vuln × 5 seed
python rq2/analyze_rq2.py               # CSV + biểu đồ trong rq2/results/
```

Thử nhanh: `python rq2/run_rq2.py --configs D G --seeds 2 --budget 300 --only reentrancy`.

Chạy lại được / tiếp tục được: mỗi file raw đã có được bỏ qua; với D và seed < 5 (ngân sách 3000) thì dùng lại kết quả RQ1 vì `guide=None` cho kết quả trùng từng bit.

## Cấu hình so sánh

| Cấu hình | Mô tả |
|---|---|
| S | Chỉ phân tích tĩnh (lấy lại từ RQ1) |
| D | Fuzzer ngẫu nhiên của RQ1 (`guide=None`) |
| G | Fuzzer có định hướng đầy đủ F+Q+V+E |
| G-F, G-Q, G-V, G-E | Ablation: bỏ lần lượt từng cơ chế |

## Kết quả (`results/`)

| File | Nội dung |
|---|---|
| `raw/<config>/<slug>__s<seed>.json` | DynamicReport mỗi lần chạy |
| `per_run.csv`, `per_contract.csv` | một dòng / lần chạy; một dòng / (config, contract) |
| `summary.csv` | số lỗi, tỷ lệ tìm ra, báo nhầm, trung vị số chuỗi theo config |
| `ablation.csv` | đóng góp của F/Q/V/E |
| `stats.csv` | Â12, Mann–Whitney, Fisher (G vs D) |
| `fig_cumulative.png`, `fig_seq_to_find.png` | biểu đồ |
