from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
import json
import re
import sys
import time
from collections.abc import Callable
from typing import TypeVar

from src.assistant import TeachingAssistant
from src.errors import RAGError
from src.remote_client import RemoteTeachingAssistantClient, resolve_remote_base_url
from src.schemas import AnswerResponse, TeachingAnswer, teaching_to_legacy_answer

T = TypeVar("T")


def run_pipeline(
    question: str,
    variant: str = "optimized",
    ingest_if_empty: bool = False,
    *,
    session_id: str | None = None,
    api_base_url: str | None = None,
    user_id: str | None = None,
) -> AnswerResponse:
    del ingest_if_empty
    turn = _run_turn(question=question, session_id=session_id, api_base_url=api_base_url, user_id=user_id, variant=variant)
    return teaching_to_legacy_answer(turn.assistant_answer)


def run_pipeline_teaching(
    question: str,
    variant: str = "optimized",
    ingest_if_empty: bool = False,
    *,
    session_id: str | None = None,
    api_base_url: str | None = None,
    user_id: str | None = None,
) -> TeachingAnswer:
    del ingest_if_empty
    turn = _run_turn(question=question, session_id=session_id, api_base_url=api_base_url, user_id=user_id, variant=variant)
    return turn.assistant_answer


def _run_turn(
    question: str,
    *,
    session_id: str | None = None,
    api_base_url: str | None = None,
    user_id: str | None = None,
    variant: str = "optimized",
):
    remote_base = resolve_remote_base_url(api_base_url, env_names=("RAG_API_BASE_URL", "CLI_API_BASE_URL"))
    if remote_base:
        client = RemoteTeachingAssistantClient(remote_base)
        session = client.get_session(session_id) if session_id else client.create_session(user_id=user_id, variant=variant)
        return client.post_message(session.session_id, question, variant=variant)

    assistant = TeachingAssistant()
    session = assistant.get_session(session_id) if session_id else assistant.create_session(user_id=user_id, variant=variant)
    return assistant.handle_message(session.session_id, question, variant=variant)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Session-backed teaching assistant CLI")
    parser.add_argument("--question", type=str, help="User question")
    parser.add_argument("--interactive", action="store_true", help="Keep one assistant/session alive for multi-turn CLI chat")
    parser.add_argument("--session-id", type=str, help="Reuse an existing session")
    parser.add_argument("--user-id", type=str, help="Associate the session with a stable user id for cross-session preference memory")
    parser.add_argument("--api-base-url", type=str, help="Call an already-running local/remote API instead of loading models in this process")
    parser.add_argument(
        "--variant",
        type=str,
        default="optimized",
        choices=["baseline", "optimized"],
        help="Run the current mainline (`optimized`) or the stripped-down evaluation baseline (`baseline`).",
    )
    parser.add_argument("--json", action="store_true", help="Print output as legacy JSON")
    parser.add_argument("--teaching-json", action="store_true", help="Print the full teaching answer JSON")
    parser.add_argument("--no-progress", action="store_true", help="Do not print human-readable progress logs while waiting")
    return parser


def _print_legacy(result: AnswerResponse) -> None:
    print(f"route={result.route}")
    print(f"confidence={result.confidence}")
    print(f"answer={result.answer}")
    if result.citations:
        print("citations=")
        for c in result.citations:
            print(f"- {c.source_id}/{c.chunk_id}: {c.quote}")
    if result.needs_clarification:
        print(f"clarification_question={result.clarification_question}")


def _compact_list(items: list[str], limit: int = 4) -> list[str]:
    seen: set[str] = set()
    compacted: list[str] = []
    for item in items:
        cleaned = " ".join(str(item).split())
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        compacted.append(cleaned)
        if len(compacted) >= limit:
            break
    return compacted


def _strip_sentence_end(text: str) -> str:
    return re.sub(r"[。；;]+$", "", text.strip())


def _ensure_sentence(text: str) -> str:
    cleaned = _strip_sentence_end(text)
    if not cleaned:
        return ""
    if cleaned.endswith(("！", "？", "!", "?")):
        return cleaned
    return f"{cleaned}。"


def _join_fragments(items: list[str]) -> str:
    return "；".join(_strip_sentence_end(item) for item in items if _strip_sentence_end(item))


