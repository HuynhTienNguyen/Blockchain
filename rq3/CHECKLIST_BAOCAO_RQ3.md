# Checklist & Đề cương chi tiết những nội dung cần đưa vào Báo cáo RQ3

Tài liệu này tổng hợp đầy đủ các hạng mục, số liệu, bằng chứng và ranh giới phát biểu cần có trong báo cáo (Word/PDF/Slide) để trả lời trọn vẹn **Câu hỏi 03** và bám sát phạm vi lỗ hổng DeFi đã đề ra.

---

## 1. Câu hỏi nghiên cứu & Phạm vi nhóm lỗ hổng DeFi

### 1.1. Câu hỏi cần trả lời trực tiếp
> **Câu hỏi 03:** Phương pháp hybrid (`G = Static + Guided Dynamic`) có phát hiện và xác nhận được các lỗ hổng logic kinh tế, liên contract và liên protocol chưa từng xuất hiện trong tập phát triển (kể cả trên các giao thức DeFi thực tế), đồng thời tự sinh được exploit PoC chạy lại được không; nếu bỏ sót thì vì sao?

### 1.2. Đối chiếu 8 nhóm lỗ hổng DeFi trong phạm vi đề bài

Báo cáo nên trình bày rõ **4–5 nhóm trọng tâm** mà RQ3 tập trung đánh giá và chỉ rõ mức độ phủ của từng nhóm trong 3 tầng dữ liệu của repo (`rq3-heldout-v1`, `rq3-extended-v2`, `rq3-production-v1`):

| Nhóm lỗ hổng DeFi | Có trong tập nào của RQ3? | Mẫu đại diện & Bằng chứng |
|---|---|---|
| **1. Price-oracle dependency & price manipulation** *(trọng tâm)* | `v1`, `v2`, `production-v1` | `puppet/Vuln_PuppetPool.vy`, **`harvest-2020-10`** (Harvest Finance, `G` & `D` đều validated) |
| **2. Cross-contract reentrancy** *(trọng tâm)* | `v2`, `production-v1` | `cross_reentrancy/Vuln_ShareVault.vy` + `CollateralBank.vy`, **`cream-amp-2021-08`** (C.R.E.A.M. Finance, **`G` validated 5/5 vs `D` 0/5**) |
| **3. Flash-loan-assisted attacks** *(cơ chế hỗ trợ)* | `v1`, `production-v1` (tag phụ) | `selfie`, `sideentrance`, `truster`; cơ chế hỗ trợ trong `harvest-2020-10` & `cream-amp-2021-08` |
| **4. Liquidation logic** *(trọng tâm)* | `v2` | `liquidation/Vuln_LendingPool.vy` (kèm bản `Fixed_`, dùng cho `rq3/demo.py`: PoC replay `3/3`) |
| **5. Incorrect accounting / rounding** | `v1` (`unstoppable`, `sideentrance`) | `unstoppable/Vuln_UnstoppableVault.vy` (ghi nhận `oracle_gap`); `euler-v1-2023-03` bị chặn ở Bước 2 (`scope_v2.json`) |
| **6. Governance manipulation** | `v1` (`selfie`) | `selfie/Vuln_SimpleGovernance.vy`; `beanstalk-2022-04` bị chặn ở Bước 2 (`scope_v2.json`) |
| **7. Permissionless interaction** | `v1` (`truster`, tiền điều kiện) | `truster/Vuln_TrusterPool.sol` (hàm `flashLoan` cho phép gọi target/data tùy ý) |
| **8. Share inflation / first-depositor** | Chưa có ở `heldout`/`production` | Chỉ có ở `dev/inflation/Vuln_Vault.vy` (ghi rõ trong mục giới hạn) |

---

## 2. Phương pháp, Cổng chống rò rỉ & Quy trình xác nhận PoC (Methodology)

Cần mô tả ngắn gọn 4 điểm then chốt để chứng minh tính khách quan khoa học:
1. **Tách biệt Engine và Ground Truth:**
   - Engine (`S`: `core.static.analyze`, `D`: `fuzz_with_guide(..., mode="D")`, `G`: `build_plan` + `fuzz_with_guide(..., mode="G")`) chỉ nhận contract/ABI/World setup trung tính; tuyệt đối không nhận nhãn, giao dịch tấn công hay đáp án.
