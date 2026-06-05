#!/usr/bin/env bash
set -euo pipefail

EXP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
ARTIFACTS="$EXP_DIR/artifacts"

python3 "$EXP_DIR/tools/postrun_audit.py" --worktree "$WORKTREE" --artifacts "$ARTIFACTS"
