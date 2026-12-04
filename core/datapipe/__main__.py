"""
CLI của pipeline dữ liệu:

    python -m core.datapipe fetch                  # 1. tải mã gốc đúng commit ghim (dataset/sources.json)
    python -m core.datapipe screen                 # 2. quét mã gốc, cập nhật cột tự động của catalog
    python -m core.datapipe validate [--run-tests] # 4. kiểm định (+ kiểm chứng nhãn bằng test tấn công)
    python -m core.datapipe coverage               # 5. độ phủ theo lớp lỗi RQ1
    python -m core.datapipe freeze                 # 6. đóng băng → dataset/manifest.json
    python -m core.datapipe all                    # screen (nếu đã fetch) → validate --run-tests → coverage → freeze
    python -m core.datapipe check                  # dataset hiện tại có khớp manifest không

Bước 3 (xử lý: port/viết contract, test tấn công, gán nhãn) làm bằng tay theo quy tắc trong dataset/METHODS.md;
các bước còn lại kiểm tra kết quả của nó.
"""
from __future__ import annotations

import sys

from core.datapipe.layout import Layout


def main(argv: list[str]) -> int:
    layout = Layout()
    cmd = argv[0] if argv else "all"
    if cmd == "fetch":
        from core.datapipe.sources import fetch
        fetch(layout)
    elif cmd == "screen":
        from core.datapipe.catalog import screen
        screen(layout)
    elif cmd == "validate":
        return _validate(layout, "--run-tests" in argv)
    elif cmd == "coverage":
        _coverage(layout)
    elif cmd == "freeze":
        from core.datapipe.manifest import freeze
        freeze(layout)
    elif cmd == "check":
        from core.datapipe.manifest import check_ready
        m = check_ready(layout)
        print(f"[check] khớp manifest, dataset_version {m['dataset_version']} ({m['n_samples']} mẫu)")
    elif cmd == "all":
        if layout.upstream.exists() and any(layout.upstream.iterdir()):
            from core.datapipe.catalog import screen
            screen(layout)
        if rc := _validate(layout, True):
            return rc
        _coverage(layout)
        from core.datapipe.manifest import freeze
        freeze(layout)
    else:
        print(__doc__)
        return 2
    return 0


def _validate(layout: Layout, run_tests: bool) -> int:
    from core.datapipe.validate import validate, write_report
    res = validate(layout, run_tests=run_tests)
    _, md = write_report(res, layout)
    for i in res.errors[:30]:
        print(f"  [{i.check}] {i.file}: {i.message}")
    if len(res.errors) > 30:
        print(f"  ... và {len(res.errors) - 30} lỗi khác")
    samples = [s for s in res.entries.values() if s.role == "sample"]
    verified = f", kiểm chứng {sum(bool(s.verified) for s in samples)}/{len(samples)} nhãn" if res.ran_tests else ""
    print(f"[validate] {'ĐẠT' if res.ok else 'KHÔNG ĐẠT'}: {len(res.errors)} lỗi, {len(res.warnings)} cảnh báo"
          f"{verified} → {md}")
    return 0 if res.ok else 1


def _coverage(layout: Layout) -> None:
    from core.datapipe.coverage import write_coverage
    out, warnings = write_coverage(layout)
    for w in warnings:
        print(f"  ⚠️ {w}")
    print(f"[coverage] → {out}")


if __name__ == "__main__":
    from core.datapipe.manifest import DatasetNotReady
    try:
        sys.exit(main(sys.argv[1:]))
    except DatasetNotReady as exc:
        print(f"[lỗi] {exc}")
        sys.exit(1)
