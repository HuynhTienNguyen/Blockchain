# Phát hiện lỗ hổng contract DeFi bằng phân tích tĩnh định hướng thực thi động

Đồ án môn IS355 – Công nghệ Blockchain (Bài tập 03). Contract viết bằng **Vyper 0.4.3**, công cụ phân tích viết bằng **Python 3.12**.

## Cài đặt

```bash
git clone https://github.com/HuynhTienNguyen/Blockchain && cd Blockchain
bash setup_env.sh                    # tạo .venv, cài requirements.txt, kiểm tra hạ tầng
bash setup_env.sh --fetch-upstream   # (tuỳ chọn) tải thêm mã gốc Solidity của DeFiVulnLabs
source .venv/bin/activate            # fish: source .venv/bin/activate.fish
```

## Cấu trúc

```
Blockchain/
├── requirements.txt · setup_env.sh · pyproject.toml · .gitignore
├── dataset/            Tập dữ liệu (có sẵn trong repo, xem dataset/README.md)
│   ├── common/         Contract hạ tầng: ERC20, MiniAMM (x·y=k), FlashLender
│   ├── dev/<nhóm>/     6 cặp Vuln_*.vy / Fixed_*.vy port từ DeFiVulnLabs
│   ├── heldout/        Contract dành riêng cho RQ3
│   └── labels.csv      Nhãn đáp án
├── core/               Thư viện dùng chung; rq1–rq3 chỉ gọi lại các lớp ở đây
│   ├── dataset.py      Dataset: truy cập dữ liệu, nhãn, cặp Vuln/Fixed, tải mã gốc
│   ├── env.py          DeFiEnv: dựng môi trường DeFi chuẩn trên EVM giả lập
│   ├── static/         Analyzer tĩnh trên cây cú pháp Vyper
│   ├── dynamic/        Fuzzer sinh chuỗi giao dịch + bất biến
│   └── guide/          Dùng cảnh báo tĩnh để định hướng fuzzer
├── rq1/                RQ1: tĩnh vs động – lớp lỗi nào phát hiện được, báo nhầm bao nhiêu
├── rq2/                RQ2: định hướng có giúp tìm lỗi nhanh / nhiều hơn không
├── rq3/                RQ3: lỗi kinh tế / liên contract chưa thấy trước + PoC chạy lại được
└── tests/              Test hạ tầng + test tấn công viết tay cho từng cặp (đáp án của dataset)
```

## Lệnh thường dùng

```bash
python -m core.dataset list               # liệt kê contract và nhãn
python -m pytest -q tests/test_common.py  # hạ tầng
python -m pytest -q tests/dataset         # test tấn công trên 6 cặp
```
