"""
Bước 2 – Đánh giá / sàng lọc: dataset/catalog/candidates.csv ghi lại MỌI ví dụ upstream đã xem xét
và quyết định cho từng ví dụ (đưa vào dev, heldout, hay loại), kèm lý do.

    python -m core.datapipe screen

`screen` chỉ làm mới các cột TỰ ĐỘNG (đọc từ mã gốc); các cột THỦ CÔNG (đánh giá của người làm dataset)
không bao giờ bị ghi đè. Ví dụ mới xuất hiện ở upstream được thêm vào với cột thủ công để trống.
Mẫu tự thiết kế (không có upstream) dùng source_id = "designed".

Tiêu chí sàng lọc (định nghĩa đầy đủ trong dataset/METHODS.md), mỗi cột nhận "y" / "n":
    c1_logic          lỗi nằm ở logic/thiết kế (hoặc là lỗi ngôn ngữ mà ta chủ đích giữ ở bản Solidity)
    c2_self_contained chạy được không cần bản sao mạng chính / giao thức thật
    c3_short          ngắn, port/rút gọn được về dưới ~150 dòng dùng hạ tầng dataset/common/
    c4_fixable        viết được bản Fixed chỉ khác đúng chỗ lỗi
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from core.datapipe.layout import Layout
from core.datapipe.sources import load_sources

AUTO_COLUMNS = ["source_id", "path", "lines", "pragma", "needs_fork", "imports"]
MANUAL_COLUMNS = ["bug_summary", "rq1_classes", "c1_logic", "c2_self_contained", "c3_short", "c4_fixable",
                  "decision", "reason", "target_lang", "port_kind", "dataset_file", "port_notes"]
COLUMNS = AUTO_COLUMNS + MANUAL_COLUMNS
DECISIONS = ("dev", "heldout", "reject")
PORT_KINDS = ("direct", "adapted", "designed", "")

_PRAGMA = re.compile(r"pragma\s+solidity\s+([^;]+);")
_IMPORT = re.compile(r'import\s+(?:[^"\']*from\s+)?["\']([^"\']+)["\']')
_FORK = re.compile(r"create(Select)?Fork")


def read_catalog(layout: Layout = Layout()) -> list[dict]:
    if not layout.catalog.exists():
        return []
    with layout.catalog.open(newline="", encoding="utf-8") as f:
        return [{c: (row.get(c) or "").strip() for c in COLUMNS} for row in csv.DictReader(f)]


def write_catalog(rows: list[dict], layout: Layout = Layout()) -> Path:
    layout.catalog.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (r["source_id"] == "designed", r["source_id"], r["path"].lower()))
    with layout.catalog.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in COLUMNS} for r in rows)
    return layout.catalog


def dataset_files(row: dict) -> list[str]:
    """Cột dataset_file: danh sách '<split>/<nhóm>/<file>' ngăn bằng ';'."""
    return [x.strip() for x in row.get("dataset_file", "").split(";") if x.strip()]


def scan_upstream(layout: Layout = Layout()) -> list[dict]:
    """Đọc mã gốc đã fetch, trả về các cột tự động cho từng đơn vị (file hoặc thư mục thử thách)."""
    out = []
    for src in load_sources(layout):
        base = layout.upstream / src["id"]
        if not base.exists():
            print(f"[screen] bỏ qua {src['id']}: chưa fetch")
            continue
        if src["unit"] == "file":
            units = [(p.relative_to(base).as_posix(), [p], [p]) for p in sorted(base.glob(src["pattern"]))]
        else:
            units = []
            for d in sorted(p for p in base.glob(src["pattern"]) if p.is_dir()):
                tests = sorted(base.glob(src["test_pattern"].format(name=d.name)))
                units.append((d.relative_to(base).as_posix(), sorted(d.rglob("*.sol")), tests))
        for rel, sols, tests in units:
            text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sols)
            test_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in tests)
            pragmas = sorted({m.strip() for m in _PRAGMA.findall(text)})
            imports = sorted({i for i in _IMPORT.findall(text) if not i.startswith(".")})
            out.append({
                "source_id": src["id"],
                "path": rel,
                "lines": str(sum(len(p.read_text(encoding="utf-8", errors="replace").splitlines()) for p in sols)),
                "pragma": " | ".join(pragmas),
                "needs_fork": "y" if _FORK.search(text + test_text) else "n",
                "imports": "; ".join(imports),
            })
    return out


def screen(layout: Layout = Layout()) -> list[dict]:
    """Gộp kết quả quét vào catalog: cập nhật cột tự động, giữ nguyên cột thủ công."""
    current = {(r["source_id"], r["path"]): r for r in read_catalog(layout)}
    added = 0
    for auto in scan_upstream(layout):
        key = (auto["source_id"], auto["path"])
        if key not in current:
            current[key] = {c: "" for c in COLUMNS}
            added += 1
        current[key].update(auto)
    rows = list(current.values())
    write_catalog(rows, layout)
    pending = sum(1 for r in rows if not r["decision"])
    print(f"[screen] {len(rows)} dòng catalog ({added} mới), {pending} chưa có quyết định → {layout.catalog}")
    return rows
