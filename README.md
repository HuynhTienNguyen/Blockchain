# Phát hiện lỗ hổng contract DeFi bằng phân tích tĩnh định hướng thực thi động

Đồ án môn IS355 – Công nghệ Blockchain (Bài tập 03). Contract viết bằng **Vyper 0.4.3** hoặc **Solidity**,
chạy chung trên một EVM giả lập (titanoboa); công cụ phân tích viết bằng **Python 3.12**.

**Xem nhanh:** [giới thiệu và video demo](report/README.md).

## Cài đặt

```bash
git clone https://github.com/HuynhTienNguyen/Blockchain && cd Blockchain
bash setup_env.sh                    # tạo .venv, cài requirements.txt, cài solc vào .solc/, kiểm tra hạ tầng
bash setup_env.sh --fetch-upstream   # (tuỳ chọn) tải thêm mã gốc (DeFiVulnLabs, Damn Vulnerable DeFi) theo commit ghim
source .venv/bin/activate            # fish: source .venv/bin/activate.fish
```

Không cần GPU. Mọi thứ chạy trên CPU; một tiến trình test dùng khoảng 100 MB RAM.

## Kiến trúc

Contract Vyper và Solidity được đưa về cùng một dạng ngay từ đầu, nên chỉ một bước phụ thuộc ngôn ngữ:

```
 X.vy ──vyper──┐                                ┌─ static/vyper_facts.py    ─┐
               ├─► Artifact (ABI, bytecode, AST)┤                            ├─► ContractFacts ─► detectors ─► findings.json
 Y.sol ──solc──┘        core/compiler.py        └─ static/solidity_facts.py ─┘     (chung)        (chung)       (chung)
                              │                                                                                    │
                              ▼                                                                                    ▼
                    core/deploy.py → EVM titanoboa ◄──────────── core/dynamic (fuzzer, chỉ dùng ABI) ◄──── core/guide
```

- **Phụ thuộc ngôn ngữ:** chỉ `core/static/vyper_facts.py` và `core/static/solidity_facts.py` (đọc AST, rút trích dữ kiện).
- **Dùng chung:** biên dịch → `Artifact`, triển khai, `ContractFacts`, detector, `findings.json`, định hướng, fuzzer, PoC.
- Contract Solidity dùng lại hạ tầng Vyper (`ERC20`, `MiniAMM`, `FlashLender`) qua các giao diện trong `dataset/common/interfaces/`.

## Cấu trúc

```
Blockchain/
├── requirements.txt · setup_env.sh · pyproject.toml · .gitignore
├── dataset/                Tập dữ liệu (có sẵn trong repo, xem dataset/README.md)
│   ├── METHODS.md          Phương pháp thu thập, sàng lọc, port, gán nhãn, kiểm định + nhật ký quyết định
│   ├── common/             Hạ tầng (Vyper): ERC20, FeeERC20, MiniAMM (x·y=k), FlashLender, MockPriceFeed
│   │   └── interfaces/     Giao diện Solidity của hạ tầng trên (IERC20, IMiniAMM, IFlashLender)
│   ├── dev/<nhóm>/         20 cặp Vuln_X / Fixed_X, bằng .vy hoặc .sol
│   ├── heldout/<nhóm>/     6 contract có lỗi dành riêng cho RQ3
│   ├── catalog/            Mọi ví dụ upstream đã xem xét + quyết định chọn/loại
│   ├── reports/            Báo cáo kiểm định và độ phủ (sinh tự động)
│   ├── labels.csv          Nhãn đáp án
│   ├── sources.json        Nguồn upstream (commit ghim)
│   └── manifest.json       Bản đóng băng mà rq1–rq3 kiểm tra trước khi chạy
├── core/                   Thư viện dùng chung; rq1–rq3 chỉ gọi lại các lớp ở đây
│   ├── compiler.py         Biên dịch .vy/.sol → Artifact (ABI, bytecode, AST); quản lý solc
│   ├── deploy.py           Triển khai .vy/.sol lên EVM giả lập
│   ├── dataset.py          Dataset: đường dẫn, nhãn, cặp Vuln/Fixed, ngôn ngữ, check_ready()
│   ├── datapipe/           Pipeline dữ liệu: fetch → screen → validate → coverage → freeze
│   ├── env.py              DeFiEnv: môi trường DeFi chuẩn (token, pool, flash lender)
│   ├── static/             Phân tích tĩnh: facts.py, vyper_facts.py, solidity_facts.py, detectors.py, findings.py
│   ├── dynamic/            Fuzzer sinh chuỗi giao dịch + bất biến
│   └── guide/              Dùng cảnh báo tĩnh để định hướng fuzzer
├── rq1/                    RQ1: tĩnh vs động – lớp lỗi nào phát hiện được, báo nhầm bao nhiêu
├── rq2/                    RQ2: định hướng có giúp tìm lỗi nhanh / nhiều hơn không
├── rq3/                    RQ3: lỗi kinh tế / liên contract chưa thấy trước + PoC chạy lại được
└── tests/
    ├── test_common.py      Hạ tầng Vyper
    ├── test_hybrid.py      Biên dịch, triển khai, gọi chéo Vyper ↔ Solidity, định dạng findings.json
    ├── test_datapipe.py    Pipeline dữ liệu: từng kiểm tra K1–K11, đóng băng, phát hiện sửa đổi
    ├── mocks/              Contract giả dùng trong test (.vy/.sol)
    ├── dataset/<nhóm>/     Test tấn công viết tay cho từng cặp dev (đáp án) + attackers/
    └── heldout/<nhóm>/     Test tấn công cho từng mẫu heldout + attackers/
```

## Lệnh thường dùng

```bash
python -m core.dataset list                       # liệt kê contract, ngôn ngữ, nhãn
python -m core.compiler dataset/common/MiniAMM.vy # biên dịch thử một file .vy/.sol
python -m pytest -q tests/test_common.py tests/test_hybrid.py   # hạ tầng
python -m pytest -q tests/dataset tests/heldout   # test tấn công trên các mẫu
python -m pytest -q                               # toàn bộ test
python -m core.datapipe all                       # kiểm định dataset + chạy test tấn công + đóng băng manifest
python -m core.datapipe check                     # dataset có khớp manifest không
```
