"""
Pipeline dữ liệu: thu thập → đánh giá/sàng lọc → xử lý → gán nhãn → kiểm định → đóng băng.
Phương pháp của từng bước: dataset/METHODS.md. Chạy: python -m core.datapipe (xem __main__.py).

    sources.py   fetch: tải mã gốc theo commit ghim (dataset/sources.json)
    catalog.py   screen: catalog mọi ví dụ đã xem xét + quyết định (dataset/catalog/candidates.csv)
    validate.py  kiểm định K1–K11 + kiểm chứng nhãn bằng test tấn công (dataset/reports/validation.*)
    coverage.py  độ phủ theo lớp lỗi RQ1 (dataset/reports/coverage.md)
    manifest.py  đóng băng (dataset/manifest.json) + check_ready cho rq1–rq3
    layout.py    đường dẫn và quy ước đặt tên
"""
