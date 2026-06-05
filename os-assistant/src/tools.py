from __future__ import annotations

from typing import Any

from src.assistant import TeachingAssistant


_SPEC_ASSET_TYPES = {"teaching_spec", "lab_spec", "guide", "rubric", "external_doc"}
_CODE_ASSET_TYPES = {"workspace_code", "upstream_code", "test_case"}
_MAX_CONTEXT_ITEMS = 4
_MAX_CONTEXT_CHARS = 900


def _normalize_context_text(text: str) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned[:_MAX_CONTEXT_CHARS]


def _as_context_candidate(item: Any, *, source_kind: str) -> dict[str, str]:
    return {
        "asset_id": str(getattr(item, "asset_id", "")),
        "asset_type": str(getattr(item, "asset_type", "")),
        "path": str(getattr(item, "path", "")),
        "text": _normalize_context_text(str(getattr(item, "text", ""))),
        "source_kind": source_kind,
    }


def _unique_context_candidates(items: list[dict[str, str]]) -> list[dict[str, str]]:
    deduped: list[dict[str, str]] = []
    seen_keys: set[str] = set()
    for item in items:
        if not item["text"]:
            continue
        key = item["path"] or item["asset_id"] or item["text"][:80]
        if key in seen_keys:
            continue
        seen_keys.add(key)
        deduped.append(item)
    return deduped


def _curate_contexts(intent: str, parents: list[Any], chunks: list[Any]) -> list[str]:
    parent_candidates = _unique_context_candidates([_as_context_candidate(parent, source_kind="parent") for parent in parents])
    chunk_candidates = _unique_context_candidates([_as_context_candidate(chunk, source_kind="chunk") for chunk in chunks])
    all_candidates = _unique_context_candidates(parent_candidates + chunk_candidates)

    spec_chunk_candidates = [item for item in chunk_candidates if item["asset_type"] in _SPEC_ASSET_TYPES]
    spec_parent_candidates = [item for item in parent_candidates if item["asset_type"] in _SPEC_ASSET_TYPES]
    code_chunk_candidates = [item for item in chunk_candidates if item["asset_type"] in _CODE_ASSET_TYPES]
    code_parent_candidates = [item for item in parent_candidates if item["asset_type"] in _CODE_ASSET_TYPES]
    spec_candidates = [item for item in all_candidates if item["asset_type"] in _SPEC_ASSET_TYPES]
    code_candidates = [item for item in all_candidates if item["asset_type"] in _CODE_ASSET_TYPES]
    other_candidates = [item for item in all_candidates if item["asset_type"] not in _SPEC_ASSET_TYPES | _CODE_ASSET_TYPES]

    selected: list[dict[str, str]] = []

    def take(group: list[dict[str, str]], limit: int | None = None) -> None:
        count = 0
        for item in group:
            if item in selected:
                continue
            selected.append(item)
            count += 1
            if len(selected) >= _MAX_CONTEXT_ITEMS:
                return
            if limit is not None and count >= limit:
                return

    if intent in {"impl_locate", "bug_reason"}:
        take(spec_parent_candidates, 1)
        take(spec_chunk_candidates, 1)
        take(code_chunk_candidates, 2)
        take(code_parent_candidates, 1)
        take(code_candidates)
    elif intent in {"summary", "compare"}:
        take(spec_parent_candidates, 2)
        take(spec_chunk_candidates, 1)
        take(code_chunk_candidates, 1)
    else:
        take(spec_parent_candidates, 1)
        take(spec_chunk_candidates, 2)
        take(code_chunk_candidates, 1)
        take(spec_candidates, 1)
    take(other_candidates)
    take(all_candidates)
    return [item["text"] for item in selected[:_MAX_CONTEXT_ITEMS]]


def retrieve_tool(
    query: str,
    top_k: int = 24,
    rerank_k: int = 8,
    *,
    user_id: str | None = None,
    variant: str = "optimized",
    assistant: TeachingAssistant | None = None,
) -> dict:
    assistant = assistant or TeachingAssistant()
    preview = assistant.preview_retrieval(query, user_id=user_id, top_k=top_k, rerank_k=rerank_k, variant=variant)
    planner_decision = preview["planner_decision"]
    result = preview["result"]
    trace = preview["trace"]
    selected_plan = trace.get("plan", {}) if isinstance(trace, dict) else {}

    if result is None:
        return {
            "query": query,
            "intent": planner_decision.intent,
            "learning_goal": planner_decision.learning_goal,
            "rewritten_query": selected_plan.get("canonical_query", query),
            "retrieval_strategy": "planner_executor_adaptive_rrf",
            "strategy_reason": planner_decision.strategy_reason,
            "strategy_factors": planner_decision.strategy_factors,
            "retrieval_plan": selected_plan,
            "retrieval_decision": trace.get("retrieval_decision", {}),
            "memory_applied": [item.model_dump(mode="json") for item in planner_decision.memory_applied],
            "tool_policy_summary": {"mcp_mode": planner_decision.mcp_mode, "allowed_domains": planner_decision.mcp_domains},
            "attempts": trace.get("attempts", []),
            "recovery_actions": trace.get("recovery_actions", []),
            "tool_audits": trace.get("tool_audits", []),
            "retrieved": [],
            "reranked": [],
            "parent_contexts": [],
            "contexts": [],
            "top_k_ids": [],
            "rerank_ids": [],
            "parent_ids": [],
            "trace": trace,
        }

    contexts = _curate_contexts(planner_decision.intent, result.parents, result.chunks)
    return {
        "query": query,
        "intent": planner_decision.intent,
        "learning_goal": planner_decision.learning_goal,
        "rewritten_query": selected_plan.get("canonical_query", planner_decision.retrieval_plan.canonical_query if planner_decision.retrieval_plan else query),
        "retrieval_strategy": "planner_executor_adaptive_rrf",
        "strategy_reason": planner_decision.strategy_reason,
        "strategy_factors": planner_decision.strategy_factors,
        "retrieval_plan": selected_plan or (planner_decision.retrieval_plan.model_dump() if planner_decision.retrieval_plan else {}),
        "retrieval_decision": trace.get("retrieval_decision", {}),
        "memory_applied": [item.model_dump(mode="json") for item in planner_decision.memory_applied],
        "tool_policy_summary": {"mcp_mode": planner_decision.mcp_mode, "allowed_domains": planner_decision.mcp_domains},
        "attempts": trace.get("attempts", []),
        "recovery_actions": trace.get("recovery_actions", []),
        "tool_audits": trace.get("tool_audits", []),
        "retrieved": [chunk.model_dump() for chunk in result.chunks],
        "reranked": [chunk.model_dump() for chunk in result.chunks],
        "parent_contexts": [parent.model_dump() for parent in result.parents],
        "contexts": contexts,
        "top_k_ids": trace.get("fused_ids", []),
        "rerank_ids": trace.get("reranked_ids", []),
        "parent_ids": trace.get("parent_ids", []),
        "trace": trace,
    }


def summarize_tool(
    topic_or_doc: str,
    max_chunks: int = 10,
    *,
    user_id: str | None = None,
    variant: str = "optimized",
    assistant: TeachingAssistant | None = None,
) -> dict:
    return retrieve_tool(
        topic_or_doc,
        top_k=max_chunks,
        rerank_k=max_chunks,
        user_id=user_id,
        variant=variant,
        assistant=assistant,
    )
