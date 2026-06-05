#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <run_dir> [audit-batch-id ...]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$(cd "$1" && pwd)"
shift || true
WORKSPACE="$(python3 - "$RUN_DIR/run.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["workspace"])
PY
)"
MODEL="${FMSTYLE_CODEX_MODEL:-gpt-5.5}"
EFFORT="${FMSTYLE_POSTAUDIT_REASONING_EFFORT:-high}"
WORKERS="${FMSTYLE_POSTAUDIT_WORKERS:-4}"

if [ "$#" -eq 0 ]; then
  mapfile -t audit_ids < <(find "$WORKSPACE/codex_fmstyle/postaudit/batches" -maxdepth 1 -name 'audit-*.md' -printf '%f\n' | sed -E 's/audit-([0-9]+)\.md/\1/' | sort)
  if [ "${#audit_ids[@]}" -eq 0 ]; then
    echo "no post-audit batches found under $WORKSPACE/codex_fmstyle/postaudit/batches"
    exit 0
  fi
  set -- "${audit_ids[@]}"
fi

mkdir -p "$WORKSPACE/codex_fmstyle/postaudit/findings" "$RUN_DIR/logs"
printf '%s\n' "$@" > "$RUN_DIR/logs/postaudit.todo"

run_one() {
  local id="$1"
  local num
  num="$(printf '%03d' "$((10#$id))")"
  local batch="$WORKSPACE/codex_fmstyle/postaudit/batches/audit-$num.md"
  local out="$WORKSPACE/codex_fmstyle/postaudit/findings/audit-$num.raw.md"
  local last="$WORKSPACE/codex_fmstyle/postaudit/findings/audit-$num.final.md"
  local log="$RUN_DIR/logs/postaudit-$num.log"
  local prompt
  prompt="$(mktemp)"
  {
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
    cat "$batch"
  } > "$prompt"
  (
    cd "$WORKSPACE"
    codex exec \
      --skip-git-repo-check \
      --dangerously-bypass-approvals-and-sandbox \
      --ephemeral \
      --output-last-message "$last" \
      -m "$MODEL" \
      -c "model_reasoning_effort='$EFFORT'" \
      - < "$prompt"
  ) > "$out" 2> "$log"
  rm -f "$prompt"
  echo "$out"
}

export ROOT RUN_DIR WORKSPACE MODEL EFFORT
export -f run_one
xargs -a "$RUN_DIR/logs/postaudit.todo" -n 1 -P "$WORKERS" bash -lc 'run_one "$0"'
