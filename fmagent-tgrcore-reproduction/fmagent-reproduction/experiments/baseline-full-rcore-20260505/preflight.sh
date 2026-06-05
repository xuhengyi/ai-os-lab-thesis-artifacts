#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/baseline-full-rcore-20260505"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
FM_AGENT="$ROOT/FM-Agent"

echo "== Phase 0 preflight =="
echo "root: $ROOT"
echo "worktree: $WORKTREE"
echo

require_cmd() {
  local name="$1"
  if ! command -v "$name" >/dev/null 2>&1; then
    echo "[missing] $name"
    return 1
  fi
  echo "[ok] $name: $(command -v "$name")"
}

require_cmd python3
require_cmd cargo
require_cmd rustc
require_cmd qemu-system-riscv64
require_cmd tg-rcore-tutorial-checker
require_cmd opencode
require_cmd bunx
require_cmd unzip

echo
python3 --version
rustc --version
cargo --version
qemu-system-riscv64 --version | sed -n '1p'
opencode --version 2>/dev/null || true
bunx --version 2>/dev/null || true
tg-rcore-tutorial-checker --version 2>/dev/null || true

echo
if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  echo "[warn] OPENROUTER_API_KEY is not set; set it before run-baseline.sh."
else
  echo "[ok] OPENROUTER_API_KEY is set."
fi

echo
if [[ ! -d "$WORKTREE" ]]; then
  echo "[error] worktree not found: $WORKTREE"
  exit 1
fi

echo "== copied worktree checks =="
if find "$WORKTREE" \( -name .git -o -name target -o -name fm_agent \) -type d -prune | grep -q .; then
  echo "[error] copied worktree contains .git, target, or fm_agent directories:"
  find "$WORKTREE" \( -name .git -o -name target -o -name fm_agent \) -type d -prune
  exit 1
fi
echo "[ok] copied worktree excludes .git, target, and fm_agent directories."

rs_files=$(find "$WORKTREE" -name '*.rs' -not -path '*/target/*' | wc -l)
rs_loc=$(find "$WORKTREE" -name '*.rs' -not -path '*/target/*' -print0 | xargs -0 wc -l | tail -n 1 | awk '{print $1}')
fn_like=$(find "$WORKTREE" -name '*.rs' -not -path '*/target/*' -print0 \
  | xargs -0 rg -n "^\\s*(pub(\\([^)]*\\))?\\s+)?(async\\s+)?fn\\s+[A-Za-z0-9_]+|^\\s*macro_rules!\\s+[A-Za-z0-9_]+" \
  | wc -l)
cargo_manifests=$(find "$WORKTREE" -maxdepth 2 -name Cargo.toml | wc -l)
test_scripts=$(find "$WORKTREE" -maxdepth 2 -name test.sh | wc -l)

echo "Rust files: $rs_files"
echo "Rust LoC: $rs_loc"
echo "Strict fn/macro definition count: $fn_like"
echo "Cargo manifests: $cargo_manifests"
echo "Chapter test scripts: $test_scripts"
du -sh "$WORKTREE"

echo
echo "== cargo metadata smoke check =="
(cd "$WORKTREE" && cargo metadata --no-deps --format-version 1 >/dev/null)
echo "[ok] cargo metadata parsed."

echo
echo "== FM-Agent config =="
sed -n '1,80p' "$FM_AGENT/config.py"

echo
echo "Preflight complete."
