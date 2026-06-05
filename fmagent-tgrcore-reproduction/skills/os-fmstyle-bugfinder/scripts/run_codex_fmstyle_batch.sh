#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 2 ]; then
  echo "usage: $0 <run_dir> <batch-id> [batch-id ...]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$(cd "$1" && pwd)"
shift
WORKSPACE="$(python3 - "$RUN_DIR/run.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["workspace"])
PY
)"

MODEL="${FMSTYLE_CODEX_MODEL:-gpt-5.5}"
EFFORT="${FMSTYLE_CODEX_REASONING_EFFORT:-high}"
mkdir -p "$WORKSPACE/codex_fmstyle/findings"

for batch_id in "$@"; do
  batch_num="$(printf '%03d' "$batch_id")"
  batch_file="$WORKSPACE/codex_fmstyle/batches/batch-$batch_num.md"
  if [ -f "$WORKSPACE/codex_fmstyle/spec-batches/batch-$batch_num.md" ]; then
    batch_file="$WORKSPACE/codex_fmstyle/spec-batches/batch-$batch_num.md"
  fi
  out_file="$WORKSPACE/codex_fmstyle/findings/batch-$batch_num.raw.md"
  last_file="$WORKSPACE/codex_fmstyle/findings/batch-$batch_num.final.md"
  log_file="$RUN_DIR/logs/batch-$batch_num.log"
  if [ ! -f "$batch_file" ]; then
    echo "missing batch file: $batch_file" >&2
    exit 1
  fi
  prompt="$(mktemp)"
  {
    cat "$WORKSPACE/prompts/fmstyle/general_batch_prompt.md"
    printf '\n\n'
    cat "$WORKSPACE/agent/codex-fmstyle/SKILL.md"
    printf '\n\n'
    if [ -f "$WORKSPACE/codex_fmstyle/project-profile.md" ]; then
      cat "$WORKSPACE/codex_fmstyle/project-profile.md"
      printf '\n\n'
    fi
    if [ -f "$WORKSPACE/codex_fmstyle/codegraph-context.md" ]; then
      cat "$WORKSPACE/codex_fmstyle/codegraph-context.md"
      printf '\n\n'
    fi
    cat "$WORKSPACE/codex_fmstyle/overview.md"
    printf '\n\n'
    if [ -f "$WORKSPACE/codex_fmstyle/public-surface.md" ]; then
      cat "$WORKSPACE/codex_fmstyle/public-surface.md"
      printf '\n\n'
    fi
    cat "$batch_file"
  } > "$prompt"
  (
    cd "$WORKSPACE"
    codex exec \
      --skip-git-repo-check \
      --dangerously-bypass-approvals-and-sandbox \
      --ephemeral \
      --output-last-message "$last_file" \
      -m "$MODEL" \
      -c "model_reasoning_effort='$EFFORT'" \
      - < "$prompt"
  ) > "$out_file" 2> "$log_file"
  rm -f "$prompt"
  echo "$out_file"
done
