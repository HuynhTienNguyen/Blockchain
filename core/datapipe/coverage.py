"""
Bước 5 – Đánh giá độ phủ: dataset có đủ mẫu cho từng lớp lỗi của RQ1 chưa.

    python -m core.datapipe coverage     → dataset/reports/coverage.md

Đếm theo lớp RQ1 × split × ngôn ngữ × có/không lỗi (một mẫu nhiều lớp được đếm ở mọi lớp của nó).
Ngưỡng: mỗi lớp cần ít nhất MIN_VULN_PER_CLASS mẫu có lỗi trong dev; thiếu thì cảnh báo.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from core.dataset import RQ1_CLASSES, Dataset
from core.datapipe.layout import Layout

MIN_VULN_PER_CLASS = 2


def coverage_table(layout: Layout = Layout()) -> tuple[dict[str, Counter], list[str]]:
    """({lớp: Counter(cột → số mẫu)}, cảnh báo). Cột: dev_vuln_vyper, dev_vuln_solidity, dev_fixed, heldout_vuln."""
    table = {c: Counter() for c in RQ1_CLASSES}
    for e in Dataset(layout.dataset).entries():
        if e.role != "sample":
            continue
        col = (f"{e.split}_vuln_{e.lang}" if e.vulnerable else f"{e.split}_fixed") if e.split == "dev" \
            else ("heldout_vuln" if e.vulnerable else "heldout_fixed")
        for c in e.rq1_classes:
            if c in table:
                table[c][col] += 1
    warnings = []
    for c, cnt in table.items():
        dev_vuln = cnt["dev_vuln_vyper"] + cnt["dev_vuln_solidity"]
        if dev_vuln < MIN_VULN_PER_CLASS:
            warnings.append(f"lớp {c} chỉ có {dev_vuln} mẫu có lỗi trong dev (cần ≥ {MIN_VULN_PER_CLASS})")
    return table, warnings


def write_coverage(layout: Layout = Layout()) -> tuple[Path, list[str]]:
    table, warnings = coverage_table(layout)
    entries = [e for e in Dataset(layout.dataset).entries() if e.role == "sample"]
    count = Counter((e.split, e.lang, e.vulnerable) for e in entries)
    lines = [
        "# Độ phủ dataset theo lớp lỗi RQ1",
        "",
        "Sinh tự động bởi `python -m core.datapipe coverage`. Một mẫu thuộc nhiều lớp được đếm ở mọi lớp của nó.",
        "",
        "## Tổng quan",
        "",
        "| Split | Ngôn ngữ | Có lỗi | Không lỗi |",
        "|---|---|---|---|",
    ]
    for split in ("dev", "heldout"):
        for lang in ("vyper", "solidity"):
            lines.append(f"| {split} | {lang} | {count[(split, lang, True)]} | {count[(split, lang, False)]} |")
    lines += [
        "",
        "## Theo lớp",
        "",
        "| Lớp | Nhóm trong đề | dev có lỗi (Vyper) | dev có lỗi (Solidity) | dev bản sửa | heldout có lỗi |",
        "|---|---|---|---|---|---|",
    ]
    for c, desc in RQ1_CLASSES.items():
        t = table[c]
        lines.append(f"| `{c}` | {desc} | {t['dev_vuln_vyper']} | {t['dev_vuln_solidity']} | {t['dev_fixed']} | "
                     f"{t['heldout_vuln']} |")
    lines += ["", "## Đánh giá", ""]
    lines += [f"- ⚠️ {w}" for w in warnings] or [f"- Mọi lớp đều có ≥ {MIN_VULN_PER_CLASS} mẫu có lỗi trong dev."]
    layout.reports.mkdir(parents=True, exist_ok=True)
    out = layout.reports / "coverage.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, warnings
