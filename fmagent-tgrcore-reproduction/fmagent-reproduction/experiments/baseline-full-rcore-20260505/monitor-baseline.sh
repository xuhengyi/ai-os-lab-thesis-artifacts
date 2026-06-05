#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXP_DIR="$ROOT/experiments/baseline-full-rcore-20260505"
WORKTREE="$EXP_DIR/tg-rcore-tutorial-worktree"
ARTIFACTS="$EXP_DIR/artifacts"

echo "== Phase 0 live status =="
echo "time: $(date -Is)"
echo

echo "== system =="
free -h | sed -n '1,3p'
df -h "$ROOT" "$ARTIFACTS" /tmp 2>/dev/null | sed -n '1,5p'
echo

echo "== process counts =="
printf 'run-baseline processes: '
(pgrep -af "run-baseline.sh|python3 main.py.*tg-rcore-tutorial-worktree" || true) | wc -l
printf 'opencode processes: '
(pgrep -af "opencode.*run|opencode-wrapper|FMAGENT_OPENCODE" || true) | wc -l
printf 'qemu processes: '
(pgrep -af "qemu-system-riscv64" || true) | wc -l
echo

echo "== top related processes =="
ps -eo pid,ppid,stat,pcpu,pmem,rss,etime,cmd --sort=-pmem \
  | rg "opencode|python3 main.py|qemu-system-riscv64|run-baseline|tg-rcore" \
  | sed -n '1,30p' || true
echo

echo "== fm_agent counters =="
bash "$EXP_DIR/check-baseline.sh" | sed -n '1,80p'
echo

if [[ -f "$ARTIFACTS/fm-agent-console.log" ]]; then
  echo "== console tail =="
  tail -n 30 "$ARTIFACTS/fm-agent-console.log"
  echo
fi

if [[ -f "$WORKTREE/fm_agent/fm_agent.log" ]]; then
  echo "== fm_agent log tail =="
  tail -n 30 "$WORKTREE/fm_agent/fm_agent.log"
  echo
fi

if [[ -f "$ARTIFACTS/opencode-wrapper-logs/opencode-wrapper.log" ]]; then
  echo "== opencode wrapper tail =="
  tail -n 20 "$ARTIFACTS/opencode-wrapper-logs/opencode-wrapper.log"
fi
