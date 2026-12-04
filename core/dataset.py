"""
Truy cập tập dữ liệu của đồ án.

Dữ liệu đã có sẵn trong repo (thư mục dataset/), không cần tải:
    dataset/common/            contract hạ tầng dùng chung (ERC20, MiniAMM, FlashLender; Vyper)
    dataset/common/interfaces/ giao diện Solidity của hạ tầng trên, cho contract .sol dùng lại
    dataset/dev/<nhóm>/        các cặp Vuln_X / Fixed_X, viết bằng Vyper (.vy) HOẶC Solidity (.sol)
    dataset/heldout/           contract chưa thấy khi phát triển công cụ (RQ3)
    dataset/labels.csv         nhãn đáp án cho từng contract (cột file có đuôi .vy/.sol)

Mã gốc (DeFiVulnLabs, Damn Vulnerable DeFi) chỉ để tham khảo, tải khi cần; quy trình xây dựng dataset
(sàng lọc, gán nhãn, kiểm định, đóng băng) nằm ở core.datapipe, phương pháp ghi trong dataset/METHODS.md:
    python -m core.dataset fetch      → dataset/upstream/<nguồn>/ (đúng commit trong dataset/sources.json)
    python -m core.dataset list       → liệt kê contract, ngôn ngữ và nhãn

Dùng trong code:
    from core.dataset import Dataset
    ds = Dataset()
    for e in ds.entries("dev"): print(e.file, e.vulnerable)
    vault = ds.load("inflation", "Vuln_Vault", usdc.address)     # triển khai bằng titanoboa
    ds.pairs()                       # {"inflation/Vault.vy": (Vuln, Fixed), ...}
    ds.artifact("oracle", "Vuln_SpotLending")                     # ABI, bytecode, AST (core.compiler)
    ds.check_ready()                 # dataset khớp manifest.json và mọi nhãn đã kiểm chứng
"""
from __future__ import annotations

import csv
import sys
from dataclasses import dataclass, field
from pathlib import Path

from core.compiler import SUFFIXES, Artifact, compile_contract, lang_of

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset"

UPSTREAM_DIR = DATASET / "upstream"     # mã gốc tải về theo commit ghim trong dataset/sources.json (gitignore)

# Mã lớp lỗi của RQ1 (cột rq1_classes của labels.csv), theo 8 nhóm trong đề bài
RQ1_CLASSES = {
    "ngon_ngu_evm": "Lỗi Solidity/EVM: reentrancy, access control, unchecked call",
    "trang_thai": "Lỗi trạng thái",
    "so_hoc": "Lỗi số học",
    "lien_contract": "Lỗi liên contract",
    "nguon_gia": "Lỗi oracle",
    "kinh_te": "Lỗi kinh tế",
    "lap_ghep": "Lỗi composability",
    "quan_tri": "Governance",
}
VULN_PREFIX, FIXED_PREFIX = "Vuln_", "Fixed_"


@dataclass
class ContractEntry:
    """Một dòng của labels.csv."""
    file: str                       # đường dẫn tính từ dataset/<split>/, ví dụ "access/Vuln_Treasury.vy" (có đuôi)
    group: str                      # nhóm lỗi, ví dụ "access"
    rq1_classes: list[str]          # các lớp lỗi của RQ1
    vulnerable: bool                # True = có lỗi
    vuln_function: str              # hàm chứa lỗi ("" nếu không có lỗi)
    description: str                # mô tả lỗi + bất biến bị phá
    source: str                     # ví dụ gốc
    split: str = "dev"              # "dev" hoặc "heldout"
    role: str = "sample"            # "sample" (mẫu có nhãn) hoặc "support" (contract phụ trợ, ví dụ VaultLender)
    path: Path = field(init=False)  # đường dẫn tuyệt đối tới file .vy

    def __post_init__(self):
        self.path = DATASET / self.split / self.file

    @property
    def name(self) -> str:
        return Path(self.file).stem

    @property
    def lang(self) -> str:
        """'vyper' hoặc 'solidity', suy ra từ đuôi file."""
        return lang_of(self.file)

    @property
    def pair_key(self) -> str | None:
        """Khoá ghép cặp "<nhóm>/<Tên><đuôi>", ví dụ "access/Treasury.vy"; None nếu không phải Vuln_/Fixed_."""
        return pair_key(self.file)


def pair_key(file: str | Path) -> str | None:
    """Ví dụ "access/Vuln_Treasury.vy" → "access/Treasury.vy". Cặp Vuln/Fixed phải cùng nhóm, cùng tên, cùng ngôn ngữ."""
    p = Path(file)
    for prefix in (VULN_PREFIX, FIXED_PREFIX):
        if p.name.startswith(prefix):
            return (p.parent / p.name[len(prefix):]).as_posix()
    return None


