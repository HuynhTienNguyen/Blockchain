"""
Demo RQ1 – phân tích tĩnh (S) so với phân tích động (D) trên một cặp Vuln/Fixed của dataset/dev.

    python rq1/demo_rq1.py                      # mặc định: rounding/Vuln_RoundingVault.vy và bản Fixed
    python rq1/demo_rq1.py --step 2             # chỉ chạy một bước (để quay từng clip)
    python rq1/demo_rq1.py --pair reentrancy/Vuln_Bank.vy --seed 0 --budget 3000

Bốn bước:
    1. S trên cả hai bản: cảnh báo nào, ở hàm nào.
    2. D trên bản Vuln: fuzzer có agent tấn công tìm chuỗi giao dịch làm oracle O1/O2 kích hoạt.
    3. D trên bản Fixed: cùng ngân sách, không tìm ra (không có cảnh báo sai về hậu quả).
    4. Đối chiếu với kết quả đã commit trong rq1/results/raw (cùng seed, cùng ngân sách → cùng kết quả).

Demo không ghi gì vào rq1/results.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

RAW = ROOT / "rq1" / "results" / "raw"


def slug(file: str) -> str:
    return file.replace("/", "__").rsplit(".", 1)[0] + "_" + file.rsplit(".", 1)[1]


def fixed_of(vuln: str) -> str:
    return vuln.replace("Vuln_", "Fixed_")


def _path(file: str) -> Path:
    from core.dataset import Dataset

    return Dataset().root / "dev" / file


def step_static(vuln: str) -> None:
    from core.static import analyze

    print("[1/4] Phân tích tĩnh (S) trên cả hai bản")
    for file in (vuln, fixed_of(vuln)):
        rep = analyze(_path(file))
        print(f"  {file}: {len(rep.findings)} cảnh báo")
        for f in rep.findings:
            print(f"    - {f.detector} @ {f.function}() [{f.confidence}]: {f.message}")
    print("  → S chỉ nói 'đáng nghi', không có bằng chứng khai thác; bản Fixed vẫn có thể bị cảnh báo.")


def _fuzz(file: str, seed: int, budget: int):
    import boa

    from core.dynamic.fuzzer import fuzz
    from core.dynamic.harnesses import build_world

    with boa.env.anchor():
        world = build_world(_path(file))
        return fuzz(world, seed=seed, budget=budget, file=file)


def usd(x: float) -> str:
    """Số tiền theo token 18 chữ số thập phân; lượng rất nhỏ (lỗi làm tròn) in theo wei."""
    if x == 0 or abs(x) >= 1e-6:
        return f"{x:,.2f} USD"
    return f"{x * 1e18:,.0f} wei"


def _print_dyn(d) -> None:
    if d.found:
        print(f"  TÌM RA: oracle={d.oracle}, lợi nhuận attacker={usd(d.profit_usd)}, "
              f"nạn nhân mất={usd(d.victim_loss_usd)}")
        print(f"  sau {d.sequences} chuỗi / {d.txs} giao dịch, {d.seconds:.1f} s")
        print("  Chuỗi giao dịch khai thác (đã rút gọn):")
        for line in d.trace:
            print(f"    {line}")
    else:
        print(f"  KHÔNG TÌM RA: hết ngân sách {d.sequences} chuỗi / {d.txs} giao dịch, {d.seconds:.1f} s")


def step_dyn(file: str, label: str, n: int, seed: int, budget: int) -> None:
    print(f"[{n}/4] Phân tích động (D) trên bản {label}: {file} (seed={seed}, ngân sách={budget} chuỗi)")
    _print_dyn(_fuzz(file, seed, budget))


def step_compare(vuln: str, seed: int, budget: int) -> None:
    print(f"[4/4] Đối chiếu với kết quả đã commit (rq1/results/raw, seed={seed})")
    ok = True
    for file in (vuln, fixed_of(vuln)):
        p = RAW / "dynamic" / f"{slug(file)}__s{seed}.json"
        if not p.exists():
            print(f"  {file}: không có kết quả đã commit cho seed {seed}")
            ok = False
            continue
        ref = json.loads(p.read_text(encoding="utf-8"))
        if ref.get("budget") != budget:
            print(f"  {file}: kết quả đã commit dùng ngân sách {ref.get('budget')}, bỏ qua đối chiếu")
            ok = False
            continue
        d = _fuzz(file, seed, budget)
        same = (d.found, d.oracle, d.sequences) == (ref["found"], ref["oracle"], ref["sequences"])
        ok &= same
        print(f"  {file}: chạy lại found={d.found}, oracle={d.oracle or '-'}, chuỗi={d.sequences} | "
              f"đã commit found={ref['found']}, oracle={ref['oracle'] or '-'}, chuỗi={ref['sequences']} "
              f"→ {'KHỚP' if same else 'KHÁC'}")
    print("  → Kết quả tái lập được." if ok else "  → Có khác biệt, xem lại cấu hình.")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pair", default="rounding/Vuln_RoundingVault.vy", help="file Vuln_ trong dataset/dev")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--budget", type=int, default=3000, help="số chuỗi giao dịch tối đa (như RQ1)")
    ap.add_argument("--step", type=int, choices=[1, 2, 3, 4], help="chỉ chạy một bước")
    a = ap.parse_args(argv)
    if "Vuln_" not in a.pair:
        ap.error("--pair phải là file Vuln_ (bản Fixed_ được suy ra)")

    steps = [a.step] if a.step else [1, 2, 3, 4]
    for i, s in enumerate(steps):
        if i:
            print()
        if s == 1:
            step_static(a.pair)
        elif s == 2:
            step_dyn(a.pair, "Vuln", 2, a.seed, a.budget)
        elif s == 3:
            step_dyn(fixed_of(a.pair), "Fixed", 3, a.seed, a.budget)
        else:
            step_compare(a.pair, a.seed, a.budget)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
