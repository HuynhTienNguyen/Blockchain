"""
RQ2 – phân tích kết quả thô của run_rq2.py: so các cấu hình về số lỗi tìm được, số chuỗi tới khi tìm ra,
báo nhầm; đo đóng góp từng cơ chế (ablation); kiểm định thống kê (Â12, Mann–Whitney, Fisher).

    python rq2/analyze_rq2.py

Đầu ra trong rq2/results/:
    per_run.csv       một dòng / (config, file, seed)
    per_contract.csv  một dòng / (config, file): tỷ lệ seed tìm ra, trung vị số chuỗi tới khi tìm ra
    summary.csv       mỗi config: số lỗi tìm được (đa số seed), tổng Vuln tìm ra, báo nhầm (Fixed), trung vị số chuỗi
    ablation.csv      đóng góp của F/Q/V/E (so G với G-X trên bản Vuln)
    stats.csv         G vs D: Â12, Mann–Whitney p (số chuỗi tới khi tìm ra, kiểm duyệt ở ngân sách), Fisher p (tỷ lệ tìm ra)
    fig_cumulative.png, fig_seq_to_find.png
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from core.dataset import Dataset  # noqa: E402
from rq2 import stats  # noqa: E402

RES = ROOT / "rq2" / "results"
RAW = RES / "raw"
MAIN = ["D", "G"]
ABLATION = ["G-F", "G-Q", "G-V", "G-E"]
BLUE, ORANGE, GREEN, GOLD = "#257de0", "#f47230", "#00b894", "#f2a600"


def is_vuln(file: str) -> bool:
    return "Vuln" in Path(file).name


def budget() -> int:
    meta = RES / "run_meta.json"
    if meta.exists():
        return json.loads(meta.read_text()).get("budget_sequences", 3000)
    return 3000


def load_runs() -> list[dict]:
    rows = []
    for d in sorted(RAW.glob("*")):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.json")):
            r = json.loads(p.read_text())
            rows.append({"config": d.name, "file": r["file"], "seed": r["seed"], "found": r["found"],
                         "oracle": r.get("oracle", ""), "sequences": r["sequences"], "txs": r["txs"],
                         "seconds": r.get("seconds", 0.0), "vuln": is_vuln(r["file"])})
    return rows


def seq_to_find(r: dict, b: int) -> int:
    """Số chuỗi tới khi tìm ra; nếu không tìm ra thì kiểm duyệt (censor) ở ngân sách."""
    return r["sequences"] if r["found"] else b


def configs_present(rows) -> list[str]:
    seen = {r["config"] for r in rows}
    return [c for c in MAIN + ABLATION if c in seen]


def per_contract(rows, b):
    out = {}
    bykey: dict[tuple, list] = {}
    for r in rows:
        bykey.setdefault((r["config"], r["file"]), []).append(r)
    for (cfg, file), rs in bykey.items():
        found = [x for x in rs if x["found"]]
        out[(cfg, file)] = {
            "config": cfg, "file": file, "vuln": rs[0]["vuln"], "seeds": len(rs),
            "n_found": len(found), "find_rate": len(found) / len(rs),
            "median_seq": statistics.median([seq_to_find(x, b) for x in rs]),
            "median_seq_hit": statistics.median([x["sequences"] for x in found]) if found else "",
            "mean_txs": round(statistics.mean([x["txs"] for x in rs]), 1),
        }
    return out


def detected(pc, cfg, file) -> bool:
    """Lỗi coi là 'phát hiện' khi đa số seed tìm ra."""
    r = pc.get((cfg, file))
    return bool(r and r["find_rate"] > 0.5)


def main():
    RES.mkdir(parents=True, exist_ok=True)
    rows = load_runs()
    if not rows:
        print("Chưa có kết quả trong rq2/results/raw/. Chạy run_rq2.py trước.")
        return
    b = budget()
    cfgs = configs_present(rows)
    vuln_files = sorted({r["file"] for r in rows if r["vuln"]})
    fixed_files = sorted({r["file"] for r in rows if not r["vuln"]})

    _write(RES / "per_run.csv", rows, ["config", "file", "seed", "found", "oracle", "sequences", "txs", "seconds"])

    pc = per_contract(rows, b)
    _write(RES / "per_contract.csv", [pc[k] for k in sorted(pc)],
           ["config", "file", "vuln", "seeds", "n_found", "find_rate", "median_seq", "median_seq_hit", "mean_txs"])

    # summary theo config
    summ = []
    for cfg in cfgs:
        crows = [r for r in rows if r["config"] == cfg]
        vrows = [r for r in crows if r["vuln"]]
        bugs = sum(1 for f in vuln_files if detected(pc, cfg, f))
        fp = sum(1 for f in fixed_files if detected(pc, cfg, f)) if any(not r["vuln"] for r in crows) else ""
        hit = [r["sequences"] for r in vrows if r["found"]]
        summ.append({"config": cfg, "bugs_detected": bugs, "of_vuln": len(vuln_files),
                     "vuln_find_rate": round(statistics.mean([r["found"] for r in vrows]), 3) if vrows else 0,
                     "fp_fixed": fp,
                     "median_seq_to_find": round(statistics.median(hit)) if hit else "",
                     "mean_seconds": round(statistics.mean([r["seconds"] for r in vrows]), 2) if vrows else 0})
    _write(RES / "summary.csv", summ,
           ["config", "bugs_detected", "of_vuln", "vuln_find_rate", "fp_fixed", "median_seq_to_find", "mean_seconds"])

    # ablation: G so với G-X trên bản Vuln
    abl = []
    if "G" in cfgs:
        g_bugs = sum(1 for f in vuln_files if detected(pc, "G", f))
        g_med = _median_hit(rows, "G")
        for cfg in [c for c in ABLATION if c in cfgs]:
            x_bugs = sum(1 for f in vuln_files if detected(pc, cfg, f))
            abl.append({"removed": cfg.split("-")[1], "config": cfg,
                        "bugs_G": g_bugs, "bugs_without": x_bugs, "delta_bugs": g_bugs - x_bugs,
                        "median_seq_G": g_med, "median_seq_without": _median_hit(rows, cfg)})
    _write(RES / "ablation.csv", abl,
           ["removed", "config", "bugs_G", "bugs_without", "delta_bugs", "median_seq_G", "median_seq_without"])

    # stats: G vs D
    st = []
    if {"D", "G"} <= set(cfgs):
        # mỗi bản Vuln: trung vị số chuỗi (kiểm duyệt) của D và của G → so ghép cặp theo phân phối
        d_seq, g_seq = [], []
        df, gf = 0, 0
        for f in vuln_files:
            d = [seq_to_find(r, b) for r in rows if r["config"] == "D" and r["file"] == f]
            g = [seq_to_find(r, b) for r in rows if r["config"] == "G" and r["file"] == f]
            if d:
                d_seq.append(statistics.median(d))
                df += detected(pc, "D", f)
            if g:
                g_seq.append(statistics.median(g))
                gf += detected(pc, "G", f)
        a = stats.a12(d_seq, g_seq)      # P(D ≥ G) theo số chuỗi; > 0.5 ⇒ G nhanh hơn
        _, p = stats.mann_whitney(d_seq, g_seq)
        pf = stats.fisher(gf, len(vuln_files) - gf, df, len(vuln_files) - df)
        st.append({"metric": "so_chuoi_toi_khi_tim_ra", "A12_D_vs_G": round(a, 3),
                   "huong": "G nhanh hon" if a > 0.5 else "D nhanh hon", "mann_whitney_p": round(p, 4),
                   "bugs_G": gf, "bugs_D": df, "fisher_p_tyle_phathien": round(pf, 4), "n_vuln": len(vuln_files)})
    _write(RES / "stats.csv", st,
           ["metric", "A12_D_vs_G", "huong", "mann_whitney_p", "bugs_G", "bugs_D", "fisher_p_tyle_phathien", "n_vuln"])

    _plot_cumulative(rows, cfgs, vuln_files, b, RES / "fig_cumulative.png")
    _plot_seq(pc, cfgs, vuln_files, RES / "fig_seq_to_find.png")
    print("Đã ghi CSV và biểu đồ vào rq2/results/. Cấu hình có dữ liệu:", ", ".join(cfgs))
    for s in summ:
        print(f"  {s['config']:4s}: {s['bugs_detected']}/{s['of_vuln']} lỗi, báo nhầm {s['fp_fixed']}, "
              f"trung vị {s['median_seq_to_find']} chuỗi")


def _median_hit(rows, cfg):
    hit = [r["sequences"] for r in rows if r["config"] == cfg and r["vuln"] and r["found"]]
    return round(statistics.median(hit)) if hit else ""


def _write(path, rows, cols):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)


def _plot_cumulative(rows, cfgs, vuln_files, b, path):
    """Số lỗi (đa số seed) tìm được nếu cắt ngân sách tại k chuỗi, theo k."""
    ks = list(range(0, b + 1, max(1, b // 60)))
    colors = {"D": BLUE, "G": ORANGE, "G-F": GREEN, "G-Q": GOLD, "G-V": "#9b59b6", "G-E": "#636e72"}
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for cfg in [c for c in cfgs if c in ("D", "G")]:
        ys = []
        for k in ks:
            n = 0
            for f in vuln_files:
                rs = [r for r in rows if r["config"] == cfg and r["file"] == f]
                if rs and statistics.mean([r["found"] and r["sequences"] <= k for r in rs]) > 0.5:
                    n += 1
            ys.append(n)
        ax.plot(ks, ys, label=cfg, color=colors.get(cfg), linewidth=2)
    ax.set_xlabel("Ngân sách (số chuỗi giao dịch)")
    ax.set_ylabel("Số lỗi phát hiện (đa số seed)")
    ax.set_title("Số lỗi tìm được theo ngân sách: định hướng vs ngẫu nhiên")
    ax.legend()
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def _plot_seq(pc, cfgs, vuln_files, path):
    data, labels = [], []
    for cfg in [c for c in cfgs if c in ("D", "G")]:
        vals = [pc[(cfg, f)]["median_seq"] for f in vuln_files if (cfg, f) in pc]
        data.append(vals)
        labels.append(cfg)
    if not data:
        return
    fig, ax = plt.subplots(figsize=(6, 4.5))
    bp = ax.boxplot(data, tick_labels=labels, patch_artist=True)
    for patch, c in zip(bp["boxes"], (BLUE, ORANGE)):
        patch.set_facecolor(c)
        patch.set_alpha(0.6)
    ax.set_ylabel("Trung vị số chuỗi tới khi tìm ra (kiểm duyệt ở ngân sách)")
    ax.set_title("Số chuỗi tới khi tìm ra, theo contract")
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


if __name__ == "__main__":
    main()
