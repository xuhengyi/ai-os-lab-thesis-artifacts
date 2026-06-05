#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/stage1-tgrcore-adaptation-20260506"
SRC="$ROOT/tg-rcore-tutorial"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"

if [[ ! -d "$SRC" ]]; then
  echo "[error] source tg-rcore-tutorial not found: $SRC" >&2
  exit 1
fi

if [[ -d "$WORKTREE" && "${STAGE1_REFRESH_WORKTREE:-0}" != "1" ]]; then
  echo "[ok] worktree already exists: $WORKTREE"
  exit 0
fi

echo "== Preparing Stage 1 worktree =="
echo "source: $SRC"
echo "target: $WORKTREE"

rm -rf "$WORKTREE"
mkdir -p "$WORKTREE"

python3 - "$SRC" "$WORKTREE" <<'PY'
import shutil
import sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2])
ignore_names = {".git", "target", "fm_agent"}

def ignore(_dir, names):
    return [name for name in names if name in ignore_names]

for item in src.iterdir():
    if item.name in ignore_names:
        continue
    target = dst / item.name
    if item.is_dir():
        shutil.copytree(item, target, ignore=ignore)
    else:
        shutil.copy2(item, target)
PY

if find "$WORKTREE" \( -name .git -o -name target -o -name fm_agent \) -type d -prune | grep -q .; then
  echo "[error] copied worktree contains excluded directories:" >&2
  find "$WORKTREE" \( -name .git -o -name target -o -name fm_agent \) -type d -prune >&2
  exit 1
fi

echo "[ok] prepared worktree without .git, target, or fm_agent"
