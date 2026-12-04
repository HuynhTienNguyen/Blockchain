# Độ phủ dataset theo lớp lỗi RQ1

Sinh tự động bởi `python -m core.datapipe coverage`. Một mẫu thuộc nhiều lớp được đếm ở mọi lớp của nó.

## Tổng quan

| Split | Ngôn ngữ | Có lỗi | Không lỗi |
|---|---|---|---|
| dev | vyper | 14 | 14 |
| dev | solidity | 6 | 6 |
| heldout | vyper | 3 | 0 |
| heldout | solidity | 3 | 0 |

## Theo lớp

| Lớp | Nhóm trong đề | dev có lỗi (Vyper) | dev có lỗi (Solidity) | dev bản sửa | heldout có lỗi |
|---|---|---|---|---|---|
| `ngon_ngu_evm` | Lỗi Solidity/EVM: reentrancy, access control, unchecked call | 5 | 2 | 7 | 2 |
| `trang_thai` | Lỗi trạng thái | 3 | 2 | 5 | 3 |
| `so_hoc` | Lỗi số học | 3 | 3 | 6 | 1 |
| `lien_contract` | Lỗi liên contract | 2 | 0 | 2 | 0 |
| `nguon_gia` | Lỗi oracle | 2 | 0 | 2 | 1 |
| `kinh_te` | Lỗi kinh tế | 4 | 0 | 4 | 3 |
| `lap_ghep` | Lỗi composability | 4 | 1 | 5 | 3 |
| `quan_tri` | Governance | 2 | 0 | 2 | 1 |

## Đánh giá

- Mọi lớp đều có ≥ 2 mẫu có lỗi trong dev.
