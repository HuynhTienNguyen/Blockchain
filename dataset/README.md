# Tập dữ liệu

Các contract DeFi có lỗi, viết bằng **Vyper 0.4.3 (.vy) hoặc Solidity (.sol)**. Tất cả chạy chung một EVM giả lập
và dùng chung hạ tầng `common/`. Dữ liệu đã nằm sẵn trong repo, **không cần tải**.
Phương pháp chọn, port, gán nhãn và kiểm định: **[METHODS.md](METHODS.md)**.

| Split | Dùng cho | Nội dung | Nguồn |
|---|---|---|---|
| `dev/` | RQ1, RQ2 | 20 cặp `Vuln_X` / `Fixed_X` (14 Vyper, 6 Solidity) + 1 contract support | DeFiVulnLabs + 4 cặp tự thiết kế |
| `heldout/` | RQ3 lịch sử (`rq3-heldout-v1`) | 6 bản có lỗi (3 Vyper, 3 Solidity) + 2 contract support | Damn Vulnerable DeFi v4 |

RQ3 đã chọn DVDF làm nguồn heldout. Sáu mẫu trong split hiện tại đã được chạy và xem kết quả; đây là cohort lịch sử, **không phải cohort blind cho lượt kế tiếp**. Cohort DVDF mới cần curator độc lập phê duyệt trước khi thêm sample, đóng băng manifest và tạo protocol mới. DeFiVulnLabs trong `dev/` là nguồn phát triển/đánh giá RQ1–RQ2, không phải heldout chính của RQ3.

Số mẫu theo từng lớp lỗi nằm ở [`reports/coverage.md`](reports/coverage.md). Cả 8 lớp đều có ≥ 2 mẫu có lỗi trong dev.

## Cấu trúc

```
dataset/
├── METHODS.md              Phương pháp + nhật ký quyết định
├── sources.json            Nguồn upstream, ghim commit
├── catalog/candidates.csv  Mọi ví dụ đã xem xét (79 dòng): tiêu chí C1–C4, chọn/loại + lý do, cách port
├── labels.csv              Nhãn đáp án
├── manifest.json           Bản đóng băng (sha256 từng file, dataset_version)
├── reports/                validation.md/.json, coverage.md (sinh tự động)
├── common/                 Hạ tầng Vyper: ERC20, FeeERC20, MiniAMM, FlashLender, MockPriceFeed
│   └── interfaces/         Giao diện Solidity của hạ tầng (IERC20, IMiniAMM, IFlashLender)
├── dev/<nhóm>/             Cặp Vuln_/Fixed_
├── heldout/<nhóm>/         Bản có lỗi cho RQ3
└── upstream/               Mã gốc tải bằng `python -m core.datapipe fetch` (không commit)
```

## Các mẫu

Dev (khoá cặp `<nhóm>/<Tên><đuôi>`):

| Cặp | Lớp RQ1 | Nguồn |
|---|---|---|
| `access/Treasury.vy`, `access/Treasury.sol` | ngon_ngu_evm | Visibility.sol |
| `inflation/Vault.vy` | so_hoc; kinh_te | first-deposit.sol |
| `rounding/RoundingVault.vy` | so_hoc | Precision-loss.sol |
| `oracle/SpotLending.vy` | nguon_gia; kinh_te | Price_manipulation.sol |
| `oracle/FeedLending.vy` | nguon_gia | Oracle-stale.sol |
| `flashloan/RewardPool.vy` | kinh_te; lap_ghep | tự thiết kế |
| `reentrancy/EthVault.vy` (+ `VaultLender.vy`) | trang_thai; lien_contract | ReadOnlyReentrancy.sol |
| `reentrancy/Bank.vy` | ngon_ngu_evm; trang_thai | Reentrancy.sol |
| `governance/Governor.vy` | quan_tri; trang_thai | tự thiết kế |
| `governance/Council.vy` | quan_tri; ngon_ngu_evm | tự thiết kế |
| `unchecked/TokenVault.sol` | ngon_ngu_evm; lap_ghep | Returnvalue.sol |
| `unchecked/Exchange.vy` | ngon_ngu_evm | tự thiết kế |
| `slippage/Zapper.vy` | kinh_te; lap_ghep | Slippage-deadline.sol |
| `state/SelfTransferBank.sol` | trang_thai; so_hoc | self-transfer.sol |
| `state/Escrow.sol` | trang_thai | Struct-deletion.sol |
| `arith/TimeLock.sol` (Solidity 0.7.6) | so_hoc | Overflow.sol |
| `arith/CreditLine.sol` | so_hoc | unsafe-downcast.sol |
| `composability/FeeVault.vy` | lap_ghep; so_hoc | fee-on-transfer.sol |
| `composability/Leverage.vy` | lap_ghep; lien_contract; ngon_ngu_evm | Flashloan-flaw.sol |

