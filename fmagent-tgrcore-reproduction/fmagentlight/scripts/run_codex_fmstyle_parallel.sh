#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "usage: $0 <run_dir> [batch-id ...]" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$(cd "$1" && pwd)"
shift || true
WORKERS="${FMSTYLE_PARALLEL_WORKERS:-4}"
if [ "$WORKERS" -lt 1 ]; then
  WORKERS=1
fi

WORKSPACE="$(python3 - "$RUN_DIR/run.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["workspace"])
PY
)"

if [ "$#" -eq 0 ]; then
  set -- $(find "$WORKSPACE/codex_fmstyle/batches" -maxdepth 1 -name 'batch-*.md' -printf '%f\n' | sed -E 's/batch-([0-9]+)\.md/\1/' | sort)
fi

mkdir -p "$RUN_DIR/logs"
printf '%s\n' "$@" > "$RUN_DIR/logs/parallel-batches.todo"

run_one() {
  local id="$1"
  "$ROOT/scripts/run_codex_fmstyle_batch.sh" "$RUN_DIR" "$((10#$id))"
}

export ROOT RUN_DIR
export -f run_one
xargs -a "$RUN_DIR/logs/parallel-batches.todo" -n 1 -P "$WORKERS" bash -lc 'run_one "$0"'
