"""
Fuzzer: sinh chuỗi giao dịch nhiều tài khoản, kiểm tra bất biến. (chưa cài đặt)

Không phụ thuộc ngôn ngữ: chỉ dùng ABI (core.compiler.Artifact.abi) để biết có những hàm nào
và kiểu tham số, rồi gửi giao dịch tới contract đã triển khai bằng core.deploy (titanoboa).
Chạy ở chế độ ngẫu nhiên (RQ1, RQ2 cấu hình "chỉ động") hoặc theo kế hoạch từ core.guide (RQ2 "định hướng").
Định nghĩa giao diện thực thi xem tại `core.dynamic.interface`.
"""
