"""
RQ2 – phân tích kết quả thô của run_rq2.py:
so sánh S, S_med, D, G, các kết hợp và 3 biến thể ablation (G_prio, G_seq, G_seed);
xuất CSV và 5 biểu đồ minh chứng vào rq2/results/.

    python rq2/analyze_rq2.py
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.dataset import Dataset  # noqa: E402
from core.guide.fuzzer import COV_CHECKPOINTS  # noqa: E402

RES = ROOT / "rq2" / "results"
RAW = RES / "raw"
CONF = {"low": 0, "medium": 1, "high": 2}
CONFIGS = ["S", "S_med", "D", "G", "S∪D", "S∪G", "S≥med∪D", "S≥med∪G", "S∩D", "S∩G"]
ABLATION_ORDER = ["D", "G_prio", "G_seq", "G_seed", "G"]
ABLATION_LABELS = {
    "D": "Động ngẫu nhiên (D)",
    "G_prio": "+Chọn hàm ưu tiên",
    "G_seq": "+Thứ tự giao dịch",
    "G_seed": "+Giá trị seed",
    "G": "Định hướng đầy đủ (G)",
}


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def _load_mode(mode: str, s: str) -> list[dict]:
    p = RAW / mode / f"{s}.json"
    if not p.exists():
        return []
    return json.loads(p.read_text(encoding="utf-8"))["runs"]


def _cov_at_checkpoint(curve: list[list[int]], cp: int) -> int:
    val = 0
    for step, cov in curve:
        if step <= cp:
            val = cov
        else:
            break
    return val


def load_rows() -> tuple[dict, list[dict]]:
    meta = json.loads((RES / "run_meta.json").read_text(encoding="utf-8"))
    seeds = meta["seeds"]
    budget = meta["budget_sequences"]
    rows = []
    for e in sorted(Dataset().entries("dev"), key=lambda x: x.file):
        if e.role != "sample":
            continue
        s = slug(e.file)
        st = json.loads((RAW / "static" / f"{s}.json").read_text(encoding="utf-8"))
        fs = st["findings"]
        med = [f for f in fs if CONF[f["confidence"]] >= 1]
        static_s = round(st.get("elapsed_s", 0.0), 4)

        d_runs = _load_mode("D", s)
        g_runs = _load_mode("G", s)
        d_hits = [r for r in d_runs if r["found"]]
        g_hits = [r for r in g_runs if r["found"]]

        S = int(bool(fs))
        S_med = int(bool(med))
        D = int(2 * len(d_hits) > len(seeds))
        G = int(2 * len(g_hits) > len(seeds))

        d_seq_med = statistics.median([r["sequences"] for r in d_hits]) if d_hits else ""
        g_seq_med = statistics.median([r["sequences"] for r in g_hits]) if g_hits else ""
        d_txs_med = statistics.median([r["txs"] for r in d_hits]) if d_hits else ""
        g_txs_med = statistics.median([r["txs"] for r in g_hits]) if g_hits else ""

        d_sec_mean = round(statistics.mean(r["seconds"] for r in d_runs), 3)
        g_sec_mean = round(statistics.mean(r["seconds"] for r in g_runs), 3)
        g_total_mean = round(static_s + g_sec_mean, 3)

        speedup_seq = round(d_seq_med / g_seq_med, 2) if (d_seq_med != "" and g_seq_med not in ("", 0)) else ""
        speedup_txs = round(d_txs_med / g_txs_med, 2) if (d_txs_med != "" and g_txs_med not in ("", 0)) else ""

        row = {
            "file": e.file,
            "pair": e.pair_key,
            "group": e.group,
            "lang": e.lang,
            "vulnerable": int(e.vulnerable),
            "classes": ";".join(e.rq1_classes),
            "vuln_function": e.vuln_function,
            "S": S,
            "S_med": S_med,
            "static_s": static_s,
            "D": D,
            "G": G,
            "S∪D": S | D,
            "S∪G": S | G,
            "S≥med∪D": S_med | D,
            "S≥med∪G": S_med | G,
            "S∩D": S & D,
            "S∩G": S & G,
            "D_seeds": len(d_hits),
            "G_seeds": len(g_hits),
            "D_seq_med": d_seq_med,
            "G_seq_med": g_seq_med,
            "D_txs_med": d_txs_med,
            "G_txs_med": g_txs_med,
            "D_sec_mean": d_sec_mean,
            "G_sec_mean": g_sec_mean,
            "G_total_sec_mean": g_total_mean,
            "D_txs_mean": round(statistics.mean(r["txs"] for r in d_runs), 1),
            "G_txs_mean": round(statistics.mean(r["txs"] for r in g_runs), 1),
            "D_cov_mean": round(statistics.mean(r["coverage"] for r in d_runs), 1),
            "G_cov_mean": round(statistics.mean(r["coverage"] for r in g_runs), 1),
            "speedup_seq": speedup_seq,
            "speedup_txs": speedup_txs,
            "G_unlocked": int(bool(e.vulnerable) and G == 1 and D == 0),
            "budget": budget,
            "_runs": {"D": d_runs, "G": g_runs},
        }
        if e.vulnerable:
            for ab in ("G_prio", "G_seq", "G_seed"):
                ab_runs = _load_mode(ab, s)
                row[f"{ab}_seeds"] = sum(1 for r in ab_runs if r["found"])
                row["_runs"][ab] = ab_runs
        else:
            for ab in ("G_prio", "G_seq", "G_seed"):
                row[f"{ab}_seeds"] = ""
        rows.append(row)
    return meta, rows


def confusion(rows: list[dict], cfg: str) -> dict:
    tp = sum(1 for r in rows if r["vulnerable"] and r[cfg])
    fn = sum(1 for r in rows if r["vulnerable"] and not r[cfg])
    fp = sum(1 for r in rows if not r["vulnerable"] and r[cfg])
    tn = sum(1 for r in rows if not r["vulnerable"] and not r[cfg])
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {
        "TP": tp,
        "FN": fn,
        "FP": fp,
        "TN": tn,
        "precision": round(prec, 3),
        "recall": round(rec, 3),
        "f1": round(f1, 3),
    }


def write_csv(path: Path, rows: list[dict], cols: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def compute_ablation(rows: list[dict], meta: dict) -> list[dict]:
    vuln_rows = [r for r in rows if r["vulnerable"]]
    budget = meta["budget_sequences"]
    n_seeds = len(meta["seeds"])
    d_maj_files = {r["file"] for r in vuln_rows if r["D"]}
    out = []
    for mode in ABLATION_ORDER:
        all_runs = [run for r in vuln_rows for run in r["_runs"].get(mode, [])]
        if not all_runs:
            continue
        hits = [run for run in all_runs if run["found"]]
        maj_files = {
            r["file"]
            for r in vuln_rows
            if 2 * sum(1 for run in r["_runs"].get(mode, []) if run["found"]) > n_seeds
        }
        any_files = {
            r["file"]
            for r in vuln_rows
            if any(run["found"] for run in r["_runs"].get(mode, []))
        }
        unlocked = sorted(maj_files - d_maj_files)
        out.append(
            {
                "mode": mode,
                "label": ABLATION_LABELS[mode],
                "runs_found": len(hits),
                "total_runs": len(all_runs),
                "run_rate_pct": round(100 * len(hits) / len(all_runs), 1),
                "contracts_maj": len(maj_files),
                "contracts_any": len(any_files),
                "hit_seq_med": round(statistics.median(x["sequences"] for x in hits), 1) if hits else "",
                "hit_txs_med": round(statistics.median(x["txs"] for x in hits), 1) if hits else "",
                "all_seq_med": round(statistics.median(x["sequences"] if x["found"] else budget for x in all_runs), 1),
                "all_txs_med": round(statistics.median(x["txs"] for x in all_runs), 1),
                "fuzz_sec_mean": round(statistics.mean(x["seconds"] for x in all_runs), 2),
                "total_sec_mean": round(
                    statistics.mean(
                        x["seconds"] + (r["static_s"] if mode != "D" else 0.0)
                        for r in vuln_rows
                        for x in r["_runs"].get(mode, [])
                    ),
                    2,
                ),
                "cov_mean": round(statistics.mean(x["coverage"] for x in all_runs), 1),
                "unlocked_vs_D": ";".join(unlocked),
            }
        )
    return out


def compute_coverage_curve(rows: list[dict], meta: dict) -> list[dict]:
    fixed_rows = [r for r in rows if not r["vulnerable"]]
    budget = meta["budget_sequences"]
    cps = [cp for cp in COV_CHECKPOINTS if cp <= budget]
    if budget not in cps:
        cps.append(budget)
    out = []
    for cp in cps:
        d_vals = [_cov_at_checkpoint(run["cov_curve"], cp) for r in fixed_rows for run in r["_runs"]["D"]]
        g_vals = [_cov_at_checkpoint(run["cov_curve"], cp) for r in fixed_rows for run in r["_runs"]["G"]]
        d_mean = statistics.mean(d_vals)
        g_mean = statistics.mean(g_vals)
        out.append(
            {
                "checkpoint": cp,
                "d_cov_mean": round(d_mean, 2),
                "d_cov_std": round(statistics.stdev(d_vals), 2) if len(d_vals) > 1 else 0.0,
                "g_cov_mean": round(g_mean, 2),
                "g_cov_std": round(statistics.stdev(g_vals), 2) if len(g_vals) > 1 else 0.0,
                "delta_cov": round(g_mean - d_mean, 2),
            }
        )
    return out


# ---------------------------------------------------------------- biểu đồ
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
PAL = {
    "S": "#257de0",
    "S_med": "#257de0",
    "D": "#f47230",
    "G_prio": "#8e44ad",
    "G_seq": "#16a085",
    "G_seed": "#d4ac0d",
    "G": "#00b894",
    "S≥med∪G": "#0984e3",
}


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_effectiveness_tp_fp(summary: list[dict], path: Path) -> None:
    import matplotlib.pyplot as plt

    cfgs = ["S", "S_med", "D", "G", "S≥med∪G"]
    names = {
        "S": "Tĩnh (S)\nmọi mức",
        "S_med": "Tĩnh\n(≥ medium)",
        "D": "Động\nngẫu nhiên (D)",
        "G": "Định hướng\ntĩnh (G)",
        "S≥med∪G": "Phân tầng\nS≥med∪G",
    }
    allrow = {r["config"]: r for r in summary if r["subset"] == "all"}
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.1), dpi=160)
    for ax, key, title in (
        (axes[0], "TP", "Báo đúng trên 20 bản Vuln (cao = tốt)"),
        (axes[1], "FP", "Báo nhầm trên 20 bản Fixed (thấp = tốt)"),
    ):
        ys = [allrow[c][key] for c in cfgs]
        bars = ax.bar(range(len(cfgs)), ys, color=[PAL[c] for c in cfgs], width=0.58)
        for b, c in zip(bars, cfgs):
            if c == "S_med":
                b.set_hatch("///")
                b.set_edgecolor("white")
        for x, (c, y) in enumerate(zip(cfgs, ys)):
            lbl = f"{y}\n(F1={allrow[c]['f1']:.2f})" if key == "TP" else str(y)
            ax.text(x, y + 0.35, lbl, ha="center", va="bottom", color=INK, fontsize=8.5)
        ax.set_xticks(range(len(cfgs)))
        ax.set_xticklabels([names[c] for c in cfgs], fontsize=8.5, color=INK)
        ax.set_ylim(0, 23.5 if key == "TP" else 21.5)
        ax.set_title(title, color=INK, fontsize=10, loc="left", pad=8)
        _style(ax)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_cumulative_bugs_budget(rows: list[dict], meta: dict, path: Path) -> None:
    import matplotlib.pyplot as plt

    vuln_rows = [r for r in rows if r["vulnerable"]]
    budget = meta["budget_sequences"]
    xs = [1, 2, 3, 5, 10, 15, 25, 40, 60, 100, 150, 250, 400, 600, 1000, 1500, 2000, 2500, 3000]
    xs = sorted({x for x in xs if x <= budget} | {budget})

    fig, ax = plt.subplots(figsize=(9.5, 4.5), dpi=160)
    styles = {
        "G": ("-", 2.6, "o"),
        "G_seq": ("--", 2.0, "^"),
        "G_seed": ("-.", 2.0, "s"),
        "G_prio": (":", 2.0, "d"),
        "D": ("-", 2.2, "x"),
    }
    for mode in ("G", "G_seq", "G_seed", "G_prio", "D"):
        runs = [run for r in vuln_rows for run in r["_runs"].get(mode, [])]
        if not runs:
            continue
        ys = [sum(1 for run in runs if run["found"] and run["sequences"] <= x) for x in xs]
        ls, lw, mk = styles[mode]
        ax.plot(
            xs,
            ys,
            linestyle=ls,
            linewidth=lw,
            marker=mk,
            markersize=4.5,
            markevery=2,
            color=PAL[mode],
            label=f"{ABLATION_LABELS[mode]} ({ys[-1]}/{len(runs)})",
        )
    ax.set_xscale("log")
    ax.set_xlim(1, budget * 1.08)
    ax.set_ylim(0, len(vuln_rows) * len(meta["seeds"]) + 5)
    ax.set_xlabel("Ngân sách số chuỗi giao dịch (thang log)", color=INK2, fontsize=9.5)
    ax.set_ylabel("Số lượt chạy tìm ra lỗi (/100 lượt)", color=INK2, fontsize=9.5)
    ax.set_title("Tốc độ tích lũy phát hiện lỗi theo ngân sách chuỗi trên 20 bản Vuln (× 5 seed)", color=INK, fontsize=10.5, loc="left", pad=10)
    _style(ax)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.legend(frameon=True, facecolor="white", edgecolor=GRID, fontsize=8.8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_speedup_per_contract(rows: list[dict], meta: dict, path: Path) -> None:
    import matplotlib.pyplot as plt

    vuln_rows = [r for r in rows if r["vulnerable"]]
    budget = meta["budget_sequences"]
    max_txs = max(
        [r["D_txs_mean"] for r in vuln_rows] + [r["G_txs_mean"] for r in vuln_rows] + [1]
    )

    def _eff_txs(r, mode_key):
        med = r[f"{mode_key}_txs_med"]
        if med != "" and r[mode_key] == 1:
            return med, True
        return r[f"{mode_key}_txs_mean"], False

    # Sắp xếp theo độ chênh lệch G so với D để dễ quan sát nhóm được mở khóa và tăng tốc.
    ordered = sorted(
        vuln_rows,
        key=lambda r: (_eff_txs(r, "G")[1] - _eff_txs(r, "D")[1], _eff_txs(r, "D")[0] / max(_eff_txs(r, "G")[0], 1)),
    )

    fig, ax = plt.subplots(figsize=(10.5, 7.2), dpi=160)
    y_pos = list(range(len(ordered)))
    h = 0.36
    for i, r in enumerate(ordered):
        d_val, d_ok = _eff_txs(r, "D")
        g_val, g_ok = _eff_txs(r, "G")
        b_d = ax.barh(i + h / 2, d_val, height=h, color=PAL["D"], alpha=0.95 if d_ok else 0.32,
                      hatch="" if d_ok else "///", edgecolor="white" if not d_ok else "none")
        b_g = ax.barh(i - h / 2, g_val, height=h, color=PAL["G"], alpha=0.95 if g_ok else 0.32,
                      hatch="" if g_ok else "///", edgecolor="white" if not g_ok else "none")
        if not d_ok:
            ax.text(d_val * 1.06, i + h / 2, f"hết {budget} chuỗi", va="center", fontsize=7.2, color="#b34712")
        if not g_ok:
            ax.text(g_val * 1.06, i - h / 2, f"hết {budget} chuỗi", va="center", fontsize=7.2, color="#006b55")
        elif r["G_unlocked"]:
            ax.text(g_val * 1.06, i - h / 2, f"Mở khóa ({int(g_val)} tx)", va="center", fontsize=7.5, fontweight="bold", color="#006b55")

    labels = [r["file"].split("/", 1)[1] for r in ordered]
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=8.3, color=INK)
    ax.set_xscale("log")
    ax.set_xlim(1, max_txs * 3.8)
    ax.set_xlabel("Số giao dịch (trung vị tới khi tìm ra lỗi; gạch chéo = hết ngân sách không đạt đa số seed)", color=INK2, fontsize=9)
    ax.set_title("So sánh chi phí giao dịch phát hiện lỗi từng bản Vuln: Động (D) vs Định hướng tĩnh (G)", color=INK, fontsize=10.5, loc="left", pad=28)
    from matplotlib.patches import Patch
    ax.legend(
        handles=[
            Patch(facecolor=PAL["D"], label="Động ngẫu nhiên (D)"),
            Patch(facecolor=PAL["G"], label="Định hướng tĩnh (G)"),
            Patch(facecolor="#cccccc", hatch="///", edgecolor="white", label=f"Chưa đạt đa số seed (hết {budget} chuỗi)"),
        ],
        frameon=False,
        fontsize=8.3,
        ncol=3,
        loc="upper left",
        bbox_to_anchor=(0.0, 1.05),
    )
    _style(ax)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.yaxis.grid(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_state_coverage_curve(curve_rows: list[dict], path: Path) -> None:
    import matplotlib.pyplot as plt

    xs = [r["checkpoint"] for r in curve_rows]
    d_m = [r["d_cov_mean"] for r in curve_rows]
    d_s = [r["d_cov_std"] for r in curve_rows]
    g_m = [r["g_cov_mean"] for r in curve_rows]
    g_s = [r["g_cov_std"] for r in curve_rows]

    fig, ax = plt.subplots(figsize=(9.2, 4.3), dpi=160)
    ax.plot(xs, g_m, "-o", color=PAL["G"], linewidth=2.4, markersize=4.5, label="Định hướng tĩnh (G)")
    ax.fill_between(xs, [m - s for m, s in zip(g_m, g_s)], [m + s for m, s in zip(g_m, g_s)], color=PAL["G"], alpha=0.14)
    ax.plot(xs, d_m, "--s", color=PAL["D"], linewidth=2.2, markersize=4.5, label="Động ngẫu nhiên (D)")
    ax.fill_between(xs, [m - s for m, s in zip(d_m, d_s)], [m + s for m, s in zip(d_m, d_s)], color=PAL["D"], alpha=0.14)

    ax.set_xscale("log")
    ax.set_xlim(1, max(xs) * 1.05)
    ax.set_xlabel("Số chuỗi giao dịch đã thử (thang log)", color=INK2, fontsize=9.5)
    ax.set_ylabel("Số trạng thái / cạnh hành vi mới khám phá", color=INK2, fontsize=9.5)
    ax.set_title("Độ bao phủ hành vi & trạng thái (cov) trên 20 bản Fixed (trung bình ± độ lệch chuẩn)", color=INK, fontsize=10.5, loc="left", pad=10)
    _style(ax)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.legend(frameon=True, facecolor="white", edgecolor=GRID, fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def plot_ablation_mechanisms(ablation: list[dict], path: Path) -> None:
    import matplotlib.pyplot as plt

    modes = [a["mode"] for a in ablation]
    labels = ["Ngẫu nhiên\n(D)", "+Chọn hàm\n(G_prio)", "+Thứ tự\n(G_seq)", "+Seed\n(G_seed)", "Đầy đủ\n(G)"]
    colors = [PAL[m] for m in modes]

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.1), dpi=160)
    # Trái: số bản lỗi tìm ra ở đa số seed (/20)
    ys1 = [a["contracts_maj"] for a in ablation]
    axes[0].bar(range(len(modes)), ys1, color=colors, width=0.56)
    for x, y in enumerate(ys1):
        axes[0].text(x, y + 0.35, f"{y}/20", ha="center", va="bottom", color=INK, fontsize=9, fontweight="bold")
    axes[0].set_xticks(range(len(modes)))
    axes[0].set_xticklabels(labels, fontsize=8.5, color=INK)
    axes[0].set_ylim(0, 22)
    axes[0].set_title("Số bản Vuln phát hiện ở ≥ 3/5 seed", color=INK, fontsize=10, loc="left")
    _style(axes[0])

    # Phải: tỷ lệ lượt chạy thành công (/100 lượt) + trung vị số chuỗi
    ys2 = [a["run_rate_pct"] for a in ablation]
    axes[1].bar(range(len(modes)), ys2, color=colors, width=0.56)
    for x, (y, a) in enumerate(zip(ys2, ablation)):
        axes[1].text(x, y + 1.5, f"{y:.0f}%\n(med={a['hit_seq_med']})", ha="center", va="bottom", color=INK, fontsize=8.2)
    axes[1].set_xticks(range(len(modes)))
    axes[1].set_xticklabels(labels, fontsize=8.5, color=INK)
    axes[1].set_ylim(0, 108)
    axes[1].set_title("Tỷ lệ lượt chạy tìm ra lỗi (% trên 100 lượt)", color=INK, fontsize=10, loc="left")
    _style(axes[1])

    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import matplotlib
    matplotlib.use("Agg")

    meta, rows = load_rows()
    RES.mkdir(parents=True, exist_ok=True)

    sample_cols = [k for k in rows[0] if not k.startswith("_") and k != "budget"]
    write_csv(RES / "per_sample.csv", rows, sample_cols)

    summary = []
    for subset, sub in (
        ("all", rows),
        (".vy", [r for r in rows if r["lang"] == "vyper"]),
        (".sol", [r for r in rows if r["lang"] == "solidity"]),
    ):
        vuln_sub = [r for r in sub if r["vulnerable"]]
        for cfg in CONFIGS:
            rec = {"subset": subset, "config": cfg, "n": len(sub), **confusion(sub, cfg)}
            if cfg in ("D", "G"):
                hits = [run for r in vuln_sub for run in r["_runs"][cfg] if run["found"]]
                all_v = [run for r in vuln_sub for run in r["_runs"][cfg]]
                rec["vuln_found_runs"] = f"{len(hits)}/{len(all_v)}"
                rec["hit_seq_med"] = round(statistics.median(x["sequences"] for x in hits), 1) if hits else ""
                rec["hit_txs_med"] = round(statistics.median(x["txs"] for x in hits), 1) if hits else ""
                rec["vuln_fuzz_sec_mean"] = round(statistics.mean(x["seconds"] for x in all_v), 2)
                rec["vuln_total_sec_mean"] = round(
                    statistics.mean(x["seconds"] + (r["static_s"] if cfg == "G" else 0.0) for r in vuln_sub for x in r["_runs"][cfg]),
                    2,
                )
            elif cfg in ("S", "S_med"):
                rec["vuln_found_runs"] = ""
                rec["hit_seq_med"] = ""
                rec["hit_txs_med"] = ""
                rec["vuln_fuzz_sec_mean"] = ""
                rec["vuln_total_sec_mean"] = round(statistics.mean(r["static_s"] for r in vuln_sub), 3)
            summary.append(rec)

    write_csv(
        RES / "summary.csv",
        summary,
        [
            "subset", "config", "n", "TP", "FN", "FP", "TN",
            "precision", "recall", "f1",
            "vuln_found_runs", "hit_seq_med", "hit_txs_med", "vuln_fuzz_sec_mean", "vuln_total_sec_mean",
        ],
    )

    ablation = compute_ablation(rows, meta)
    if ablation:
        write_csv(RES / "ablation.csv", ablation, list(ablation[0]))

    curve = compute_coverage_curve(rows, meta)
    write_csv(RES / "coverage_curve.csv", curve, list(curve[0]))

    timing = [
        {
            "file": r["file"],
            "vulnerable": r["vulnerable"],
            "static_s": r["static_s"],
            "d_sec_mean": r["D_sec_mean"],
            "g_fuzz_sec_mean": r["G_sec_mean"],
            "g_total_sec_mean": r["G_total_sec_mean"],
            "d_txs_mean": r["D_txs_mean"],
            "g_txs_mean": r["G_txs_mean"],
        }
        for r in rows
    ]
    write_csv(RES / "timing.csv", timing, list(timing[0]))

    plot_effectiveness_tp_fp(summary, RES / "fig_effectiveness_tp_fp.png")
    plot_cumulative_bugs_budget(rows, meta, RES / "fig_cumulative_bugs_budget.png")
    plot_speedup_per_contract(rows, meta, RES / "fig_speedup_per_contract.png")
    plot_state_coverage_curve(curve, RES / "fig_state_coverage_curve.png")
    if ablation:
        plot_ablation_mechanisms(ablation, RES / "fig_ablation_mechanisms.png")

    print(f"dataset_version {meta['dataset_version']}, {len(rows)} contract, budget={meta['budget_sequences']}")
    print(f"{'cấu hình':10s} {'TP':>3} {'FN':>3} {'FP':>3} {'TN':>3}  prec   rec    F1")
    for s in summary:
        if s["subset"] == "all":
            print(f"{s['config']:10s} {s['TP']:3d} {s['FN']:3d} {s['FP']:3d} {s['TN']:3d}  {s['precision']:.3f} {s['recall']:.3f} {s['f1']:.3f}")
    if ablation:
        print("\nAblation trên 20 bản Vuln:")
        for a in ablation:
            print(f"  {a['mode']:8s}: {a['contracts_maj']:2d}/20 (>=3/5 seed), {a['runs_found']:3d}/{a['total_runs']} lượt ({a['run_rate_pct']:4.1f}%), hit_seq_med={a['hit_seq_med']}, cov={a['cov_mean']}")


if __name__ == "__main__":
    main()
