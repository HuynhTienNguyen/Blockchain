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
- **Trả lời ngắn:** Tập `rq3-production-v1` chứng minh khả năng chuyển giao trên 2 incident đã nhận ở vòng 1 (`G` `2/2` vs `D` `1/2`).

---

## 7. Mở rộng đầy đủ 4/4 Incident Production (`rq3-production-v2`)

Sau khi bổ sung đối chiếu Etherscan Standard JSON ([verify_etherscan.py](realworld/verify_etherscan.py)) cho `Beanstalk GovernanceFacet` (`exact_stripped_match=True`) và `Euler` (`Markets`, `Governance`, `Exec`: `immutable_masked_match=True`), cả **4/4** incident thuộc [scope_v1.json](realworld/scope_v1.json) đều vượt qua [check_admission.py](realworld/check_admission.py) (`ADMISSIBLE`) và được khóa trong [production_protocol_v2.json](realworld/production_protocol_v2.json) (`protocol_sha256 = 36e7d0f08575100471b378be26804f62dbe21572e42cd9c6afaccf304f55e1f5`, `git_commit = 581f809ade291cb9103a8052f9890da4b50e8991`).

### 7.1. Kết quả `S / D / G` trên 4 Incident Production ([summary_production.md](realworld/results_production_v2/summary_production.md))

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

### 7.2. Tổng kết & Ranh giới phát biểu
- **Tổng hợp `/4` nhóm production:** `S` gắn cờ **4/4**; `D` xác nhận **1/4** (`harvest-2020-10`); **`G` (hybrid) xác nhận 3/4** (`harvest-2020-10`, `cream-amp-2021-08` 5/5 seed, và `beanstalk-2022-04` 1/5 seed), với **0 timeout, 0 error**, và **9/9** PoC `pytest` tự sinh chạy lại pass (`9 passed in 12.30s`).
- **Phân tích ca bỏ sót `euler-v1-2023-03`:** `S` phát hiện được cảnh báo tĩnh, nhưng `D`/`G` hết ngân sách `3.000` chuỗi vì chuỗi khai thác đòi hỏi phối hợp 2 actor có điều kiện phụ thuộc lẫn nhau (`attacker` `deposit` → `mintBorrow` → `donateToReserves` làm tài khoản tự âm vốn, rồi `sybil` phải `deposit` trước khi `liquidate(attacker)` và `withdraw` để không bị revert `underwater`).
- **Ranh giới kết luận:** Kết quả chứng minh khả năng chuyển giao của pipeline hybrid trên **4 incident lịch sử đã đóng băng** thông qua mô hình trạng thái snapshot offline; không suy rộng thành tỷ lệ phát hiện zero-day trực tiếp trên mainnet hay FPR (do không có mẫu an toàn production đi kèm).

---

## 8. Giải trình kỹ thuật & Ranh giới phương pháp

1. **Ánh xạ các mô hình `*Sim.vy` với mã nguồn upstream (Items 11):**
   - `HarvestVaultSim.vy` ↔ `harvest-production/contracts/Vault.sol` + `CRVStrategyYCRVMainnet.sol` (`deposit`, `withdraw`, `underlyingBalanceWithInvestment`) + Curve yPool: giữ nguyên cơ chế định giá cổ phần theo tỷ lệ dự trữ Curve bị lệch khi swap, đơn giản hóa phí/lộ trình đa pool của Curve.
   - `CreamMarketSim.vy` ↔ `cream-production/contracts/CErc20Delegate.sol` + `Comptroller.sol` (`borrow`, `repay`): giữ nguyên thứ tự gọi callback ra ngoài trước khi cập nhật `borrows[msg.sender]` dẫn đến kiểm tra nợ cũ (stale debt), lược bỏ tính lãi suất tích lũy theo block.
   - `BeanstalkGovSim.vy` ↔ `beanstalk-production/protocol/contracts/farm/facets/GovernanceFacet/GovernanceFacet.sol` + `VotingBooth.sol` (`propose`, `vote`, `emergencyCommit`): giữ nguyên cơ chế tính phiếu theo số dư Silo tức thời không khóa thời gian, lược bỏ quy đổi đa LP token.
   - `EulerDonateSim.vy` ↔ `euler-legacy-contracts/contracts/modules/EToken.sol` + `Liquidation.sol` + `RiskManager.sol` (`deposit`, `mintBorrow`, `donateToReserves`, `liquidate`, `withdraw`): giữ nguyên thiếu sót không gọi `checkLiquidity` trong `donateToReserves` và cơ chế thanh lý thưởng 20%, lược bỏ sub-account và đường cong lãi suất.
