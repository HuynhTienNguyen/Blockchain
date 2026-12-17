"""
RQ2 – kiểm định thống kê D và G trên 20 bản Vuln_, đọc từ rq2/results/raw (không chạy lại fuzzer).

    python rq2/stats_rq2.py        # in bảng và ghi rq2/results/stats.csv

Với mỗi bản lỗi: so số chuỗi tới lần đầu tìm ra lỗi của 5 seed D và 5 seed G (lượt không tìm ra tính
bằng ngân sách 3.000 chuỗi). p: Mann–Whitney U hai phía, tính chính xác bằng hoán vị (có xử lý hạng trùng).
Â12 (Vargha–Delaney): xác suất một lượt G cần ít chuỗi hơn một lượt D; 0,5 là ngang nhau, 1 là G luôn ít hơn.
"""
from __future__ import annotations

import csv
import json
from itertools import combinations
from pathlib import Path

RES = Path(__file__).resolve().parent / "results"


def a12(d: list[int], g: list[int]) -> float:
    return sum((x > y) + 0.5 * (x == y) for x in d for y in g) / (len(d) * len(g))


def mann_whitney_p(d: list[int], g: list[int]) -> float:
    """p hai phía: tỉ lệ cách chia lại 10 giá trị có Â12 lệch khỏi 0,5 ít nhất bằng giá trị quan sát."""
    pool = d + g
    observed = abs(a12(d, g) - 0.5)
    splits = list(combinations(range(len(pool)), len(d)))
    hits = 0
    for idx in splits:
        chosen = set(idx)
        x = [pool[i] for i in idx]
        y = [pool[i] for i in range(len(pool)) if i not in chosen]
        hits += abs(a12(x, y) - 0.5) >= observed - 1e-12
    return hits / len(splits)


def costs(mode: str, name: str) -> tuple[str, int, list[int]]:
    data = json.loads((RES / "raw" / mode / name).read_text(encoding="utf-8"))
    runs = data["runs"]
    return data["file"], sum(r["found"] for r in runs), [r["sequences"] if r["found"] else r["budget"] for r in runs]


def main() -> None:
    rows = []
    for path in sorted((RES / "raw" / "D").glob("*__Vuln_*.json")):
        file, d_found, d = costs("D", path.name)
        _, g_found, g = costs("G", path.name)
        rows.append({"file": file, "D_seeds": d_found, "G_seeds": g_found,
                     "D_seq_median": sorted(d)[len(d) // 2], "G_seq_median": sorted(g)[len(g) // 2],
                     "A12": round(a12(d, g), 2), "p": round(mann_whitney_p(d, g), 4)})
    with (RES / "stats.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['file']:42s} D {r['D_seeds']}/5 ({r['D_seq_median']:>4})  G {r['G_seeds']}/5 ({r['G_seq_median']:>4})"
              f"  Â12={r['A12']:.2f}  p={r['p']:.4f}")
    better = sum(r["p"] < 0.05 and r["A12"] > 0.5 for r in rows)
    worse = sum(r["p"] < 0.05 and r["A12"] < 0.5 for r in rows)
    print(f"G ít chuỗi hơn có ý nghĩa (p < 0,05): {better}/{len(rows)}; nhiều hơn: {worse}/{len(rows)}; "
          f"không đủ khác biệt: {len(rows) - better - worse}/{len(rows)}")


if __name__ == "__main__":
    main()