def format_teaching_natural(answer: TeachingAnswer) -> str:
    if answer.needs_clarification:
        question = answer.clarification_question or answer.direct_answer
        return f"我需要先确认一个问题：\n\n{question}"

    paragraphs: list[str] = []
    direct = answer.direct_answer.strip()
    concept = answer.concept_explanation.strip()
    if direct and concept and concept not in direct:
        paragraphs.append(f"{direct}\n\n{concept}")
    elif direct:
        paragraphs.append(direct)
    elif concept:
        paragraphs.append(concept)

    if concept and concept not in direct:
        opening = paragraphs[-1]
        if "老师" not in opening and "这门课" not in opening:
            paragraphs[-1] = opening

    course_mapping = _format_course_mapping(answer.course_mapping)
    answer_symbols = _extract_answer_symbols(answer)
    mapping_sentences: list[str] = []
    for item in _primary_implementation_mappings(answer):
        symbols = _compact_list(answer_symbols or item.symbols, limit=6)
        tests = _compact_list(item.tests, limit=3)
        details: list[str] = []
        if tests:
            details.append("相关测试可以看 " + "、".join(f"`{test}`" for test in tests))
        if item.explanation:
            details.append(item.explanation.strip())
        symbol_text = f"，重点符号是 {'、'.join(f'`{symbol}`' for symbol in symbols)}" if symbols else ""
        detail_text = _join_fragments(details)
        if detail_text:
            mapping_sentences.append(f"代码上先定位 `{item.path}`{symbol_text}，{detail_text}")
        else:
            mapping_sentences.append(f"代码上先定位 `{item.path}`{symbol_text}")
    location_parts: list[str] = []
    if course_mapping:
        location_parts.append(f"对应到课程资料，{_strip_sentence_end(course_mapping)}")
    if mapping_sentences:
        location_parts.append(_join_fragments(mapping_sentences[:3]))
    if location_parts:
        paragraphs.append(_ensure_sentence("。".join(_strip_sentence_end(part) for part in location_parts)))

    validation = _compact_list(answer.validation_steps, limit=5)
    debug_checks = _compact_list(answer.debug_checks, limit=6)
    check_sentences: list[str] = []
    if validation:
        check_sentences.append("验证时可以按这个顺序来：" + _join_fragments(validation))
    if debug_checks:
        check_sentences.append("如果现象不对，排查时先看：" + _join_fragments(debug_checks))
    if check_sentences:
        paragraphs.append(_ensure_sentence("。".join(_strip_sentence_end(part) for part in check_sentences)))

    misconceptions = _compact_list(answer.misconceptions or answer.common_misunderstandings, limit=3)
    if misconceptions:
        paragraphs.append(_ensure_sentence("这里最容易误解的是：" + _join_fragments(misconceptions)))

    evidence_paths = []
    for item in answer.evidence[:4]:
        prefix = "课程说明" if item.asset_type in {"guide", "teaching_spec", "lab_spec", "rubric"} else "代码证据"
        evidence_paths.append(f"{prefix} `{item.path}`")
    evidence_paths = _compact_list(evidence_paths, limit=4)
    if evidence_paths:
        paragraphs.append("溯源上，" + "；".join(evidence_paths) + "。")

    return "\n\n".join(paragraphs)


def _primary_implementation_mappings(answer: TeachingAnswer) -> list:
    seen_paths: set[str] = set()
    unique = []
    for item in answer.implementation_mapping:
        if item.path in seen_paths:
            continue
        seen_paths.add(item.path)
        unique.append(item)
    if not unique:
        return []
    preferred = [item for item in unique if "repair-" not in item.path and "fast_but_shallow" not in item.path]
    candidates = preferred or unique
    return candidates[:1]


def _extract_answer_symbols(answer: TeachingAnswer) -> list[str]:
    text = "\n".join(
        [
            answer.direct_answer,
            answer.concept_explanation,
            answer.course_mapping,
            "\n".join(answer.validation_steps),
            "\n".join(answer.debug_checks),
        ]
    )
    candidates: list[tuple[int, int, str]] = []
    for index, match in enumerate(re.findall(r"`([^`]+)`", text)):
        term = " ".join(match.split())
        if not term or "/" in term or len(term) > 80 or term in {"ret", "0", "1", "-1"}:
            continue
        score = 0
        if "::" in term:
            score += 5
        if "_" in term:
            score += 3
        if "(" in term or ")" in term:
            score += 3
        if any(ch.isupper() for ch in term):
            score += 2
        if re.fullmatch(r"a[0-7]|sepc|pc|satp", term):
            score += 2
        candidates.append((-score, index, term))

    ordered: list[str] = []
    for _score, _index, term in sorted(candidates):
        if any(term == existing or term in existing for existing in ordered):
            continue
        ordered.append(term)
        if len(ordered) >= 8:
            break
    return ordered


def _format_course_mapping(course_mapping: str) -> str:
    raw = course_mapping.strip()
    if not raw:
        return ""
    if raw.startswith("{") and raw.endswith("}"):
        try:
            payload = ast.literal_eval(raw)
        except (SyntaxError, ValueError):
            payload = None
        if isinstance(payload, dict):
            parts: list[str] = []
            experiment = str(payload.get("experiment") or "").strip()
            stage = str(payload.get("stage") or "").strip()
            module = str(payload.get("module") or "").strip()
            concept = payload.get("concept")
            if experiment:
                parts.append(f"实验 `{experiment}`")
            if stage:
                parts.append(f"阶段 `{stage}`")
            if module:
                parts.append(f"模块 `{module}`")
            if isinstance(concept, list):
                concepts = _compact_list([str(item) for item in concept], limit=5)
                if concepts:
                    parts.append("关联知识点：" + "、".join(concepts))
            elif concept:
                parts.append(f"关联知识点：{concept}")
            if parts:
                return "；".join(parts) + "。"
    return raw


