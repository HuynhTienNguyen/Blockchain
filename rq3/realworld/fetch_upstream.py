"""Clone or update pinned production upstream repositories for RQ3 realworld admission."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REGISTRY_PATH = HERE / "candidate_incidents_v1.json"


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, check=False)


def ensure_case_upstream(case: dict) -> list[str]:
    cid = case["id"]
    repo_url = case["source_repository"]
    rev = case["source_revision"]
    dest = (ROOT / case["source_root"]).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)

    if not (dest / ".git").exists():
        print(f"[CLONE] {cid} -> {case['source_root']} @ {rev[:10]}")
        res = _run(["git", "clone", "--filter=blob:none", "--no-checkout", repo_url, str(dest)])
        if res.returncode != 0:
            return [f"git clone failed: {res.stderr.strip()}"]

    # source_files_sha256 được tính trên bản checkout CRLF (Git for Windows mặc định
    # core.autocrlf=true). Ép cùng chế độ để mã băm khớp trên Linux/macOS.
    prev = _run(["git", "config", "--get", "core.autocrlf"], cwd=dest).stdout.strip()
    if prev != "true":
        _run(["git", "config", "core.autocrlf", "true"], cwd=dest)
        if _run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=dest).returncode == 0:
            # Bản checkout cũ (LF): viết lại toàn bộ file theo chế độ mới.
            _run(["git", "rm", "-r", "-q", "--cached", "."], cwd=dest)
            _run(["git", "reset", "-q", "--hard", "HEAD"], cwd=dest)

    head = _run(["git", "rev-parse", "HEAD"], cwd=dest)
    if head.returncode != 0 or head.stdout.strip() != rev:
        co = _run(["git", "checkout", "--force", rev], cwd=dest)
        if co.returncode != 0:
            _run(["git", "fetch", "--depth=1", "origin", rev], cwd=dest)
            co = _run(["git", "checkout", "--force", rev], cwd=dest)
        if co.returncode != 0:
            return [f"git checkout {rev} failed: {co.stderr.strip()}"]

    errors: list[str] = []
    for rel, expected_sha in (case.get("source_files_sha256") or {}).items():
        fpath = dest / rel
        if not fpath.is_file():
            errors.append(f"missing {rel}")
            continue
        actual = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if actual != expected_sha:
            errors.append(f"sha256 mismatch for {rel}: {actual}")
    return errors


def main() -> int:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    all_ok = True
    for case in registry["candidates"]:
        errs = ensure_case_upstream(case)
        if errs:
            all_ok = False
            print(f"[FAIL] {case['id']}: {'; '.join(errs)}", file=sys.stderr)
        else:
            print(f"[OK]   {case['id']}: {case['source_root']} @ {case['source_revision'][:10]}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
