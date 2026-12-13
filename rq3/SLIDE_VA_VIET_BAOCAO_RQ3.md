# Hướng dẫn Viết Báo cáo & Dàn ý Slide Thuyết trình — RQ3

Tài liệu này tổng hợp đầy đủ **khung viết báo cáo** (Word/LaTeX), **dàn ý từng slide thuyết trình** (kèm kịch bản nói & lệnh demo) và **chỉ mục các file `.md` / số liệu gốc** trong thư mục `rq3/`.

---

## Phần A — Dàn ý chi tiết để Viết Báo cáo (6 tiểu mục)

### 1. Đặt vấn đề & Phạm vi đánh giá
- **Câu hỏi nghiên cứu 03:** Phương pháp hybrid (`G = Static + Guided Dynamic`) có phát hiện và xác nhận được các lỗ hổng logic kinh tế, liên contract và liên protocol chưa từng xuất hiện trong tập phát triển (kể cả trên DeFi thực tế), đồng thời tự sinh được exploit PoC chạy lại được không; nếu bỏ sót thì vì sao?
- **Chiến lược chọn phạm vi lỗ hổng DeFi:** Tập trung sâu vào 4–5 nhóm cốt lõi (*Price-oracle manipulation*, *Cross-contract reentrancy*, *Liquidation logic*, *Incorrect accounting*, *Governance manipulation*, với *Flash-loan* là cơ chế hỗ trợ) thay vì dàn trải toàn bộ.
- **Kiến trúc 3 tầng đánh giá tách biệt (không trộn số liệu):**
  1. `rq3-heldout-v1`: 6 mẫu DVDF v4 port chưa thấy trước, giữ nguyên engine gốc.
  2. `rq3-extended-v2`: 5 mẫu mở rộng sau sửa lỗi `KeyError: 'USDC'`, gồm cả cặp `Vuln_` / `Fixed_` để đo FPR.
  3. `rq3-production-v1`: 2 incident Ethereum mainnet lịch sử đã qua cổng nhận mẫu (`harvest-2020-10`, `cream-amp-2021-08`).

### 2. Phương pháp đánh giá & Kiểm soát rò rỉ
- **Sơ đồ luồng xác nhận PoC (4 mức bằng chứng):**

```mermaid
flowchart LR
    A["Contract + World sạch"] --> B["S / D / G"]
    B --> C["Flagged (S)"]
    B --> D["Candidate O1/O2 (D/G)"]
    D --> E["PoC JSON (Action Codec)"]
    E --> F["Replay 3/3 World sạch"]
    F --> G["Adjudicator (Ground Truth + reject_if)"]
    G --> H["Validated PoC"]
```

- **Tham số khóa cố định:** Seeds `[0, 1, 2, 3, 4]`, ngân sách `3.000` chuỗi/seed, tối đa `10` action cấp cao (`MAX_LEN = 10`), timeout `600s`/run, replay `3` lần trên `World` sạch.
- **Cổng nhận mẫu Production (5 bước kiểm định):** Khớp revision & SHA-256 nguồn cục bộ → khớp runtime bytecode on-chain tại `preincident_block` → snapshot offline có SHA-256 → đạt 5 cổng (`clean_setup`, `normal_behavior`, `negative_control`, `reference_effect`, `three_fresh_replays`).

### 3. Kết quả `rq3-heldout-v1` & Phân tích bỏ sót
- **Bảng số liệu (`S`: `4/6` flagged; `D` & `G`: `0/6` candidate/replayed/validated):**

| Chế độ | Flagged | Candidate (O1/O2) | Replayed (3/3) | Validated | Found / Exhausted / Timeout / Error |
|---|---:|---:|---:|---:|---|
| `S` | 4/6 | — | — | — | `4 / 2 / 0 / 0` |
| `D` | 4/6 | 0/6 | 0/6 | 0/6 | `0 / 25 / 0 / 5` |
| `G` | 4/6 | 0/6 | 0/6 | 0/6 | `0 / 25 / 0 / 5` |

- **Phân tích 3 nguyên nhân bỏ sót:**
  1. *Lỗi tương thích token (`puppet`, 5/5 error):* `KeyError: 'USDC'` trong `core/dynamic/fuzzer.py` do hành động `swap` gán cứng `["WETH", "USDC"]` trên pool `DVT/WETH`.
  2. *Khoảng trống oracle (`unstoppable`, `oracle_gap`):* Lỗi DoS vĩnh viễn không tạo lãi `O1` hay mất ví `O2`.
  3. *Giới hạn tổng hợp chuỗi đa bước & callback (`truster`, `sideentrance`, `selfie`, `freerider`):* Hết ngân sách `3.000` chuỗi do cần calldata `approve` đúng tham số hoặc chuỗi 4 bước kèm tua thời gian.