def _print_teaching_natural(answer: TeachingAnswer) -> None:
    print(format_teaching_natural(answer))


_format_teaching_natural = format_teaching_natural


def _progress_enabled(*, teaching_json: bool, legacy_json: bool, no_progress: bool) -> bool:
    return not no_progress and not teaching_json and not legacy_json


def _run_with_progress(action: Callable[[], T], *, enabled: bool) -> T:
    if not enabled:
        return action()

    milestones = [
        (0.0, "正在理解问题，并识别实验/阶段锚点..."),
        (3.0, "正在检索课程讲义、实验代码和测试文件..."),
        (10.0, "正在整理证据，准备生成一段可直接讲给学生听的回答..."),
        (20.0, "DeepSeek 还在生成，首次响应可能需要几十秒；这里不会打印内部 JSON。"),
        (40.0, "仍在等待模型返回，已保留检索到的课程上下文。"),
        (70.0, "生成时间偏长，但请求仍在进行；可以继续等待最终讲解。"),
    ]
    started = time.monotonic()
    next_log = 0
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(action)
        while True:
            elapsed = time.monotonic() - started
            while next_log < len(milestones) and elapsed >= milestones[next_log][0]:
                print(f"[demo] {milestones[next_log][1]}", file=sys.stderr, flush=True)
                next_log += 1
            try:
                return future.result(timeout=0.5)
            except FutureTimeoutError:
                continue


def _run_interactive(
    teaching_json: bool,
    legacy_json: bool,
    no_progress: bool,
    *,
    api_base_url: str | None = None,
    session_id: str | None = None,
    user_id: str | None = None,
    variant: str = "optimized",
) -> None:
    remote_base = resolve_remote_base_url(api_base_url, env_names=("RAG_API_BASE_URL", "CLI_API_BASE_URL"))
    if remote_base:
        client = RemoteTeachingAssistantClient(remote_base)
        session = client.get_session(session_id) if session_id else client.create_session(user_id=user_id, variant=variant)
        sender = lambda message: client.post_message(session.session_id, message, variant=variant)
    else:
        assistant = TeachingAssistant()
        session = assistant.get_session(session_id) if session_id else assistant.create_session(user_id=user_id, variant=variant)
        sender = lambda message: assistant.handle_message(session.session_id, message, variant=variant)

    print(f"session_id={session.session_id}")
    print("interactive=true")
    print("输入空行或 /exit 退出。")

    while True:
        try:
            question = input("you> ").strip()
        except EOFError:
            print()
            break
        if not question or question in {"/exit", "exit", "quit"}:
            break

        turn = _run_with_progress(
            lambda: sender(question),
            enabled=_progress_enabled(
                teaching_json=teaching_json,
                legacy_json=legacy_json,
                no_progress=no_progress,
            ),
        )
        teaching = turn.assistant_answer
        if teaching_json:
            print(teaching.model_dump_json(indent=2, exclude_none=True))
            continue

        if legacy_json:
            legacy = teaching_to_legacy_answer(teaching)
            print(legacy.model_dump_json(indent=2, ensure_ascii=False))
            continue

        _print_teaching_natural(teaching)


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    if args.interactive:
        try:
            _run_interactive(
                teaching_json=args.teaching_json,
                legacy_json=args.json,
                no_progress=args.no_progress,
                api_base_url=args.api_base_url,
                session_id=args.session_id,
                user_id=args.user_id,
                variant=args.variant,
            )
            return
        except RAGError as exc:
            payload = {"error": type(exc).__name__, "message": str(exc)}
            if args.json or args.teaching_json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                print(f"error={type(exc).__name__}: {exc}", file=sys.stderr)
            raise SystemExit(2) from exc

    if not args.question:
        parser.error("--question is required")

    try:
        if args.teaching_json:
            result = run_pipeline_teaching(
                question=args.question,
                variant=args.variant,
                session_id=args.session_id,
                api_base_url=args.api_base_url,
                user_id=args.user_id,
            )
            print(result.model_dump_json(indent=2, exclude_none=True))
            return

        teaching = _run_with_progress(
            lambda: run_pipeline_teaching(
                question=args.question,
                variant=args.variant,
                session_id=args.session_id,
                api_base_url=args.api_base_url,
                user_id=args.user_id,
            ),
            enabled=_progress_enabled(
                teaching_json=args.teaching_json,
                legacy_json=args.json,
                no_progress=args.no_progress,
            ),
        )
        if args.json:
            result = teaching_to_legacy_answer(teaching)
            print(result.model_dump_json(indent=2, ensure_ascii=False))
            return

        _print_teaching_natural(teaching)
    except RAGError as exc:
        if args.json or args.teaching_json:
            print(json.dumps({"error": type(exc).__name__, "message": str(exc)}, ensure_ascii=False, indent=2))
        else:
            print(f"error={type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
