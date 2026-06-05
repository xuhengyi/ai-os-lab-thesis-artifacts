#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  if [[ -n "${DEEPSEEK_API_KEY:-}" ]]; then
    export OPENAI_API_KEY="$DEEPSEEK_API_KEY"
  fi
fi

export OPENAI_BASE_URL="${OPENAI_BASE_URL:-https://api.deepseek.com}"
export ANSWER_MODEL="${ANSWER_MODEL:-deepseek-v4-pro}"
export ANSWER_FALLBACK_MODEL="${ANSWER_FALLBACK_MODEL:-}"
export ANSWER_USE_RAW_JSON="${ANSWER_USE_RAW_JSON:-1}"
export STRICT_LLM_MODE="${STRICT_LLM_MODE:-1}"
export ALLOW_DEGRADED_MODE="${ALLOW_DEGRADED_MODE:-0}"

export NEW_OS_LAB_ROOT="${NEW_OS_LAB_ROOT:-$PROJECT_DIR/../new-os-lab}"
export UPSTREAM_OS_REPO_ROOT="${UPSTREAM_OS_REPO_ROOT:-$PROJECT_DIR/../rCore-single-with-tests}"

export EMBEDDING_BACKEND="${EMBEDDING_BACKEND:-hashing}"
export EMBEDDING_MODEL="${EMBEDDING_MODEL:-hashing-bow-512}"
export HASHING_EMBEDDING_DIM="${HASHING_EMBEDDING_DIM:-512}"
export CHUNKING_STRATEGY="${CHUNKING_STRATEGY:-fixed}"
export ANSWER_PARENT_CONTEXT_CHARS="${ANSWER_PARENT_CONTEXT_CHARS:-2800}"
export ANSWER_TRACE_CHAR_BUDGET="${ANSWER_TRACE_CHAR_BUDGET:-420}"
export ANSWER_EVIDENCE_LIMIT="${ANSWER_EVIDENCE_LIMIT:-5}"
export ANSWER_EVIDENCE_SNIPPET_CHARS="${ANSWER_EVIDENCE_SNIPPET_CHARS:-240}"
export ANSWER_TIMEOUT_SECONDS="${ANSWER_TIMEOUT_SECONDS:-120}"
export ANSWER_MAX_RETRIES="${ANSWER_MAX_RETRIES:-2}"
export TOP_K="${TOP_K:-24}"
export RERANK_K="${RERANK_K:-8}"

if [[ "${DEMO_KEEP_PROXY:-0}" != "1" ]]; then
  for proxy_var in ALL_PROXY all_proxy; do
    proxy_value="${!proxy_var:-}"
    if [[ "$proxy_value" == socks://* || "$proxy_value" == socks4://* || "$proxy_value" == socks5://* ]]; then
      unset "$proxy_var"
    fi
  done
fi

if [[ $# -gt 0 ]]; then
  exec "$@"
fi

echo "DeepSeek demo environment is ready."
echo "model=$ANSWER_MODEL"
echo "base_url=$OPENAI_BASE_URL"
if [[ -n "${OPENAI_API_KEY:-}" ]]; then
  echo "api_key=set"
else
  echo "api_key=missing"
fi
