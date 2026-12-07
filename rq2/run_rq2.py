"""
RQ2 – chạy fuzzer ở các cấu hình để đo tác dụng của định hướng tĩnh.

    python rq2/run_rq2.py                         # D, G trên 40 contract × 10 seed; 4 ablation trên 20 Vuln × 5 seed
    python rq2/run_rq2.py --configs D G --seeds 3 # nhanh
    python rq2/run_rq2.py --only reentrancy --budget 500

Cấu hình (mechanisms = cơ chế định hướng đang BẬT):
    D      không định hướng (fuzzer ngẫu nhiên của RQ1)        — guide=None
    G      F+Q+V+E (đầy đủ)
    G-F    bỏ chọn hàm            G-Q  bỏ thứ tự giao dịch
    G-V    bỏ giá trị seed        G-E  bỏ khám phá trạng thái

Kết quả thô (đọc bởi rq2/analyze_rq2.py):
    rq2/results/raw/<config>/<slug>__s<seed>.json   DynamicReport
    rq2/results/run_meta.json

Chạy lại được / tiếp tục được: mỗi file raw đã có sẽ được bỏ qua. Với D và seed < 5, nếu đã có kết quả RQ1
(cùng seed, cùng ngân sách 3000) thì DÙNG LẠI, vì guide=None cho kết quả trùng từng bit.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RAW = ROOT / "rq2" / "results" / "raw"
RQ1_DYN = ROOT / "rq1" / "results" / "raw" / "dynamic"
RQ1_BUDGET = 3000

MECHANISMS = {"G": ("F", "Q", "V", "E"), "G-F": ("Q", "V", "E"), "G-Q": ("F", "V", "E"),
              "G-V": ("F", "Q", "E"), "G-E": ("F", "Q", "V"), "D": ()}
MAIN = ["D", "G"]                           # chạy trên cả Vuln và Fixed, 10 seed
ABLATION = ["G-F", "G-Q", "G-V", "G-E"]     # chỉ Vuln, 5 seed


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def job(args) -> dict:
    """Một (config, file): phân tích tĩnh 1 lần (nếu cần guide) rồi fuzz từng seed, bỏ qua seed đã có kết quả."""
    config, file, seeds, budget = args
    import boa

    from core.dataset import Dataset
    from core.dynamic.fuzzer import DynamicReport, fuzz
    from core.dynamic.harnesses import build_world
    from core.guide import plan
    from core.static import analyze

    path = Dataset().root / "dev" / file
    s = slug(file)
    out_dir = RAW / config
    out_dir.mkdir(parents=True, exist_ok=True)
    guide = None if config == "D" else plan(analyze(path), MECHANISMS[config])

    done = []
    for seed in seeds:
        dst = out_dir / f"{s}__s{seed}.json"
        if dst.exists():
            done.append((seed, "skip"))
            continue
        # dùng lại kết quả D của RQ1 (byte-identical) cho seed < 5, ngân sách 3000
        if config == "D" and budget == RQ1_BUDGET and seed < 5:
            src = RQ1_DYN / f"{s}__s{seed}.json"
            if src.exists():
                d = DynamicReport.load(src)
                d.config = "D"
                d.save(dst)
                done.append((seed, "reuse"))
                continue
        with boa.env.anchor():
            d = fuzz(build_world(path), seed=seed, budget=budget, file=file, guide=guide, config=config)
        d.save(dst)
        done.append((seed, "found" if d.found else "miss"))
    return {"config": config, "file": file, "done": done}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--configs", nargs="+", default=MAIN + ABLATION)
    ap.add_argument("--seeds", type=int, default=10, help="số seed cho D/G (ablation luôn dùng tối đa 5)")
    ap.add_argument("--budget", type=int, default=3000)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)

    from core.dataset import Dataset
    ds = Dataset()
    manifest = ds.check_ready()
    samples = [e for e in ds.entries("dev") if e.role == "sample" and a.only in e.file]
    vuln = sorted(e.file for e in samples if "Vuln" in Path(e.file).name)
    allf = sorted(e.file for e in samples)

    tasks = []
    for cfg in a.configs:
        if cfg in ABLATION:
            files, seeds = vuln, list(range(min(a.seeds, 5)))
        else:
            files, seeds = allf, list(range(a.seeds))
        for f in files:
            tasks.append((cfg, f, seeds, a.budget))
    print(f"dataset_version {manifest['dataset_version']}: {len(tasks)} việc (config×file), ngân sách {a.budget}")

    t0 = time.time()
    ctx = mp.get_context("spawn")
    counts: dict[str, dict[str, int]] = {}
    with ctx.Pool(a.workers, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(job, tasks):
            c = counts.setdefault(r["config"], {})
            for _, st in r["done"]:
                c[st] = c.get(st, 0) + 1
            hits = sum(1 for _, st in r["done"] if st in ("found", "reuse"))
            print(f"  [{r['config']:4s}] {r['file']:40s} {hits}/{len(r['done'])}", flush=True)

    from importlib.metadata import version
    meta = {
        "dataset_version": manifest["dataset_version"], "split": "dev", "budget_sequences": a.budget,
        "configs": a.configs, "seeds_main": a.seeds, "workers": a.workers, "only": a.only,
        "wall_seconds": round(time.time() - t0, 1), "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)),
        "counts": counts,
        "versions": {"python": platform.python_version(),
                     **{p: version(p) for p in ("vyper", "titanoboa", "py-solc-x", "eth-abi")}},
    }
    (ROOT / "rq2" / "results" / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(f"xong sau {meta['wall_seconds']} giây → rq2/results/raw/")


if __name__ == "__main__":
    main()
