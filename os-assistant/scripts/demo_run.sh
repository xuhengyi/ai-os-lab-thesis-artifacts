#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_DIR"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
PYTHON_BIN="${PYTHON:-python3}"

health_host="$HOST"
if [[ "$health_host" == "0.0.0.0" || "$health_host" == "::" ]]; then
  health_host="127.0.0.1"
fi

print_urls() {
  local port="$1"
  echo "OS-Assistant demo 已可访问："
  echo "  学生界面：  http://$health_host:$port/"
  echo "  教师面板：  http://$health_host:$port/instructors"
  echo "  健康检查：  http://$health_host:$port/healthz"
}

health_ok() {
  local port="$1"
  curl --noproxy '*' -fsS "http://$health_host:$port/healthz" >/dev/null 2>&1
}

port_listening() {
  local port="$1"
  ss -ltn "sport = :$port" | awk 'NR > 1 {found=1} END {exit found ? 0 : 1}'
}

if health_ok "$PORT"; then
  echo "端口 $PORT 上已经有健康的 OS-Assistant 服务，直接复用。"
  print_urls "$PORT"
  exit 0
fi

chosen_port="$PORT"
if port_listening "$PORT"; then
  chosen_port=""
  for candidate in 8001 8002 8003 8004 8005 8006 8007 8008 8009 8010; do
    if ! port_listening "$candidate"; then
      chosen_port="$candidate"
      break
    fi
  done
  if [[ -z "$chosen_port" ]]; then
    echo "8000-8010 都被占用，且没有发现健康的 OS-Assistant 服务。" >&2
    echo "可以用这个命令检查端口：ss -ltnp 'sport = :8000'" >&2
    exit 2
  fi
  echo "端口 $PORT 已被其他进程占用，改用 $chosen_port 启动 demo 服务。"
fi

mkdir -p logs
echo "$$" > logs/demo-server.pid
echo "$chosen_port" > logs/demo-server.port
print_urls "$chosen_port"
exec bash scripts/demo_env.sh "$PYTHON_BIN" -m uvicorn src.api:app --host "$HOST" --port "$chosen_port"
