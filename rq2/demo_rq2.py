"""
Demo RQ2 – phân tích tĩnh định hướng thực thi động: so sánh D (ngẫu nhiên) với G (định hướng) trên cùng contract.

    python rq2/demo_rq2.py                      # mặc định: reentrancy/Vuln_EthVault.vy, seed 0, 3000 chuỗi
    python rq2/demo_rq2.py --step 3             # chỉ chạy một bước (để quay từng clip)
    python rq2/demo_rq2.py --file oracle/Vuln_SpotLending.vy

Năm bước:
    1. S: cảnh báo tĩnh (hàm bị nghi, gợi ý cho bộ định hướng).
    2. Kế hoạch định hướng: hàm ưu tiên, chuỗi mẫu, giá trị seed suy ra từ S.
    3. D (ngẫu nhiên) với cùng seed và ngân sách.
    4. G (định hướng) với cùng seed và ngân sách.
    5. Đối chiếu với kết quả đã commit trong rq2/results/raw (cùng seed, cùng ngân sách → cùng kết quả).

Demo không ghi gì vào rq2/results.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RAW = ROOT / "rq2" / "results" / "raw"
N = 5


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def _path(file: str) -> Path:
    from core.dataset import Dataset

    return Dataset().root / "dev" / file


def _static(file: str):
    from core.static import analyze

    return analyze(_path(file))


def _plan(file: str):
    from core.guide import build_plan

    return build_plan(_static(file))


def usd(x: float) -> str:
    """Số tiền theo token 18 chữ số thập phân; lượng rất nhỏ (lỗi làm tròn) in theo wei."""
    if x == 0 or abs(x) >= 1e-6:
        return f"{x:,.2f} USD"
    return f"{x * 1e18:,.0f} wei"


def step_static(file: str) -> None:
    print(f"[1/{N}] Phân tích tĩnh (S): {file}")
    rep = _static(file)
    print(f"  {len(rep.findings)} cảnh báo")
    for f in rep.findings:
        print(f"    - {f.detector} @ {f.function}() [{f.confidence}]: {f.message}")


def step_plan(file: str) -> None:
    import time

    from core.guide import build_plan

    print(f"[2/{N}] Kế hoạch định hướng suy ra từ S (core.guide.build_plan)")
    t0 = time.perf_counter()
    plan = build_plan(_static(file))
    elapsed = time.perf_counter() - t0
    top = sorted(plan.fn_weights.items(), key=lambda kv: -kv[1])[:5]
    if top:
        print("  Hàm ưu tiên (trọng số): " + ", ".join(f"{fn}×{w:g}" for fn, w in top))
    if plan.reenter_targets:
        print("  Điểm tái nhập: " + ", ".join(fn for fn, _ in plan.reenter_targets))
    if plan.templates:
        print("  Chuỗi mẫu:")
        for t in sorted(plan.templates, key=lambda t: -t.weight)[:4]:
            print(f"    [{t.kind}] " + " → ".join(t.steps))
    if plan.narrow_bits:
        print("  Giá trị biên ép kiểu: " + ", ".join(f"2^{b}" for b in plan.narrow_bits))
    print(f"  (phân tích tĩnh + lập kế hoạch: {elapsed:.2f} s, tính vào chi phí của G)")


def _run(file: str, mode: str, seed: int, budget: int):
    import boa

    from core.dynamic.harnesses import build_world
    from core.guide import fuzz_with_guide

    plan = _plan(file) if mode != "D" else None
    with boa.env.anchor():
        world = build_world(_path(file))
        return fuzz_with_guide(world, plan, mode=mode, seed=seed, budget=budget, file=file)


def _print(rep) -> None:
    if rep.found:
        print(f"  TÌM RA: oracle={rep.oracle}, lợi nhuận attacker={usd(rep.profit_usd)}, "
              f"nạn nhân mất={usd(rep.victim_loss_usd)}")
        print(f"  sau {rep.sequences} chuỗi / {rep.txs} giao dịch, {rep.seconds:.1f} s")
        print("  Chuỗi giao dịch khai thác (đã rút gọn):")
        for line in rep.trace:
            print(f"    {line}")
    else:
        print(f"  KHÔNG TÌM RA: hết ngân sách {rep.sequences} chuỗi / {rep.txs} giao dịch, {rep.seconds:.1f} s")


def step_mode(file: str, mode: str, n: int, seed: int, budget: int) -> None:
    name = "ngẫu nhiên" if mode == "D" else "định hướng"
    print(f"[{n}/{N}] {mode} ({name}): seed={seed}, ngân sách={budget} chuỗi")
    _print(_run(file, mode, seed, budget))


def step_compare(file: str, seed: int, budget: int) -> None:
    print(f"[5/{N}] Đối chiếu với kết quả đã commit (rq2/results/raw, seed={seed})")
    ok = True
    rows = []
    for mode in ("D", "G"):
        p = RAW / mode / f"{slug(file)}.json"
        runs = json.loads(p.read_text(encoding="utf-8"))["runs"] if p.exists() else []
        ref = next((r for r in runs if r["seed"] == seed and r["budget"] == budget), None)
        if ref is None:
            print(f"  {mode}: không có kết quả đã commit cho seed {seed}, ngân sách {budget}")
            ok = False
            continue
        rep = _run(file, mode, seed, budget)
        same = (rep.found, rep.oracle, rep.sequences) == (ref["found"], ref["oracle"], ref["sequences"])
        ok &= same
        rows.append((mode, rep))
        print(f"  {mode}: chạy lại found={rep.found}, chuỗi={rep.sequences} | "
              f"đã commit found={ref['found']}, chuỗi={ref['sequences']} → {'KHỚP' if same else 'KHÁC'}")
    print("  → Kết quả tái lập được." if ok else "  → Có khác biệt, xem lại cấu hình.")
    if len(rows) == 2:
        (_, d), (_, g) = rows
        verdict = (
            "G tìm ra, D không tìm ra" if g.found and not d.found
            else "cả hai tìm ra" if g.found and d.found
            else "D tìm ra, G không tìm ra" if d.found
            else "cả hai không tìm ra"
        )
        print(f"  Tóm tắt: {verdict}; số chuỗi D={d.sequences}, G={g.sequences}.")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", default="reentrancy/Vuln_EthVault.vy", help="contract trong dataset/dev")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--budget", type=int, default=3000, help="số chuỗi giao dịch tối đa (như RQ2)")
    ap.add_argument("--step", type=int, choices=range(1, N + 1), help="chỉ chạy một bước")
    a = ap.parse_args(argv)

    steps = [a.step] if a.step else list(range(1, N + 1))
    for i, s in enumerate(steps):
        if i:
            print()
        if s == 1:
            step_static(a.file)
        elif s == 2:
            step_plan(a.file)
        elif s == 3:
            step_mode(a.file, "D", 3, a.seed, a.budget)
        elif s == 4:
            step_mode(a.file, "G", 4, a.seed, a.budget)
        else:
            step_compare(a.file, a.seed, a.budget)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
