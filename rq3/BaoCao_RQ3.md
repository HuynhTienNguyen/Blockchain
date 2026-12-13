# Báo cáo RQ3 — Kết quả lịch sử trên DVDF và khả năng sinh PoC

> **Phạm vi dataset:** RQ1/RQ2 dùng split dev từ DeFiVulnLabs; RQ3 chọn Damn Vulnerable DeFi v4 (DVDF) làm nguồn challenge. Báo cáo này ghi cohort lịch sử `rq3-heldout-v1`, gồm sáu mẫu đã được chạy và xem kết quả; không dùng cohort này làm bằng chứng trên mẫu chưa dùng. `rq3-extended-v2` là vòng khám phá sau v1. Giữ nguyên số liệu lịch sử, không gộp hai vòng với cohort mới. DVDF là bộ thử thách học tập, không đại diện cho protocol DeFi production. Xem [README.md](README.md#phạm-vi-dataset-đã-chốt) để biết phạm vi kết luận RQ3.

## 1. Phạm vi câu hỏi và giao thức lịch sử

**Câu hỏi đánh giá cho cohort kế tiếp (chưa có kết quả):** Với engine đã đóng băng, công cụ có phát hiện và xác nhận được lỗi logic kinh tế/liên contract trong cohort challenge DVDF mới do nhóm đăng ký trước, đồng thời sinh PoC replay được không? Câu hỏi này không kiểm chứng lỗ hổng mới trên protocol production; cohort mới cũng không được gọi là blind đối với nhóm nghiên cứu.

**Cohort đã chọn và khóa digest, chưa chạy:** `rq3-dvdf-preregistered-v2` gồm `the-rewarder`, `shards`, `climber`, `curvy-puppet` và `puppet-v3`, với ground truth riêng theo mẫu. Năm nhóm phân tích theo sample thuộc bốn họ lỗi rộng: accounting, governance, price-oracle dependency và cross-contract read-only reentrancy; Curvy Puppet còn có hậu quả liquidation. Các họ lỗi rộng có giao với dev hoặc lượt lịch sử, nên đây là challenge implementations chưa dùng trước đó, không phải lớp lỗ hổng mới. Snapshot nguồn/công cụ giai đoạn 2 đã commit, nhưng cohort chưa tích hợp đầy đủ vào manifest/harness, hai mẫu cần mainnet fork cố định chưa có setup offline đã kiểm chứng, và chưa có kết quả S/D/G. Xem [biên bản chọn cohort và ground truth](docs/COHORT_SELECTION_AND_GROUND_TRUTH_V2.md).

Báo cáo bên dưới chỉ trình bày kết quả lịch sử của `rq3-heldout-v1`; các kết quả đó chưa trả lời câu hỏi đánh giá cho cohort kế tiếp.

### Thiết lập thực nghiệm đã khóa (`rq3-heldout-v1`)
- **Tài liệu giao thức:** [evaluation_protocol.json](evaluation_protocol.json) (`protocol_sha256 = 9079799df9f1178ea3d89654068bc2bb1a595ce63a6b47507691e9be5fa5407c`).
- **Dữ liệu:** `dataset_version = 961130b4b17c`, gồm **6 mẫu** `split=heldout, role=sample` (3 Vyper, 3 Solidity) và 2 contract support (`FreeRiderNFT.sol`, `SelfiePool.vy`), không có mẫu `Fixed_` hay `lien_contract` trong tập này.
- **Khóa phiên bản công cụ ([run_meta.json](results/run_meta.json)):**
  - `git_commit`: `be4e8d3958f20994b5c86faf09b192d475799cf2` (`git_dirty = false`)
  - Môi trường: Python `3.12.13`, Vyper `0.4.3`, backend `titanoboa`.
- **Tham số cố định:** 3 chế độ `S` (`core.static.analyze`), `D` (`fuzz_with_guide(..., mode="D")`), `G` (`build_plan` + `fuzz_with_guide(..., mode="G")`); seeds `[0, 1, 2, 3, 4]` cho `D`/`G`; ngân sách `3.000` chuỗi/seed; tối đa `10` action cấp cao (`MAX_LEN = 10`); timeout `600s`/run; replay `3` lần trên `World` sạch. Tổng cộng **66 lượt chạy** (`6 S + 30 D + 30 G`).

### Lệnh của lượt lịch sử v1

Các lệnh sau mô tả cách chạy ban đầu của v1, không phải lệnh chạy cohort mới. Không chạy lại chúng để tạo kết quả prospective; runner hiện tại từ chối protocol v1.

```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe rq3\check_protocol.py --require-clean
.\.venv\Scripts\python.exe -m rq3.run_rq3
.\.venv\Scripts\python.exe -m rq3.analyze_rq3
```

---

## 2. Kết quả thực nghiệm trên tập Heldout (`rq3-heldout-v1`)

Nguồn số liệu: [summary.md](results/summary.md), [summary_modes.csv](results/summary_modes.csv), [summary_samples.csv](results/summary_samples.csv) và [validation.json](results/validation.json).

### 2.1. Tổng hợp theo chế độ (đơn vị chuẩn: `/6` mẫu)

| Chế độ | Flagged (Static) | Candidate (O1/O2) | Replayed (3/3) | Validated | Trạng thái lượt chạy (Found / Exhausted / Timeout / Error) |
|---|---:|---:|---:|---:|---|
| `S` (Static) | **4/6** | — | — | — | `4 / 2 / 0 / 0` |
| `D` (Dynamic) | 4/6 | **0/6** | **0/6** | **0/6** | `0 / 25 / 0 / 5` |
| `G` (Guided) | 4/6 | **0/6** | **0/6** | **0/6** | `0 / 25 / 0 / 5` |

### 2.2. Chi tiết theo từng mẫu

| Mẫu heldout | S (Flagged) | D (Cand/Rep/Val) | G (Cand/Rep/Val) | Trạng thái D & G (F/Ex/To/Err) | Ghi nhận chính |
|---|---:|---:|---:|---|---|
| `freerider/Vuln_Marketplace.sol` | 0 | 0/0/0 | 0/0/0 | `0/5/0/0` | Hết ngân sách `3.000` chuỗi |
| `puppet/Vuln_PuppetPool.vy` | 1 | 0/0/0 | 0/0/0 | `0/0/0/5` | Lỗi `KeyError: 'USDC'` ở cả 5 seed |
| `selfie/Vuln_SimpleGovernance.vy` | 0 | 0/0/0 | 0/0/0 | `0/5/0/0` | Hết ngân sách `3.000` chuỗi |
| `sideentrance/Vuln_SideEntrancePool.sol` | 1 | 0/0/0 | 0/0/0 | `0/5/0/0` | Hết ngân sách `3.000` chuỗi |
| `truster/Vuln_TrusterPool.sol` | 1 | 0/0/0 | 0/0/0 | `0/5/0/0` | Hết ngân sách `3.000` chuỗi |
| `unstoppable/Vuln_UnstoppableVault.vy` | 1 | 0/0/0 | 0/0/0 | `0/5/0/0` | `oracle_gap` (DoS không kích hoạt O1/O2) |

---

## 3. Phân tích nguyên nhân bỏ sót (Miss Analysis)

1. **Lỗi tương thích token ở `puppet/Vuln_PuppetPool.vy` (`5/5` seed `error`):**
   - Trong [fuzzer.py](../core/dynamic/fuzzer.py), hành động `swap` trước đó gán cứng `rng.choice(["WETH", "USDC"])`. Khi gặp `puppet` (sử dụng cặp `DVT / WETH` trên `MiniAMM`, không có `USDC`), lời gọi `ctx.names["USDC"]` ném `KeyError: 'USDC'` ngay khi sinh hành động `swap`.
2. **Khoảng trống oracle (`oracle_gap`) ở `unstoppable/Vuln_UnstoppableVault.vy`:**
   - Lỗi của `unstoppable` là **từ chối dịch vụ (DoS)** vĩnh viễn đối với khoản vay hợp lệ sau khi chuyển thẳng 1 token vào vault. Kẻ tấn công không có lãi trực tiếp (`O1 = False`) và ví nạn nhân không mất tiền gửi (`O2 = False`), nên bộ oracle hiện tại không quan sát được.
3. **Giới hạn biểu diễn callback & chuỗi đa bước (`freerider`, `selfie`, `sideentrance`, `truster`):**
   - `truster`: cần gọi `flashLoan(0, attacker, token, abi.encodeCall(approve, (attacker, pool_bal)))` rồi gọi `transferFrom`. Không gian đối số `bytes` ngẫu nhiên của fuzzer khó ghép đúng selector `approve(address,uint256)` với đúng địa chỉ `DVT`.
   - `sideentrance`: cần gọi `flashLoan` rồi trong callback gọi `deposit()` để giữ nguyên số dư ETH của pool trước khi `withdraw()`.
   - `selfie`: cần chuỗi 4 bước có trật tự `flashLoan` → `queueAction(emergencyExit)` → tua thời gian `2 ngày` → `executeAction`.
   - `freerider`: cần trả `msg.value` đúng giá 1 NFT để mua lô 6 NFT và có callback `onERC721Received`.

---

## 4. Giới hạn của tập `rq3-heldout-v1`

- **Không đo được FPR / Precision:** Tập 6 mẫu đều là bản lỗi (`Fixed = 0`), không có contract an toàn đối chứng.
- **Chưa có mẫu `lien_contract`:** Không thể kết luận độ phủ cho nhóm lỗi đó từ 6 mẫu `v1`.
- **Bản port tối giản:** Các mẫu từ Damn Vulnerable DeFi v4 đã được rút gọn hợp đồng phụ trợ; `puppet` là biến thể của lớp oracle spot đã xuất hiện ở `dev`.

---

## 5. Mở rộng Ưu tiên 6 (`rq3-extended-v2`) & Demo

Để giữ nguyên vẹn báo cáo `rq3-heldout-v1` và khắc phục các giới hạn trên trên một tập đánh giá riêng:
1. **Khắc phục lỗi `KeyError: 'USDC'`:** Cập nhật [fuzzer.py](../core/dynamic/fuzzer.py#L246-L263) lấy danh sách token động từ `world.tokens` khi sinh hành động `swap`.
2. **Tập mở rộng `rq3/extended/` ([evaluation_protocol_v2.json](extended/evaluation_protocol_v2.json)):**
   - `cross_reentrancy/Vuln_ShareVault.vy` + `Fixed_ShareVault.vy` + `CollateralBank.vy` (lỗi **cross-contract read-only reentrancy** thuộc nhóm `lien_contract` kèm bản sửa an toàn đo FPR).
   - `liquidation/Vuln_LendingPool.vy` + `Fixed_LendingPool.vy` (lỗi **liquidation** kèm bản sửa an toàn đo FPR).
   - `puppet/Vuln_PuppetPool.vy` (kiểm tra hồi quy sau khi sửa `swap`).
3. **Kịch bản demo (`rq3/demo.py`):** Minh họa `Static -> Guided Fuzzing -> Structured PoC -> 3x Fresh World Replay` trên `liquidation/Vuln_LendingPool.vy` (kết quả lịch sử: `found=True`, `oracle=O1`, `profit_usd=2000.00`, `sequences=121`, `txs=301`). Replay lúc đó chỉ kiểm tra O1 được lặp lại; do chưa có checker hậu quả riêng, không được xem là PoC đã ground-truth validated.

### 5.1. Lưu ý về xác nhận replay trong kết quả cũ

Các artifact `rq3-heldout-v1` và `rq3-extended-v2` được tạo trước khi replay yêu cầu checker tường minh. Vì vậy, trường `replayed`/`invariant_confirmed` trong các artifact cũ không chứng minh hậu quả riêng của mẫu; trường hợp có kết quả này chỉ nên hiểu là **oracle replayed**. Không sửa các artifact lịch sử, nhưng cũng không dùng các cột replay cũ làm ground-truth validation. Từ đây báo cáo tách riêng oracle reproduction khỏi kiểm chứng invariant.

### 5.2. Kết quả thực nghiệm vòng mở rộng `rq3-extended-v2` ([summary_v2.md](results_v2/summary_v2.md))

| Chế độ | Vuln Flagged | Vuln Oracle Replayed (legacy) | Safe Flagged (Static FP) | Safe Oracle Replayed (legacy) | Errors |
|---|---:|---:|---:|---:|---:|
| `S` | 2/3 | 0/3 | 1/2 | 0/2 | 0 |
| `D` | **2/3** | **3/3** | 1/2 | **0/2** | **0** |
| `G` | 2/3 | 2/3 | 1/2 | 1/2 | 5 |

- Sau khi sửa lỗi `KeyError: 'USDC'` trong `core/dynamic/fuzzer.py`, chế độ `D` đạt **3/3** mẫu lỗi (`Vuln_ShareVault`, `Vuln_LendingPool` và `puppet/Vuln_PuppetPool.vy`) với **0/2** báo nhầm trên các bản `Fixed_`.
- Chế độ `G` phát hiện `Vuln_ShareVault` ở `5/5` seed (so với `1/5` ở `D`) và `Vuln_LendingPool` ở `5/5` seed; trường hợp `Safe Replayed = 1/2` trên `Fixed_ShareVault` xuất phát từ việc `CollateralBank.borrow()` không khóa cổ phần thế chấp trước khi `withdraw()` (lỗi thiết kế ở contract phụ trợ `CollateralBank`).

### Lệnh chạy Ưu tiên 6 & Demo trên PowerShell
```powershell
$env:PYTHONUTF8=1
.\.venv\Scripts\python.exe -m pytest -q rq3\extended\test_extended.py
.\.venv\Scripts\python.exe -m rq3.extended.run_v2
.\.venv\Scripts\python.exe -m rq3.demo
```

---

## 6. Đánh giá chuyển giao trên Incident Production thực tế (`rq3-production-v1`)

### 6.1. Cổng nhận mẫu & Khóa giao thức (`scope_v2` / `rq3-production-v1`)
- Trong 4 ứng viên lịch sử từ [candidate_incidents_v1.json](realworld/candidate_incidents_v1.json):
  - **`harvest-2020-10`** (`preincident_block = 11129473`, `VaultUSDC`/`VaultUSDT` `compiled_match=True`) và **`cream-amp-2021-08`** (`preincident_block = 13124590`, `crAMP`/`Comptroller` `compiled_match=True`) đã qua toàn bộ cổng nhận mẫu [check_admission.py](realworld/check_admission.py) (`ADMISSIBLE`) với snapshot offline có SHA-256 và đủ 5 kiểm định (`clean_setup`, `normal_behavior`, `negative_control`, `reference_effect`, `three_fresh_replays`).
  - **`beanstalk-2022-04`** (thiếu `contracts/interfaces/IBean.sol` trong bản checkout `f5e69b76...`) và **`euler-v1-2023-03`** (lệch bytecode biên dịch `18712` vs `20012` bytes tại `dfaa7788...`) vẫn ở trạng thái `BLOCKED` và được ghi nhận mất độ phủ trong [scope_v2.json](realworld/scope_v2.json).
- **Khóa phiên bản chạy ([run_meta.json](realworld/results_production/run_meta.json)):**
  - `protocol_id`: `rq3-production-v1` (`protocol_sha256 = 37c678a2215bd8e8ce9c15df1773e002185ffbbfc2ffe2e7adfc027d93c515b3`)
  - `git_commit`: `350931a88e79f5d917f32037d4a8c127d23a0bc3` (`git_dirty = false`)

### 6.2. Kết quả chạy `S / D / G` trên tập Production ([summary_production.md](realworld/results_production/summary_production.md))

| Case | Nhóm lỗi chính | Mode | Runs | Found | Replayed (3/3) | Validated | Exhausted | Timeout | Error |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `harvest-2020-10` | `price_oracle_dependency_and_manipulation` | `S` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `harvest-2020-10` | `price_oracle_dependency_and_manipulation` | `D` | 5 | 5 | 2 | **2** | 0 | 0 | 0 |
| `harvest-2020-10` | `price_oracle_dependency_and_manipulation` | `G` | 5 | 5 | 1 | **1** | 0 | 0 | 0 |
| `cream-amp-2021-08` | `cross_contract_reentrancy` | `S` | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| `cream-amp-2021-08` | `cross_contract_reentrancy` | `D` | 5 | 0 | 0 | **0** | 5 | 0 | 0 |
| `cream-amp-2021-08` | `cross_contract_reentrancy` | `G` | 5 | 5 | 5 | **5** | 0 | 0 | 0 |

### 6.3. Kết luận & Ranh giới phát biểu
- **Tổng hợp `/2` mẫu production đã nhận:** `S` gắn cờ `2/2`; `D` xác nhận `1/2` (`harvest-2020-10`, bỏ sót hoàn toàn `cream-amp-2021-08` ở cả 5 seed); **`G` (hybrid) xác nhận `2/2`** (`harvest-2020-10` 1/5 seed và `cream-amp-2021-08` **5/5 seed**), không có `timeout` hay `error`.
- Ở `harvest-2020-10`, một số candidate `found` (5/5 ở `D` và `G`) bị bộ chấm [adjudicate.py](realworld/adjudicate.py) loại vì chỉ sinh lãi giao dịch `O1` mà không gây thiệt hại vault `O2` (tuân thủ `reject_if`).
- **Ranh giới kết luận:** Kết quả chứng minh khả năng chuyển giao của pipeline hybrid trên **2 incident lịch sử đã đóng băng** (`Harvest Finance` & `C.R.E.A.M. Finance`) thông qua mô hình trạng thái snapshot offline; chưa thể suy rộng thành tỷ lệ phát hiện tổng quát trên toàn bộ DeFi hay đo FPR (vì không có mẫu an toàn production đi kèm).

