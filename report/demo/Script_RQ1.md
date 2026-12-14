# RQ1 – Phân tích tĩnh và động phát hiện được những lỗ hổng nào?

**Video:** [RQ1_Demo.mp4](RQ1_Demo.mp4) · **Thời lượng:** 1 phút 50 giây · **Phụ đề:** [RQ1_Demo.srt](RQ1_Demo.srt)

**Mẫu minh hoạ:** một kho tiền (vault) bị lỗi làm tròn số. Có hai bản: bản lỗi và bản đã sửa.

## Hai cách tiếp cận được so sánh

- **Phân tích tĩnh:** đọc mã nguồn mà không chạy. Công cụ có 15 bộ phát hiện, mỗi bộ tìm một mẫu đáng ngờ, ví dụ "trừ số dư bằng phép chia làm tròn xuống" hay "chuyển tiền ra ngoài trước khi cập nhật số dư". Phân tích tĩnh nhanh, nhưng chỉ nói được "đáng nghi", không chứng minh được là khai thác được.
- **Phân tích động (fuzzing):** triển khai hợp đồng lên một chuỗi khối giả lập, sinh ngẫu nhiên hàng nghìn chuỗi giao dịch từ nhiều tài khoản (kẻ tấn công, nạn nhân, …), rồi kiểm tra sau mỗi chuỗi:
  - kẻ tấn công có lời không?
  - nạn nhân có mất tiền không?
  - hợp đồng có bị khoá, không dùng được nữa không?

  Khi một tiêu chí bị vi phạm, ta có luôn chuỗi giao dịch khai thác làm bằng chứng.

## Diễn biến và lời thuyết trình

| Thời điểm | Trên màn hình | Lời thuyết trình gợi ý |
|---|---|---|
| 0:00–0:03 | Thẻ tiêu đề | "Câu hỏi thứ nhất: hai cách phân tích, mỗi cách bắt được loại lỗ hổng nào?" |
| 0:03–0:13 | **Bước 1 · Phân tích tĩnh.** Bản lỗi có 3 cảnh báo, bản đã sửa vẫn còn 2 | "Phân tích tĩnh bắt đúng lỗi làm tròn ở hàm rút tiền. Nhưng cả hai bản đều bị cảnh báo về token thu phí khi chuyển, kể cả bản đã sửa. Đó là báo nhầm: tĩnh thấy mẫu đáng ngờ nhưng không biết nó có thực sự khai thác được hay không." |
| 0:13–0:24 | **Bước 2 · Động ngẫu nhiên trên bản lỗi.** Tìm ra sau 389 chuỗi giao dịch | "Phân tích động thử ngẫu nhiên và đến chuỗi thứ 389 thì tìm ra: kẻ tấn công chỉ cần rút một lượng rất nhỏ là đã rút được nhiều hơn phần của mình. Lời ở đây chỉ 2 wei, nhưng có thể lặp lại không giới hạn." |
| 0:24–0:47 | **Bước 3 · Động ngẫu nhiên trên bản đã sửa** (đã tua nhanh ×4) | "Trên bản đã sửa, 3000 chuỗi giao dịch không vi phạm tiêu chí nào. Phân tích động không báo nhầm, vì nó chỉ báo khi thực sự có thiệt hại." |
| 0:47–1:09 | **Bước 4 · Chạy lại** (đã tua nhanh ×4) | "Chạy lại với cùng hạt giống ngẫu nhiên cho đúng kết quả đã lưu: cùng số chuỗi, cùng kết luận. Kết quả của nhóm là tất định và kiểm chứng lại được." |
| 1:09–1:21 | **Bước 5 · Bảng tổng hợp** 20 cặp mẫu | "Trên 20 cặp mẫu, tĩnh bắt 19 trên 20 lỗi nhưng báo nhầm 11 trên 20 bản đã sửa. Động chỉ bắt 12 trên 20 nhưng gần như không báo nhầm (1 trên 20)." |
| 1:21–1:34 | Dòng kết hợp | "Kết hợp hai cách, chỉ giữ cảnh báo tĩnh có độ tin cậy từ trung bình trở lên rồi hợp với kết quả động, cho F1 = 0,905, cao hơn từng cách riêng lẻ. Bảng được sinh lại giống hệt bản đã lưu." |
| 1:34–1:50 | **Biểu đồ Venn** | "Bên trái là 20 bản lỗi: 11 lỗi cả hai cùng bắt, 8 lỗi chỉ tĩnh bắt, 1 lỗi chỉ động bắt. Bên phải là 20 bản đã sửa: tĩnh báo nhầm 11, động báo nhầm 1. Hai cách bổ sung cho nhau." |

## Nguyên lý DeFi: lỗi làm tròn trong kho tiền

Kho tiền nhận tài sản và phát cho người gửi một lượng **cổ phần** tỉ lệ với phần đóng góp. Khi rút một lượng tài sản *a*, hợp đồng phải huỷ số cổ phần tương ứng:

> cổ phần bị huỷ = *a* × (tổng cổ phần) ÷ (tổng tài sản)

Máy ảo Ethereum chỉ có số nguyên, nên phép chia phải làm tròn. Bản lỗi làm tròn **xuống**:

> cổ phần bị huỷ = ⌊ *a* × tổng cổ phần ÷ tổng tài sản ⌋

Khi mỗi cổ phần đáng giá hơn 1 đơn vị tài sản, rút một lượng *a* rất nhỏ có thể bị huỷ 0 cổ phần. Người rút nhận tài sản miễn phí, và phần thiệt dồn lên những người gửi khác. Bản sửa làm tròn **lên** (⌈ ⌉), tức là luôn làm tròn có lợi cho kho tiền, không có lợi cho người rút. Đây là nguyên tắc chung của mọi giao thức DeFi có cổ phần, ví dụ chuẩn kho tiền token hoá.

## Các chỉ số trong bảng

- **TP:** bắt đúng lỗi trên bản lỗi.
- **FN:** bỏ sót lỗi.
- **FP:** báo nhầm trên bản đã sửa.
- **TN:** im lặng đúng trên bản đã sửa.
- **Độ chính xác** = TP ÷ (TP + FP). Ví dụ với tĩnh: 19 ÷ (19 + 11) = 0,633.
- **Độ phủ** = TP ÷ (TP + FN). Ví dụ với tĩnh: 19 ÷ 20 = 0,95.
- **F1** = 2 × độ chính xác × độ phủ ÷ (độ chính xác + độ phủ). F1 là trung bình điều hoà, nên chỉ cao khi cả hai chỉ số cùng cao.

**Kết luận RQ1:** tĩnh phủ rộng nhưng báo nhầm nhiều; động chính xác và có bằng chứng nhưng bỏ sót những lỗi cần chuỗi giao dịch đặc biệt. Hai cách bổ sung cho nhau. Đây là động lực cho RQ2: dùng tĩnh để chỉ đường cho động.
