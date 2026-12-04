"""
Thư viện dùng chung của đồ án. Các thư mục rq1/, rq2/, rq3/ chỉ GỌI LẠI các lớp ở đây,
không tự viết lại logic.

    core.dataset   Dataset: truy cập tập dữ liệu (đường dẫn, nhãn, cặp Vuln/Fixed, tải mã gốc)
    core.env       DeFiEnv: dựng môi trường DeFi chuẩn trên EVM giả lập (token, pool, flash lender)
    core.static    analyzer tĩnh trên cây cú pháp Vyper  (chưa cài đặt)
    core.dynamic   fuzzer sinh chuỗi giao dịch + bất biến  (chưa cài đặt)
    core.guide     dùng cảnh báo tĩnh để định hướng fuzzer  (chưa cài đặt)
"""
