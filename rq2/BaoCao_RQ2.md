# Báo cáo RQ2: Static-guided dynamic analysis cải thiện hiệu quả đến mức nào?

> **Câu hỏi 02.** Việc sử dụng kết quả phân tích tĩnh để định hướng sinh chuỗi giao dịch (transaction sequence), lựa chọn seed và khám phá trạng thái có cải thiện hiệu quả phát hiện lỗ hổng so với các phương pháp static hoặc dynamic độc lập hay không?

Số liệu trong báo cáo được rút trực tiếp từ `rq2/results/` trên `dataset_version 1d836989070a` (40 contract của `dataset/dev`: 20 cặp `Vuln_`/`Fixed_`, gồm 28 `.vy` và 12 `.sol`), chạy với 5 seed `[0, 1, 2, 3, 4]` và ngân sách tối đa `3.000` chuỗi mỗi seed. Cách tái lập xem tại [rq2/README.md](README.md).

---

## Tóm tắt câu trả lời

- **Cải thiện vượt trội so với phân tích động độc lập (`D`), cả về độ phủ lẫn tốc độ hội tụ:**
  - Trên 20 bản `Vuln_`, số lỗi phát hiện được ở đa số seed (`≥ 3/5`) tăng từ **12/20** (`D`, recall `0,600`) lên **18/20** (`G`, recall `0,900`), nâng **F1 từ `0,727` lên `0,923`** và tỷ lệ lượt chạy tìm ra lỗi từ **58/100 (58,0%)** lên **90/100 (90,0%)**.
  - Sáu bản lỗi chuỗi sâu mà `D` bỏ sót được `G` mở khóa toàn bộ (`5/5` seed): `Vuln_Vault.vy`, `Vuln_EthVault.vy`, `Vuln_FeedLending.vy`, `Vuln_SpotLending.vy`, `Vuln_Escrow.sol`, và `Vuln_CreditLine.sol`.
  - Ở các lượt tìm ra lỗi, trung vị chi phí giảm **10,2× về số chuỗi** (`51,0` → `5,0` chuỗi) và **20,8× về số giao dịch** (`229,0` → `11,0` tx); thời gian trung bình trên mỗi lần chạy bản `Vuln_` (đã cộng `0,385` giây phân tích tĩnh) giảm **4,4×** (`47,56`s → `10,88`s).
- **Cải thiện mạnh độ chính xác so với phân tích tĩnh độc lập (`S`, `S_med`):**
  - So với `S` (19/20 TP, 11/20 FP, precision `0,633`, F1 `0,760`), `G` giữ được 18/20 TP nhưng chỉ còn **1/20 FP** (precision `0,947`, F1 `0,923`) vì mỗi cảnh báo của `G` kèm một chuỗi giao dịch khai thác thực thi được.
  - Khi kết hợp phân tầng `S≥med∪G`, độ phủ đạt **20/20 (100% recall)** với 3/20 FP (**F1 = `0,930`**), cao hơn `S≥med∪D` (`0,905`).
- **Ba cơ chế định hướng cần kết hợp cùng nhau (Ablation Study):**
  - Bật đơn lẻ từng cơ chế chỉ tăng nhẹ: `+Chọn hàm ưu tiên` (`G_prio`: `13/20`, `65%`), `+Giá trị seed` (`G_seed`: `14/20`, `69%`), `+Thứ tự giao dịch` (`G_seq`: `15/20`, `74%`).
  - Khi gộp cả ba (`G`), hiệu ứng cộng hưởng đưa kết quả vọt lên **`18/20` (`90%`)** và rút ngắn trung vị toàn bộ 100 lượt từ `1.358,5` chuỗi (`D`) xuống **`6,5` chuỗi** (`G`).
- **Không mặc định hybrid luôn thắng trong mọi tình huống:**
  - Với các lỗi 1–2 bước đơn giản (`Vuln_Treasury`, `Vuln_FeeVault`), `D` chỉ mất `0,09–0,21`s nên chi phí phân tích tĩnh (`0,24–0,28`s) làm tổng thời gian của `G` (`0,30–0,36`s) chậm hơn.
  - Trên các bản `Fixed_`, `G` chủ động thu hẹp không gian tìm kiếm vào nhánh nghi vấn nên tổng số cạnh hành vi chạm tới ở cuối 3.000 chuỗi thấp hơn `D` (`107,8` vs `117,9`), dù khám phá nhanh hơn ở 10 chuỗi đầu (`17,1` vs `15,6`).
  - `G` vẫn bỏ sót 2/20 mẫu (`Vuln_TimeLock.sol`, `Vuln_Governor.vy`) do giới hạn của oracle kinh tế và chuỗi nhiều block cần tua thời gian; đồng thời `G` làm lộ một ca báo nhầm mới (`3/5` seed) trên `Fixed_FeedLending.vy` do lỗ hổng mô hình hoá trong oracle `O1 + crash` (người vay trước khi thị trường sập).

