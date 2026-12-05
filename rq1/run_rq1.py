"""
RQ1 – chạy phân tích tĩnh và phân tích động trên mọi contract mẫu của dataset/dev (bỏ qua role=support).

    python rq1/run_rq1.py                       # 5 seed × 3000 chuỗi, 2 tiến trình
    python rq1/run_rq1.py --seeds 5 --budget 3000 --workers 2 --only reentrancy

Kết quả thô (đọc bởi rq1/analyze_rq1.py):
    rq1/results/raw/static/<nhóm>__<tên>.json           StaticReport (cảnh báo + dữ kiện)
    rq1/results/raw/dynamic/<nhóm>__<tên>__s<seed>.json DynamicReport (tìm ra?, oracle, chuỗi giao dịch, ngân sách)
    rq1/results/raw/dynamic/<nhóm>__<tên>__base.json    kiểm tra chuỗi rỗng (harness không tự báo oracle)
    rq1/results/run_meta.json                            dataset_version, cấu hình, phiên bản công cụ, thời gian

Mỗi contract chạy trong một tiến trình mới (maxtasksperchild=1): kết quả chỉ phụ thuộc (contract, seed, ngân sách),
không phụ thuộc thứ tự lập lịch → chạy lại cho cùng kết quả.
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

RAW = ROOT / "rq1" / "results" / "raw"


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def job(args) -> dict:
    """Một contract: phân tích tĩnh 1 lần + fuzz với từng seed (mỗi seed dựng lại World từ đầu)."""
    file, seeds, budget = args
    import boa

    from core.dataset import Dataset
    from core.dynamic.fuzzer import baseline_check, fuzz
    from core.dynamic.harnesses import build_world
    from core.static import analyze

    path = Dataset().root / "dev" / file
    s = slug(file)
    t0 = time.perf_counter()
    rep = analyze(path)
    rep.save(RAW / "static" / f"{s}.json")
    t_static = time.perf_counter() - t0

    out = {"file": file, "static_s": round(t_static, 3), "seeds": []}
    with boa.env.anchor():
        b = baseline_check(build_world(path))
    (RAW / "dynamic").mkdir(parents=True, exist_ok=True)
    (RAW / "dynamic" / f"{s}__base.json").write_text(json.dumps(
        {"o1": b.o1, "o2": b.o2, "profit_usd": b.profit / 1e18, "victim_loss_usd": b.victim_loss / 1e18}))
    for seed in seeds:
        with boa.env.anchor():
            world = build_world(path)
            d = fuzz(world, seed=seed, budget=budget, file=file)
        d.save(RAW / "dynamic" / f"{s}__s{seed}.json")
        out["seeds"].append((seed, d.found, d.sequences, d.seconds))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--budget", type=int, default=3000, help="số chuỗi giao dịch tối đa mỗi seed")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--only", default="", help="chỉ chạy file chứa chuỗi này (thử nhanh)")
    a = ap.parse_args(argv)

    from core.dataset import Dataset
    ds = Dataset()
    manifest = ds.check_ready()
    files = sorted(e.file for e in ds.entries("dev") if e.role == "sample" and a.only in e.file)
    seeds = list(range(a.seeds))
    print(f"dataset_version {manifest['dataset_version']}: {len(files)} contract, seed {seeds}, ngân sách {a.budget}")

    t0 = time.time()
    results = []
    ctx = mp.get_context("spawn")
    with ctx.Pool(a.workers, maxtasksperchild=1) as pool:
        for r in pool.imap_unordered(job, [(f, seeds, a.budget) for f in files]):
            hits = sum(1 for _, found, _, _ in r["seeds"] if found)
            print(f"  {r['file']:40s} động: {hits}/{len(seeds)} seed tìm ra", flush=True)
            results.append(r)

    from importlib.metadata import version
    meta = {
        "dataset_version": manifest["dataset_version"],
        "split": "dev",
        "contracts": len(files),
        "seeds": seeds,
        "budget_sequences": a.budget,
        "workers": a.workers,
        "only": a.only,
        "wall_seconds": round(time.time() - t0, 1),
        "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0)),
        "versions": {"python": platform.python_version(),
                     **{p: version(p) for p in ("vyper", "titanoboa", "py-solc-x", "eth-abi")}},
        "timing": sorted(results, key=lambda r: r["file"]),
    }
    (ROOT / "rq1" / "results" / "run_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(f"xong sau {meta['wall_seconds']} giây → rq1/results/raw/, rq1/results/run_meta.json")


if __name__ == "__main__":
    main()