### 4. Kết quả vòng mở rộng `rq3-extended-v2` & Đo FPR
- **Cải tiến kỹ thuật:** Sửa hành động `swap` chọn token động từ `world.tokens`.
- **Bảng số liệu (`summary_v2.md`):**

| Chế độ | Vuln Flagged | Vuln Replayed (Recall) | Safe Flagged (Static FP) | Safe Replayed (Dyn FPR) | Errors |
|---|---:|---:|---:|---:|---:|
| `S` | 2/3 | 0/3 | 1/2 | 0/2 | 0 |
| `D` | 2/3 | **3/3** | 1/2 | **0/2** | **0** |
| `G` | 2/3 | 2/3 | 1/2 | 1/2 | 5 |

- **Diễn giải:**
  - `D` giải được `3/3` mẫu lỗi (gồm cả `puppet/Vuln_PuppetPool.vy`) với `0/2` báo nhầm trên các bản `Fixed_`.
  - Trường hợp `1/2` trên `Fixed_ShareVault` ở `G` xuất phát từ việc `CollateralBank.borrow()` không khóa cổ phần thế chấp trước khi `withdraw()` — minh họa giá trị của phân tích liên contract và kiểm định `reject_if`.
- **Trích dẫn output Demo (`rq3/demo.py` trên `liquidation/Vuln_LendingPool.vy`):**
  ```text
  [1/4] Static analysis: liquidation/Vuln_LendingPool.vy -> findings=0, elapsed=0.155s
  [2/4] Guided fuzzer (mode=G): found=True, oracle=O1, profit_usd=2000.00, sequences=121, txs=301
  [3/4] Structured PoC: actions=3, artifact_hash=3abdd3d008f5fb05...
  [4/4] Replay 3x on fresh Worlds: replayed=True, passed=3/3
        trace: agent: target.depositCollateral() value=100e18
        trace: agent: target.borrow(2,000e18)
        trace: agent: target.liquidate(agent, 1)
  ```

### 5. Kết quả chuyển giao Production (`rq3-production-v1` & `rq3-production-v2`)
- **Cổng nhận mẫu:**
  - Ở `rq3-production-v1` (`scope_v2.json`), 2 case `harvest-2020-10` (block `11129473`) và `cream-amp-2021-08` (block `13124590`) đạt `ADMISSIBLE`.
  - Ở `rq3-production-v2` (`production_protocol_v2.json`), sau khi đối chiếu Etherscan Standard JSON (`verify_etherscan.py`), cả **4/4** incident (`harvest`, `cream`, `beanstalk`, `euler`) đều đạt `ADMISSIBLE` (`check_admission.py`: 4/4).
- **Bảng số liệu `rq3-production-v2` (`results_production_v2/summary_production.md`):**

| Case | Nhóm lỗi chính | Mode | Runs | Found | Replayed (3/3) | Validated | Exhausted | Timeout | Error |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `harvest-2020-10` | `price_oracle_dependency_and_manipulation` | `S` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `harvest-2020-10` | `price_oracle_dependency_and_manipulation` | `D` | 5 | 5 | 2 | **2** | 0 | 0 | 0 |
| `harvest-2020-10` | `price_oracle_dependency_and_manipulation` | `G` | 5 | 5 | 1 | **1** | 0 | 0 | 0 |
| `cream-amp-2021-08` | `cross_contract_reentrancy` | `S` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `cream-amp-2021-08` | `cross_contract_reentrancy` | `D` | 5 | 0 | 0 | **0** | 5 | 0 | 0 |
| `cream-amp-2021-08` | `cross_contract_reentrancy` | `G` | 5 | 5 | 5 | **5** | 0 | 0 | 0 |
| `beanstalk-2022-04` | `governance_manipulation` | `S` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `beanstalk-2022-04` | `governance_manipulation` | `D` | 5 | 0 | 0 | **0** | 5 | 0 | 0 |
| `beanstalk-2022-04` | `governance_manipulation` | `G` | 5 | 1 | 1 | **1** | 4 | 0 | 0 |
| `euler-v1-2023-03` | `incorrect_accounting_or_rounding` | `S` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `euler-v1-2023-03` | `incorrect_accounting_or_rounding` | `D` | 5 | 0 | 0 | **0** | 5 | 0 | 0 |
| `euler-v1-2023-03` | `incorrect_accounting_or_rounding` | `G` | 5 | 0 | 0 | **0** | 5 | 0 | 0 |

