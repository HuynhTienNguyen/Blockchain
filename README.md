# Phát hiện lỗ hổng contract DeFi bằng phân tích tĩnh định hướng thực thi động

Đồ án môn IS355 – Công nghệ Blockchain (Bài tập 03). Contract viết bằng **Vyper 0.4.3** hoặc **Solidity**,
chạy chung trên một EVM giả lập (titanoboa); công cụ phân tích viết bằng **Python 3.12**.

## Cài đặt

```bash
git clone https://github.com/HuynhTienNguyen/Blockchain && cd Blockchain
bash setup_env.sh                    # tạo .venv, cài requirements.txt, cài solc vào .solc/, kiểm tra hạ tầng
bash setup_env.sh --fetch-upstream   # (tuỳ chọn) tải thêm mã gốc Solidity của DeFiVulnLabs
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
│   ├── common/             Hạ tầng (Vyper): ERC20, MiniAMM (x·y=k), FlashLender
│   │   └── interfaces/     Giao diện Solidity của hạ tầng trên (IERC20, IMiniAMM, IFlashLender)
│   ├── dev/<nhóm>/         Cặp Vuln_X / Fixed_X, bằng .vy hoặc .sol
│   ├── heldout/            Contract dành riêng cho RQ3
│   └── labels.csv          Nhãn đáp án
├── core/                   Thư viện dùng chung; rq1–rq3 chỉ gọi lại các lớp ở đây
│   ├── compiler.py         Biên dịch .vy/.sol → Artifact (ABI, bytecode, AST); quản lý solc
│   ├── deploy.py           Triển khai .vy/.sol lên EVM giả lập
│   ├── dataset.py          Dataset: đường dẫn, nhãn, cặp Vuln/Fixed, ngôn ngữ, tải mã gốc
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
    ├── mocks/              Contract giả dùng trong test (.vy/.sol)
    └── dataset/            Test tấn công viết tay cho từng cặp (đáp án của dataset) + attackers/
```

## Lệnh thường dùng

```bash
python -m core.dataset list                       # liệt kê contract, ngôn ngữ, nhãn
python -m core.compiler dataset/common/MiniAMM.vy # biên dịch thử một file .vy/.sol
python -m pytest -q tests/test_common.py tests/test_hybrid.py   # hạ tầng
python -m pytest -q tests/dataset                 # test tấn công trên các cặp
```