2. **4 mức bằng chứng tách bạch (đơn vị chính là sample/incident, không đếm trùng theo seed):**
   - `flagged` (cảnh báo tĩnh `S`) → `candidate_found` (kích hoạt oracle `O1`/`O2`) → `replayed` (`3/3` lần chạy lại trên `World` sạch độc lập qua [replay.py](replay.py)) → `validated` (đối chiếu hậu quả thực tế, bác bỏ lãi hợp lệ hay nested call không gây thiệt hại).
3. **Cổng nhận mẫu & Khóa giao thức cho Production (`rq3/realworld/`):**
   - Kiểm tra revision & SHA-256 nguồn cục bộ, đối chiếu runtime bytecode on-chain tại `preincident_block` ([verify_bytecode.py](realworld/verify_bytecode.py)), trích xuất snapshot offline có SHA-256 ([snapshot_step3.py](realworld/snapshot_step3.py)), và đạt 5 cổng kiểm định ([check_admission.py](realworld/check_admission.py): `clean_setup`, `normal_behavior`, `negative_control`, `reference_effect`, `three_fresh_replays`).
   - Bộ chấm hậu quả [adjudicate.py](realworld/adjudicate.py) thực thi nghiêm quy tắc `reject_if` (ví dụ Harvest bắt buộc có `victim_loss > 0`, không tính lãi giao dịch `O1` đơn thuần).
4. **Cấu hình khóa cố định chung:** Seeds `[0, 1, 2, 3, 4]`, ngân sách `3.000` chuỗi/seed, tối đa `10` action cấp cao (`MAX_LEN = 10`), timeout `600s`/run, replay `3` lần.

---

## 3. Kết quả thực nghiệm cần đưa vào báo cáo

### 3.1. Tầng 1 — Tập Heldout chưa thấy trước (`rq3-heldout-v1`, 6 mẫu DVDF port)
Nguồn: [run_meta.json](results/run_meta.json) (`git_commit = be4e8d3958f20994b5c86faf09b192d475799cf2`, `dataset_version = 961130b4b17c`), [summary.md](results/summary.md), [validation.json](results/validation.json).

- **Bảng số liệu:** `S` gắn cờ **4/6** (`puppet`, `sideentrance`, `truster`, `unstoppable`); `D` và `G` đều đạt **0/6** (`25` exhausted, `5` error trên `puppet`).
- **Phân tích nguyên nhân bỏ sót (bắt buộc nêu rõ bằng chứng):**
  1. `puppet`: Cả `5/5` seed lỗi `KeyError: 'USDC'` ([D_seed0.json](results/raw/puppet__Vuln_PuppetPool/D_seed0.json)) do fuzzer `v1` gán cứng `["WETH", "USDC"]` ở hành động `swap`.
  2. `unstoppable`: `oracle_gap` — lỗi DoS vĩnh viễn không tạo lãi `O1` hay mất ví nạn nhân `O2`.
  3. `truster`, `sideentrance`, `selfie`, `freerider`: Hết ngân sách `3.000` chuỗi do cần chuỗi callback có cấu trúc hoặc chuỗi 4 bước kèm tua thời gian.

### 3.2. Tầng 2 — Vòng mở rộng sau sửa lỗi (`rq3-extended-v2`, 3 mẫu lỗi + 2 mẫu `Fixed_` đo FPR)
Nguồn: [summary_v2.md](results_v2/summary_v2.md), [fuzzer.py](../core/dynamic/fuzzer.py).

- **Cải tiến kỹ thuật:** Sửa `swap` lấy token động từ `world.tokens` (hết `KeyError: 'USDC'`).
- **Bảng số liệu:**
  - `S`: Vuln Flagged `2/3`, Safe Flagged (Static FP) `1/2`, Errors `0`.
  - `D`: Vuln Replayed (Recall) **`3/3`** (phát hiện cả `Vuln_ShareVault`, `Vuln_LendingPool` và `puppet/Vuln_PuppetPool.vy`), Safe Replayed (Dyn FPR) **`0/2`**, Errors `0`.
  - `G`: Vuln Replayed `2/3` (`Vuln_ShareVault` 5/5 seed so với `D` 1/5 seed; `Vuln_LendingPool` 5/5 seed), Safe Replayed `1/2` (phát hiện lỗi thiết kế ở contract phụ `CollateralBank.borrow()` không khóa cổ phần khi vay trên `Fixed_ShareVault`).

