#!/usr/bin/env bash
# Thiết lập toàn bộ môi trường cho đồ án.
# Cách chạy (bash, zsh hay fish đều được):   bash setup_env.sh [--fetch-upstream]
#   --fetch-upstream : tải mã gốc đúng commit ghim vào dataset/upstream/: DeFiVulnLabs, Damn Vulnerable DeFi
#                      (để đối chiếu) và 4 sự cố thực tế của RQ3 (cần cho reproduce.sh)
set -euo pipefail
cd "$(dirname "$0")"

PY_VERSION="3.12"
VENV=".venv"

if ! command -v git >/dev/null 2>&1; then
    echo "Không tìm thấy git. Cài git rồi chạy lại." >&2
    exit 1
fi

echo "==> 1/4 Tạo môi trường ảo $VENV (Python $PY_VERSION)"
if command -v uv >/dev/null 2>&1; then
    [ -d "$VENV" ] || uv venv --python "$PY_VERSION" "$VENV"
    echo "==> 2/4 Cài thư viện bằng uv"
    uv pip install --python "$VENV/bin/python" -r requirements.txt
elif command -v "python$PY_VERSION" >/dev/null 2>&1; then
    [ -d "$VENV" ] || "python$PY_VERSION" -m venv "$VENV"
    echo "==> 2/4 Cài thư viện bằng pip"
    "$VENV/bin/python" -m pip install --upgrade pip
    "$VENV/bin/python" -m pip install -r requirements.txt
else
    echo "Không tìm thấy uv hoặc python$PY_VERSION. Cài uv: https://docs.astral.sh/uv/ rồi chạy lại." >&2
    exit 1
fi

echo "==> 3/4 Cài solc, kiểm tra trình biên dịch và hạ tầng dùng chung"
"$VENV/bin/vyper" --version
"$VENV/bin/python" -m core.compiler install
"$VENV/bin/python" -m pytest -q tests/test_common.py tests/test_hybrid.py

if [ "${1:-}" = "--fetch-upstream" ]; then
    echo "==> 4/4 Tải mã gốc theo dataset/sources.json"
    "$VENV/bin/python" -m core.datapipe fetch
    "$VENV/bin/python" -m rq3.realworld.fetch_upstream
else
    echo "==> 4/4 Bỏ qua tải mã gốc (thêm --fetch-upstream nếu cần)"
fi

echo
echo "Xong. Kích hoạt môi trường:"
echo "  fish : source $VENV/bin/activate.fish"
echo "  bash : source $VENV/bin/activate"
echo "Kiểm tra nhanh và chạy lại thực nghiệm:  bash reproduce.sh --help"
