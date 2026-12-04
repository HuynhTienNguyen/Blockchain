"""
Bước 1 – Thu thập: tải mã gốc của các nguồn upstream, ĐÚNG commit đã ghim trong dataset/sources.json.

    python -m core.datapipe fetch

Ghim commit để ai chạy lại cũng nhận được đúng bản đã dùng khi sàng lọc và port (tái lập được).
Chỉ tải các thư mục cần (sparse checkout, độ sâu 1). Kết quả nằm ở dataset/upstream/<id>/ (gitignore).
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from core.datapipe.layout import Layout


def load_sources(layout: Layout = Layout()) -> list[dict]:
    """Danh sách nguồn: [{id, name, url, commit, sparse, license, note}]."""
    return json.loads(layout.sources.read_text(encoding="utf-8"))["sources"]


def fetch(layout: Layout = Layout(), only: list[str] | None = None) -> list[Path]:
    out = []
    for src in load_sources(layout):
        if only and src["id"] not in only:
            continue
        dest = layout.upstream / src["id"]
        out.append(_fetch_one(src, dest))
    return out


def _git(dest: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(dest), *args], check=True, capture_output=True, text=True).stdout.strip()


def _fetch_one(src: dict, dest: Path) -> Path:
    if (dest / ".git").exists() and _git(dest, "rev-parse", "HEAD") == src["commit"]:
        print(f"[fetch] {src['id']}: đã có đúng commit {src['commit'][:7]}")
        return dest
    dest.mkdir(parents=True, exist_ok=True)
    if not (dest / ".git").exists():
        _git(dest, "init", "-q")
        _git(dest, "remote", "add", "origin", src["url"])
    _git(dest, "sparse-checkout", "set", *src["sparse"])
    print(f"[fetch] {src['id']}: tải {src['url']} @ {src['commit'][:7]} ({', '.join(src['sparse'])})")
    _git(dest, "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", src["commit"])
    _git(dest, "checkout", "-q", "--detach", "FETCH_HEAD")
    head = _git(dest, "rev-parse", "HEAD")
    if head != src["commit"]:
        raise RuntimeError(f"{src['id']}: HEAD {head} khác commit ghim {src['commit']}")
    return dest
