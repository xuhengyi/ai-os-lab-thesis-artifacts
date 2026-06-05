#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <target_repo> [run_id] [target_name]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_SRC="$(cd "$1" && pwd)"
RUN_ID="${2:-$(date +%Y%m%d-%H%M%S)}"
TARGET_NAME="${3:-$(basename "$TARGET_SRC")}"
RUN_ROOT="${FMSTYLE_RUN_ROOT:-$ROOT/repro}"
RUN_DIR="$RUN_ROOT/codex-fmstyle-$TARGET_NAME-$RUN_ID"
WORKSPACE="$RUN_DIR/workspace/$TARGET_NAME"

mkdir -p "$RUN_DIR/workspace" "$RUN_DIR/logs"

rsync -a --delete \
  --exclude '.git' \
  --exclude '.github' \
  --exclude 'target' \
  --exclude 'build' \
  --exclude 'fm_agent' \
  --exclude 'lightbug' \
  --exclude 'codex_fmstyle' \
  "$TARGET_SRC/" "$WORKSPACE/"

mkdir -p "$WORKSPACE/agent/codex-fmstyle" "$WORKSPACE/prompts/fmstyle"
cp "$ROOT/agent/codex-fmstyle/SKILL.md" "$WORKSPACE/agent/codex-fmstyle/SKILL.md"
cp "$ROOT/prompts/fmstyle/general_batch_prompt.md" "$WORKSPACE/prompts/fmstyle/general_batch_prompt.md"

cat > "$WORKSPACE/AGENTS.md" <<'EOF'
# Codex FM-Style Run Guardrails

- Do not read or use any historical benchmark or answer list during this run.
- Do not call or import the original FM-Agent framework.
- Do not modify target source code.
- Write outputs only under `codex_fmstyle/`.
- Use `agent/codex-fmstyle/SKILL.md` as the controlling workflow.
- Preserve full repository scope and function/macro-level granularity.
EOF

python3 "$ROOT/harness/fmstyle_extract.py" \
  "$WORKSPACE" \
  --out "$WORKSPACE/codex_fmstyle" \
  --batch-size "${FMSTYLE_BATCH_SIZE:-8}" \
  --max-units "${FMSTYLE_MAX_UNITS:-0}" \
  | tee "$RUN_DIR/logs/index.json"

python3 "$ROOT/harness/os_profile.py" \
  "$WORKSPACE" \
  --out-dir "$WORKSPACE/codex_fmstyle" \
  | tee "$RUN_DIR/logs/project-profile.json"

python3 "$ROOT/harness/fmstyle_codegraph_context.py" \
  "$WORKSPACE" \
  --out-dir "$WORKSPACE/codex_fmstyle" \
  --mode "${FMSTYLE_CODEGRAPH_MODE:-auto}" \
  | tee "$RUN_DIR/logs/codegraph-context.json"

python3 "$ROOT/harness/fmstyle_risk_spec_prepare.py" \
  "$WORKSPACE/codex_fmstyle" \
  --batch-size "${FMSTYLE_BATCH_SIZE:-8}" \
  --min-risk "${FMSTYLE_MIN_RISK:-0}" \
  --max-units "${FMSTYLE_MAX_SPEC_UNITS:-0}" \
  | tee "$RUN_DIR/logs/risk-spec-summary.json"

cat > "$RUN_DIR/run.json" <<EOF
{
  "schema": "codex-fmstyle-run/v1",
  "run_id": "$RUN_ID",
  "target": "$TARGET_NAME",
  "source": "$TARGET_SRC",
  "root": "$ROOT",
  "workspace": "$WORKSPACE",
  "backend": "codex",
  "uses_fmagent_framework": false,
  "no_benchmark_input": true,
  "started_at": "$(date -Is)"
}
EOF

echo "$RUN_DIR"
