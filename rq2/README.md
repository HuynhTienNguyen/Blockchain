# RQ2. Dùng kết quả tĩnh để định hướng thực thi động có hiệu quả hơn không?

**Câu hỏi:** So sánh các cấu hình (chỉ tĩnh `S`, `S≥med`, chỉ fuzzer ngẫu nhiên `D`, tĩnh định hướng fuzzer `G`, các kết hợp và 3 biến thể ablation `G_prio`, `G_seq`, `G_seed`) về độ phủ (recall), cảnh báo sai (FP), F1, số chuỗi/giao dịch, thời gian tới khi tìm ra lỗi và khám phá trạng thái.

**Báo cáo trả lời câu hỏi:** [`BaoCao_RQ2.md`](BaoCao_RQ2.md).

## Chạy lại

```bash
# Kích hoạt môi trường Python 3.12 (.venv)
python rq2/run_rq2.py                  # 40 contract dev × 5 seed × 3000 chuỗi (D, G + ablation trên Vuln_)
python rq2/analyze_rq2.py              # sinh các bảng CSV và 5 biểu đồ trong rq2/results/
```

Thử nhanh: `python rq2/run_rq2.py --seeds 2 --budget 300 --only oracle --skip-ablation`

Demo một contract (khoảng 45 giây, không ghi vào `results/`): `python rq2/demo_rq2.py`. Mặc định chạy `reentrancy/Vuln_EthVault.vy`: cảnh báo tĩnh, kế hoạch định hướng, D hết 3000 chuỗi không tìm ra, G tìm ra sau 5 chuỗi, rồi đối chiếu với kết quả đã commit. `--step N` chạy riêng từng bước, `--file` đổi contract.

`run_rq2.py` gọi `Dataset().check_ready()` trước khi chạy. Mỗi contract chạy trong tiến trình riêng (`maxtasksperchild=1`), xen kẽ `D` và `G` trên từng seed để so sánh công bằng và tái lập hoàn toàn với cùng `seed` và `dataset_version`.

Kiểm định thống kê D và G trên từng bản `Vuln_` (Mann–Whitney chính xác, hệ số Vargha–Delaney Â12): `python rq2/stats_rq2.py`, đọc kết quả thô và ghi `rq2/results/stats.csv`.

## Thành phần dùng

| Phần | Vai trò |
|---|---|
| `core/static/` | Rút trích `ContractFacts` và 15 detector → `StaticReport` (`Finding.hints`, `reads`/`writes`) |
| `core/dynamic/` | `World`, `harnesses.py`, `AttackerAgent.vy`, `Executor` và oracle chung `O1`/`O2` |
| `core/guide/plan.py` | Chuyển `StaticReport` thành `GuidancePlan` độc lập ngôn ngữ (trọng số hàm, đồ thị Def-Use, `SeqTemplate`, đặc tả seed) |
| `core/guide/fuzzer.py` | `GuidedGenerator` & `fuzz_with_guide` (hỗ trợ `D`, `G`, `G_prio`, `G_seq`, `G_seed` và ghi đường cong độ phủ) |

## Kết quả (`results/`)

| File | Nội dung |
|---|---|
| `raw/static/*.json`, `raw/<mode>/*.json` | Kết quả thô từng contract và 5 seed (kèm `cov_curve`, `trace`, `seconds`) |
| `per_sample.csv` | 40 dòng: chỉ số `S`, `D`, `G`, `speedup_seq`, `speedup_txs`, `G_unlocked`, và kết quả ablation |
| `summary.csv` | `TP/FN/FP/TN`, precision, recall, F1, trung vị chuỗi/tx cho 10 cấu hình (tất cả, `.vy`, `.sol`) |
| `ablation.csv` | So sánh `D`, `G_prio`, `G_seq`, `G_seed`, `G` trên 20 bản `Vuln_` |
| `coverage_curve.csv` | Độ phủ hành vi trung bình và độ lệch chuẩn tại các mốc 1–3.000 chuỗi trên 20 bản `Fixed_` |
| `timing.csv` | Thời gian tĩnh, thời gian fuzz và tổng thời gian hybrid cho từng contract |
| `stats.csv` | Kiểm định D so với G theo số chuỗi trên từng bản `Vuln_` (Â12, p) |
| `fig_*.png` (5 ảnh) | 5 biểu đồ minh chứng dùng trong `BaoCao_RQ2.md` |
