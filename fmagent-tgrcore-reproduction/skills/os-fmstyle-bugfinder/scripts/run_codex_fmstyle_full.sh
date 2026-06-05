#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <target_repo> [run_id] [target_name]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$("$ROOT/scripts/init_codex_fmstyle_run.sh" "$@" | tail -n 1)"

"$ROOT/scripts/run_codex_fmstyle_parallel.sh" "$RUN_DIR"
python3 "$ROOT/harness/fmstyle_merge.py" "$RUN_DIR"
python3 "$ROOT/harness/fmstyle_postaudit_prepare.py" "$RUN_DIR"
"$ROOT/scripts/run_codex_fmstyle_postaudit.sh" "$RUN_DIR"
python3 "$ROOT/harness/fmstyle_postaudit_merge.py" "$RUN_DIR"
python3 "$ROOT/harness/fmstyle_render_report.py" "$RUN_DIR"

echo "$RUN_DIR"
