"""
RQ1 – phân tích kết quả thô của run_rq1.py: so với labels.csv, tính độ phủ / báo nhầm theo lớp lỗi, vẽ biểu đồ.

    python rq1/analyze_rq1.py

Cấu hình so sánh (một contract "bị báo" khi):
    S        có ≥ 1 cảnh báo tĩnh (mọi độ tin cậy)
    S_med    có ≥ 1 cảnh báo tĩnh độ tin cậy ≥ medium
    D        fuzzer tìm ra khai thác (O1 hoặc O2) ở đa số seed (> 50%; 5 seed → ≥ 3)
    D_time   như D nhưng tính cả lãi có tua thời gian (o1_time) – oracle lỏng hơn
    S∪D      S hoặc D (độ phủ tối đa)
    S∩D      S và D (cảnh báo tĩnh được động xác nhận → lọc báo nhầm)
    Smed∪D, Smed∩D: như trên với S_med

Đầu ra trong rq1/results/:
    per_sample.csv  một dòng / contract     per_class.csv  độ phủ + báo nhầm theo 8 lớp
    summary.csv     TP/FN/FP/TN, precision, recall, F1 theo cấu hình (tất cả, .vy, .sol)
    timing.csv      thời gian tĩnh / động (không dùng để so sánh tái lập)
    fig_coverage_by_class.png, fig_false_positives.png, fig_venn.png
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.dataset import RQ1_CLASSES, Dataset  # noqa: E402

RES = ROOT / "rq1" / "results"
RAW = RES / "raw"
CONF = {"low": 0, "medium": 1, "high": 2}
CONFIGS = ["S", "S_med", "D", "D_time", "S∪D", "S∩D", "Smed∪D", "Smed∩D"]
CLASS_SHORT = {"ngon_ngu_evm": "EVM/ngôn ngữ", "trang_thai": "Trạng thái", "so_hoc": "Số học",
               "lien_contract": "Liên contract", "nguon_gia": "Oracle", "kinh_te": "Kinh tế",
               "lap_ghep": "Composability", "quan_tri": "Governance"}


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def load_rows() -> list[dict]:
    meta = json.loads((RES / "run_meta.json").read_text())
    seeds = meta["seeds"]
    rows = []
    for e in sorted(Dataset().entries("dev"), key=lambda e: e.file):
        if e.role != "sample":
            continue
        s = slug(e.file)
        st = json.loads((RAW / "static" / f"{s}.json").read_text())
        fs = st["findings"]
        med = [f for f in fs if CONF[f["confidence"]] >= 1]
        dyn = [json.loads((RAW / "dynamic" / f"{s}__s{k}.json").read_text()) for k in seeds]
        base = json.loads((RAW / "dynamic" / f"{s}__base.json").read_text())
        found = [d for d in dyn if d["found"]]
        k_found = len(found)
        k_time = sum(1 for d in dyn if d["found"] or d["o1_time_hits"] > 0)
        dfuncs = sorted({fn for d in found for fn in d["functions"]})
        r = {
            "file": e.file, "pair": e.pair_key, "group": e.group, "lang": e.lang,
            "vulnerable": int(e.vulnerable), "classes": ";".join(e.rq1_classes), "vuln_function": e.vuln_function,
            # tĩnh
            "s_findings": len(fs), "s_findings_med": len(med),
            "s_detectors": ";".join(sorted({f"{f['detector']}({f['confidence'][0]})" for f in fs})),
            "s_classes": ";".join(sorted({f["rq1_class"] for f in fs})),
            "s_class_match": int(any(f["rq1_class"] in e.rq1_classes for f in fs)),
            "s_fn_match": int(bool(e.vuln_function) and any(
                e.vuln_function in (f["function"], f["hints"].get("entrypoint")) for f in fs)),
            # động
            "d_seeds_found": k_found, "d_seeds_total": len(seeds),
            "d_oracles": ";".join(sorted({o for d in found for o in d["oracle"].split("+")})),
            "d_fn_match": int(bool(e.vuln_function) and e.vuln_function in dfuncs),
            "d_functions": ";".join(dfuncs),
            "d_seq_to_find_median": statistics.median([d["sequences"] for d in found]) if found else "",
            "d_txs_to_find_median": statistics.median([d["txs"] for d in found]) if found else "",
            "d_seeds_o1_time": sum(1 for d in dyn if d["o1_time_hits"] > 0),
            "d_profit_usd_max": round(max((d["profit_usd"] for d in found), default=0.0), 6),
            "d_victim_loss_usd_max": round(max((d["victim_loss_usd"] for d in found), default=0.0), 2),
            "d_empty_sequence_hit": int(base["o1"] or base["o2"]),
        }
        S, Smed = int(bool(fs)), int(bool(med))
        D, Dt = int(2 * k_found > len(seeds)), int(2 * k_time > len(seeds))
        r.update({"S": S, "S_med": Smed, "D": D, "D_time": Dt, "S∪D": S | D, "S∩D": S & D,
                  "Smed∪D": Smed | D, "Smed∩D": Smed & D})
        r["_dyn"] = dyn
        rows.append(r)
    return rows


def confusion(rows, cfg):
    tp = sum(1 for r in rows if r["vulnerable"] and r[cfg])
    fn = sum(1 for r in rows if r["vulnerable"] and not r[cfg])
    fp = sum(1 for r in rows if not r["vulnerable"] and r[cfg])
    tn = sum(1 for r in rows if not r["vulnerable"] and not r[cfg])
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"TP": tp, "FN": fn, "FP": fp, "TN": tn, "precision": round(prec, 3), "recall": round(rec, 3),
            "f1": round(f1, 3)}


def write_csv(path, rows, cols):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def per_class(rows):
    out = []
    for c in RQ1_CLASSES:
        vul = [r for r in rows if r["vulnerable"] and c in r["classes"].split(";")]
        fix = [r for r in rows if not r["vulnerable"] and c in r["classes"].split(";")]
        row = {"class": c, "name": CLASS_SHORT[c], "n_vuln": len(vul), "n_fixed": len(fix)}
        for cfg in CONFIGS:
            row[f"recall_{cfg}"] = round(sum(r[cfg] for r in vul) / len(vul), 3) if vul else ""
            row[f"fp_{cfg}"] = sum(r[cfg] for r in fix)
        row["recall_S_right_class"] = round(sum(c in r["s_classes"].split(";") for r in vul) / len(vul), 3) if vul else ""
        row["vuln_files"] = ";".join(r["file"] for r in vul)
        out.append(row)
    return out


# ---------------------------------------------------------------- biểu đồ
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = {"S": "#257de0", "D": "#f47230", "S∪D": "#00b894", "S∩D": "#f2a600"}
LABEL = {"S": "Tĩnh (S)", "D": "Động (D)", "S∪D": "Kết hợp S∪D", "S∩D": "Kết hợp S∩D"}


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_coverage(classes, path):
    import matplotlib.pyplot as plt
    cls = [c for c in classes if c["n_vuln"]]
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=150)
    width = 0.2
    for i, cfg in enumerate(SERIES):
        xs = [j + (i - 1.5) * width for j in range(len(cls))]
        ys = [100 * c[f"recall_{cfg}"] for c in cls]
        ax.bar(xs, ys, width=width - 0.03, color=SERIES[cfg], label=LABEL[cfg])
    ax.set_xticks(range(len(cls)))
    ax.set_xticklabels([f"{c['name']}\n(n={c['n_vuln']})" for c in cls], color=INK, fontsize=8.5)
    ax.set_ylabel("Độ phủ trên bản Vuln (%)", color=INK2, fontsize=9)
    ax.set_ylim(0, 105)
    _style(ax)
    ax.legend(ncol=4, frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, 1.13), labelcolor=INK)
    ax.set_title("Độ phủ theo lớp lỗi – 20 bản Vuln của dev", color=INK, fontsize=11, pad=28, loc="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_fp(summary, path):
    import matplotlib.pyplot as plt
    cfgs = ["S", "S_med", "D", "S∪D", "Smed∪D", "S∩D"]
    names = {"S": "Tĩnh\n(mọi mức)", "S_med": "Tĩnh\n(≥ medium)", "D": "Động", "S∪D": "S∪D",
             "Smed∪D": "S≥med∪D", "S∩D": "S∩D"}
    color = {"S": SERIES["S"], "S_med": SERIES["S"], "D": SERIES["D"], "S∪D": SERIES["S∪D"],
             "Smed∪D": SERIES["S∪D"], "S∩D": SERIES["S∩D"]}
    allrow = {r["config"]: r for r in summary if r["subset"] == "all"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), dpi=150)
    for ax, key, title in ((axes[0], "TP", "Báo đúng trên 20 bản Vuln (cao = tốt)"),
                           (axes[1], "FP", "Báo nhầm trên 20 bản Fixed (thấp = tốt)")):
        ys = [allrow[c][key] for c in cfgs]
        bars = ax.bar(range(len(cfgs)), ys, color=[color[c] for c in cfgs], width=0.6)
        for b, c in zip(bars, cfgs):
            if c in ("S_med", "Smed∪D"):                       # biến thể chỉ dùng cảnh báo tĩnh ≥ medium
                b.set_hatch("///")
                b.set_edgecolor("white")
        for x, y in enumerate(ys):
            ax.text(x, y + 0.3, str(y), ha="center", va="bottom", color=INK, fontsize=9)
        ax.set_xticks(range(len(cfgs)))
        ax.set_xticklabels([names[c] for c in cfgs], fontsize=8.5, color=INK)
        ax.set_ylim(0, 21.5)
        ax.set_title(title, color=INK, fontsize=10, loc="left")
        _style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_venn(rows, path):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), dpi=150)
    for ax, vuln, title in ((axes[0], 1, "20 bản Vuln: ai bắt được?"), (axes[1], 0, "20 bản Fixed: ai báo nhầm?")):
        sub = [r for r in rows if r["vulnerable"] == vuln]
        only_s = [r for r in sub if r["S"] and not r["D"]]
        only_d = [r for r in sub if r["D"] and not r["S"]]
        both = [r for r in sub if r["S"] and r["D"]]
        none = [r for r in sub if not r["S"] and not r["D"]]
        ax.add_patch(Circle((-0.55, 0), 1.0, facecolor=SERIES["S"], alpha=0.25, edgecolor=SERIES["S"], linewidth=2))
        ax.add_patch(Circle((0.55, 0), 1.0, facecolor=SERIES["D"], alpha=0.25, edgecolor=SERIES["D"], linewidth=2))
        ax.text(-1.0, 0, str(len(only_s)), ha="center", va="center", fontsize=18, color=INK)
        ax.text(1.0, 0, str(len(only_d)), ha="center", va="center", fontsize=18, color=INK)
        ax.text(0, 0, str(len(both)), ha="center", va="center", fontsize=18, color=INK)
        ax.text(-0.55, 1.15, "Tĩnh (S)", ha="center", color=INK, fontsize=10)
        ax.text(0.55, 1.15, "Động (D)", ha="center", color=INK, fontsize=10)
        ax.text(0, -1.35, f"không phía nào: {len(none)}", ha="center", color=INK2, fontsize=9)
        ax.set_xlim(-1.8, 1.8)
        ax.set_ylim(-1.6, 1.5)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(title, color=INK, fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    import matplotlib
    matplotlib.use("Agg")
    rows = load_rows()
    cols = [k for k in rows[0] if not k.startswith("_")]
    write_csv(RES / "per_sample.csv", rows, cols)

    classes = per_class(rows)
    ccols = ["class", "name", "n_vuln", "n_fixed", "recall_S_right_class"] + \
        [f"recall_{c}" for c in CONFIGS] + [f"fp_{c}" for c in CONFIGS] + ["vuln_files"]
    write_csv(RES / "per_class.csv", classes, ccols)

    summary = []
    for subset, sub in (("all", rows), (".vy", [r for r in rows if r["lang"] == "vyper"]),
                        (".sol", [r for r in rows if r["lang"] == "solidity"])):
        for cfg in CONFIGS:
            summary.append({"subset": subset, "config": cfg, "n": len(sub), **confusion(sub, cfg)})
    fn_rows = [r for r in rows if r["vulnerable"]]
    summary.append({"subset": "all", "config": "S_fn_match", "n": len(fn_rows),
                    "TP": sum(r["s_fn_match"] for r in fn_rows)})
    summary.append({"subset": "all", "config": "D_fn_match", "n": len(fn_rows),
                    "TP": sum(r["d_fn_match"] for r in fn_rows if r["D"])})
    write_csv(RES / "summary.csv", summary, ["subset", "config", "n", "TP", "FN", "FP", "TN", "precision", "recall", "f1"])

    meta = json.loads((RES / "run_meta.json").read_text())
    st = {t["file"]: t for t in meta["timing"]}
    timing = []
    for r in rows:
        dyn = r["_dyn"]
        timing.append({"file": r["file"], "static_s": st.get(r["file"], {}).get("static_s", ""),
                       "dyn_seconds_mean": round(statistics.mean(d["seconds"] for d in dyn), 2),
                       "dyn_sequences_mean": round(statistics.mean(d["sequences"] for d in dyn), 1),
                       "dyn_txs_mean": round(statistics.mean(d["txs"] for d in dyn), 1)})
    write_csv(RES / "timing.csv", timing, list(timing[0]))

    plot_coverage(classes, RES / "fig_coverage_by_class.png")
    plot_fp(summary, RES / "fig_false_positives.png")
    plot_venn(rows, RES / "fig_venn.png")

    print(f"dataset_version {meta['dataset_version']}, {len(rows)} contract")
    print(f"{'cấu hình':10s} {'TP':>3} {'FN':>3} {'FP':>3} {'TN':>3}  precision recall  F1")
    for s in summary:
        if s["subset"] == "all" and "FN" in s:
            print(f"{s['config']:10s} {s['TP']:3d} {s['FN']:3d} {s['FP']:3d} {s['TN']:3d}  "
                  f"{s['precision']:9.3f} {s['recall']:6.3f} {s['f1']:5.3f}")
    print("→ rq1/results/per_sample.csv, per_class.csv, summary.csv, timing.csv, fig_*.png")


if __name__ == "__main__":
    main()
