"""
Thư viện dùng chung của đồ án. Các thư mục rq1/, rq2/, rq3/ chỉ GỌI LẠI các lớp ở đây,
không tự viết lại logic.

Contract có thể viết bằng Vyper (.vy) hoặc Solidity (.sol); cả hai chạy chung một EVM giả lập.

    core.compiler  biên dịch .vy/.sol về cùng dạng Artifact (ABI, bytecode, AST)
    core.deploy    triển khai .vy/.sol lên titanoboa, contract hai ngôn ngữ gọi lẫn nhau được
    core.dataset   Dataset: truy cập tập dữ liệu (đường dẫn, nhãn, cặp Vuln/Fixed, tải mã gốc)
    core.env       DeFiEnv: dựng môi trường DeFi chuẩn trên EVM giả lập (token, pool, flash lender)
    core.static    phân tích tĩnh: rút trích dữ kiện theo ngôn ngữ → detector dùng chung → findings.json
                   (khung đã có; rút trích dữ kiện và detector chưa cài đặt)
    core.dynamic   fuzzer sinh chuỗi giao dịch + bất biến, chỉ dùng ABI  (chưa cài đặt)
    core.guide     dùng cảnh báo tĩnh để định hướng fuzzer  (chưa cài đặt)
"""
