#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/baseline-full-rcore-20260505"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
ARTIFACTS="$EXP_DIR/artifacts"
FM_AGENT="$ROOT/FM-Agent"

mkdir -p "$ARTIFACTS"

if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
  echo "[error] OPENROUTER_API_KEY is not set."
  echo "Run: export OPENROUTER_API_KEY='your-openrouter-key'"
  exit 1
fi

echo "== Starting Phase 0 full tg-rCore FM-Agent baseline =="
date -Is
echo "root: $ROOT"
echo "worktree: $WORKTREE"
echo "artifacts: $ARTIFACTS"
echo

if [[ "${FMAGENT_THROTTLE_OPENCODE:-1}" == "1" ]]; then
  export REAL_OPENCODE="${REAL_OPENCODE:-$(command -v opencode)}"
  export FMAGENT_EXPERIMENT_DIR="$EXP_DIR"
  export FMAGENT_OPENCODE_SLOTS="${FMAGENT_OPENCODE_SLOTS:-2}"
  export FMAGENT_OPENCODE_LOCK_DIR="$ARTIFACTS/opencode-locks"
  export FMAGENT_OPENCODE_DATA_ROOT="$ARTIFACTS/opencode-data"
  export FMAGENT_OPENCODE_WRAPPER_LOG_DIR="$ARTIFACTS/opencode-wrapper-logs"
  export PATH="$EXP_DIR/bin:$PATH"
  echo "[safe-run] OpenCode throttling enabled."
  echo "[safe-run] REAL_OPENCODE=$REAL_OPENCODE"
  echo "[safe-run] FMAGENT_OPENCODE_SLOTS=$FMAGENT_OPENCODE_SLOTS"
  echo
fi

bash "$EXP_DIR/preflight.sh" | tee "$ARTIFACTS/preflight.log"

start_epoch=$(date +%s)
set +e
(
  cd "$FM_AGENT"
  python3 main.py "$WORKTREE"
) 2>&1 | tee "$ARTIFACTS/fm-agent-console.log"
status=${PIPESTATUS[0]}
set -e
end_epoch=$(date +%s)
elapsed=$((end_epoch - start_epoch))

echo
echo "== FM-Agent exited with status $status after ${elapsed}s =="
date -Is

if [[ -d "$WORKTREE/fm_agent" ]]; then
  tar -C "$WORKTREE" -czf "$ARTIFACTS/fm_agent-output.tar.gz" fm_agent
  echo "[ok] archived fm_agent output to $ARTIFACTS/fm_agent-output.tar.gz"
else
  echo "[warn] no fm_agent directory found under worktree."
fi

bash "$EXP_DIR/check-baseline.sh" | tee "$ARTIFACTS/postrun-summary.txt"

exit "$status"
