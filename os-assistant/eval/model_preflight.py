from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import get_settings
from src.generator import AnswerGenerator
from src.schemas import QueryIntentDecision, TeachingAnswer


def _raw_client():
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is missing")
    try:
        from openai import OpenAI

        return OpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url or None,
        )
    except Exception as exc:  # pragma: no cover - provider bootstrap
        raise RuntimeError(f"failed to initialize OpenAI-compatible client: {exc}") from exc


def _structured_client(raw_client):
    try:
        import instructor

        return instructor.from_openai(raw_client)
    except Exception as exc:  # pragma: no cover - provider bootstrap
        raise RuntimeError(f"failed to initialize structured-output client: {exc}") from exc


def _probe_intent(client, model: str) -> dict[str, str]:
    try:
        response = client.chat.completions.create(
            model=model,
            temperature=0,
            max_retries=1,
            response_model=QueryIntentDecision,
            messages=[
                {"role": "system", "content": "你是意图分类器。"},
                {"role": "user", "content": "vmspace-base-novice 的 from_elf 为什么必须补 portal 映射"},
            ],
        )
        if not response.intent:
            raise RuntimeError("empty intent")
        return {"role": "intent", "model": model, "status": "ok"}
    except Exception as exc:
        raise RuntimeError(f"intent model {model!r} failed structured preflight: {exc}") from exc


def _probe_rewrite(raw_client, model: str) -> dict[str, str]:
    try:
        response = raw_client.chat.completions.create(
            model=model,
            temperature=0,
            max_tokens=24,
            messages=[
                {"role": "system", "content": "只输出改写后的检索查询。"},
                {"role": "user", "content": "原问题：portal 为什么要映射"},
            ],
        )
        content = response.choices[0].message.content or ""
        if not content.strip():
            raise RuntimeError("empty rewrite response")
        return {"role": "rewrite", "model": model, "status": "ok"}
    except Exception as exc:
        raise RuntimeError(f"rewrite model {model!r} failed preflight: {exc}") from exc


def _probe_answer(raw_client, client, model: str) -> dict[str, str]:
    try:
        generator = AnswerGenerator()
        if generator._should_use_raw_json_answer():
            response = raw_client.chat.completions.create(
                model=model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "你是操作系统实验课程的教学助手。"
                            "只输出一个 JSON object，字段必须包含："
                            "route, direct_answer, concept_explanation, implementation_mapping, evidence, "
                            "common_misunderstandings, next_steps, confidence, needs_clarification, "
                            "clarification_question, session_actions。"
                            "route 只能是 retrieve、summarize、clarify。"
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            "问题：protected-control-base-novice 里为什么 syscall 分发必须从 a7 取 ID、从 a0..a5 收参数。\n"
                            "证据：generated/protected-control-base-novice/workspace/syscall/src/kernel.rs 中 "
                            "UserEnvCall 路径读取 a7 作为 syscall id，并从 a0..a5 收集参数。"
                        ),
                    },
                ],
                timeout=generator.settings.answer_timeout_seconds,
            )
            payload = generator._parse_json_object(response.choices[0].message.content or "{}")
            response = generator._coerce_teaching_answer_payload(payload, fallback_route="retrieve", chunks=[])
        else:
            response = client.chat.completions.create(
                model=model,
                temperature=0,
                max_retries=1,
                response_model=TeachingAnswer,
                messages=[
                    {"role": "system", "content": "Return a minimal valid TeachingAnswer for an OS teaching assistant."},
                    {"role": "user", "content": "解释 portal 为什么要映射。"},
                ],
            )
        if not response.route:
            raise RuntimeError("empty route")
        return {"role": "answer", "model": model, "status": "ok"}
    except Exception as exc:
        raise RuntimeError(f"answer model {model!r} failed preflight: {exc}") from exc


def _probe_llm_rerank(raw_client, model: str) -> dict[str, str]:
    try:
        response = raw_client.chat.completions.create(
            model=model,
            temperature=0,
            response_format={"type": "json_object"},
            max_tokens=64,
            messages=[
                {"role": "system", "content": "Return JSON only: {\"ordered_asset_ids\": [\"a\", \"b\"]}."},
                {"role": "user", "content": "Query: portal\nCandidates: [{\"asset_id\": \"a\"}, {\"asset_id\": \"b\"}]"},
            ],
        )
        content = response.choices[0].message.content or ""
        payload = json.loads(content)
        if not isinstance(payload.get("ordered_asset_ids"), list):
            raise RuntimeError("invalid rerank json")
        return {"role": "llm_rerank", "model": model, "status": "ok"}
    except Exception as exc:
        raise RuntimeError(f"llm_rerank model {model!r} failed preflight: {exc}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description="Preflight-check the exact LLM call shapes used by the current mainline eval path")
    parser.add_argument("--json", action="store_true", help="Print structured JSON instead of text")
    args = parser.parse_args()

    settings = get_settings()
    raw_client = _raw_client()
    structured_client = _structured_client(raw_client)

    results = [
        _probe_intent(structured_client, settings.intent_model),
        _probe_rewrite(raw_client, settings.rewrite_model),
        _probe_answer(raw_client, structured_client, settings.answer_model),
    ]
    if settings.enable_llm_rerank:
        results.append(_probe_llm_rerank(raw_client, settings.llm_rerank_model))

    if args.json:
        print(json.dumps({"results": results}, ensure_ascii=False, indent=2))
        return

    for item in results:
        print(f"{item['role']}: {item['model']} -> {item['status']}")


if __name__ == "__main__":
    main()
