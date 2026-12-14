# RQ1. Phân tích tĩnh và phân tích động phát hiện được những lớp lỗi nào?

**Câu hỏi:** Với từng lớp lỗi, phân tích tĩnh phát hiện được bao nhiêu (độ phủ) và báo nhầm bao nhiêu; phân tích động thì sao; lớp nào chỉ một phía thấy được; kết hợp hai phía cải thiện độ phủ và giảm báo nhầm ra sao.

**Báo cáo trả lời câu hỏi:** [`BaoCao_RQ1.md`](BaoCao_RQ1.md).

## Chạy lại

```bash
source .venv/bin/activate              # Python 3.12
python rq1/run_rq1.py                  # 40 contract dev × (tĩnh + 5 seed × 3000 chuỗi), 2 tiến trình, ~30 phút
python rq1/analyze_rq1.py              # CSV + biểu đồ trong rq1/results/
```

Thử nhanh: `python rq1/run_rq1.py --seeds 2 --budget 100 --only reentrancy` (kết quả thô ghi đè `results/raw/`).

Demo một cặp (khoảng 50 giây, không ghi vào `results/`): `python rq1/demo_rq1.py`. Mặc định chạy `rounding/Vuln_RoundingVault.vy` và bản Fixed: S cảnh báo cả hai bản, D chỉ xác nhận bản Vuln, rồi đối chiếu với kết quả đã commit. `--step N` chạy riêng từng bước, `--pair` đổi cặp.

`run_rq1.py` gọi `Dataset().check_ready()` trước: dataset phải khớp `manifest.json`. `run_meta.json` ghi lại `dataset_version`, cấu hình và phiên bản công cụ. Mỗi contract chạy trong một tiến trình mới, nên cùng seed và cùng ngân sách cho cùng `per_sample.csv`. Chỉ thời gian chạy (`timing.csv`) là thay đổi giữa các lần.

## Thành phần dùng

| Phần | Vai trò |
|---|---|
| `core/static/` | Rút trích dữ kiện từ AST (Vyper, Solidity) và chạy 15 detector theo mẫu → `Finding` (lớp lỗi, hàm, độ tin cậy) |
| `core/dynamic/AttackerAgent.vy` | Contract tấn công chung: gọi lại khi nhận ETH, làm người vay chớp nhoáng, gọi nhân danh agent |
| `core/dynamic/harnesses.py` | Cách triển khai từng cặp dev (tham số, thanh khoản, nạn nhân gửi tiền, cách nạn nhân rút ra); không chứa kiến thức về lỗi |
| `core/dynamic/fuzzer.py` | Fuzzer chuỗi giao dịch có corpus; oracle chung O1 (kẻ tấn công có lãi trong cùng block) và O2 (nạn nhân mất > 5%) |

## Kết quả (`results/`)

| File | Nội dung |
|---|---|
| `raw/static/*.json`, `raw/dynamic/*.json` | Kết quả thô: cảnh báo tĩnh; mỗi seed fuzz (tìm ra?, oracle, chuỗi giao dịch đã rút gọn) |
| `per_sample.csv` | Một dòng cho mỗi contract: cảnh báo, số seed tìm ra, khớp hàm lỗi, các cấu hình S/D/S∪D/S∩D |
| `per_class.csv` | Độ phủ trên bản Vuln và báo nhầm trên bản Fixed theo 8 lớp lỗi |
| `summary.csv` | TP/FN/FP/TN, precision, recall, F1 theo cấu hình; tách theo `.vy` / `.sol` |
| `timing.csv` | Thời gian phân tích tĩnh, thời gian và số giao dịch của fuzzer |
| `fig_coverage_by_class.png`, `fig_false_positives.png`, `fig_venn.png` | Biểu đồ dùng trong báo cáo |
