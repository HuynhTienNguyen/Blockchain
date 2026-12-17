#!/usr/bin/env bash
# Chạy lại thực nghiệm của đồ án và so với kết quả đã công bố trong repo.
# Cần chạy trước:  bash setup_env.sh --fetch-upstream
#
#   bash reproduce.sh quick            kiểm tra dữ liệu, test, demo, PoC; sinh lại bảng từ kết quả thô có sẵn
#   bash reproduce.sh rq1|rq2|rq3      chạy lại toàn bộ thực nghiệm của một câu hỏi
#   bash reproduce.sh full             quick + rq1 + rq2 + rq3
#
# Tuỳ chọn:
#   --workers N    số tiến trình song song cho RQ1/RQ2 (mặc định 2)
#   --out DIR      nơi ghi kết quả chạy lại (mặc định ../Blockchain-reproduce)
#
# rq1/rq2/rq3 chạy trên bản clone riêng của commit hiện tại trong DIR,
# nên không ghi đè kết quả đã commit. Cần commit thay đổi trước khi chạy.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

usage() { sed -n '2,15p' "$ROOT/reproduce.sh" | sed 's/^# \{0,1\}//'; }

TARGET="${1:-}"
case "$TARGET" in
    quick|rq1|rq2|rq3|full) shift ;;
    -h|--help|"") usage; exit 0 ;;
    *) usage; exit 2 ;;
esac
WORKERS=2
OUT="$(dirname "$ROOT")/Blockchain-reproduce"
while [ $# -gt 0 ]; do
    case "$1" in
        --workers) WORKERS="${2:?thiếu số tiến trình}"; shift 2 ;;
        --out) mkdir -p "${2:?thiếu đường dẫn}"; OUT="$(cd "$2" && pwd)"; shift 2 ;;
        *) echo "Tuỳ chọn không hợp lệ: $1" >&2; exit 2 ;;
    esac
done

PY="$ROOT/.venv/bin/python"
export PYTHONUTF8=1 MPLBACKEND=Agg
if [ ! -x "$PY" ] || [ ! -d "$ROOT/.solc" ]; then
    echo "Chưa có môi trường. Chạy: bash setup_env.sh --fetch-upstream" >&2
    exit 1
fi
if ! git rev-parse HEAD >/dev/null 2>&1; then
    echo "Thư mục này không phải repo git. Dùng git clone hoặc bản nén có kèm thư mục .git." >&2
    exit 1
fi

step() { printf '\n==> %s\n' "$*"; }
FAILED=""

# clone_for <tên>: tạo bản clone sạch $OUT/<tên>, dùng chung .venv và .solc
clone_for() {
    WORK="$OUT/$1"
    if [ -e "$WORK" ]; then
        echo "Đã có $WORK. Xoá thư mục này hoặc chọn --out khác rồi chạy lại." >&2
        exit 1
    fi
    if ! git diff --quiet HEAD; then
        echo "Cảnh báo: có thay đổi chưa commit; bản chạy lại chỉ dùng commit $(git rev-parse --short HEAD)." >&2
    fi
    mkdir -p "$OUT"
    git clone -q "$ROOT" "$WORK"
    ln -s "$ROOT/.venv" "$WORK/.venv"
    ln -s "$ROOT/.solc" "$WORK/.solc"
    printf '%s\n' /.venv /.solc 'results_repro/' >> "$WORK/.git/info/exclude"
}

compare() { # <tên> <đích>: so với kết quả đã công bố, ghi nhận nếu lệch
    "$PY" "$ROOT/scripts/compare_results.py" "$1" --new "$2" || FAILED="$FAILED $1"
}

run_quick() {
    step "1/5 Dataset khớp manifest"
    "$PY" -m core.datapipe check
    step "2/5 Cổng nhận 4 sự cố thực tế"
    "$PY" rq3/realworld/check_admission.py || {
        echo "Thiếu mã gốc của các sự cố. Chạy: bash setup_env.sh --fetch-upstream" >&2; exit 1; }
    step "3/5 Toàn bộ kiểm thử, gồm 9 PoC sự cố thực tế"
    "$PY" -m pytest -q tests rq3
    step "4/5 Demo RQ1, RQ2, RQ3"
    "$PY" rq1/demo_rq1.py
    "$PY" rq2/demo_rq2.py
    "$PY" -m rq3.demo --sample cream-amp-2021-08 --seed 2
    step "5/5 Sinh lại bảng và biểu đồ từ kết quả thô đã công bố"
    local tmp; tmp="$(mktemp -d)"
    git clone -q "$ROOT" "$tmp/repo"
    (cd "$tmp/repo" && "$PY" rq1/analyze_rq1.py >/dev/null && "$PY" rq2/analyze_rq2.py >/dev/null)
    compare rq1 "$tmp/repo"
    compare rq2 "$tmp/repo"
    rm -rf "$tmp"
}

run_rq1() {
    step "RQ1: 40 contract × (tĩnh + 5 seed × 3.000 chuỗi)"
    clone_for rq1
    (cd "$WORK" && "$PY" rq1/run_rq1.py --workers "$WORKERS" && "$PY" rq1/analyze_rq1.py)
    compare rq1 "$WORK"
}

run_rq2() {
    step "RQ2: D, G và 3 biến thể ablation"
    clone_for rq2
    (cd "$WORK" && "$PY" rq2/run_rq2.py --workers "$WORKERS" && "$PY" rq2/analyze_rq2.py)
    compare rq2 "$WORK"
}

run_rq3() {
    clone_for rq3
    step "RQ3 Tầng 3: 4 sự cố thực tế (S, D, G)"
    mkdir -p "$WORK/dataset/upstream"
    cp -R "$ROOT/dataset/upstream/." "$WORK/dataset/upstream/"
    (cd "$WORK" && "$PY" rq3/realworld/check_admission.py \
        && "$PY" -m rq3.realworld.run_production \
            --protocol rq3/realworld/production_protocol_v2.json \
            --results-dir rq3/realworld/results_repro)
    compare rq3-tier3 "$WORK"
    step "RQ3 Tầng 1: 6 mẫu heldout trên engine hiện tại"
    (cd "$WORK" && "$PY" -m rq3.run_rq3 \
            --results-dir "$WORK/rq3/results_repro" --poc-dir "$WORK/rq3/results_repro/poc" \
        && "$PY" -m rq3.analyze_rq3 --results-dir rq3/results_repro)
    compare rq3-tier1 "$WORK"
    step "RQ3 Tầng 2: 3 mẫu lỗi + 2 mẫu đối chứng"
    (cd "$WORK" && "$PY" -m rq3.extended.run_v2)
    compare rq3-tier2 "$WORK"
}

case "$TARGET" in
    quick) run_quick ;;
    rq1) run_rq1 ;;
    rq2) run_rq2 ;;
    rq3) run_rq3 ;;
    full) run_quick; run_rq1; run_rq2; run_rq3 ;;
esac

echo
if [ -n "$FAILED" ]; then
    echo "Có kết quả khác bản đã công bố:$FAILED (xem chi tiết ở trên)." >&2
    exit 1
fi
echo "Xong. Kết quả khớp với bản đã công bố."
[ "$TARGET" = quick ] || echo "Kết quả chạy lại nằm trong: $OUT"
