#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/stage1-tgrcore-adaptation-20260506"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
ARTIFACTS="$EXP_DIR/artifacts"
FM_AGENT="$ROOT/FM-Agent"

mkdir -p "$ARTIFACTS"
source "$EXP_DIR/stage1-env.sh"

setup_opencode_wrapper() {
  export REAL_OPENCODE="${REAL_OPENCODE:-$(command -v opencode)}"
  export FMAGENT_EXPERIMENT_DIR="$EXP_DIR"
  export FMAGENT_OPENCODE_SLOTS="${FMAGENT_OPENCODE_SLOTS:-2}"
  export FMAGENT_OPENCODE_LOCK_DIR="$ARTIFACTS/opencode-locks"
  export FMAGENT_OPENCODE_DATA_ROOT="$ARTIFACTS/opencode-data"
  export FMAGENT_OPENCODE_WRAPPER_LOG_DIR="$ARTIFACTS/opencode-wrapper-logs"
  export PATH="$EXP_DIR/bin:$PATH"
}

set_openrouter_fallback() {
  export FMAGENT_LLM_PROVIDER=openrouter
  export FMAGENT_LLM_MODEL="${FMAGENT_FALLBACK_OPENROUTER_MODEL:-anthropic/claude-sonnet-4.6}"
  export FMAGENT_LLM_BASE_URL="https://openrouter.ai/api/v1"
  export FMAGENT_LLM_API_KEY_ENV="OPENROUTER_API_KEY"
  export FMAGENT_OPENCODE_PROVIDER=openrouter
  export FMAGENT_OPENCODE_MODEL="openrouter/${FMAGENT_LLM_MODEL}"
}

write_fallback_metadata() {
  local reason="$1"
  python3 - "$ARTIFACTS/provider-fallback.json" "$reason" <<'PY'
import json
import os
import sys
from datetime import datetime, timezone

path, reason = sys.argv[1], sys.argv[2]
data = {
    "time": datetime.now(timezone.utc).isoformat(),
    "fallback_reason": reason,
    "provider": os.environ.get("FMAGENT_LLM_PROVIDER"),
    "model": os.environ.get("FMAGENT_LLM_MODEL"),
    "opencode_model": os.environ.get("FMAGENT_OPENCODE_MODEL"),
}
with open(path + ".tmp", "w") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
os.replace(path + ".tmp", path)
PY
}

run_preflight() {
  bash "$EXP_DIR/preflight.sh" 2>&1 | tee "$ARTIFACTS/preflight.log"
}

run_fmagent_once() {
  local label="$1"
  local console_log="$ARTIFACTS/fm-agent-console.${label}.log"
  echo "== Stage 1 full run ($label) =="
  date -Is
  stage1_print_provider_status
  echo
  stage1_write_opencode_config "$WORKTREE"
  setup_opencode_wrapper
  local start_epoch end_epoch elapsed status
  start_epoch=$(date +%s)
  set +e
  (
    cd "$FM_AGENT"
    python3 main.py "$WORKTREE"
  ) 2>&1 | tee "$console_log"
  status=${PIPESTATUS[0]}
  set -e
  end_epoch=$(date +%s)
  elapsed=$((end_epoch - start_epoch))
  cp "$console_log" "$ARTIFACTS/fm-agent-console.log"
  echo "== FM-Agent ($label) exited with status $status after ${elapsed}s =="
  return "$status"
}

bash "$EXP_DIR/prepare-worktree.sh"

preflight_status=0
set +e
run_preflight
preflight_status=$?
set -e

if [[ "$preflight_status" -ne 0 && "$FMAGENT_LLM_PROVIDER" == "deepseek" && "${FMAGENT_OPENCODE_SLOTS:-2}" != "1" ]]; then
  echo "[warn] DeepSeek preflight failed at slots=${FMAGENT_OPENCODE_SLOTS:-2}; retrying slots=1."
  export FMAGENT_OPENCODE_SLOTS=1
  set +e
  run_preflight
  preflight_status=$?
  set -e
  if [[ "$preflight_status" -eq 0 && "${FMAGENT_FORCE_DEEPSEEK_SLOTS1:-0}" != "1" && -n "${OPENROUTER_API_KEY:-}" ]]; then
    echo "[warn] DeepSeek only passed at slots=1; falling back to OpenRouter to avoid excessive wall-clock."
    set_openrouter_fallback
    export FMAGENT_OPENCODE_SLOTS="${FMAGENT_FALLBACK_OPENCODE_SLOTS:-2}"
    write_fallback_metadata "deepseek_direct_slots2_failed_slots1_only"
    run_preflight
    preflight_status=$?
  fi
fi

if [[ "$preflight_status" -ne 0 ]]; then
  echo "[error] preflight failed; not starting full run."
  exit "$preflight_status"
fi

run_status=0
set +e
run_fmagent_once "$FMAGENT_LLM_PROVIDER"
run_status=$?
set -e

if [[ "$run_status" -ne 0 && "$FMAGENT_LLM_PROVIDER" == "deepseek" && "${FMAGENT_DISABLE_OPENROUTER_FALLBACK:-0}" != "1" && -n "${OPENROUTER_API_KEY:-}" ]]; then
  echo "[warn] DeepSeek run failed; preserving partial output and falling back to OpenRouter."
  if [[ -d "$WORKTREE/fm_agent" ]]; then
    tar -C "$WORKTREE" -czf "$ARTIFACTS/fm_agent-deepseek-partial.tar.gz" fm_agent
  fi
  set_openrouter_fallback
  write_fallback_metadata "deepseek_full_run_failed_status_${run_status}"
  run_preflight
  set +e
  run_fmagent_once "openrouter"
  run_status=$?
  set -e
fi

if [[ -d "$WORKTREE/fm_agent" ]]; then
  tar -C "$WORKTREE" -czf "$ARTIFACTS/fm_agent-output.tar.gz" fm_agent
  echo "[ok] archived fm_agent output to $ARTIFACTS/fm_agent-output.tar.gz"
else
  echo "[warn] no fm_agent directory found under worktree."
fi

python3 "$EXP_DIR/tools/summarize_stage1.py" --worktree "$WORKTREE" --artifacts "$ARTIFACTS"

exit "$run_status"
