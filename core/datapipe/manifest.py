"""
Bước 6 – Đóng băng: ghi dataset/manifest.json, bản chụp chính thức mà RQ1–RQ3 dùng.

    python -m core.datapipe freeze

Chỉ đóng băng khi kiểm định (kể cả chạy test tấn công) không có lỗi và mọi nhãn đã được kiểm chứng.
Manifest ghi sha256 của mọi file ảnh hưởng tới nhãn (contract, nhãn, catalog, nguồn, test tấn công),
nên `Dataset().check_ready()` phát hiện được mọi thay đổi sau khi đóng băng.
Manifest không chứa thời điểm tạo: cùng dữ liệu luôn cho cùng manifest (tái lập được).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from core.compiler import SUFFIXES
from core.datapipe.layout import SPLITS, Layout
from core.datapipe.validate import sha256_file, validate, write_report

MANIFEST_VERSION = 1


class DatasetNotReady(RuntimeError):
    pass


def tracked_files(layout: Layout) -> list[Path]:
    """Mọi file mà nhãn phụ thuộc vào."""
    files = [layout.labels, layout.sources, layout.catalog, layout.root / "tests" / "conftest.py"]
    for d in [layout.dataset / x for x in ("common", *SPLITS)]:
        if d.exists():
            files += [
                p for p in d.rglob("*")
                if p.is_file() and p.suffix in (*SUFFIXES, ".json")
            ]
    vendor = layout.dataset / "vendor"
    if vendor.exists():
        files += [p for p in vendor.rglob("*") if p.is_file()]
    for d in [layout.tests_dir(s) for s in SPLITS]:
        if d.exists():
            files += [p for p in d.rglob("*") if p.is_file() and p.suffix in (*SUFFIXES, ".py")]
    return sorted({p for p in files if p.exists()})


def build_manifest(layout: Layout = Layout()) -> dict:
    res = validate(layout, run_tests=True)
    write_report(res, layout)
    if not res.ok:
        raise DatasetNotReady(f"kiểm định còn {len(res.errors)} lỗi, xem {layout.reports / 'validation.md'}")
    unverified = [k for k, s in res.entries.items() if s.role == "sample" and not s.verified]
    if unverified:
        raise DatasetNotReady(f"nhãn chưa được kiểm chứng: {unverified}")

    hashes = {p.relative_to(layout.root).as_posix(): sha256_file(p) for p in tracked_files(layout)}
    version = hashlib.sha256("\n".join(f"{k}:{v}" for k, v in sorted(hashes.items())).encode()).hexdigest()[:12]
    entries = []
    for key, s in sorted(res.entries.items()):
        entries.append({
            "split": s.split, "file": s.file, "role": s.role, "lang": s.lang, "vulnerable": s.vulnerable,
            "rq1_classes": s.rq1_classes, "compiler": s.compiler, "functions": s.functions,
            "sha256": s.sha256, "verified": s.verified,
        })
    return {"manifest_version": MANIFEST_VERSION, "dataset_version": version,
            "n_samples": sum(e["role"] == "sample" for e in entries), "entries": entries, "files": hashes}


def freeze(layout: Layout = Layout()) -> dict:
    m = build_manifest(layout)
    layout.manifest.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[freeze] dataset_version {m['dataset_version']}: {m['n_samples']} mẫu → {layout.manifest}")
    return m


def load_manifest(layout: Layout = Layout()) -> dict:
    if not layout.manifest.exists():
        raise DatasetNotReady("chưa có dataset/manifest.json: chạy python -m core.datapipe all")
    return json.loads(layout.manifest.read_text(encoding="utf-8"))


def check_ready(layout: Layout = Layout()) -> dict:
    """Dataset hiện tại phải khớp manifest sau chuẩn hóa xuống dòng, và mọi mẫu đã kiểm chứng."""
    m = load_manifest(layout)
    now = {p.relative_to(layout.root).as_posix(): sha256_file(p) for p in tracked_files(layout)}
    problems = []
    for f in sorted(m["files"].keys() - now.keys()):
        problems.append(f"thiếu file {f}")
    for f in sorted(now.keys() - m["files"].keys()):
        problems.append(f"file mới chưa đóng băng {f}")
    for f in sorted(m["files"].keys() & now.keys()):
        if m["files"][f] != now[f]:
            problems.append(f"đã bị sửa sau khi đóng băng: {f}")
    problems += [f"nhãn chưa kiểm chứng: {e['split']}/{e['file']}" for e in m["entries"]
                 if e["role"] == "sample" and not e["verified"]]
    if problems:
        raise DatasetNotReady("dataset không khớp manifest (chạy lại python -m core.datapipe all):\n  "
                              + "\n  ".join(problems))
    return m
