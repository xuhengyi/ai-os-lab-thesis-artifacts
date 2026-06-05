#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat >&2 <<'USAGE'
usage: os_fmstyle_run.sh [--index-only] [--finder-only] [--run-id ID] [--target-name NAME] [target_repo]

Runs an OS FM-Agent-style bug-finding pipeline.

Options:
  --index-only       Build project profile, units, batches, and final_report.md; do not call Codex.
  --finder-only      Run Finder Agent and merge candidates, but skip Reviewer Agent.
  --run-id ID        Stable run id. Defaults to current timestamp.
  --target-name NAME Stable target name. Defaults to basename of target repo.

Environment:
  FMSTYLE_RUN_ROOT                 Output root. Defaults to ./repro under this skill.
  FMSTYLE_MAX_UNITS                0 means all units. Useful for smoke tests.
  FMSTYLE_MIN_RISK                 Minimum deterministic risk score for spec fragments. Defaults to 0.
  FMSTYLE_MAX_SPEC_UNITS           Optional cap after risk ranking. Defaults to 0 (all selected).
  FMSTYLE_BATCH_SIZE               Finder batch size. Defaults to 8.
  FMSTYLE_PARALLEL_WORKERS         Finder workers. Defaults to 4.
  FMSTYLE_POSTAUDIT_WORKERS        Reviewer workers. Defaults to 4.
  FMSTYLE_CODEX_MODEL              Codex model. Defaults to gpt-5.5.
  FMSTYLE_CODEX_REASONING_EFFORT   Finder reasoning effort. Defaults to high.
  FMSTYLE_POSTAUDIT_REASONING_EFFORT Reviewer reasoning effort. Defaults to high.
  FMSTYLE_CODEGRAPH_MODE           auto, off, or required. Defaults to auto.
USAGE
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="."
RUN_ID=""
TARGET_NAME=""
INDEX_ONLY=0
FINDER_ONLY=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --index-only)
      INDEX_ONLY=1
      shift
      ;;
    --finder-only)
      FINDER_ONLY=1
      shift
      ;;
    --run-id)
      RUN_ID="${2:-}"
      if [ -z "$RUN_ID" ]; then
        usage
        exit 2
      fi
      shift 2
      ;;
    --target-name)
      TARGET_NAME="${2:-}"
      if [ -z "$TARGET_NAME" ]; then
        usage
        exit 2
      fi
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --*)
      echo "unknown option: $1" >&2
      usage
      exit 2
      ;;
    *)
      TARGET="$1"
      shift
      ;;
  esac
done

if [ "$INDEX_ONLY" -eq 0 ] && ! command -v codex >/dev/null 2>&1; then
  echo "codex CLI not found. Use --index-only for a no-model smoke test." >&2
  exit 127
fi

init_args=("$TARGET")
if [ -n "$RUN_ID" ]; then
  init_args+=("$RUN_ID")
elif [ -n "$TARGET_NAME" ]; then
  init_args+=("$(date +%Y%m%d-%H%M%S)")
fi
if [ -n "$TARGET_NAME" ]; then
  init_args+=("$TARGET_NAME")
fi

RUN_DIR="$("$ROOT/scripts/init_codex_fmstyle_run.sh" "${init_args[@]}" | tail -n 1)"

if [ "$INDEX_ONLY" -eq 1 ]; then
  python3 "$ROOT/harness/fmstyle_render_report.py" "$RUN_DIR"
  echo "$RUN_DIR"
  exit 0
fi

"$ROOT/scripts/run_codex_fmstyle_parallel.sh" "$RUN_DIR"
python3 "$ROOT/harness/fmstyle_merge.py" "$RUN_DIR"

if [ "$FINDER_ONLY" -eq 0 ]; then
  python3 "$ROOT/harness/fmstyle_postaudit_prepare.py" "$RUN_DIR"
  "$ROOT/scripts/run_codex_fmstyle_postaudit.sh" "$RUN_DIR"
  python3 "$ROOT/harness/fmstyle_postaudit_merge.py" "$RUN_DIR"
fi

python3 "$ROOT/harness/fmstyle_render_report.py" "$RUN_DIR"
echo "$RUN_DIR"