class Dataset:
    """Cổng truy cập duy nhất vào tập dữ liệu. Mọi rqX/ và core/ đều đi qua lớp này."""

    def __init__(self, root: Path = DATASET):
        self.root = root
        self.common_dir = root / "common"
        self.labels_file = root / "labels.csv"

    # ---- đường dẫn ----
    def contract_path(self, group: str, name: str, split: str = "dev") -> Path:
        """
        Đường dẫn tới dataset/<split>/<group>/<name>. `name` có thể kèm đuôi (.vy/.sol);
        không kèm thì tự tìm, và báo lỗi nếu có cả bản .vy lẫn .sol cùng tên.
        """
        return resolve_source(self.root / split / group, name)

    def common_path(self, name: str) -> Path:
        return resolve_source(self.common_dir, name)

    def files(self, split: str = "dev") -> list[Path]:
        """Mọi file .vy/.sol trong dataset/<split>/ (không cần nhãn), sắp xếp theo tên."""
        return sorted(p for p in (self.root / split).rglob("*") if p.suffix in SUFFIXES)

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
                    role=(row.get("role") or "sample").strip(),
                )
                e.path = self.root / e.split / e.file      # theo gốc của CHÍNH dataset này
                if split is None or e.split == split:
                    out.append(e)
        return out

    def pairs(self, split: str = "dev", lang: str | None = None) -> dict[str, tuple[ContractEntry, ContractEntry]]:
        """
        {khoá cặp: (bản Vuln, bản Fixed)}, ví dụ {"access/Treasury.vy": (...), "oracle/SpotLending.sol": (...)}.
        Một nhóm có thể có nhiều cặp (biến thể, hoặc cùng lỗi ở hai ngôn ngữ). `lang` lọc theo ngôn ngữ.
        """
        found: dict[str, dict[str, ContractEntry]] = {}
        for e in self.entries(split):
            key = e.pair_key
            if key is None or (lang and e.lang != lang):
                continue
            kind = "vuln" if e.name.startswith(VULN_PREFIX) else "fixed"
            found.setdefault(key, {})[kind] = e
        return {k: (d["vuln"], d["fixed"]) for k, d in sorted(found.items()) if {"vuln", "fixed"} <= d.keys()}

    # ---- biên dịch / triển khai ----
    def artifact(self, group: str, name: str, split: str = "dev", contract_name: str | None = None) -> Artifact:
        """Kết quả biên dịch (ABI, bytecode, AST) của một contract, cho analyzer tĩnh."""
        return compile_contract(self.contract_path(group, name, split), contract_name)

    def load(self, group: str, name: str, *args, split: str = "dev", **kwargs):
        """Triển khai contract của tập dữ liệu (Vyper hoặc Solidity) lên EVM giả lập titanoboa."""
        from core.deploy import deploy  # nhập muộn để các lệnh không cần EVM (list, fetch) chạy nhanh

        return deploy(self.contract_path(group, name, split), *args, **kwargs)

    # ---- mã gốc + trạng thái sẵn sàng (do core.datapipe quản lý) ----
    @staticmethod
    def fetch_upstream() -> Path:
        """Tải mã gốc của mọi nguồn trong dataset/sources.json, đúng commit đã ghim."""
        from core.datapipe.sources import fetch

        fetch()
        return UPSTREAM_DIR

    def manifest(self) -> dict:
        """Nội dung dataset/manifest.json (bản đóng băng do `python -m core.datapipe freeze` sinh ra)."""
        from core.datapipe.manifest import load_manifest

        return load_manifest(self._layout())

    def check_ready(self) -> dict:
        """
        Gọi ở đầu rq1/rq2/rq3: dataset phải khớp manifest (không file nào bị sửa/thêm/bớt sau khi đóng băng)
        và mọi nhãn đã được kiểm chứng bằng test tấn công. Trả về manifest; sai thì raise DatasetNotReady.
        """
        from core.datapipe.manifest import check_ready

        return check_ready(self._layout())

    def _layout(self):
        from core.datapipe.layout import Layout

        return Layout(self.root.parent)


def resolve_source(folder: Path, name: str) -> Path:
    """Tìm file nguồn `name` trong `folder`; `name` có hoặc không có đuôi .vy/.sol."""
    if Path(name).suffix in SUFFIXES:
        p = folder / name
        if not p.exists():
            raise FileNotFoundError(p)
        return p
    candidates = [folder / f"{name}{s}" for s in SUFFIXES if (folder / f"{name}{s}").exists()]
    if not candidates:
        raise FileNotFoundError(folder / f"{name}{{{','.join(SUFFIXES)}}}")
    if len(candidates) > 1:
        raise ValueError(f"{name} có ở cả {', '.join(c.name for c in candidates)}: ghi rõ đuôi file")
    return candidates[0]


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
                print(f"{split:8} {lang_of(p):9} {rel:44} {tag}")
    else:
        sys.exit("Dùng: python -m core.dataset [list|fetch]")


if __name__ == "__main__":
    _main(sys.argv[1:])
