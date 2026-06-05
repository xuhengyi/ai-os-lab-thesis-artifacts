#!/usr/bin/env bash
set -euo pipefail

if [[ -n "${BASH_SOURCE:-}" ]]; then
  _stage1_source="${BASH_SOURCE[0]}"
elif [[ -n "${ZSH_VERSION:-}" ]]; then
  _stage1_source="${(%):-%x}"
else
  _stage1_source="$0"
fi
STAGE1_DIR="$(cd "$(dirname "$_stage1_source")" && pwd)"
unset _stage1_source
ROOT="$(cd "$STAGE1_DIR/../.." && pwd)"
export FMAGENT_LLM_PROVIDER="${FMAGENT_LLM_PROVIDER:-deepseek}"

case "$FMAGENT_LLM_PROVIDER" in
  deepseek)
    export FMAGENT_LLM_MODEL="${FMAGENT_LLM_MODEL:-deepseek-v4-pro}"
    export FMAGENT_LLM_BASE_URL="${FMAGENT_LLM_BASE_URL:-https://api.deepseek.com}"
    export FMAGENT_LLM_API_KEY_ENV="${FMAGENT_LLM_API_KEY_ENV:-DEEPSEEK_API_KEY}"
    export FMAGENT_OPENCODE_PROVIDER="${FMAGENT_OPENCODE_PROVIDER:-deepseek}"
    export FMAGENT_OPENCODE_MODEL="${FMAGENT_OPENCODE_MODEL:-deepseek/deepseek-v4-pro}"
    ;;
  openrouter)
    export FMAGENT_LLM_MODEL="${FMAGENT_LLM_MODEL:-anthropic/claude-sonnet-4.6}"
    export FMAGENT_LLM_BASE_URL="${FMAGENT_LLM_BASE_URL:-https://openrouter.ai/api/v1}"
    export FMAGENT_LLM_API_KEY_ENV="${FMAGENT_LLM_API_KEY_ENV:-OPENROUTER_API_KEY}"
    export FMAGENT_OPENCODE_PROVIDER="${FMAGENT_OPENCODE_PROVIDER:-openrouter}"
    export FMAGENT_OPENCODE_MODEL="${FMAGENT_OPENCODE_MODEL:-openrouter/anthropic/claude-sonnet-4.6}"
    ;;
  *)
    echo "[error] unsupported FMAGENT_LLM_PROVIDER=$FMAGENT_LLM_PROVIDER" >&2
    exit 2
    ;;
esac

export GRANULARITY="${GRANULARITY:-40}"
export MAX_WORKERS="${MAX_WORKERS:-10}"
export OPENCODE_MAX_RETRIES="${OPENCODE_MAX_RETRIES:-5}"
export FMAGENT_VALIDATOR_TIMEOUT_SECONDS="${FMAGENT_VALIDATOR_TIMEOUT_SECONDS:-900}"
export FMAGENT_DISABLE_OPENROUTER_FALLBACK="${FMAGENT_DISABLE_OPENROUTER_FALLBACK:-1}"

stage1_print_provider_status() {
  local key_env="${FMAGENT_LLM_API_KEY_ENV}"
  echo "provider=$FMAGENT_LLM_PROVIDER"
  echo "model=$FMAGENT_LLM_MODEL"
  echo "base_url=$FMAGENT_LLM_BASE_URL"
  echo "api_key_env=$key_env"
  if eval "[[ -n \"\${$key_env:-}\" ]]"; then
    echo "api_key=set"
  else
    echo "api_key=unset"
  fi
  echo "opencode_model=$FMAGENT_OPENCODE_MODEL"
}

stage1_write_opencode_config() {
  local worktree="$1"
  mkdir -p "$worktree"
  python3 - "$worktree" <<'PY'
import json
import os
import sys
from pathlib import Path

worktree = Path(sys.argv[1])
provider = os.environ["FMAGENT_LLM_PROVIDER"]
model = os.environ["FMAGENT_LLM_MODEL"]
base_url = os.environ["FMAGENT_LLM_BASE_URL"]
key_env = os.environ["FMAGENT_LLM_API_KEY_ENV"]
opencode_model = os.environ["FMAGENT_OPENCODE_MODEL"]

config = {
    "$schema": "https://opencode.ai/config.json",
    "model": opencode_model,
    "small_model": opencode_model,
}

if provider == "deepseek":
    config["provider"] = {
        "deepseek": {
            "npm": "@ai-sdk/openai-compatible",
            "name": "DeepSeek",
            "options": {
                "baseURL": base_url,
                "apiKey": "{env:%s}" % key_env,
            },
            "models": {
                model: {
                    "name": "DeepSeek V4 Pro",
                    "limit": {
                        "context": 1000000,
                        "output": 384000,
                    },
                }
            },
        }
    }

path = worktree / "opencode.json"
tmp = path.with_suffix(".json.tmp")
tmp.write_text(json.dumps(config, indent=2) + "\n")
tmp.replace(path)
PY
}
