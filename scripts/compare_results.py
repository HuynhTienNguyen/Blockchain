"""So kết quả chạy lại với kết quả đã công bố trong repo, bỏ qua các cột thời gian.

    python scripts/compare_results.py rq1 --new /đường/dẫn/bản-clone-đã-chạy-lại

Tên: rq1, rq2, rq3-tier1, rq3-tier2, rq3-tier3. Mã thoát 0 nếu mọi bảng khớp, 1 nếu lệch.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# tên → [(file đã công bố, file chạy lại)], tính từ gốc repo
TABLES: dict[str, list[tuple[str, str]]] = {
    "rq1": [(f"rq1/results/{n}.csv",) * 2 for n in ("per_sample", "per_class", "summary")],
    "rq2": [(f"rq2/results/{n}.csv",) * 2 for n in ("per_sample", "summary", "ablation", "coverage_curve")],
    "rq3-tier1": [(f"rq3/results_v1_sync/{n}.csv", f"rq3/results_repro/{n}.csv")
                  for n in ("summary_modes", "summary_samples")],
    "rq3-tier2": [("rq3/results_v2_sync/raw_v2.json", "rq3/results_v2/raw_v2.json")],
    "rq3-tier3": [("rq3/realworld/results_production_v3_sync/summary_production.csv",
                   "rq3/realworld/results_repro/summary_production.csv")],
}


def is_time(column: str) -> bool:
    return "seconds" in column or "_sec" in column or column == "static_s"


def load(path: Path) -> list[dict[str, str]]:
    if path.suffix == ".json":
        rows = json.loads(path.read_text(encoding="utf-8"))
    else:
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    return [{k: str(v) for k, v in r.items() if not is_time(k)} for r in rows]


def diff(old: list[dict[str, str]], new: list[dict[str, str]]) -> list[str]:
    out = []
    if len(old) != len(new):
        out.append(f"số dòng {len(old)} → {len(new)}")
    for i, (a, b) in enumerate(zip(old, new), 1):
        label = " ".join(list(a.values())[:3])
        out += [f"dòng {i} ({label}) cột {k}: {a.get(k)} → {b.get(k)}"
                for k in a.keys() | b.keys() if a.get(k) != b.get(k)]
    return sorted(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", choices=sorted(TABLES))
    ap.add_argument("--new", type=Path, required=True, help="thư mục gốc của bản chạy lại")
    a = ap.parse_args()
    ok = True
    for old_rel, new_rel in TABLES[a.name]:
        old_path, new_path = ROOT / old_rel, a.new / new_rel
        missing = [str(p) for p in (old_path, new_path) if not p.is_file()]
        if missing:
            print(f"[THIẾU] {', '.join(missing)}")
            ok = False
            continue
        changes = diff(load(old_path), load(new_path))
        print(f"[{'LỆCH' if changes else 'KHỚP'}] {old_rel}")
        for line in changes[:20]:
            print(f"    {line}")
        if len(changes) > 20:
            print(f"    … và {len(changes) - 20} chỗ khác")
        ok = ok and not changes
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