2. **Tạo và tái lập snapshot lịch sử (Item 12):** Các file trong `rq3/realworld/snapshots/` được trích xuất từ Ethereum Mainnet Archive RPC tại đúng `preincident_block` (`11129473`, `13124590`, `14602789`, `16817995`), băm SHA-256 và lưu sẵn trong repo để người khác chạy lại 100% offline không cần RPC.
3. **Đối chiếu DeFiHackLabs (Item 13):** Cả 4 sự cố (`Harvest`, `C.R.E.A.M.`, `Beanstalk`, `Euler`) đều là các sự cố công khai có mặt trong DeFiHackLabs (mục `20201026 Harvest Finance`, `20210830 Cream Finance`, `20220416 BeanstalkFarms`, `20230313 EulerFinance` trong README của [DeFiHackLabs](https://github.com/SunWeb3Sec/DeFiHackLabs)), tức thuộc một nguồn dataset được đề bài liệt kê; quá trình tuyển chọn chỉ dùng postmortem gốc và giao dịch tham chiếu ở phía người chấm (`evaluator-only`), không đưa vào engine.
4. **Nguồn gốc mẫu mở rộng `v2` & tín hiệu `Fixed_ShareVault` (Item 14):** `Vuln_ShareVault` / `CollateralBank` mô hình hóa read-only reentrancy theo mẫu `dev/reentrancy/Vuln_EthVault.vy` + `VaultLender.vy`; `Vuln_LendingPool` mô hình hóa lỗi thanh lý thiếu kiểm tra hệ số sức khỏe. Tín hiệu `5/5` trên `Fixed_ShareVault` ở mode `G` xuất phát từ việc `CollateralBank.borrow()` đọc `balanceOf` mà không khóa cổ phần thế chấp trước khi rút — đây là lỗi thiết kế ở contract phụ trợ `CollateralBank`, không phải reentrancy trên `Fixed_ShareVault`.
5. **Trạng thái `rq3-dvdf-preregistered-v2` & đồng bộ RQ2 (Items 9, 10, 15):** Cohort `rq3-dvdf-preregistered-v2` (`climber`, `shards`, …) nằm ngoài phạm vi đánh giá lần này và không chạy trước hạn. Bản vá `KeyError: 'USDC'` sửa cả `core/dynamic/fuzzer.py` (fuzzer ngẫu nhiên D) và `core/guide/fuzzer.py` (fuzzer định hướng G). Phần sửa trong `core/guide/fuzzer.py` thay đổi cách G chọn token/số lượng cho `@swap`, `@swap_back`, flash và swap tự do, làm RQ2 lệch `13/22` lần chạy kiểm tra so với kết quả đã commit và `tests/test_guide.py` (SpotLending) fail. Nhánh `rq3/guide-rq2-compat` khôi phục vai trò quote/base như RQ2 (chỉ rơi về token ngẫu nhiên khi world không có cặp quote/base): RQ2 tái lập `22/22`, toàn bộ test pass, heldout G tìm thêm `puppet` (`1/5`). Kết quả chạy lại production trên engine đồng bộ ở mục 9. Kết quả lịch sử `rq3/results/` (`be4e8d3`) được giữ nguyên vẹn không ghi đè.
6. **Ghi nhận `git_dirty: true` ở `results_production_v2/run_meta.json` (Item 8) & nhãn `oracle_only` (Item 16):** Lượt chạy chính 44 runs của `rq3-production-v2` bắt đầu trên working tree sạch tại commit `581f809ade291cb9103a8052f9890da4b50e8991`; lần chạy `--resume --retry-errors --allow-dirty` tại `22eb433` (sửa format đường dẫn tương đối `poc_path`) ghi `git_dirty: true` chỉ vì thư mục `results_production_v2/` mới sinh chưa được commit lúc đó. Với replay PoC, `rq3/replay.py` phân tách rõ `oracle_only` (chỉ lặp lại O1/O2) và `ground_truth_validated` (khi có `invariant_check`); toàn bộ 9 PoC production đều được kiểm tra `adjudicate_poc` với `invariant_check` tường minh.


---

## 9. Chạy lại `rq3-production-v2` trên engine đồng bộ RQ2

Nhánh `rq3/guide-rq2-compat` chỉ đổi `core/guide/fuzzer.py` so với lượt chạy ở mục 7. Để kiểm tra kết luận Tầng 3 không phụ thuộc phần lệch này, toàn bộ protocol được chạy lại trên một bản clone sạch theo README (Linux, `fetch_upstream` → `check_admission` 4/4), ghi vào thư mục mới [results_production_v3_sync/](realworld/results_production_v3_sync/summary_production.md). Kết quả mục 7 giữ nguyên.

- Commit `df612b0`, `git_dirty: false`, cùng `protocol_sha256 = 36e7d0f0…5e1f5`, 44 lượt (S + D/G × 5 seed × 4 sự cố), ngân sách 3.000 chuỗi.
- **Bảng tổng hợp trùng khớp từng ô với `results_production_v2`:** S 4/4 có cảnh báo; D xác nhận 1/4 sự cố (Harvest 2/5); G xác nhận 3/4 sự cố (Harvest 1/5, C.R.E.A.M. 5/5, Beanstalk 1/5); Euler bỏ sót ở cả D và G. 9 PoC sinh mới đều replay 3/3 (`pytest rq3/realworld/results_production_v3_sync/poc`: 9 passed).
- **Khác biệt duy nhất là số chuỗi tới lần phát hiện đầu tiên của G** (do luồng ngẫu nhiên thay đổi):

| Sự cố (G) | Bản RQ3 gốc (mục 7) | Engine đồng bộ |
|---|---|---|
| Harvest | 108, 59, 513, 21, 12 (trung vị 59) | 3, 210, 72, 58, 12 (trung vị 58) |
| C.R.E.A.M. | 120, 329, 1449, 260, 444 (trung vị 329) | 1296, 222, 113, 997, 937 (trung vị 937) |
| Beanstalk (seed 2) | 767 | 752 |

- **Demo:** `python -m rq3.demo --sample cream-amp-2021-08` (seed 0) trên engine đồng bộ cần 1.296 chuỗi (O1, lợi nhuận 28.000) thay vì 120; vẫn replay 3/3. Seed 2 (`--seed 2`) tìm ra sau 113 chuỗi.

**Kết luận:** kết quả Tầng 3 (G 3/4, D 1/4, S 4/4 không có PoC) không thay đổi khi đồng bộ engine với RQ2; báo cáo chung dùng engine đồng bộ cho cả RQ2 và RQ3.

---

## 10. Chạy lại Tầng 1 và Tầng 2 trên engine đồng bộ RQ2

Chạy bằng `bash reproduce.sh rq3`, lưu vào [results_v1_sync/](results_v1_sync/summary.md) và [results_v2_sync/](results_v2_sync/summary_v2.md). Kết quả lịch sử ở mục 2 và mục 5 giữ nguyên. Đây là bản sao của lượt chạy trong clone riêng, chỉ đổi đường dẫn thư mục kết quả; `engine_version` `22ce12e` là commit tạm của clone đó, chỉ thêm script cài đặt và tái lập so với `8e7f748` (mã trong `core/`, `rq3/`, `dataset/` giống hệt).

**Tầng 1 (6 mẫu DVDF, D/G × 5 seed):**

| Mẫu | D tìm ra | G tìm ra | Mức bằng chứng |
|---|---:|---:|---|
| `unstoppable` | 5/5 | 5/5 | O3, ground-truth validated |
| `sideentrance` | 3/5 (2 timeout 600s) | 5/5 | O1+O2, oracle reproduced |
| `freerider` | 5/5 | 5/5 | O1, oracle reproduced |
| `puppet` | 1/5 | 1/5 | O1, oracle reproduced |
| `truster`, `selfie` | 0/5 | 0/5 | — |

- D và G đều có ứng viên ở 4/6 mẫu, xác nhận 1/6. Engine đã được sửa sau khi xem các ca bỏ sót của `rq3-heldout-v1`, nên 4/6 **không** phải kết quả ngoài tập; kết quả ngoài tập vẫn là 0/6 ở mục 2.
- Hai lượt timeout (`D`, seed 1 và 4) được chạy lại riêng và vẫn hết 600 giây. Giới hạn này tính theo thời gian thực, nên máy có tốc độ khác có thể cho trạng thái khác ở mẫu này.

**Tầng 2 (3 mẫu lỗi, 2 đối chứng):** tái lập tín hiệu oracle S 0/3, D 3/3, G 3/3 mẫu lỗi; đối chứng S 0/2, D 0/2, G 1/2; không có lượt lỗi. `PuppetPool` được G tái lập ở 1/5 seed (bản cũ: 5 lỗi `KeyError`).
