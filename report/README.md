# Tĩnh định hướng động: tìm lỗ hổng DeFi và chứng minh bằng giao dịch

> Đưa vào một hợp đồng DeFi. Công cụ đọc mã để khoanh vùng chỗ đáng ngờ, rồi tự sinh chuỗi giao dịch tấn công nhắm đúng vào đó. Kết quả trả về là một **bằng chứng khai thác chạy lại được**, không chỉ là một dòng cảnh báo.

![Demo định hướng](demo/gif/RQ2_Demo.gif)

## Vì sao cần

Hợp đồng DeFi giữ tiền thật và không sửa được sau khi triển khai. Hai cách kiểm tra quen thuộc đều có điểm yếu:

| | Ưu điểm | Nhược điểm |
|---|---|---|
| **Đọc mã (tĩnh)** | Nhanh, phủ rộng | Chỉ nói "đáng nghi", báo nhầm nhiều |
| **Chạy thử ngẫu nhiên (động)** | Tìm ra là có bằng chứng | Mò kim đáy bể, bỏ sót lỗi cần nhiều bước |

Công cụ ghép hai cách lại: **cảnh báo tĩnh chỉ đường cho kiểm thử động.**

```mermaid
flowchart LR
    A[Hợp đồng<br/>Vyper / Solidity] --> B[Đọc mã<br/>15 bộ phát hiện]
    B -->|chỗ đáng ngờ| C[Kế hoạch tấn công<br/>hàm nào · thứ tự nào · giá trị nào]
    C --> D[Chạy chuỗi giao dịch<br/>trên chuỗi khối giả lập]
    D -->|kẻ tấn công có lời<br/>nạn nhân mất tiền| E[Bằng chứng khai thác<br/>chạy lại 3/3 lần]
```

## Kết quả nổi bật

| | Chạy ngẫu nhiên | **Có định hướng** |
|---|---|---|
| Lỗi tìm ra trên 20 mẫu có lỗi | 12/20 | **18/20** |
| Báo nhầm trên 20 bản đã sửa | 1/20 | 1/20 |
| Số chuỗi giao dịch tới khi tìm ra lỗi (trung vị) | 51 | **5** |
| Sự cố thực tế xác nhận được kèm bằng chứng | 1/4 | **3/4** |

- 6 lỗi cần chuỗi giao dịch dài, mà chạy ngẫu nhiên gần như không tìm ra trong 3.000 lần thử, nay được tìm ra ở cả 5/5 lần chạy.
- Bốn sự cố thực tế: Harvest (2020), C.R.E.A.M. (2021), Beanstalk (2022), Euler (2023). Euler chưa xác nhận được.

## Xem demo

Bấm vào ảnh động để mở video đầy đủ, có phụ đề tiếng Việt. Mỗi kịch bản đi kèm giải thích nguyên lý DeFi đằng sau.

| | |
|---|---|
| [![Tĩnh và động](demo/gif/RQ1_Demo.gif)](demo/RQ1_Demo.mp4)<br/>**Tĩnh cảnh báo, động chứng minh** · 1:50<br/>Kho tiền lỗi làm tròn: đọc mã báo cả bản đã sửa, chạy thử chỉ bắt được bản lỗi. [Kịch bản](demo/Script_RQ1.md) | [![Định hướng](demo/gif/RQ2_Demo.gif)](demo/RQ2_Demo.mp4)<br/>**Định hướng thắng ngẫu nhiên** · 1:52<br/>Lỗi gọi lại xuyên hợp đồng: ngẫu nhiên hết 3.000 chuỗi không tìm ra, định hướng tìm ra sau 5 chuỗi. [Kịch bản](demo/Script_RQ2.md) |
| [![Sự cố thật](demo/gif/RQ3_Demo.gif)](demo/RQ3_Demo.mp4)<br/>**Sự cố thật, bằng chứng thật** · 1:28<br/>Tái hiện vụ C.R.E.A.M. 2021: tìm ra sau 113 chuỗi, chạy lại 3/3; bằng chứng bị sửa đổi đều bị từ chối. [Kịch bản](demo/Script_RQ3.md) | [![Môi trường](demo/gif/Video0_MoiTruong.gif)](demo/Video0_MoiTruong.mp4)<br/>**Ai cũng chạy lại được** · 0:43<br/>Dữ liệu khớp mã băm đã công bố, 308/308 kiểm thử đạt. [Kịch bản](demo/Script_Video0.md) |

## Thử ngay

Cần có `git` và [`uv`](https://docs.astral.sh/uv/) hoặc Python 3.12.

```bash
git clone https://github.com/HuynhTienNguyen/Blockchain && cd Blockchain
bash setup_env.sh --fetch-upstream                        # cài môi trường, solc, mã gốc các sự cố (2–3 phút)
source .venv/bin/activate                                 # fish: activate.fish

python rq1/demo_rq1.py                                    # tĩnh và động trên kho tiền lỗi làm tròn
python rq2/demo_rq2.py                                    # ngẫu nhiên và định hướng trên lỗi gọi lại
python -m rq3.demo --sample cream-amp-2021-08 --seed 2    # tái hiện C.R.E.A.M., chạy lại 3/3

bash reproduce.sh quick                                   # kiểm tra toàn bộ trong khoảng 4 phút
bash reproduce.sh full                                    # chạy lại toàn bộ RQ1, RQ2, RQ3 và so kết quả
```

Chi tiết cài đặt, thời gian chạy và cách xử lý lỗi: [README chính](../README.md#cài-đặt).

Không cần GPU, không cần testnet: mọi thứ chạy trên CPU trong một chuỗi khối giả lập.

## Giới hạn

- Bộ mẫu phát triển chỉ có 20 cặp và công cụ được thiết kế trên chính bộ này, nên kết quả trên đó còn lạc quan.
- Sự cố thực tế chạy trên mô hình rút gọn kèm trạng thái chụp từ mainnet: đây là tái hiện lỗi đã biết, không phải tìm lỗi mới.
- Chỉ thấy lỗi làm mất tiền hoặc làm hợp đồng ngừng hoạt động; lỗi không gây thiệt hại tài sản thì công cụ không bắt được.

## Tìm hiểu thêm

- [README chính](../README.md): cài đặt, kiến trúc, cấu trúc mã nguồn.
- Báo cáo chi tiết: [RQ1](../rq1/BaoCao_RQ1.md) · [RQ2](../rq2/BaoCao_RQ2.md) · [RQ3](../rq3/BaoCao_RQ3.md).
