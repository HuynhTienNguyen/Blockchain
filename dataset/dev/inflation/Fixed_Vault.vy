# pragma version 0.4.3
"""
@title Fixed_Vault: bản ĐÃ SỬA của Vuln_Vault
@dev   Chép Vuln_Vault.vy sang đây rồi sửa. Chọn MỘT trong hai cách (ghi "# FIX: ..."):
       (a) Ghi sổ nội bộ: thêm biến _totalAssets tăng khi deposit, giảm khi redeem;
           totalAssets() trả về biến này, nên token "tặng" thẳng không làm đổi giá.
       (b) Cổ phần ảo: cộng một hằng số ảo vào cả tổng cổ phần và tổng tài sản khi quy đổi.
       Với cả hai cách đều thêm: assert shares > 0, "zero shares".
"""