---

## 1. Thiết lập thực nghiệm và kiến trúc định hướng (`core/guide/`)

```mermaid
flowchart LR
    C[Contract .vy / .sol] --> SA[core/static: analyze]
    SA --> SR[StaticReport<br/>ContractFacts + Findings]
    SR --> GP[core/guide/plan.py<br/>build_plan]
    GP --> PRIO[1. G_prio: Trọng số hàm<br/>& loại hành động]
    GP --> SEQ[2. G_seq: Chuỗi mẫu &<br/>đồ thị Def-Use đọc/ghi]
    GP --> SEED[3. G_seed: Seed ID, view<br/>số dư/hạn mức, hằng hẹp]
    PRIO --> GG[core/guide/fuzzer.py<br/>GuidedGenerator]
    SEQ --> GG
    SEED --> GG
    GG --> EX[Executor & Oracle O1/O2<br/>titanoboa EVM dùng chung với D]
```

### 1.1 Nguyên tắc thiết kế công bằng & độc lập ngôn ngữ

1. **Dùng chung hoàn toàn môi trường thực thi với `D`:** `G` và 3 biến thể ablation (`G_prio`, `G_seq`, `G_seed`) chạy trên cùng `World`, `Executor`, tập hành động, tập hằng số, oracle `O1`/`O2` và ngân sách `3.000` chuỗi như `core.dynamic.fuzzer.fuzz`. Chế độ `D` trong `fuzz_with_guide` dùng chính `Generator` gốc với trình tự `rng` trùng khớp 100% với RQ1 (đã kiểm chứng bằng unit test).
2. **Độc lập ngôn ngữ và không gắn tên contract cụ thể:** `build_plan(StaticReport)` chỉ đọc `ContractFacts` (`state_vars`, `reads`, `writes`, `calls`, `sender_checks`, `auth_vars`, `arithmetic`, `nonreentrant`) và `Finding.hints` (`entrypoint`, `target_var`, `seed_actions`), không chứa bất kỳ luật riêng nào cho một file hay hàm đặt tên trước.
3. **Đo đủ cả thời gian tĩnh lẫn thời gian động:** Toàn bộ báo cáo thời gian của `G` tách rõ `static_s` và `fuzz_s`, tổng thời gian `total_s = static_s + fuzz_s`.

### 1.2 Ba cơ chế định hướng trong `core/guide/`

| Cơ chế | Cờ | Thông tin tĩnh đầu vào | Tác động khi fuzz |
|---|---|---|---|
| **Chọn hàm & hành động (`fn_prio`)** | `use_prio` | `Finding.confidence`, `entrypoint`, `target_var`, `seed_actions`, `auth_vars` | Hạ trọng số hàm quản trị bị khoá (`0,15`); tăng trọng số hàm có cảnh báo và hàm ghi biến liên quan; nhân hệ số cho hành động `swap`, `crash`, `transfer`/`victim`, `flash`, `reenter` và giảm `time` khi contract không đọc timestamp/block. |
| **Định hướng chuỗi giao dịch (`seq_order`)** | `use_seq` | Đồ thị Def-Use `writes -> reads`, `nonreentrant`, `delete`/`+=`/`-=` trên `target_var`, `seed_actions` | Sinh các khuôn mẫu chuỗi tổng quát (`swap_setup_call`, `crash_setup_call`, `donate_victim_exit`, `reenter_chain`, `flash_chain`, `state_escape_cycle`, `delete_reuse_cycle`, `sandwich`, `def_use_pair`) với cùng một `caller` xuyên suốt; nối bước tự do theo cạnh Def-Use `reads/writes`. |
| **Chọn hạt giống tham số (`seed_sel`)** | `use_seeds` | Tên/kiểu tham số ABI, `token_in_vars` (`transferFrom`), `dec_vars` (`-=`), `narrow_bits`, `unchecked_call` | Đồng bộ chung `id` trong một chuỗi; khớp hàm giảm số dư với view (`balanceOf`/`debt`/`collateral`); khớp hàm nạp token với `balance(sym, self)`; khớp hàm rút/vay với `max*` view hoặc hằng vừa phải; thêm ngưỡng `2^b, 2^b+1` khi phát hiện kiểu hẹp; ưu tiên `agent` khi `attacker` thiếu token (không có AMM) và `sybil` cho `unchecked_call`. |

