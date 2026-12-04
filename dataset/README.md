# Tập dữ liệu

**Nguồn:** [DeFiVulnLabs](https://github.com/SunWeb3Sec/DeFiVulnLabs) (một trong 4 bộ dữ liệu đề cho), **port sang Vyper 0.4.3**.
Dữ liệu đã nằm sẵn trong repo, **không cần tải**. Mã gốc Solidity chỉ để tham khảo: `python -m core.dataset fetch` → `dataset/upstream/` (không commit).

**Vì sao chọn DeFiVulnLabs** trong 4 bộ dữ liệu đề cho:

| Bộ dữ liệu | Đánh giá |
|---|---|
| SmartBugs Curated | Chủ yếu lỗi cổ điển, gần như không có lỗi kinh tế DeFi |
| DeFiHackLabs | Tái hiện vụ hack thật trên bản sao mạng chính: cần nút lưu trữ, contract thật rất lớn, toàn Solidity |
| CSE DeFi attack dataset | Mô tả sự cố, không có code chạy được |
| **DeFiVulnLabs** ✅ | Mỗi lỗi là một ví dụ ngắn, độc lập, có sẵn kịch bản tấn công, nên port sang Vyper được; phủ đúng các nhóm lỗi đã chọn |

**Vì sao port sang Vyper thay vì dùng nguyên bản:**
1. Công cụ phân tích tĩnh đọc cây cú pháp Vyper.
2. Đa số ví dụ không có bản đã sửa, cần bản `Fixed` để đo báo động giả.
3. Một số ví dụ cần bản sao mạng chính (`ReadOnlyReentrancy.sol` gọi pool Curve thật).
4. Mọi cặp dùng chung hạ tầng `dataset/common/` và cùng kiểu test, để công cụ chạy đồng loạt.

Chỉ lấy 6 trong 57 ví dụ: tập trung vào lỗi DeFi; nhiều ví dụ khác chỉ có ở Solidity (`Delegatecall`, `Storage-collision`, `unsafe-downcast`…) hoặc không phải lỗi DeFi (`Randomness`, `SignatureReplay`…).
`Flashloan-flaw.sol` không được chọn cho nhóm `flashloan` vì thực chất là lỗi thiếu kiểm tra người gọi trong hàm gọi ngược (trùng nhóm `access`); nhóm `flashloan` được thiết kế thành lỗi kinh tế thuần.

| Nhóm | Ví dụ gốc (`src/test/`) | Mức giống |
|---|---|---|
| `access` | `Visibility.sol` | Port thẳng |
| `inflation` | `first-deposit.sol` | Port thẳng |
| `rounding` | `Precision-loss.sol`, `Divmultiply.sol` | Phỏng theo (làm tròn sai hướng khi rút) |
| `oracle` | `Price_manipulation.sol` | Port, nguồn giá là dự trữ của MiniAMM |
| `flashloan` | `Price_manipulation.sol` (phần vay chớp nhoáng) | Tự thiết kế: chia thưởng theo số dư tức thời |
| `reentrancy` | `ReadOnlyReentrancy.sol`, `Reentrancy.sol` | Port, bỏ pool Curve thật |

**Quy ước:**
- Tên file bắt đầu bằng `Vuln_` hoặc `Fixed_`; hai bản cùng chữ ký hàm.
- Bản `Fixed` có comment `# FIX:` tại chỗ sửa.
- Contract tấn công nằm trong `tests/dataset/attackers/`, không nằm ở đây.

**`labels.csv`:** `file, group, rq1_classes (ngăn bằng ;), vulnerable (1/0), vuln_function, description, source, split (dev/heldout)`.
Mã lớp RQ1: `ngon_ngu_evm, trang_thai, so_hoc, lien_contract, nguon_gia, kinh_te, lap_ghep, quan_tri`.

**Truy cập bằng code:**
```python
from core.dataset import Dataset
ds = Dataset()
ds.entries("dev")        # danh sách ContractEntry từ labels.csv
ds.pairs()               # {nhóm: (Vuln, Fixed)}
ds.files("dev")          # mọi file .vy, kể cả chưa có nhãn
ds.load("access", "Vuln_Treasury", usdc.address)   # triển khai lên EVM giả lập
```
