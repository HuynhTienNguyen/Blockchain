# Phát hiện lỗ hổng contract DeFi bằng phân tích tĩnh định hướng thực thi động

Đồ án môn IS355 – Công nghệ Blockchain (Bài tập 03). Contract viết bằng **Vyper 0.4.3** hoặc **Solidity**,
chạy chung trên một EVM giả lập (titanoboa); công cụ phân tích viết bằng **Python 3.12**.

**Xem nhanh:** [giới thiệu và video demo](report/README.md).

## Cài đặt

**Cần có sẵn:** `git`, và [`uv`](https://docs.astral.sh/uv/) (tự tải Python 3.12) hoặc Python 3.12. Khoảng 2 GB đĩa trống, 4 GB RAM,
kết nối mạng ở lần cài đầu. Không cần GPU, không cần nút Ethereum hay testnet.

**Lấy mã nguồn**, một trong hai cách:

- Tải từ GitHub: `git clone https://github.com/HuynhTienNguyen/Blockchain`
- Giải nén `Blockchain.zip`. Giữ nguyên thư mục `.git` bên trong, vì các script RQ3 dùng nó để kiểm tra phiên bản mã nguồn.

**Linux, macOS, hoặc WSL 2 trên Windows:**

```bash
cd Blockchain
bash setup_env.sh --fetch-upstream   # khoảng 2–3 phút
source .venv/bin/activate            # fish: source .venv/bin/activate.fish
bash reproduce.sh quick              # khoảng 4 phút: kiểm tra mọi thứ đã sẵn sàng
```

`setup_env.sh` tạo `.venv`, cài đúng phiên bản thư viện trong `requirements.txt`, tải các bản solc vào `.solc/` và chạy test hạ tầng.
`--fetch-upstream` tải thêm mã gốc theo commit ghim vào `dataset/upstream/`: DeFiVulnLabs, Damn Vulnerable DeFi và 4 sự cố thực tế của RQ3.
Bỏ tuỳ chọn này vẫn chạy được RQ1 và RQ2; RQ3 Tầng 3 và `reproduce.sh` thì cần.

<details>
<summary>Windows PowerShell, không dùng WSL (chưa được kiểm tra trên bản nộp này, nên ưu tiên WSL)</summary>

```powershell
$env:PYTHONUTF8 = 1
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m core.compiler install
.\.venv\Scripts\python.exe -m core.datapipe fetch
.\.venv\Scripts\python.exe -m rq3.realworld.fetch_upstream
.\.venv\Scripts\python.exe -m pytest -q tests rq3
```

`reproduce.sh` cần bash; trên PowerShell chạy trực tiếp các lệnh Python trong README của [rq1](rq1/README.md), [rq2](rq2/README.md), [rq3](rq3/README.md).
</details>

## Chạy lại toàn bộ thực nghiệm

| Lệnh | Nội dung | Thời gian tham khảo |
|---|---|---|
| `bash reproduce.sh quick` | Dataset khớp manifest, 4/4 sự cố qua cổng nhận mẫu, 308 test (gồm 9 PoC sự cố thực tế), 3 demo, sinh lại bảng RQ1/RQ2 từ kết quả thô | ~4 phút |
| `bash reproduce.sh rq1` | 40 contract × (tĩnh + 5 seed × 3.000 chuỗi) | ~25 phút với `--workers 4`, ~35 phút với 2 |
| `bash reproduce.sh rq2` | D, G và 3 biến thể ablation | ~1 giờ với `--workers 5`, lâu hơn nếu ít tiến trình hơn |
| `bash reproduce.sh rq3` | Tầng 3 (4 sự cố), Tầng 1 (6 mẫu DVDF), Tầng 2 (3 mẫu lỗi + 2 đối chứng) | ~1,5 giờ (chạy tuần tự) |
| `bash reproduce.sh full` | Tất cả các mục trên | tổng các dòng trên |

- `--workers N`: số tiến trình song song cho RQ1/RQ2 (mặc định 2). `--out DIR`: nơi ghi kết quả (mặc định `../Blockchain-reproduce`).
- Mỗi mục chạy trong một bản clone riêng nên **không ghi đè kết quả đã công bố**. Cuối mỗi mục, script so với kết quả trong repo
  và in `KHỚP` nếu mọi cột trừ cột thời gian giống nhau. Cùng seed và phiên bản thì kết quả phải khớp hoàn toàn.
  Ngoại lệ: ở RQ3 Tầng 1, mỗi lượt giới hạn 600 giây, nên `sideentrance` chế độ D có thể lệch trên máy có tốc độ khác.

**Lỗi thường gặp**

| Hiện tượng | Cách xử lý |
|---|---|
| `Chưa có môi trường` | Chạy `bash setup_env.sh --fetch-upstream` |
| Cổng nhận mẫu báo `BLOCKED` | Thiếu mã gốc của sự cố: `python -m rq3.realworld.fetch_upstream` |
| `Thư mục này không phải repo git` | Dùng `git clone`, hoặc giải nén lại bản zip còn `.git` |
| Dataset lệch manifest | File trong `dataset/` đã bị sửa: `git checkout -- dataset` |
| `Đã có .../rq1` khi chạy lại | Xoá thư mục kết quả cũ hoặc chọn `--out` khác |
| Thiếu RAM | `--workers 1` |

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
├── setup_env.sh            Cài môi trường và tải tài nguyên
├── reproduce.sh            Chạy lại thực nghiệm và so với kết quả đã công bố
├── scripts/                compare_results.py: so hai bộ kết quả, bỏ qua cột thời gian
├── requirements.txt · pyproject.toml · .gitignore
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
