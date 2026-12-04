"""
Truy cập tập dữ liệu của đồ án.

Dữ liệu đã có sẵn trong repo (thư mục dataset/), không cần tải:
    dataset/common/            contract hạ tầng dùng chung (ERC20, MiniAMM, FlashLender)
    dataset/dev/<nhóm>/        6 cặp Vuln_*.vy / Fixed_*.vy, port từ DeFiVulnLabs (dùng cho RQ1, RQ2)
    dataset/heldout/           contract chưa thấy khi phát triển công cụ (RQ3)
    dataset/labels.csv         nhãn đáp án cho từng contract

Mã gốc Solidity của DeFiVulnLabs chỉ để tham khảo, tải khi cần:
    python -m core.dataset fetch      → dataset/upstream/DeFiVulnLabs/src/test/*.sol
    python -m core.dataset list       → liệt kê contract và nhãn

Dùng trong code:
    from core.dataset import Dataset
    ds = Dataset()
    for e in ds.entries("dev"): print(e.file, e.vulnerable)
    vault = ds.load("inflation", "Vuln_Vault", usdc.address)     # triển khai bằng titanoboa
"""
from __future__ import annotations

import csv
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset"

UPSTREAM_REPO = "https://github.com/SunWeb3Sec/DeFiVulnLabs"
UPSTREAM_DIR = DATASET / "upstream" / "DeFiVulnLabs"

# Nhóm lỗi → ví dụ gốc trong DeFiVulnLabs/src/test (lý do chọn: dataset/README.md)
UPSTREAM_SOURCES: dict[str, list[str]] = {
    "access": ["Visibility.sol"],
    "inflation": ["first-deposit.sol"],
    "rounding": ["Precision-loss.sol", "Divmultiply.sol"],
    "oracle": ["Price_manipulation.sol"],
    "flashloan": ["Price_manipulation.sol"],
    "reentrancy": ["ReadOnlyReentrancy.sol", "Reentrancy.sol"],
}


@dataclass
class ContractEntry:
    """Một dòng của labels.csv."""
    file: str                       # đường dẫn tính từ dataset/<split>/, ví dụ "access/Vuln_Treasury.vy"
    group: str                      # nhóm lỗi, ví dụ "access"
    rq1_classes: list[str]          # các lớp lỗi của RQ1
    vulnerable: bool                # True = có lỗi
    vuln_function: str              # hàm chứa lỗi ("" nếu không có lỗi)
    description: str                # mô tả lỗi + bất biến bị phá
    source: str                     # ví dụ gốc
    split: str = "dev"              # "dev" hoặc "heldout"
    path: Path = field(init=False)  # đường dẫn tuyệt đối tới file .vy

    def __post_init__(self):
        self.path = DATASET / self.split / self.file

    @property
    def name(self) -> str:
        return Path(self.file).stem


class Dataset:
    """Cổng truy cập duy nhất vào tập dữ liệu. Mọi rqX/ và core/ đều đi qua lớp này."""

    def __init__(self, root: Path = DATASET):
        self.root = root
        self.common_dir = root / "common"
        self.labels_file = root / "labels.csv"

    # ---- đường dẫn ----
    def contract_path(self, group: str, name: str, split: str = "dev") -> Path:
        """Đường dẫn tới dataset/<split>/<group>/<name>.vy (name không cần đuôi .vy)."""
        p = self.root / split / group / f"{name}.vy"
        if not p.exists():
            raise FileNotFoundError(p)
        return p

    def common_path(self, name: str) -> Path:
        return self.common_dir / f"{name}.vy"

    def files(self, split: str = "dev") -> list[Path]:
        """Mọi file .vy trong dataset/<split>/ (không cần nhãn), sắp xếp theo tên."""
        return sorted((self.root / split).rglob("*.vy"))

    def groups(self, split: str = "dev") -> list[str]:
        return sorted(p.name for p in (self.root / split).iterdir() if p.is_dir())

    # ---- nhãn ----
    def entries(self, split: str | None = None) -> list[ContractEntry]:
        """Đọc labels.csv. split=None lấy tất cả. Dòng nào không có cột split thì coi là 'dev'."""
        if not self.labels_file.exists():
            return []
        out = []
        with self.labels_file.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                e = ContractEntry(
                    file=row["file"].strip(),
                    group=row["group"].strip(),
                    rq1_classes=[c.strip() for c in row["rq1_classes"].split(";") if c.strip()],
                    vulnerable=row["vulnerable"].strip() == "1",
                    vuln_function=row.get("vuln_function", "").strip(),
                    description=row.get("description", "").strip(),
                    source=row.get("source", "").strip(),
                    split=(row.get("split") or "dev").strip(),
                )
                if split is None or e.split == split:
                    out.append(e)
        return out

    def pairs(self, split: str = "dev") -> dict[str, tuple[ContractEntry, ContractEntry]]:
        """{nhóm: (bản Vuln, bản Fixed)} lấy theo tiền tố tên file."""
        by_group: dict[str, dict[str, ContractEntry]] = {}
        for e in self.entries(split):
            kind = "vuln" if e.name.startswith("Vuln_") else "fixed" if e.name.startswith("Fixed_") else None
            if kind:
                by_group.setdefault(e.group, {})[kind] = e
        return {g: (d["vuln"], d["fixed"]) for g, d in by_group.items() if {"vuln", "fixed"} <= d.keys()}

    # ---- triển khai ----
    def load(self, group: str, name: str, *args, split: str = "dev", **kwargs):
        """Triển khai contract của tập dữ liệu lên EVM giả lập titanoboa."""
        import boa  # nhập muộn để các lệnh không cần EVM (list, fetch) chạy nhanh

        return boa.load(self.contract_path(group, name, split), *args, **kwargs)

    # ---- mã gốc ----
    @staticmethod
    def fetch_upstream(dest: Path = UPSTREAM_DIR) -> Path:
        """Tải (clone nông, chỉ thư mục src/test) mã gốc DeFiVulnLabs. Bỏ qua nếu đã có."""
        if (dest / ".git").exists():
            print(f"Đã có: {dest}")
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", UPSTREAM_REPO, str(dest)], check=True)
        subprocess.run(["git", "-C", str(dest), "sparse-checkout", "set", "src/test"], check=True)
        return dest

    @staticmethod
    def upstream_files(group: str) -> list[Path]:
        """Đường dẫn file Solidity gốc của một nhóm (cần fetch_upstream trước)."""
        return [UPSTREAM_DIR / "src" / "test" / f for f in UPSTREAM_SOURCES.get(group, [])]


def _main(argv: list[str]) -> None:
    cmd = argv[0] if argv else "list"
    ds = Dataset()
    if cmd == "fetch":
        print(Dataset.fetch_upstream())
    elif cmd == "list":
        labels = {(e.split, e.file): e for e in ds.entries()}
        for split in ("dev", "heldout"):
            for p in ds.files(split):
                rel = p.relative_to(ds.root / split).as_posix()
                e = labels.get((split, rel))
                tag = "chưa có nhãn" if e is None else ("CÓ LỖI" if e.vulnerable else "không lỗi")
                print(f"{split:8} {rel:40} {tag}")
    else:
        sys.exit("Dùng: python -m core.dataset [list|fetch]")


if __name__ == "__main__":
    _main(sys.argv[1:])
