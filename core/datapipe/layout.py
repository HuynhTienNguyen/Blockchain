"""
Đường dẫn và quy ước đặt tên dùng chung cho mọi bước của pipeline dữ liệu.

`Layout` gom toàn bộ đường dẫn vào một chỗ để có thể chạy pipeline trên một dataset khác
(ví dụ dataset thu nhỏ trong thư mục tạm khi test) mà không phải sửa code.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from core.dataset import ROOT, pair_key

LABEL_COLUMNS = ["file", "group", "rq1_classes", "vulnerable", "vuln_function",
                 "description", "source", "split", "role"]
SPLITS = ("dev", "heldout")
ROLES = ("sample", "support")
FIX_MARKERS = ("# FIX:", "// FIX:")

# Tên test bắt buộc của mỗi cặp (xem tests/dataset/*/test_*.py)
T_NORMAL, T_EXPLOIT_VULN, T_EXPLOIT_FIXED = "test_normal_usage", "test_exploit_vuln", "test_exploit_fixed"


@dataclass(frozen=True)
class Layout:
    root: Path = ROOT

    @property
    def dataset(self) -> Path:
        return self.root / "dataset"

    @property
    def labels(self) -> Path:
        return self.dataset / "labels.csv"

    @property
    def sources(self) -> Path:
        return self.dataset / "sources.json"

    @property
    def upstream(self) -> Path:
        return self.dataset / "upstream"

    @property
    def catalog(self) -> Path:
        return self.dataset / "catalog" / "candidates.csv"

    @property
    def reports(self) -> Path:
        return self.dataset / "reports"

    @property
    def manifest(self) -> Path:
        return self.dataset / "manifest.json"

    @property
    def core(self) -> Path:
        return self.root / "core"

    def tests_dir(self, split: str) -> Path:
        """Thư mục test tấn công của một split: tests/dataset (dev) hoặc tests/heldout."""
        return self.root / "tests" / ("dataset" if split == "dev" else "heldout")

    def test_file(self, key: str, split: str) -> Path:
        """
        File test của một cặp, suy ra từ khoá cặp:
            ("access/Treasury.vy", "dev")          → tests/dataset/access/test_treasury_vy.py
            ("oracle/SpotLending.sol", "heldout")  → tests/heldout/oracle/test_spot_lending_sol.py
        """
        p = Path(key)
        return self.tests_dir(split) / p.parent / f"test_{snake(p.stem)}_{p.suffix[1:]}.py"


def snake(name: str) -> str:
    """'RoundingVault' → 'rounding_vault'; 'EthVault' → 'eth_vault'."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


__all__ = ["Layout", "LABEL_COLUMNS", "SPLITS", "ROLES", "FIX_MARKERS", "snake", "pair_key",
           "T_NORMAL", "T_EXPLOIT_VULN", "T_EXPLOIT_FIXED"]