### 3.3. Tầng 3 — Incident Production thực tế (`rq3-production-v1`)
Nguồn: [run_meta.json](realworld/results_production/run_meta.json) (`protocol_sha256 = 37c678a2215bd8e8ce9c15df1773e002185ffbbfc2ffe2e7adfc027d93c515b3`, `git_commit = 350931a88e79f5d917f32037d4a8c127d23a0bc3`), [summary_production.md](realworld/results_production/summary_production.md), [scope_v2.json](realworld/scope_v2.json).

- **Cổng nhận mẫu:** `harvest-2020-10` (block `11129473`, `VaultUSDC`/`VaultUSDT` `compiled_match=True`) và `cream-amp-2021-08` (block `13124590`, `crAMP`/`Comptroller` `compiled_match=True`) đạt `ADMISSIBLE`; `beanstalk-2022-04` và `euler-v1-2023-03` bị chặn ở Bước 2 (được công bố mất độ phủ minh bạch trong `scope_v2.json`).
- **Bảng số liệu:**
  - `harvest-2020-10`: `S` `1/1` flagged; `D` `5/5` found → **`2/5` replayed & validated**; `G` `5/5` found → **`1/5` replayed & validated** (các candidate chỉ có `O1` không có `O2` bị `adjudicate_poc` loại).
  - `cream-amp-2021-08` (`cross_contract_reentrancy`): `S` `1/1` flagged; `D` **`0/5`** (`5/5` exhausted); **`G` `5/5` found → `5/5` replayed & validated**.
  - **Tổng hợp:** `G` đạt **`2/2`** mẫu production (so với `D` `1/2`), `0` timeout, `0` error; toàn bộ **8/8** file pytest PoC tự sinh (`rq3/realworld/results_production/poc/test_poc_*.py`) chạy lại pass (`8 passed in 9.45s`).

---

## 4. Demo trực tiếp & Minh họa PoC khi thuyết trình

1. **Live Demo (`rq3/demo.py`):**
   - Lệnh: `.\.venv\Scripts\python.exe -m rq3.demo`
   - Trình diễn 4 bước (`Static` → `Guided Fuzzing G` → `PoC Artifact + hash` → `3x Replay`) trên `liquidation/Vuln_LendingPool.vy` (`profit_usd=2000.00`, `sequences=121`, `txs=301`, `replayed=True 3/3`).
2. **Chạy lại PoC Production tự sinh (`pytest`):**
   - Lệnh: `.\.venv\Scripts\python.exe -m pytest -q rq3\realworld\results_production\poc` (`8 passed`).
3. **Minh họa hình/log trong slide:**
   - Trích log lỗi `KeyError: 'USDC'` ở `v1` ([D_seed0.json](results/raw/puppet__Vuln_PuppetPool/D_seed0.json)) đối chiếu với bảng kết quả `v2` & `production-v1` để làm nổi bật đóng góp của guidance `G` trên `C.R.E.A.M. Finance` (`5/5` vs `0/5`).

---

## 5. Kết luận trả lời Câu hỏi 03 & Ranh giới phát biểu (Claim Boundary)

- **Câu trả lời tổng hợp:**
  - Trên tập port `rq3-heldout-v1` ban đầu, công cụ gốc đạt `0/6` PoC tự sinh do 1 lỗi kỹ thuật (`KeyError: 'USDC'`), 1 khoảng trống oracle (`oracle_gap` DoS) và giới hạn callback đa bước.
  - Sau khi sửa lỗi `swap` và đánh giá trên các mẫu mở rộng (`v2`) cùng 2 incident production đã qua cổng kiểm định (`Harvest Finance 2020-10` và `C.R.E.A.M. Finance 2021-08`), phương pháp **hybrid (`G`) đã phát hiện, xác nhận hậu quả và sinh được PoC `pytest` chạy lại `3/3` lần** cho cả **2/2** incident production (vượt trội `D` `1/2` ở lỗi `cross_contract_reentrancy`).
- **Ranh giới bắt buộc phải ghi rõ (tránh suy rộng quá mức):**
  1. Các incident production là **incident lịch sử công khai** chạy trên mô hình trạng thái snapshot offline — **không** chứng minh việc tìm ra lỗ hổng zero-day mới trên mainnet trực tiếp.
  2. Không ước lượng được FPR trên tập `v1` và `production-v1` vì không có mẫu an toàn production đi kèm (FPR chỉ đo trên 2 mẫu `Fixed_` ở vòng `v2`).
  3. Độ phủ `governance_manipulation` (Beanstalk) và `incorrect_accounting_or_rounding` (Euler) ở tầng production chưa được kiểm chứng do 2 case này bị chặn tại cổng đối chiếu bytecode Bước 2.