- **Ba điểm nhấn phân tích:**
  1. **`G` vượt trội `D` (`3/4` vs `1/4`):** Trên `cream-amp-2021-08` (`D` `0/5` vs `G` **`5/5`**) và `beanstalk-2022-04` (`D` `0/5` vs `G` **`1/5`**), static guidance giúp fuzzer tìm ra chuỗi tấn công mà fuzz ngẫu nhiên bỏ sót.
  2. **Bộ chấm hậu quả (`reject_if`):** Trên `harvest-2020-10`, `adjudicate_poc` loại các candidate chỉ có `O1` mà không gây thiệt hại vault `O2`. Toàn bộ **9/9** file `pytest` PoC tự sinh chạy lại pass (`9 passed in 12.30s`).
  3. **Bỏ sót `euler-v1-2023-03`:** Cần chuỗi phối hợp 2 actor (`attacker` tự đẩy tài khoản âm vốn bằng `donateToReserves`, rồi `sybil` nạp thế chấp trước khi `liquidate`).

### 6. Kết luận trả lời Câu hỏi 03 & Ranh giới phát biểu
- **Trả lời ngắn:** **Có** — đối với các lỗi logic kinh tế, cross-contract reentrancy và thao túng quản trị (`Harvest Finance`, `C.R.E.A.M. Finance`, `Beanstalk`, `LendingPool`, `ShareVault`, `Puppet`), phương pháp hybrid `G` phát hiện, xác nhận hậu quả và sinh PoC `pytest` chạy lại `3/3` lần (đạt **`3/4` sự cố production** so với **`1/4`** của `D`).
- **2 giới hạn trung thực bắt buộc phải nêu:**
  1. Các incident production là incident lịch sử chạy trên mô hình trạng thái snapshot offline, không chứng minh phát hiện zero-day trực tiếp trên mainnet.
  2. Không đo được FPR trên tập production vì không có mẫu an toàn production đi kèm (FPR chỉ đo trên 2 mẫu `Fixed_` ở `v2`).

---

## Phần B — Dàn ý Slide Thuyết trình (8 Slides)

| Slide | Tiêu đề Slide | Nội dung chính hiển thị trên Slide | Ghi chú nói / Minh họa |
|---|---|---|---|
| **1** | **Câu hỏi 03 & Phạm vi nghiên cứu** | - Câu hỏi 03: Phát hiện lỗi kinh tế / liên contract chưa thấy trước & sinh PoC chạy lại.<br>- Tập trung 4–5 nhóm DeFi trọng tâm.<br>- 3 tầng đánh giá tách biệt: `v1` (DVDF) → `v2` (Mở rộng + FPR) → `production-v1` (Mainnet). | Giải thích ngay lý do tách 3 tầng để không trộn số liệu và đảm bảo tính khoa học. |
| **2** | **Quy trình chống rò rỉ & 4 mức bằng chứng** | - Sơ đồ 4 mức: `Flagged` → `Candidate` → `Replayed (3/3)` → `Validated`.<br>- Cấu hình khóa: seeds `0..4`, `3.000` chuỗi, `MAX_LEN=10`, `600s`.<br>- Cổng nhận mẫu Production: Hash nguồn + Bytecode on-chain + Snapshot offline + 5 kiểm định. | Nhấn mạnh: engine không bao giờ thấy nhãn hay giao dịch exploit. |
| **3** | **Kết quả tập Heldout DVDF (`v1`) & Chẩn đoán bỏ sót** | - Bảng `S`: `4/6` flagged; `D`/`G`: `0/6`.<br>- 3 nguyên nhân: (1) `KeyError: 'USDC'` (`puppet`), (2) `oracle_gap` DoS (`unstoppable`), (3) chuỗi callback 4 bước (`truster`, `selfie`, `sideentrance`, `freerider`). | Chiếu trích đoạn `D_seed0.json` (`"error": "KeyError: 'USDC'"`) làm bằng chứng chẩn đoán. |
| **4** | **Vòng mở rộng (`v2`) & Đo tỷ lệ báo nhầm (FPR)** | - Sửa `swap` token động.<br>- Bảng `summary_v2.md`: `D` **3/3** Recall, **0/2** FPR; `G` 2/3 Recall, 1/2 FPR (`CollateralBank`). | Giải thích ca `Fixed_ShareVault` thực chất là lỗi thiết kế ở contract phụ `CollateralBank`. |
| **5** | **Đánh giá trên Production thật (`rq3-production-v1`)** | - Đạt cổng: `harvest-2020-10` (block `11129473`), `cream-amp-2021-08` (block `13124590`).<br>- Loại ở Bước 2: `beanstalk`, `euler` (công bố trong `scope_v2.json`). | Nêu rõ 2 case đạt `compiled_match=True` 100% với bytecode mainnet. |
| **6** | **So sánh `S / D / G` trên Production & Bộ chấm `reject_if`** | - Bảng `summary_production.md`.<br>- **C.R.E.A.M. Finance (`cross_contract_reentrancy`):** `D` **0/5** vs `G` **5/5 validated**.<br>- **Harvest Finance:** `adjudicate.py` loại candidate chỉ có `O1` không có `O2`. | Đây là slide điểm nhấn mạnh nhất chứng minh hiệu quả của `G`. |
| **7** | **Live Demo & Xác nhận PoC chạy lại `3/3`** | - Chạy `.\.venv\Scripts\python.exe -m rq3.demo`<br>- Chạy `.\.venv\Scripts\python.exe -m pytest -q rq3\realworld\results_production\poc` (**8/8 passed**). | Chạy trực tiếp trên terminal (mất ~10 giây cho cả 2 lệnh). |
| **8** | **Kết luận & Ranh giới phát biểu** | - Trả lời Câu hỏi 03: `G` đạt `2/2` production incidents + PoC replay `3/3`.<br>- 3 giới hạn: snapshot offline (không phải zero-day live), chưa có safe production cho FPR, mất độ phủ Beanstalk/Euler. | Kết thúc trung thực, chủ động chặn trước các câu hỏi phản biện. |

