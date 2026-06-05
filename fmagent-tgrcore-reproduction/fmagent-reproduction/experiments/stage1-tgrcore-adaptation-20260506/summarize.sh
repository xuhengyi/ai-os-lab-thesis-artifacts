#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/stage1-tgrcore-adaptation-20260506"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
ARTIFACTS="$EXP_DIR/artifacts"

python3 "$EXP_DIR/tools/summarize_stage1.py" --worktree "$WORKTREE" --artifacts "$ARTIFACTS"
