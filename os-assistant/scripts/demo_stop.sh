#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_DIR"

pid_file="logs/demo-server.pid"
if [[ ! -f "$pid_file" ]]; then
  echo "No demo server pid file found at $pid_file."
  exit 0
fi

pid="$(tr -d '[:space:]' < "$pid_file")"
if [[ -z "$pid" ]]; then
  rm -f "$pid_file"
  echo "Demo server pid file was empty and has been removed."
  exit 0
fi

if kill -0 "$pid" >/dev/null 2>&1; then
  kill "$pid"
  echo "Stopped OS-Assistant demo server pid=$pid."
else
  echo "Demo server pid=$pid is not running."
fi

rm -f "$pid_file" logs/demo-server.port
