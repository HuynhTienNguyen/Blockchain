# RQ3 – Lỗ hổng chưa từng thấy và sự cố DeFi thực tế, kèm bằng chứng khai thác

**Video:** [RQ3_Demo.mp4](RQ3_Demo.mp4) · **Thời lượng:** 1 phút 28 giây · **Phụ đề:** [RQ3_Demo.srt](RQ3_Demo.srt)

**Câu hỏi:** công cụ được xây dựng trên tập mẫu phát triển. Nó có phát hiện được lỗ hổng ở những hợp đồng chưa từng thấy, đặc biệt là các vụ tấn công DeFi đã xảy ra thật, và có đưa ra **bằng chứng khai thác** (PoC) chạy lại được không?

## Bốn sự cố thực tế

| Sự cố | Thời điểm | Bản chất (theo báo cáo sau sự cố công khai) |
|---|---|---|
| Harvest Finance | 10/2020 | Kho tiền định giá cổ phần theo tỉ lệ dự trữ của một pool đổi token. Một giao dịch đổi lớn làm lệch giá tạm thời, kẻ tấn công gửi vào lúc giá thấp và rút ra lúc giá đã hồi. |
| C.R.E.A.M. Finance | 08/2021 | Thị trường cho vay gọi ra ngoài (qua cơ chế gọi lại khi chuyển token) **trước khi** ghi nhận khoản nợ, nên trong lúc đó vẫn kiểm tra theo khoản nợ cũ. |
| Beanstalk | 04/2022 | Quyền biểu quyết tính theo số dư tức thời, không khoá theo thời gian. Vốn vay chớp nhoáng mua được đa số phiếu trong một giao dịch. |
| Euler Finance | 03/2023 | Hàm "tặng vào quỹ dự trữ" không kiểm tra khả năng thanh toán, nên tài khoản có thể tự làm mình âm vốn rồi bị thanh lý có thưởng. |

Cả 4 sự cố đều có trong danh mục DeFiHackLabs. Nhóm mô hình hoá lại cơ chế cốt lõi của từng sự cố, đối chiếu với mã nguồn gốc ở đúng phiên bản trước sự cố, và chạy trên ảnh chụp trạng thái lưu sẵn, không cần kết nối mạng.

## Diễn biến và lời thuyết trình

| Thời điểm | Trên màn hình | Lời thuyết trình gợi ý |
|---|---|---|
| 0:00–0:03 | Thẻ tiêu đề | "Câu hỏi thứ ba: công cụ có đứng vững trên các vụ tấn công thật không?" |
| 0:03–0:25 | **Bước 1 · Cổng nhận mẫu** | "Trước khi chạy, mỗi sự cố phải qua cổng nhận mẫu: đúng phạm vi, mã nguồn khớp với bản gốc, có ca đối chứng. Cả 4 đều hợp lệ. Giao thức thí nghiệm (mẫu nào, bao nhiêu lần chạy, ngân sách bao nhiêu) được cố định bằng dấu vân tay **trước** khi xem kết quả, và mã nguồn không bị sửa. Như vậy nhóm không thể chỉnh thí nghiệm cho đẹp kết quả." |
| 0:25–0:34 | **Bước 2 · Chạy đủ luồng trên C.R.E.A.M.** | "Ở sự cố C.R.E.A.M., tĩnh cảnh báo 1 điểm. Động có định hướng dựa vào cảnh báo đó và tìm ra lỗi sau 113 chuỗi giao dịch, kẻ tấn công lời 26.000 USD." |
| 0:34–0:43 | Đóng gói và chạy lại PoC | "Chuỗi khai thác được rút gọn còn 2 hành động và đóng gói thành bằng chứng có dấu vân tay. Bằng chứng được chạy lại 3 lần trên 3 môi trường sạch, độc lập, và cả 3 lần đều thành công." |
| 0:43–0:56 | **Bước 3 · Chạy lại 9 PoC đã lưu** | "Toàn bộ 9 bằng chứng khai thác của thí nghiệm chính đều chạy lại đạt. Người chấm có thể tự kiểm chứng mà không cần chạy lại cả thí nghiệm." |
| 0:56–1:07 | **Bước 4 · Kiểm tra chống làm giả** | "Một bằng chứng chỉ được chấp nhận khi nó thực sự gây thiệt hại. Nếu chỉ có nhật ký mà không có hành động, nếu sửa một tham số quan trọng, hoặc nếu bất biến của giao thức không bị phá, thì bằng chứng bị từ chối. Cả 6 kiểm thử về điều này đều đạt." |
| 1:07–1:17 | **Bảng tổng hợp** 4 sự cố × 5 lần chạy | "Kết quả: tĩnh cảnh báo được cả 4 nhưng không chứng minh được sự cố nào. Động ngẫu nhiên xác nhận 1/4 (Harvest). Động có định hướng xác nhận 3/4: Harvest, C.R.E.A.M. ở cả 5 lần chạy, và Beanstalk." |
| 1:17–1:27 | Dòng Euler | "Euler chưa phương pháp nào xác nhận được. Khai thác Euler cần hai tài khoản phối hợp theo đúng thứ tự, với các điều kiện phụ thuộc lẫn nhau, và đó là giới hạn hiện tại của công cụ." |

## Nguyên lý DeFi minh hoạ ở bước 2 (C.R.E.A.M.)

Thị trường cho vay cho phép vay tối đa:

> khoản vay ≤ giá trị tài sản thế chấp × hệ số thế chấp − nợ hiện có

Khi chuyển tiền vay cho người vay, hợp đồng trao quyền điều khiển cho bên nhận (cơ chế gọi lại khi chuyển). Nếu lúc đó khoản "nợ hiện có" **chưa được cộng** khoản vừa vay, bên nhận có thể vay thêm một lần nữa và vẫn qua được bất đẳng thức trên, vì hợp đồng vẫn dùng con số nợ cũ. Lặp lại nhiều lần thì tổng nợ vượt xa tài sản thế chấp, và phần chênh lệch là lợi nhuận của kẻ tấn công, đồng thời là khoản lỗ của những người cho vay. Đây chính là nguyên tắc "kiểm tra → cập nhật → tương tác" ở RQ2, chỉ khác là xảy ra giữa nhiều hợp đồng.

## Thế nào là bằng chứng khai thác hợp lệ?

Một bằng chứng được chấp nhận phải thoả cả ba điều kiện:

1. **Tái hiện được:** chạy lại từ trạng thái sạch thì cho cùng kết quả, ở cả 3 lần độc lập.
2. **Gây thiệt hại thật:** lợi nhuận của kẻ tấn công hoặc khoản lỗ của nạn nhân lớn hơn 0, **và** bất biến của giao thức (ví dụ "tổng nợ ≤ giới hạn cho phép") bị phá vỡ.
3. **Không bị làm giả:** dấu vân tay khớp, và nếu đổi một tham số quan trọng thì khai thác phải thất bại.

**Kết luận RQ3:** trên sự cố thực tế, tĩnh chỉ dừng ở mức cảnh báo, ngẫu nhiên xác nhận được 1/4, còn **tĩnh định hướng động xác nhận được 3/4 sự cố, kèm bằng chứng khai thác chạy lại được**. Các sự cố cần nhiều bên phối hợp, như Euler, là hướng mở rộng tiếp theo.
