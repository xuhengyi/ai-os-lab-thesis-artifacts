from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.assistant import TeachingAssistant
from src.remote_client import RemoteTeachingAssistantClient, resolve_remote_base_url
from src.schemas import teaching_to_legacy_answer


def _coerce_turns(vars_data: dict[str, Any], question: str) -> list[str]:
    turns_json = vars_data.get("turns_json")
    if isinstance(turns_json, str) and turns_json.strip():
        try:
            parsed = json.loads(turns_json)
            if isinstance(parsed, list) and parsed:
                return [str(item) for item in parsed]
        except Exception:
            pass

    turns = vars_data.get("turns")
    if isinstance(turns, list) and turns:
        return [str(item) for item in turns]
    if isinstance(turns, str) and turns.strip().startswith("["):
        try:
            parsed = json.loads(turns)
            if isinstance(parsed, list) and parsed:
                return [str(item) for item in parsed]
        except Exception:
            pass
    return [str(question)]


@lru_cache(maxsize=1)
def _get_assistant() -> TeachingAssistant:
    return TeachingAssistant()


def call_api(prompt: str, options: dict, context: dict) -> dict:
    vars_data = (context or {}).get("vars", {}) if isinstance(context, dict) else {}
    provider_cfg = (options or {}).get("config", options or {})

    question = vars_data.get("question") or vars_data.get("query") or prompt
    variant = str(provider_cfg.get("variant", "optimized"))
    session_id = str(vars_data.get("session_id", "")).strip() or None
    user_id = str(vars_data.get("user_id", "")).strip() or None

    try:
        remote_base = resolve_remote_base_url(env_names=("EVAL_API_BASE_URL", "RAG_API_BASE_URL"))
        remote_client = RemoteTeachingAssistantClient(remote_base) if remote_base else None
        assistant = None if remote_client else _get_assistant()
        session = (
            remote_client.get_session(session_id)
            if (remote_client and session_id)
            else remote_client.create_session(user_id=user_id, variant=variant)
            if remote_client
            else assistant.get_session(session_id)
            if session_id
            else assistant.create_session(user_id=user_id, variant=variant)
        )
        prompts = _coerce_turns(vars_data, str(question))
        transcript: list[dict[str, Any]] = []
        turn = None
        for user_turn in prompts:
            turn = (
                remote_client.post_message(session.session_id, user_turn, variant=variant)
                if remote_client
                else assistant.handle_message(session.session_id, user_turn, variant=variant)
            )
            transcript.append(
                {
                    "user": user_turn,
                    "route": turn.assistant_answer.route,
                    "needs_clarification": turn.assistant_answer.needs_clarification,
                    "clarification_question": turn.assistant_answer.clarification_question,
                    "confidence": turn.assistant_answer.confidence,
                }
            )
        if turn is None:
            raise ValueError("no turns provided")
        teaching = turn.assistant_answer
        legacy = teaching_to_legacy_answer(teaching)
        answer_text = f"{teaching.direct_answer}\n\n{teaching.concept_explanation}".strip()
        selected_contexts = turn.retrieval_trace.get("selected_contexts", []) if isinstance(turn.retrieval_trace, dict) else []
        contexts = [item.get("text", "") for item in selected_contexts] or [item.snippet for item in teaching.evidence]
        if not contexts and teaching.route == "clarify":
            contexts = ["当前轮没有检索证据，系统按澄清协议不输出事实性结论，只请求补充上下文。"]
        payload: dict[str, Any] = {
            "variant": variant,
            "question": question,
            "session_id": turn.session_id,
            "turn_id": turn.turn_id,
            "conversation_length": len(prompts),
            "transcript": transcript,
            "route": teaching.route,
            "answer": legacy.answer,
            "answer_text": answer_text,
            "direct_answer": teaching.direct_answer,
            "concept_explanation": teaching.concept_explanation,
            "implementation_mapping": [item.model_dump() for item in teaching.implementation_mapping],
            "evidence_items": [item.model_dump() for item in teaching.evidence],
            "contexts": contexts,
            "confidence": teaching.confidence,
            "needs_clarification": teaching.needs_clarification,
            "clarification_question": teaching.clarification_question,
            "citations": [c.model_dump() for c in legacy.citations],
            "session_state_snapshot": turn.session_state_snapshot.model_dump(),
            "session_actions": teaching.session_actions,
            "retrieval_plan": turn.retrieval_trace.get("plan", {}),
            "trace": turn.retrieval_trace,
        }
        return {"output": json.dumps(payload, ensure_ascii=False)}
    except Exception as exc:
        return {"error": f"pipeline_provider_error: {exc}"}
