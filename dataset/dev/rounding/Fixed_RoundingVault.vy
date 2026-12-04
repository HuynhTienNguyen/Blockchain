# pragma version 0.4.3
"""
@title Fixed_RoundingVault: bản ĐÃ SỬA của Vuln_RoundingVault
@dev   Chép Vuln sang rồi sửa withdraw: số cổ phần phải đốt làm tròn LÊN
       (có lợi cho kho, bất lợi cho người rút). Công thức chia làm tròn lên: (a + b - 1) // b.
       Ghi "# FIX: ...".
"""
