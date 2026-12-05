"""
RQ2 – chạy thực nghiệm so sánh D (ngẫu nhiên), G (tĩnh định hướng) và 3 biến thể ablation
(G_prio, G_seq, G_seed) trên toàn bộ 40 contract mẫu của dataset/dev (bỏ qua role=support).

    python rq2/run_rq2.py                       # 5 seed × 3000 chuỗi, 6 tiến trình
    python rq2/run_rq2.py --seeds 2 --budget 300 --only oracle

Kết quả thô (đọc bởi rq2/analyze_rq2.py):
    rq2/results/raw/static/<nhóm>__<tên>.json        StaticReport
    rq2/results/raw/<mode>/<nhóm>__<tên>.json        kết quả 5 seed của chế độ <mode>
    rq2/results/run_meta.json                        dataset_version, cấu hình, phiên bản, thời gian
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import platform
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RAW = ROOT / "rq2" / "results" / "raw"
ABLATION_MODES = ("G_prio", "G_seq", "G_seed")


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def _save_mode_file(mode: str, s: str, payload: dict) -> None:
    out_dir = RAW / mode
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{s}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )


def job(args) -> dict:
    """Một contract: chạy tĩnh 1 lần, sau đó chạy D/G (và ablation nếu là bản Vuln) qua từng seed."""
    file, is_vuln, seeds, budget, skip_ablation = args
    import boa

    from core.dataset import Dataset
    from core.dynamic.harnesses import build_world
    from core.guide import build_plan, fuzz_with_guide
    from core.static import analyze

    path = Dataset().root / "dev" / file
    s = slug(file)
    t0 = time.perf_counter()
    st_rep = analyze(path)
    st_rep.save(RAW / "static" / f"{s}.json")
    t_static = round(time.perf_counter() - t0, 4)
    plan = build_plan(st_rep)

    runs_by_mode: dict[str, list[dict]] = {"D": [], "G": []}
    for seed in seeds:
        for mode in ("D", "G"):
            with boa.env.anchor():
                world = build_world(path)
                rep = fuzz_with_guide(
                    world,
                    plan if mode != "D" else None,
                    mode=mode,
                    seed=seed,
                    budget=budget,
                    file=file,
                )
            runs_by_mode[mode].append(asdict(rep))

    if is_vuln and not skip_ablation:
        for mode in ABLATION_MODES:
            runs_by_mode[mode] = []
            for seed in seeds:
                with boa.env.anchor():
                    world = build_world(path)
                    rep = fuzz_with_guide(
                        world,
                        plan,
                        mode=mode,
                        seed=seed,
                        budget=budget,
                        file=file,
                    )
                runs_by_mode[mode].append(asdict(rep))

    for mode, runs in runs_by_mode.items():
        _save_mode_file(
            mode,
            s,
            {
                "file": file,
                "vulnerable": is_vuln,
                "mode": mode,
                "static_s": t_static if mode != "D" else 0.0,
                "runs": runs,
            },
        )

    return {
        "file": file,
        "vulnerable": is_vuln,
        "static_s": t_static,
        "d_hits": sum(1 for r in runs_by_mode["D"] if r["found"]),
        "g_hits": sum(1 for r in runs_by_mode["G"] if r["found"]),
        "d_seconds_mean": round(sum(r["seconds"] for r in runs_by_mode["D"]) / len(seeds), 3),
        "g_seconds_mean": round(sum(r["seconds"] for r in runs_by_mode["G"]) / len(seeds), 3),
    }


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--budget", type=int, default=3000, help="số chuỗi giao dịch tối đa mỗi seed")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--only", default="", help="chỉ chạy file chứa chuỗi này (thử nhanh)")
    ap.add_argument("--skip-ablation", action="store_true", help="bỏ qua 3 chế độ ablation G_prio/G_seq/G_seed")
    a = ap.parse_args(argv)

    from core.dataset import Dataset

    ds = Dataset()
    manifest = ds.check_ready()
    entries = sorted((e for e in ds.entries("dev") if e.role == "sample" and a.only in e.file), key=lambda e: e.file)
    seeds = list(range(a.seeds))
    print(f"dataset_version {manifest['dataset_version']}: {len(entries)} contract, seed {seeds}, ngân sách {a.budget}, workers={a.workers}")

    t0 = time.time()
    results = []
    ctx = mp.get_context("spawn")
    tasks = [(e.file, e.vulnerable, seeds, a.budget, a.skip_ablation) for e in entries]
    with ctx.Pool(a.workers, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(job, tasks):
            tag = "Vuln" if r["vulnerable"] else "Fixed"
            print(
                f"  [{tag:5s}] {r['file']:38s} D: {r['d_hits']}/{len(seeds)} | G: {r['g_hits']}/{len(seeds)} (static={r['static_s']:.2f}s)",
                flush=True,
            )
            results.append(r)

    from importlib.metadata import version

    modes = ["D", "G"] + ([] if a.skip_ablation else list(ABLATION_MODES))
    meta = {
        "dataset_version": manifest["dataset_version"],
        "split": "dev",
        "contracts": len(entries),
        "seeds": seeds,
        "budget_sequences": a.budget,
        "modes": modes,
        "workers": a.workers,
        "only": a.only,
        "wall_seconds": round(time.time() - t0, 1),
        "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)),
        "versions": {
            "python": platform.python_version(),
            **{p: version(p) for p in ("vyper", "titanoboa", "py-solc-x", "eth-abi")},
        },
        "timing": sorted(results, key=lambda r: r["file"]),
    }
    meta_path = ROOT / "rq2" / "results" / "run_meta.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"xong sau {meta['wall_seconds']} giây -> rq2/results/raw/, rq2/results/run_meta.json")


if __name__ == "__main__":
    main()
