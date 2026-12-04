# Tập dữ liệu

**Nguồn:** [DeFiVulnLabs](https://github.com/SunWeb3Sec/DeFiVulnLabs) (một trong các bộ dữ liệu đề cho).
Contract trong tập dữ liệu viết bằng **Vyper 0.4.3 (.vy) hoặc Solidity (.sol)**; cả hai chạy chung một EVM giả lập
và dùng chung hạ tầng `common/`.
Dữ liệu đã nằm sẵn trong repo, **không cần tải**. Mã gốc Solidity để tham khảo: `python -m core.dataset fetch` → `dataset/upstream/` (không commit).

**Vì sao chọn DeFiVulnLabs** (so với một số bộ khác trong đề):

| Bộ dữ liệu | Đánh giá |
|---|---|
| SmartBugs Curated | Chủ yếu lỗi cổ điển, gần như không có lỗi kinh tế DeFi |
| DeFiHackLabs | Tái hiện vụ hack thật trên bản sao mạng chính: cần nút lưu trữ, contract thật rất lớn, toàn Solidity |
| CSE DeFi attack dataset | Mô tả sự cố, không có code chạy được |
| **DeFiVulnLabs** ✅ | Mỗi lỗi là một ví dụ ngắn, độc lập, có sẵn kịch bản tấn công, nên port sang Vyper được; phủ đúng các nhóm lỗi đã chọn |

**Vì sao 6 cặp đầu tiên được port sang Vyper:**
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

**Dùng Solidity khi nào:** khi lỗi chỉ có ở Solidity (unchecked call cấp thấp, `delegatecall`/proxy, `unchecked { }`…),
hoặc khi muốn dùng thẳng mã gốc thay vì port. Lỗi logic/kinh tế port sang Vyper được thì có thể làm cả hai bản
để đối chiếu (cùng kịch bản tấn công phải cho cùng kết quả).

**Quy ước:**
- Tên file bắt đầu bằng `Vuln_` hoặc `Fixed_`; hai bản cùng nhóm, cùng tên, **cùng ngôn ngữ**, cùng chữ ký hàm.
  Khoá cặp là `<nhóm>/<Tên><đuôi>`, ví dụ `access/Treasury.vy`; một nhóm có thể có nhiều cặp (biến thể, hai ngôn ngữ).
- Bản `Fixed` có comment `# FIX:` (Vyper) hoặc `// FIX:` (Solidity) tại chỗ sửa.
- File `.sol`: contract chính **trùng tên file**; dùng hạ tầng qua `import "../../common/interfaces/IERC20.sol";`
  (đường dẫn tương đối tính từ file). Khai báo `pragma solidity` rõ ràng: solc khớp pragma được tự cài vào `.solc/`.
- Contract tấn công nằm trong `tests/dataset/attackers/` (.vy hoặc .sol), không nằm ở đây.

**`labels.csv`:** `file, group, rq1_classes (ngăn bằng ;), vulnerable (1/0), vuln_function, description, source, split (dev/heldout)`.
Cột `file` tính từ `dataset/<split>/` và **có đuôi**, ví dụ `access/Vuln_Treasury.vy`; ngôn ngữ suy ra từ đuôi.
Mã lớp RQ1 (`core.dataset.RQ1_CLASSES`), theo 8 nhóm của đề:

| Mã | Nhóm trong đề |
|---|---|
| `ngon_ngu_evm` | Lỗi Solidity/EVM: reentrancy, access control, unchecked call |
| `trang_thai` | Lỗi trạng thái |
| `so_hoc` | Lỗi số học |
| `lien_contract` | Lỗi liên contract |
| `nguon_gia` | Lỗi oracle |
| `kinh_te` | Lỗi kinh tế |
| `lap_ghep` | Lỗi composability |
| `quan_tri` | Governance |

**Truy cập bằng code:**
```python
from core.dataset import Dataset
ds = Dataset()
ds.entries("dev")        # danh sách ContractEntry từ labels.csv
ds.pairs()               # {"access/Treasury.vy": (Vuln, Fixed), ...}; ds.pairs(lang="solidity")
ds.files("dev")          # mọi file .vy/.sol, kể cả chưa có nhãn
ds.load("access", "Vuln_Treasury", usdc.address)   # triển khai lên EVM giả lập (.vy hoặc .sol)
ds.artifact("access", "Vuln_Treasury")             # ABI, bytecode, AST cho phân tích tĩnh
```
