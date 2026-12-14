#!/usr/bin/env bash
set -euo pipefail

PYTHON="${PYTHON:-.venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
  echo "Virtual environment Python not found at $PYTHON" >&2
  exit 1
fi

export PYTHONUTF8=1

RESUME_FLAG=""
if [ "${1:-}" = "--resume" ] || [ "${1:-}" = "-Resume" ]; then
  RESUME_FLAG="--resume"
fi

echo "[1/5] Checking frozen protocol and clean Git state..."
"$PYTHON" rq3/check_protocol.py --require-clean

echo "[2/5] Checking dataset manifest..."
"$PYTHON" -m core.datapipe check

echo "[3/5] Running pre-heldout gate tests..."
"$PYTHON" -m pytest -q rq3/test_harnesses.py rq3/test_replay_dev.py rq3/test_runner_and_analyzer.py

echo "[4/5] Running official RQ3 evaluation (S, D, G on 6 heldout samples)..."
"$PYTHON" -m rq3.run_rq3 $RESUME_FLAG

if ls rq3/poc/test_poc_*.py >/dev/null 2>&1; then
  echo "[4b] Verifying generated pytest PoCs..."
  "$PYTHON" -m pytest -q rq3/poc
fi

echo "[5/5] Aggregating results..."
"$PYTHON" -m rq3.analyze_rq3

echo "Done. Review rq3/results/summary.md."