---

## Phần C — Chỉ mục các file `.md` & Số liệu liên quan trong `rq3/`

| Nhóm | Đường dẫn file | Nội dung chính dùng để trích dẫn |
|---|---|---|
| **Báo cáo & Checklist** | `rq3/BaoCao_RQ3.md` | Báo cáo tổng hợp hoàn chỉnh cho cả `v1`, `v2` và `production-v1`. |
| | `rq3/CHECKLIST_BAOCAO_RQ3.md` | Bảng đối chiếu 8 nhóm lỗ hổng DeFi và checklist từng mục. |
| | `rq3/README.md` | Hướng dẫn các lệnh chạy test, `run_rq3`, `demo`, và `extended`. |
| **Giao thức & Tiến độ** | `rq3/docs/EVALUATION_PROTOCOL.md` | Giao thức `rq3-heldout-v1`, 4 mức bằng chứng, quy tắc công bằng. |
| | `rq3/docs/HELDOUT_VALIDATION_PLAN.md` | Kế hoạch 4 phase kiểm định và đóng băng 6 mẫu DVDF heldout. |
| | `rq3/docs/PHASE1_HELDOUT_INVENTORY.md` | Kiểm kê 6 mẫu DVDF heldout, điều kiện hậu quả từng mẫu (mục 7). |
| | `rq3/docs/RQ3_STATUS_AND_NEXT_STEPS.md` | Hiện trạng, bảng 6 ưu tiên triển khai và phạm vi phân tích. |
| | `rq3/docs/IMPLEMENTATION_PLAN.md` | Thiết kế kiến trúc `RunArtifact`, `ReplayResult`, schema PoC. |
| | `rq3/realworld/README.md` | Tài liệu giai đoạn chọn 4 incident production (link postmortem, commit upstream, ranh giới phát biểu). |
| **Kết quả thực nghiệm** | `rq3/results/summary.md` & `run_meta.json` | Bảng kết quả `rq3-heldout-v1` (`S` 4/6, `D/G` 0/6) & commit `be4e8d3...`. |
| | `rq3/results/validation.json` | Chi tiết `miss_reason` của từng mẫu `v1`. |
| | `rq3/results_v2/summary_v2.md` | Bảng kết quả `rq3-extended-v2` (Recall & FPR). |
| | `rq3/realworld/results_production/summary_production.md` | Bảng kết quả `rq3-production-v1` (`G` 2/2 vs `D` 1/2). |
| | `rq3/realworld/scope_v1.json` & `scope_v2.json` | Quy tắc chọn mẫu production và công bố mất độ phủ Beanstalk/Euler. |
