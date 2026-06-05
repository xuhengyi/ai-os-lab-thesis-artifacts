#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/stage1-tgrcore-adaptation-20260506"
ARTIFACTS="$EXP_DIR/artifacts"

mkdir -p "$ARTIFACTS"
source "$EXP_DIR/stage1-env.sh"

echo "== Stage 1 small gate =="
date -Is
stage1_print_provider_status
echo

bash "$EXP_DIR/prepare-worktree.sh"
python3 "$EXP_DIR/tools/small_test_gate.py" "$ARTIFACTS"

echo "[ok] wrote $ARTIFACTS/small-test-summary.md"