Heldout: `puppet/PuppetPool.vy`, `sideentrance/SideEntrancePool.sol`, `truster/TrusterPool.sol`,
`selfie/SimpleGovernance.vy` (+ `SelfiePool.vy`), `unstoppable/UnstoppableVault.vy`, `freerider/Marketplace.sol` (+ `FreeRiderNFT.sol`).
Tên lớp và mô tả của từng mẫu có trong `labels.csv`.

## Quy ước

- Tên file bắt đầu bằng `Vuln_` hoặc `Fixed_`. Hai bản cùng nhóm, cùng tên, **cùng ngôn ngữ**, cùng chữ ký hàm.
  Bản `Fixed` có `# FIX:` (Vyper) / `// FIX:` (Solidity) tại chỗ sửa; bản lỗi ở dev có `LỖI CỐ Ý` tại dòng lỗi.
  Heldout không có chú thích chỉ ra lỗi.
- File `.sol`:
  - contract chính **trùng tên file**;
  - dùng hạ tầng qua `import "../../common/interfaces/IERC20.sol";`;
  - `pragma solidity` quyết định phiên bản solc, được tự cài vào `.solc/`.
- Test tấn công (đáp án):
  - đặt ở `tests/{dataset|heldout}/<nhóm>/test_<tên_snake>_<vy|sol>.py`;
  - contract tấn công ở `tests/{dataset|heldout}/attackers/`;
  - bắt buộc có `test_normal_usage`, `test_exploit_vuln` và `test_exploit_fixed` (chỉ dev).

**`labels.csv`** có các cột `file, group, rq1_classes (ngăn bằng ;), vulnerable (1/0), vuln_function, description, source, split, role`.
Cột `file` tính từ `dataset/<split>/` và có đuôi. Cột `role` nhận `sample` hoặc `support`; contract support không được tính là mẫu.

| Mã lớp | Nhóm trong đề |
|---|---|
| `ngon_ngu_evm` | Lỗi Solidity/EVM: reentrancy, access control, unchecked call |
| `trang_thai` | Lỗi trạng thái |
| `so_hoc` | Lỗi số học |
| `lien_contract` | Lỗi liên contract |
| `nguon_gia` | Lỗi oracle |
| `kinh_te` | Lỗi kinh tế |
| `lap_ghep` | Lỗi composability |
| `quan_tri` | Governance |

## Pipeline

```bash
python -m core.datapipe all        # screen → validate --run-tests → coverage → freeze
python -m core.datapipe check      # dataset hiện tại có khớp manifest không
python -m core.datapipe fetch      # (tuỳ chọn) tải mã gốc theo commit ghim
```

## Dùng trong code

```python
from core.dataset import Dataset
ds = Dataset()
ds.check_ready()         # báo DatasetNotReady nếu dataset khác manifest; trả về manifest (có dataset_version)
ds.entries("dev")        # ContractEntry từ labels.csv (lọc e.role == "sample" để bỏ contract support)
ds.pairs()               # {"access/Treasury.vy": (Vuln, Fixed), ...}; ds.pairs(lang="solidity")
ds.load("access", "Vuln_Treasury", usdc.address)          # triển khai lên EVM giả lập
ds.load("puppet", "Vuln_PuppetPool", ..., split="heldout")
ds.artifact("access", "Vuln_Treasury")                     # ABI, bytecode, AST cho phân tích tĩnh
```
