#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/stage1-tgrcore-adaptation-20260506"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
ARTIFACTS="$EXP_DIR/artifacts"
FM_AGENT="$ROOT/FM-Agent"

mkdir -p "$ARTIFACTS"
source "$EXP_DIR/stage1-env.sh"

echo "== Stage 1 preflight =="
echo "time: $(date -Is)"
echo "root: $ROOT"
echo "worktree: $WORKTREE"
echo
stage1_print_provider_status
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
require_cmd rg

echo
python3 --version
rustc --version
cargo --version
qemu-system-riscv64 --version | sed -n '1p'
timeout 30 opencode --version 2>/dev/null || true
bunx --version 2>/dev/null || true
tg-rcore-tutorial-checker --version 2>/dev/null || true

key_env="$FMAGENT_LLM_API_KEY_ENV"
if [[ -z "${!key_env:-}" ]]; then
  echo "[error] $key_env is not set."
  exit 1
fi

if [[ ! -d "$WORKTREE" ]]; then
  bash "$EXP_DIR/prepare-worktree.sh"
fi

stage1_write_opencode_config "$WORKTREE"

echo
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
echo "Rust files: $rs_files"
echo "Rust LoC: $rs_loc"
echo "Strict fn/macro definition count: $fn_like"
du -sh "$WORKTREE"

echo
echo "== Python static checks =="
python3 -m py_compile "$FM_AGENT"/config.py "$FM_AGENT"/main.py "$FM_AGENT"/src/*.py
python3 "$EXP_DIR/tools/small_test_gate.py" "$ARTIFACTS"

echo
echo "== cargo metadata smoke check =="
(cd "$WORKTREE" && cargo metadata --no-deps --format-version 1 >/dev/null)
echo "[ok] cargo metadata parsed."

if [[ "${FMAGENT_SKIP_PROVIDER_PREFLIGHT:-0}" != "1" ]]; then
  echo
  echo "== provider concurrency preflight =="
  export REAL_OPENCODE="${REAL_OPENCODE:-$(command -v opencode)}"
  export FMAGENT_EXPERIMENT_DIR="$EXP_DIR"
  export FMAGENT_OPENCODE_SLOTS="${FMAGENT_OPENCODE_SLOTS:-2}"
  export FMAGENT_OPENCODE_LOCK_DIR="$ARTIFACTS/opencode-locks"
  export FMAGENT_OPENCODE_DATA_ROOT="$ARTIFACTS/opencode-data"
  export FMAGENT_OPENCODE_WRAPPER_LOG_DIR="$ARTIFACTS/opencode-wrapper-logs"
  export PATH="$EXP_DIR/bin:$PATH"
  python3 "$EXP_DIR/tools/provider_preflight.py" \
    --worktree "$WORKTREE" \
    --artifacts "$ARTIFACTS"
else
  echo
  echo "[warn] provider preflight skipped by FMAGENT_SKIP_PROVIDER_PREFLIGHT=1"
fi

echo
echo "Preflight complete."
