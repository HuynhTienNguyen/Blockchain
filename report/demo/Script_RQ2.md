# RQ2 – Dùng phân tích tĩnh định hướng kiểm thử động có hiệu quả hơn không?

**Video:** [RQ2_Demo.mp4](RQ2_Demo.mp4) · **Thời lượng:** 1 phút 52 giây · **Phụ đề:** [RQ2_Demo.srt](RQ2_Demo.srt)

**Mẫu minh hoạ:** kho gửi ETH bị lỗi gọi lại xuyên hợp đồng (read-only reentrancy). Đây là mẫu mà kiểm thử động ngẫu nhiên ở RQ1 bỏ sót.

## Ý tưởng

RQ1 cho thấy tĩnh "biết chỗ đáng ngờ" còn động "chứng minh được". RQ2 nối hai cách lại: cảnh báo tĩnh được biến thành một **kế hoạch định hướng** cho bộ sinh giao dịch. Kế hoạch gồm ba cơ chế:

1. **Chọn hàm ưu tiên:** hàm bị cảnh báo, và các hàm ghi dữ liệu mà hàm đó đọc, được gọi thường xuyên hơn.
2. **Thứ tự giao dịch:** sinh các chuỗi mẫu đi theo quan hệ "hàm A ghi dữ liệu → hàm B đọc dữ liệu đó", kết thúc ở hàm bị cảnh báo. Với lỗi gọi lại, chuỗi mẫu còn chen một lời gọi vào đúng lúc hợp đồng gửi tiền ra ngoài.
3. **Giá trị đầu vào:** ưu tiên các hằng số có trong mã, giá trị biên, số tiền rất nhỏ hoặc rất lớn, thay vì số ngẫu nhiên thuần.

Thời gian phân tích tĩnh và lập kế hoạch được tính luôn vào chi phí của cách có định hướng, để so sánh công bằng.

## Diễn biến và lời thuyết trình

| Thời điểm | Trên màn hình | Lời thuyết trình gợi ý |
|---|---|---|
| 0:00–0:03 | Thẻ tiêu đề | "Câu hỏi thứ hai: nếu để phân tích tĩnh chỉ đường, kiểm thử động có tìm lỗi tốt hơn không?" |
| 0:03–0:12 | **Bước 1 · Cảnh báo tĩnh** | "Tĩnh cảnh báo hàm rút tiền: nó gửi ETH cho người rút trước, rồi mới trừ số dư. Hàm này có khoá chống gọi lại chính nó, nhưng một hợp đồng khác vẫn có thể đọc phải số dư cũ." |
| 0:12–0:22 | **Bước 2 · Kế hoạch định hướng** | "Từ một cảnh báo đó, công cụ tự lập kế hoạch: ưu tiên hàm rút và hàm gửi, và thử chuỗi 'gửi tiền rồi rút tiền, chen thêm một lời gọi vào lúc nhận ETH'. Toàn bộ việc phân tích và lập kế hoạch mất chưa tới 0,1 giây." |
| 0:22–0:42 | **Bước 3 · Động ngẫu nhiên** (đã tua nhanh ×4) | "Không có định hướng, 3000 chuỗi giao dịch ngẫu nhiên không tìm ra lỗi. Xác suất để ngẫu nhiên chen đúng một lời gọi vào đúng khoảnh khắc là rất nhỏ." |
| 0:42–0:54 | **Bước 4 · Động định hướng** | "Có định hướng thì chỉ sau 5 chuỗi giao dịch, khoảng 0,1 giây, công cụ đã tìm ra: kẻ tấn công lời 1.000 USD. Chuỗi khai thác chỉ gồm hai bước, gửi rồi rút, và trong lúc nhận ETH thì vay ở hợp đồng cho vay." |
| 0:54–1:10 | **Bước 5 · Chạy lại** (đã tua nhanh ×4) | "Cả hai kết quả đều trùng khớp với kết quả đã lưu của lần thực nghiệm chính thức." |
| 1:10–1:22 | **Bảng tổng hợp** 20 cặp mẫu, 5 lần chạy mỗi mẫu | "Trên toàn bộ 20 cặp mẫu: có định hướng bắt 18 trên 20 lỗi, ngẫu nhiên chỉ 12 trên 20, và số báo nhầm vẫn chỉ 1 trên 20. F1 tăng từ 0,727 lên 0,923." |
| 1:22–1:34 | Phần đánh giá từng cơ chế | "Bật riêng từng cơ chế chỉ được 13 đến 15 trên 20. Bật cả ba được 18 trên 20. Các cơ chế bổ sung cho nhau chứ không trùng lặp." |
| 1:34–1:51 | **Biểu đồ tích luỹ** | "Trục ngang là số chuỗi giao dịch đã thử (thang log), trục dọc là số lượt chạy đã tìm ra lỗi. Đường định hướng đầy đủ (màu xanh lục) luôn nằm trên cùng: cùng một ngân sách, nó tìm ra nhiều lỗi hơn, và tìm ra sớm hơn nhiều." |

## Nguyên lý DeFi: gọi lại xuyên hợp đồng (read-only reentrancy)

Trên Ethereum, khi một hợp đồng gửi ETH cho một hợp đồng khác, **quyền điều khiển tạm thời chuyển sang bên nhận**: bên nhận được chạy mã của nó trước khi lệnh gửi kết thúc. Quy tắc an toàn kinh điển gồm ba bước theo thứ tự: **kiểm tra → cập nhật trạng thái → tương tác ra ngoài**.

Kho tiền trong mẫu làm ngược thứ tự: gửi ETH trước rồi mới trừ số dư. Nó có khoá nên kẻ tấn công không gọi lại được chính hàm rút. Nhưng trong khoảnh khắc đang nhận ETH, một **hợp đồng cho vay khác** dùng số dư trong kho làm tài sản thế chấp, và lúc đó vẫn thấy số dư cũ, chưa bị trừ. Kẻ tấn công vì vậy:

> rút hết tiền **và** vay thêm dựa trên số tiền vừa rút → lời = khoản vay không có tài sản bảo đảm

Lỗi kiểu này từng xảy ra thật với các giao thức đọc giá hoặc số dư từ một pool khác ngay giữa giao dịch. Cách sửa là cập nhật số dư trước khi gửi ETH.

## Vì sao định hướng hiệu quả?

Gọi *p* là xác suất một chuỗi ngẫu nhiên "trúng" điều kiện khai thác. Sau *n* chuỗi, xác suất tìm ra lỗi là

> 1 − (1 − *p*)ⁿ

Khi *p* rất nhỏ, ví dụ phải đúng hàm, đúng thứ tự, đúng thời điểm chen lời gọi, thì 3000 chuỗi vẫn chưa đủ. Định hướng không tăng *n* mà tăng *p*, bằng cách loại bỏ các chuỗi vô ích. Đổi lại, cách có định hướng khám phá ít trạng thái hơn, vì nó tập trung vào vùng bị cảnh báo. Đây là lý do độ phủ của nó thấp hơn nhưng lại tìm ra nhiều lỗi hơn.

**Kết luận RQ2:** có. Định hướng bằng phân tích tĩnh tăng số lỗi tìm được (từ 12 lên 18 trên 20), tìm nhanh hơn nhiều (trung vị 5 chuỗi so với 51 chuỗi), và giữ được độ chính xác của phân tích động.
