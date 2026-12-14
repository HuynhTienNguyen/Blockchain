# Video 0 – Môi trường và khả năng tái lập

**Video:** [Video0_MoiTruong.mp4](Video0_MoiTruong.mp4) · **Thời lượng:** 43 giây · **Phụ đề:** [Video0_MoiTruong.srt](Video0_MoiTruong.srt)

**Mục đích:** trước khi trình bày kết quả, cho người xem thấy rằng dữ liệu và chương trình là cố định. Bất kỳ ai tải dự án về đều chạy lại được và nhận đúng các con số trong báo cáo.

## Diễn biến và lời thuyết trình

| Thời điểm | Trên màn hình | Lời thuyết trình gợi ý |
|---|---|---|
| 0:00–0:03 | Thẻ tiêu đề | "Trước khi đi vào ba câu hỏi nghiên cứu, nhóm kiểm tra rằng môi trường chạy là cố định và tái lập được." |
| 0:03–0:11 | Tải mã nguồn gốc của 4 sự cố thực tế, cả 4 dòng báo khớp | "Mã nguồn gốc của 4 sự cố DeFi thực tế được tải về đúng phiên bản đã ghi lại từ trước. Chương trình so dấu vân tay của từng tệp với giá trị đã lưu: cả 4 đều khớp. Nghĩa là không ai có thể vô tình hay cố ý dùng một phiên bản khác." |
| 0:11–0:17 | Kiểm tra bộ dữ liệu: khớp bản kê khai, 46 mẫu | "Bộ dữ liệu gồm 46 hợp đồng mẫu. Bản kê khai lưu dấu vân tay của từng tệp, nên chỉ cần một ký tự bị sửa là phép kiểm tra sẽ báo lệch." |
| 0:17–0:32 | Chạy toàn bộ kiểm thử (đã tua nhanh ×12; thực tế khoảng 2 phút) | "Tiếp theo là toàn bộ kiểm thử của dự án: kiểm tra các bộ phát hiện tĩnh, bộ sinh giao dịch, các tiêu chí phát hiện và việc chạy lại bằng chứng khai thác." |
| 0:32–0:43 | 308/308 kiểm thử đạt | "Tất cả 308 kiểm thử đều đạt. Đây là nền để tin vào các kết quả ở ba phần sau." |

## Nguyên lý cần nắm

**Vì sao cần "ghim" phiên bản?** Hợp đồng thông minh trên blockchain là bất biến sau khi triển khai, nhưng mã nguồn trên các kho lưu trữ thì liên tục thay đổi. Nếu không cố định đúng phiên bản, cùng một thí nghiệm có thể cho kết quả khác. Nhóm cố định từng nguồn theo một mã phiên bản và kiểm tra lại nội dung bằng hàm băm.

**Hàm băm là gì?** Hàm băm biến một tệp thành một chuỗi ngắn, gọi là "dấu vân tay". Tệp chỉ cần thay đổi một ký tự thì dấu vân tay đổi hoàn toàn. So dấu vân tay cho phép khẳng định hai tệp giống hệt nhau mà không cần so từng dòng. Blockchain cũng dùng chính nguyên lý này để liên kết các khối và phát hiện dữ liệu bị sửa.

**Vì sao cần kiểm thử tự động?** Kiểm thử bảo đảm rằng khi người khác chạy lại dự án trên máy của họ, các thành phần vẫn hoạt động như lúc nhóm đo kết quả.