---

## 2. Kết quả thực nghiệm trên 40 contract `dev`

### 2.1 Hiệu quả tổng thể: Độ phủ, Cảnh báo sai và F1 (`summary.csv`)

![So sánh TP, FP và F1 giữa các cấu hình](results/fig_effectiveness_tp_fp.png)

| Cấu hình | TP | FN | FP | TN | Precision | Recall | F1 | Lượt phát hiện (`Vuln_`) | Trung vị chuỗi / tx (khi tìm ra) | Thời gian TB/mẫu `Vuln_` (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **S** (tĩnh, mọi mức) | 19 | 1 | 11 | 9 | 0,633 | 0,950 | 0,760 | — | — | 0,385 |
| **S≥med** (tĩnh, ≥ medium) | 16 | 4 | 2 | 18 | 0,889 | 0,800 | 0,842 | — | — | 0,385 |
| **D** (động ngẫu nhiên) | 12 | 8 | 1 | 19 | 0,923 | 0,600 | 0,727 | 58/100 | 51,0 chuỗi / 229,0 tx | 47,56 |
| **G** (định hướng tĩnh) | **18** | **2** | **1** | **19** | **0,947** | **0,900** | **0,923** | **90/100** | **5,0 chuỗi / 11,0 tx** | **10,88** *(0,39 + 10,49)* |
| **S∪D** | 20 | 0 | 12 | 8 | 0,625 | 1,000 | 0,769 | — | — | — |
| **S∪G** | 20 | 0 | 11 | 9 | 0,645 | 1,000 | 0,784 | — | — | — |
| **S≥med∪D** | 19 | 1 | 3 | 17 | 0,864 | 0,950 | 0,905 | — | — | — |
| **S≥med∪G** | **20** | **0** | 3 | 17 | 0,870 | **1,000** | **0,930** | — | — | — |
| **S∩D** | 11 | 9 | 0 | 20 | 1,000 | 0,550 | 0,710 | — | — | — |
| **S∩G** | 17 | 3 | 1 | 19 | 0,944 | 0,850 | 0,895 | — | — | — |

Phân tách theo ngôn ngữ cho thấy cơ chế định hướng tổng quát hoạt động đồng đều trên cả **Vyper** (28 mẫu: `D` F1 = `0,750` → `G` F1 = **`0,929`**, `13/14` TP; `S≥med∪G` đạt F1 = **`0,966`**) lẫn **Solidity** (12 mẫu: `D` F1 = `0,667` → `G` F1 = **`0,909`**, `5/6` TP, `0` FP).

### 2.2 Sáu bản lỗi mới được mở khóa và tốc độ hội tụ (`per_sample.csv`)

![So sánh chi phí giao dịch trên từng bản Vuln giữa D và G](results/fig_speedup_per_contract.png)

Các ca mà `D` bỏ sót hoặc chỉ chạm may mắn nhưng `G` tìm ra ổn định **5/5 seed**:

| Bản `Vuln_` | Kết quả `D` (seed, trung vị) | Kết quả `G` (seed, trung vị) | Tổng thời gian `G` (s) | Chuỗi khai thác tiêu biểu do `G` sinh ra (rút gọn) |
|---|---|---|---|---|
| `inflation/Vuln_Vault.vy` | 0/5 (hết 3.000) | **5/5** (1 chuỗi / 4 tx) | 0,62 | `deposit(1)` → `chuyển 10.000e18 USDC` → `victim_deposit` → `redeem(balanceOf)` |
| `reentrancy/Vuln_EthVault.vy` | 0/5 (hết 3.000) | **5/5** (5 chuỗi / 16 tx) | 0,56 | `deposit(value=5e18)` → `withdraw(balanceOf) ⟲ VaultLender.borrow(1.000e18)` |
| `oracle/Vuln_FeedLending.vy` | 1/5 (1.359 chuỗi / 5.386 tx) | **5/5** (13 chuỗi / 26 tx) | 0,82 | `agent: depositCollateral(bal(WETH))` → `crash` → `agent: borrow(maxBorrow)` |
| `state/Vuln_Escrow.sol` | 0/5 (hết 3.000) | **5/5** (13 chuỗi / 41 tx) | 1,18 | `open(1, 500e18)` → `setOperator(1, self)` → `withdrawTo(1, attacker)` → `victim_open` → `withdrawTo(1, self)` |
| `oracle/Vuln_SpotLending.vy` | 0/5 (hết 3.000) | **5/5** (31 chuỗi / 73 tx) | 1,50 | `amm.swap(USDC, bal/4)` → `depositCollateral(bal(WETH))` → `borrow(maxBorrow)` |
| `arith/Vuln_CreditLine.sol` | 0/5 (hết 3.000) | **5/5** (129 chuỗi / 411 tx) | 10,57 | `agent: depositCollateral(bal(WETH))` → `borrow(1.000e18)` → `repay(debt)` → `withdrawCollateral(collateral)` |

Ở các ca `D` vốn tìm được nhưng chậm, `G` cũng rút ngắn rất mạnh chi phí giao dịch:
- `slippage/Vuln_Zapper.vy`: `9.723` tx → **`3` tx** (giảm **3.241×**; thời gian `96,33`s → `0,39`s).
- `state/Vuln_SelfTransferBank.sol`: `5.118,5` tx → **`17` tx** (giảm **301×**; thời gian `47,14`s → `0,48`s).
- `reentrancy/Vuln_Bank.vy`: `1.442` tx → **`16` tx** (giảm **90×**; thời gian `7,93`s → `0,29`s).
- `governance/Vuln_Council.vy` *(tĩnh không có cảnh báo)*: `954` tx → **`22` tx** (giảm **43×**; thời gian `6,96`s → `1,20`s) nhờ cạnh Def-Use cấp hàm `propose -> execute` và đồng bộ `_pid`.
- `unchecked/Vuln_TokenVault.sol`: `360` tx → **`10` tx** (giảm **36×**).

### 2.3 Đánh giá đóng góp từng cơ chế — Ablation Study (`ablation.csv`)

![Tốc độ tích lũy phát hiện lỗi theo ngân sách chuỗi](results/fig_cumulative_bugs_budget.png)

![So sánh đóng góp của từng cơ chế định hướng](results/fig_ablation_mechanisms.png)

| Chế độ | Bản `Vuln_` (`≥ 3/5` seed) | Lượt thành công (/100) | Trung vị khi tìm ra (chuỗi / tx) | Trung vị toàn 100 lượt (chuỗi) | Tổng thời gian TB (s) | Bản mở khóa mới so với `D` |
|---|---:|---:|---:|---:|---:|---|
| **D** (ngẫu nhiên) | 12/20 | 58% | 51,0 / 229,0 | 1.358,5 | 47,56 | — |
| **G_prio** (+Chọn hàm) | 13/20 | 65% | 72,0 / 433,0 | 506,5 | 42,13 | `EthVault` |
| **G_seed** (+Giá trị seed) | 14/20 | 69% | 39,0 / 161,0 | 186,5 | 31,48 | `FeedLending`, `SpotLending` |
| **G_seq** (+Thứ tự giao dịch) | 15/20 | 74% | 56,5 / 188,0 | 151,0 | 28,06 | `Vault`, `FeedLending`, `EthVault` |
| **G** (Đầy đủ 3 cơ chế) | **18/20** | **90%** | **5,0 / 11,0** | **6,5** | **10,88** | Tất cả 6 bản chuỗi sâu |

Kết quả ablation trả lời rõ cơ chế nào đóng góp nhiều nhất và vì sao cần cả ba:
1. **Định hướng thứ tự giao dịch (`G_seq`) đóng góp cá thể lớn nhất** (`+16` điểm % lượt thành công, `+3` bản lỗi so với `D`), vì các chuỗi 3–5 bước như `deposit -> donate -> victim -> redeem` (`Vault`) hay `deposit -> withdraw ⟲ borrow` (`EthVault`) gần như không thể ghép đúng bằng chọn bước ngẫu nhiên.
2. **Chọn hạt giống (`G_seed`) đóng góp mạnh thứ hai** (`+11` điểm %, giảm trung vị 100 lượt xuống `186,5` chuỗi), đặc biệt mở khóa `SpotLending` và `FeedLending` (chọn `agent` khi `attacker` không có `WETH`, chọn `balance(WETH)` và `maxBorrow`).
3. **Chọn hàm ưu tiên (`G_prio`) đóng vai trò sàng lọc hỗ trợ** (`+7` điểm %, đặc biệt giảm tần suất gọi hàm `onlyOwner` bị khoá và tăng tỷ lệ thử `reenter` cho `EthVault`).
4. **Cộng hưởng giữa `G_seq` và `G_seed` quyết định bước nhảy vọt lên 18/20 (`90%`):** `Vuln_CreditLine.sol` và `Vuln_Escrow.sol` **không đạt đa số seed ở bất kỳ cơ chế đơn lẻ nào** (`G_prio`: 0/5 và 0/5; `G_seq`: 1/5 và 0/5; `G_seed`: 1/5 và 0/5), nhưng khi ghép đúng *thứ tự chu kỳ* với đúng *seed* (`agent` có `WETH`, `1.000e18` > $2^{64}$, view `debt`/`collateral`; hoặc cùng một `order_id = 1` xuyên suốt 5 bước của `Escrow`), cả hai đều đạt **5/5 seed**!

### 2.4 Khám phá trạng thái trên 20 bản `Fixed_` (`coverage_curve.csv`)

![Đường cong khám phá trạng thái trên 20 bản Fixed](results/fig_state_coverage_curve.png)

Trên 20 bản `Fixed_` (chạy đủ 3.000 chuỗi):
- Ở **10 chuỗi đầu tiên**, `G` đạt độ phủ cạnh/hành vi cao hơn `D` (`17,09` so với `15,62` ở chuỗi 10) nhờ khởi tạo chuỗi theo cấu trúc hợp lệ ngay từ đầu.
- Từ chuỗi `25` trở đi đến `3.000`, `D` chạm tới **nhiều cặp `(hàm, người gọi, kết quả)` hơn** (`117,91 ± 92,06` so với `107,81 ± 70,87` của `G`). Nguyên nhân là `D` rải đều ngân sách sang cả các hàm/tài khoản bị revert hoặc các tổ hợp không liên quan cảnh báo tĩnh, trong khi `G` **tập trung ngân sách** vào vùng trạng thái quanh biến mục tiêu. Điều này chứng minh phân tích tĩnh giúp *định hướng khai thác có mục tiêu* chứ không tự động làm tăng mọi chỉ số phủ bề mặt trên contract an toàn.

---

## 3. Phân tích chuyên sâu & Giới hạn ("Không giả định hybrid luôn tốt hơn")

### 3.1 Chi phí tĩnh và trường hợp lỗi đơn giản
Trong thực nghiệm, phân tích tĩnh mất trung bình **`0,385`s/contract** (`0,11`s đến `1,09`s). Với các lỗi 1–2 bước như `Vuln_Treasury.vy` (`D` chỉ mất `0,159`s / 4 tx) hay `Vuln_FeeVault.vy` (`D` mất `0,089`s / 3 tx), tổng thời gian của `G` (`0,338`s và `0,302`s) **chậm hơn `D` khoảng 2,1–3,4×** vì phải trả chi phí chạy bộ trích AST và detector trước. Tuy nhiên, chi phí cố định dưới 1 giây này hoàn toàn không đáng kể khi đối chiếu với mức tiết kiệm **46–96 giây** trên các ca chuỗi sâu như `CreditLine`, `Vault`, `SpotLending`, `FeedLending`, `Escrow`, `EthVault` và `Zapper`.

### 3.2 Báo nhầm trên tập `Fixed_`: dịch chuyển giữa `Fixed_Zapper` và `Fixed_FeedLending`
Cả `D` và `G` đều chỉ có **1 FP trên 20 bản `Fixed_`**, nhưng ở **hai contract khác nhau**:
- Trên `slippage/Fixed_Zapper.vy`: `D` báo nhầm **4/5 seed** (tác nhân bán WETH kiếm chênh lệch sau khi nạn nhân swap hợp lệ trong biên trượt giá 1%). `G` giảm tỷ lệ này xuống **1/5 seed** (không đạt ngưỡng đa số) vì `G` ưu tiên thực thi các chuỗi có cảnh báo và ít lặp lại chuỗi back-run không định hướng.
- Ngược lại, trên `oracle/Fixed_FeedLending.vy` (bản đã sửa kiểm tra `updatedAt` và `answer > 0`): `D` không báo (`0/5`), nhưng **`G` kích hoạt oracle `O1` ở `3/5` seed** với chuỗi:
  1. `agent: depositCollateral(balance(WETH, self))` *(50 WETH, trị giá \$100.000 trước khi sập)*
  2. `agent: borrow(maxBorrow(self))` *(vay \$80.000 USDC khi oracle vẫn còn mới)*
  3. `crash` *(tua 1 ngày và giảm giá WETH còn \$1.000)*

  Đây là **cảnh báo giả của mô hình oracle `O1 + crash`** chứ không phải lỗ hổng oracle cũ: `Fixed_FeedLending` đã chặn `borrow()` sau `crash`, nhưng `G` tìm ra thứ tự *vay hợp lệ trước khi thị trường sập*, khiến `World.value()` định giá lại số WETH ban đầu theo giá cuối chuỗi (`\$50.000`) và ghi nhận người vay cầm `\$80.000` USDC là "lãi \$30.000" (thực chất là nợ xấu khi giao thức thiếu cơ chế thanh lý, và `crash` đã tua 1 ngày nhưng `fuzzer.py` không đánh dấu `time_passed = True`). Phát hiện này cho thấy **khi fuzzer thông minh hơn, nó cũng dễ khai thác các điểm hở trong định nghĩa oracle chung hơn**.

### 3.3 Hai mẫu `G` vẫn bỏ sót (2/20 FN)
1. **`arith/Vuln_TimeLock.sol` (`0/5`):** Dù `G` biết biến `lockTime` và phép cộng tràn số trước Solidity 0.8 (`StaticReport` có cảnh báo mức `medium`), việc gọi `increaseLockTime` để đặt lại khoá về `0` rồi `withdraw` rút tiền **của chính mình** không làm tăng tài sản của kẻ tấn công hay làm mất tiền của nạn nhân. Oracle tài chính `O1`/`O2` không quan sát được vi phạm bất biến thời gian.
2. **`governance/Vuln_Governor.vy` (`0/5`):** Cần chuỗi **9 bước** qua nhiều ví (gửi `GOV`, `propose`, `vote`, `withdraw`, `transfer` sang ví thứ hai, gửi lại, `vote`, tua thời gian `3` ngày, `execute`) để cộng dồn phiếu vượt `50%` tổng cung. Hơn nữa, vì bắt buộc phải tua `3` ngày mới qua được `execute`, quy tắc loại trừ `time_passed` của `O1` xếp trường hợp này vào `o1_time` thay vì khai thác nguyên tử.

### 3.4 Đối chiếu với các công trình liên quan
- **Smartian (Choi et al., ASE 2021):** Chứng minh kết hợp Static Data-Flow (khởi tạo chuỗi def-use + seed) và Dynamic Data-Flow vượt trội so với bật từng thành phần đơn lẻ trên EVM bytecode. Thực nghiệm trên `dataset/dev` tái hiện đúng kết luận này: từng thành phần đơn lẻ chỉ đạt `65%–74%` lượt chạy, trong khi kết hợp cả ba đạt **`90%`** và giảm trung vị số chuỗi đi **10×** (`51 → 5`).
- **ConFuzzius (Torres et al., EuroS&P 2021):** Dùng đồ thị đọc/ghi biến lưu trữ để xếp thứ tự chuỗi và tạo pool seed vượt điều kiện rẽ nhánh; kết quả `G_seq` (`74%`) và `G_seed` (`69%`) ở đây khẳng định vai trò chủ đạo của cặp cơ chế này khi không cần giải ràng buộc symbolic nặng nề.
- **Harvey (Wüstholz & Christakis, ESEC/FSE 2020), SAILFISH (Bose et al., S&P 2022) & ItyFuzz (Shou et al., ISSTA 2023):** Cho thấy giá trị của việc thu hẹp tìm kiếm về các biến trạng thái nguy cơ và tận dụng snapshot EVM (`titanoboa` `boa.env.anchor()`). Tuy nhiên kết quả trên `Fixed_FeedLending` và `Vuln_TimeLock` cũng nhắc lại bài học của RQ1: fuzzer định hướng tốt tới đâu vẫn bị giới hạn bởi **tính chính xác của oracle** (`O1`/`O2` vs invariant đặc thù từng giao thức).

---

## 4. Trả lời Câu hỏi 02

**Static-guided dynamic analysis cải thiện rất rõ rệt hiệu quả phát hiện lỗ hổng so với cả hai phương pháp độc lập, nhưng hiệu quả đó phụ thuộc vào tính đồng bộ giữa ba cơ chế và chất lượng oracle:**

1. **So với phân tích động độc lập (`D`):** Định hướng tĩnh nâng số bản lỗi phát hiện ở đa số seed từ **12/20 (60%) lên 18/20 (90%)**, tăng **F1 từ `0,727` lên `0,923`**, tăng tỷ lệ lượt chạy thành công từ **58% lên 90%**, giảm **10,2×** trung vị số chuỗi (`51 → 5`), giảm **20,8×** trung vị số giao dịch (`229 → 11`) và giảm **4,4×** tổng thời gian chạy trung bình trên tập `Vuln_` (`47,56`s → `10,88`s). Sáu lỗ hổng chuỗi sâu (`Vault`, `EthVault`, `FeedLending`, `SpotLending`, `Escrow`, `CreditLine`) chỉ được mở khóa ổn định khi định hướng tĩnh dẫn đường.
2. **So với phân tích tĩnh độc lập (`S`, `S_med`):** Kết hợp định hướng giúp giảm cảnh báo sai từ **11/20 (`S`) xuống còn 1/20 (`G`)** (precision tăng từ `0,633` lên `0,947`) và khi kết hợp phân tầng `S≥med∪G` đạt **20/20 (100% recall, F1 = `0,930`)**.
3. **Đóng góp từng cơ chế:** **Định hướng thứ tự giao dịch (`G_seq`, `74%`)** đóng góp cá thể lớn nhất, tiếp theo là **chọn giá trị seed (`G_seed`, `69%`)** và **ưu tiên hàm/hành động (`G_prio`, `65%`)**; nhưng các ca phụ thuộc cả đúng thứ tự lẫn đúng giá trị (`CreditLine`, `Escrow`) chỉ bứt phá (`90%`) khi cả ba cơ chế phối hợp cùng lúc.
4. **Giới hạn thực nghiệm:** Phân tích tĩnh mất thêm ~`0,39`s nên không nhanh hơn ở các lỗi 1–2 bước; trên các contract an toàn, định hướng thu hẹp độ phủ bề mặt lại để tập trung chiều sâu; và fuzzer định hướng không thể bù đắp giới hạn của oracle (`TimeLock` không gây mất tiền, `Governor` cần tua thời gian) hoặc có thể phơi bày sai số mô hình trong chính oracle (`Fixed_FeedLending`).

---

## 5. Hạn chế và mối đe doạ tính hợp lệ

- **Kích thước tập mẫu:** `dataset/dev` gồm 20 cặp (40 contract). Các lớp có 2 mẫu khiến mỗi ca tương ứng 5 điểm phần trăm recall toàn cục.
- **Khả năng tổng quát hoá trên `heldout`:** Các detector trong `core/static/` và thiết kế harness trong `core/dynamic/` được phát triển trên `dev`; dù các quy tắc trong `core/guide/` hoàn toàn tổng quát theo `ContractFacts` và `Finding.hints` (không chứa tên contract cụ thể), khả năng tổng quát hoá trên contract chưa gặp sẽ được kiểm chứng độc lập tại **RQ3** trên `dataset/heldout`.
- **Chi phí đo bằng giây và số giao dịch:** Số chuỗi và số giao dịch tái lập 100% với cùng `seed` và `dataset_version`; riêng thời gian chạy (giây) phụ thuộc tải CPU (thí nghiệm chạy với `workers=6` trên Windows nên mỗi lượt 3.000 chuỗi chậm hơn cấu hình `workers=2` trên Linux ở RQ1, nhưng cả `D` và `G` đều chạy xen kẽ trên cùng một máy và cùng worker cho mỗi cặp `(contract, seed)`).
- **Mô hình hoá oracle `O1 + crash`:** Việc `crash` dịch chuyển thời gian 1 ngày nhưng không gắn cờ `time_passed` đã tạo ra 1 FP (`3/5` seed) trên `Fixed_FeedLending.vy` khi `G` đặt `borrow` trước `crash`. Báo cáo giữ nguyên kết quả thực nghiệm này thay vì chỉnh sửa fuzzer/oracle gốc của nhóm.
