#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/baseline-full-rcore-20260505"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
FM="$WORKTREE/fm_agent"

echo "== Phase 0 baseline summary =="
echo "time: $(date -Is)"
echo "worktree: $WORKTREE"
echo

rs_files=$(find "$WORKTREE" -name '*.rs' -not -path '*/target/*' -not -path '*/fm_agent/*' | wc -l)
rs_loc=$(find "$WORKTREE" -name '*.rs' -not -path '*/target/*' -not -path '*/fm_agent/*' -print0 | xargs -0 wc -l | tail -n 1 | awk '{print $1}')
fn_like=$(find "$WORKTREE" -name '*.rs' -not -path '*/target/*' -not -path '*/fm_agent/*' -print0 \
  | xargs -0 rg -n "^\\s*(pub(\\([^)]*\\))?\\s+)?(async\\s+)?fn\\s+[A-Za-z0-9_]+|^\\s*macro_rules!\\s+[A-Za-z0-9_]+" \
  | wc -l)

echo "source.rust_files=$rs_files"
echo "source.rust_loc=$rs_loc"
echo "source.strict_fn_macro_defs=$fn_like"

if [[ ! -d "$FM" ]]; then
  echo
  echo "fm_agent.status=missing"
  echo "No fm_agent output directory exists yet."
  exit 0
fi

echo
echo "fm_agent.status=present"
[[ -f "$FM/fm_agent.log" ]] && echo "fm_agent.log=$FM/fm_agent.log"
[[ -f "$FM/phases.json" ]] && echo "phases_json=present" || echo "phases_json=missing"

if [[ -d "$FM/extracted_functions" ]]; then
  extracted=$(find "$FM/extracted_functions" -type f | wc -l)
  specced=$(rg -l '\[SPEC\]' "$FM/extracted_functions" 2>/dev/null | wc -l)
  echo "extracted_functions=$extracted"
  echo "specced_functions=$specced"
else
  echo "extracted_functions_dir=missing"
fi

if [[ -d "$FM/logic_verification_results" ]]; then
  logic_json=$(find "$FM/logic_verification_results" -name '*.json' | wc -l)
  echo "logic_result_json=$logic_json"
else
  echo "logic_verification_results_dir=missing"
fi

if [[ -d "$FM/bug_validation" ]]; then
  bug_md=$(find "$FM/bug_validation" -maxdepth 1 -name '*.md' | wc -l)
  result_json=$(find "$FM/bug_validation" -maxdepth 1 -name '*.result.json' | wc -l)
  echo "bug_validation_markdown=$bug_md"
  echo "bug_validation_result_json=$result_json"
  [[ -f "$FM/bug_validation/summary.json" ]] && echo "bug_validation_summary=present" || echo "bug_validation_summary=missing"
else
  echo "bug_validation_dir=missing"
fi

echo
python3 - "$FM" <<'PY'
import json
import sys
from collections import Counter
from pathlib import Path

fm = Path(sys.argv[1])

logic_dir = fm / "logic_verification_results"
verdicts = Counter()
if logic_dir.exists():
    for path in logic_dir.rglob("*.json"):
        try:
            data = json.loads(path.read_text())
        except Exception:
            verdicts["unreadable"] += 1
            continue
        verdicts[str(data.get("verdict", "missing"))] += 1
print("logic_verdicts=" + json.dumps(dict(verdicts), ensure_ascii=False, sort_keys=True))

validation_dir = fm / "bug_validation"
statuses = Counter()
if validation_dir.exists():
    for path in validation_dir.glob("*.result.json"):
        try:
            data = json.loads(path.read_text())
        except Exception:
            statuses["unreadable"] += 1
            continue
        statuses[str(data.get("confirmation_status", "missing"))] += 1
print("validation_statuses=" + json.dumps(dict(statuses), ensure_ascii=False, sort_keys=True))
PY

echo
if [[ -f "$FM/fm_agent.log" ]]; then
  echo "== log tail =="
  tail -n 40 "$FM/fm_agent.log"
fi
