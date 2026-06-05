from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "eval"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

from src.assistant import TeachingAssistant
from src.config import get_settings
from src.remote_client import RemoteTeachingAssistantClient, resolve_remote_base_url
from src.tools import retrieve_tool
from source_aliases import accepted_sources


def _to_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return default


@lru_cache(maxsize=1)
def _get_assistant() -> TeachingAssistant:
    return TeachingAssistant()


def call_api(prompt: str, options: dict, context: dict) -> dict:
    settings = get_settings()
    vars_data = (context or {}).get("vars", {}) if isinstance(context, dict) else {}
    provider_cfg = (options or {}).get("config", options or {})

    question = vars_data.get("question") or vars_data.get("query") or prompt
    expected_source = str(vars_data.get("expected_source", ""))
    variant = str(provider_cfg.get("variant", "optimized"))
    user_id = str(vars_data.get("user_id", "")).strip() or None
    top_k = _to_int(provider_cfg.get("top_k", settings.top_k), settings.top_k)
    rerank_k = _to_int(provider_cfg.get("rerank_k", settings.rerank_k), settings.rerank_k)

    try:
        remote_base = resolve_remote_base_url(env_names=("EVAL_API_BASE_URL", "RAG_API_BASE_URL"))
        if remote_base:
            client = RemoteTeachingAssistantClient(remote_base)
            result = client.retrieve(str(question), top_k=top_k, rerank_k=rerank_k, user_id=user_id, variant=variant)
            trace = result.get("trace", {}) if isinstance(result, dict) else {}
            payload = {
                "variant": variant,
                "question": question,
                "accepted_source_prefixes": accepted_sources(expected_source),
                "rewritten_query": result.get("rewritten_query", question),
                "retrieved_chunk_ids": result.get("top_k_ids", []),
                "reranked_chunk_ids": result.get("rerank_ids", []),
                "contexts": result.get("contexts", []),
                "retrieval_plan": result.get("retrieval_plan", {}),
                "trace": trace,
            }
        else:
            result = retrieve_tool(
                question,
                top_k=top_k,
                rerank_k=rerank_k,
                user_id=user_id,
                variant=variant,
                assistant=_get_assistant(),
            )
            payload = {
                "variant": variant,
                "question": question,
                "accepted_source_prefixes": accepted_sources(expected_source),
                "rewritten_query": result.get("rewritten_query", question),
                "retrieved_chunk_ids": result.get("top_k_ids", []),
                "reranked_chunk_ids": result.get("rerank_ids", []),
                "contexts": result.get("contexts", []),
                "retrieval_plan": result.get("retrieval_plan", {}),
                "trace": result.get("trace", {}),
            }

        return {"output": json.dumps(payload, ensure_ascii=False)}
    except Exception as exc:
        return {"error": f"retrieval_provider_error: {exc}"}
