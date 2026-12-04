# pragma version 0.4.3
"""
@title Fixed_SpotLending: bản ĐÃ SỬA của Vuln_SpotLending
@dev   Chép Vuln sang rồi sửa _price(): KHÔNG đọc giá spot nữa mà dùng nguồn giá tin cậy.
       Cách đơn giản cho đồ án: biến price + owner; hàm setPrice(_p) chỉ owner gọi được
       (đóng vai một oracle bên ngoài như Chainlink). Constructor nhận thêm giá ban đầu
       HOẶC đặt cố định 2000 * 10**18. Ghi "# FIX: ...".
       Lưu ý: muốn dùng chung file test, hãy giữ nguyên chữ ký constructor (_weth, _usdc, _amm)
       và đặt giá ban đầu bên trong constructor.
"""
