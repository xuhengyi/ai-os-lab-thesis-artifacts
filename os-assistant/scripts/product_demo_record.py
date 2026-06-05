from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from dataclasses import asdict, dataclass
from datetime import datetime
import json
import re
import sys
import time
from pathlib import Path
from typing import Callable, TypeVar

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.pipeline import (
    _extract_answer_symbols,
    _format_course_mapping,
    _strip_sentence_end,
    format_teaching_natural,
    run_pipeline_teaching,
)
from src.schemas import TeachingAnswer


T = TypeVar("T")


@dataclass
class DemoEvent:
    role: str
    text: str
    at_seconds: float


DEMO_QUESTIONS = [
    (
        "实验提示模式",
        "concurrency-base-novice 里 waittid 目标线程没退出时为什么不能直接返回失败？只给提示。",
    ),
    (
        "知识点讲解模式",
        "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
    ),
]

PROGRESS_LINES = [
    (0.0, "我先识别你问的是哪一个实验和知识点。"),
    (3.0, "正在查课程 wiki、实验说明、代码锚点和测试线索。"),
    (9.0, "我会把检索到的材料整理成一段能直接听懂的讲解。"),
    (20.0, "模型还在生成，我会继续保留课程上下文，只把整理后的结论给你。"),
    (40.0, "仍在等待回答完成；我会继续整理课程上下文并保持回答聚焦。"),
]


def append_event(events: list[DemoEvent], started: float, role: str, text: str) -> None:
    events.append(DemoEvent(role=role, text=text, at_seconds=round(time.perf_counter() - started, 2)))


def print_block(role: str, text: str) -> None:
    if role == "user":
        prefix = "你"
    elif role == "progress":
        prefix = "助手"
    elif role == "assistant":
        prefix = "助手"
    else:
        prefix = "系统"
    print(f"\n{prefix}：{text}", flush=True)


def run_with_product_progress(
    action: Callable[[], T],
    *,
    events: list[DemoEvent],
    started: float,
) -> T:
    next_line = 0
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(action)
        while True:
            elapsed = time.perf_counter() - started
            while next_line < len(PROGRESS_LINES) and elapsed >= PROGRESS_LINES[next_line][0]:
                line = PROGRESS_LINES[next_line][1]
                append_event(events, started, "progress", line)
                print_block("progress", line)
                next_line += 1
            try:
                return future.result(timeout=0.5)
            except FutureTimeoutError:
                continue


DOMAIN_TERMS = [
    "死锁",
    "互斥",
    "持有并等待",
    "不可抢占",
    "循环等待",
    "资源",
    "锁",
    "信号量",
    "进程",
    "线程",
    "调度",
    "SCHED_YIELD",
    "yield",
    "waittid",
    "syscall",
    "sepc",
    "ecall",
    "a0",
    "a7",
    "portal",
    "虚拟地址",
    "地址空间",
    "from_elf",
    "ELF",
    "trap",
]

GENERIC_VALIDATION_MARKERS = [
    "再把这个概念映射到当前实验",
    "确认你知道它落在哪里",
    "当前实验中的一个具体文件或函数",
]


def product_answer(answer: TeachingAnswer, *, question: str = "") -> str:
    # Keep the demo output product-like: no internal fields, no raw JSON, no route/confidence labels.
    if answer.answer_mode == "hint_only":
        text = format_teaching_natural(answer).strip()
        return text.replace("溯源上，", "我参考的材料主要是：")

    paragraphs: list[str] = []
    if answer.direct_answer.strip():
        paragraphs.append(answer.direct_answer.strip())

    concept = _product_concept_summary(answer.concept_explanation, direct_answer=answer.direct_answer)
    if concept and concept not in "\n".join(paragraphs):
        paragraphs.append(concept)

    mapping = _format_product_course_mapping(answer.course_mapping)
    map_bits: list[str] = []
    if mapping:
        map_bits.append(f"放回这门课里看，{_strip_sentence_end(mapping)}")
    if answer.implementation_mapping:
        item = answer.implementation_mapping[0]
        symbols = _extract_answer_symbols(answer)[:3] or item.symbols[:3]
        symbol_text = "、".join(f"`{symbol}`" for symbol in symbols)
        suffix = f"，先理解 {symbol_text} 这几个点" if symbol_text else ""
        map_bits.append(f"代码不用一上来就改，先定位到 `{item.path}`{suffix}")
    if map_bits:
        paragraphs.append("；".join(map_bits) + "。")

    validation = _filter_product_items(answer.validation_steps, question=question, answer=answer, limit=3, drop_generic=True)
    if validation:
        heading = "你可以按这几步自查：" if len(validation) > 1 else "你可以这样自查："
        paragraphs.append(heading + "\n" + "\n".join(f"{idx}. {step}。" for idx, step in enumerate(validation, start=1)))

    misconceptions = _filter_product_items(
        answer.misconceptions or answer.common_misunderstandings,
        question=question,
        answer=answer,
        limit=2,
        drop_generic=False,
    )
    if misconceptions:
        paragraphs.append("最容易踩的坑是：" + "；".join(misconceptions) + "。")

    evidence = []
    for item in answer.evidence[:2]:
        label = "课程说明" if item.asset_type in {"guide", "teaching_spec", "lab_spec", "rubric"} else "代码证据"
        evidence.append(f"{label} `{item.path}`")
    if evidence:
        paragraphs.append("我参考的材料主要是：" + "；".join(evidence) + "。")

    return "\n\n".join(paragraphs).strip()


def _first_sentences(text: str, *, limit: int) -> str:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return ""
    parts = [part.strip() for part in re_split_sentences(cleaned) if part.strip()]
    return " ".join(parts[:limit]).strip()


def _product_concept_summary(text: str, *, direct_answer: str) -> str:
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return ""
    direct = " ".join((direct_answer or "").split())
    # Product mode should never show a half-cut numbered list. If the direct
    # answer already gives the conclusion, skip enumerated concept prose instead
    # of risking an incomplete "以下四个/三点" paragraph.
    if direct and re.search(r"(?:^|\s)[1-4][.)、]", cleaned):
        return ""
    return _first_sentences(cleaned, limit=2)


def re_split_sentences(text: str) -> list[str]:
    return re.split(r"(?<=[。！？!?])\s+|(?<=\.)\s+(?=[A-Z])", text)


def _format_product_course_mapping(course_mapping: str) -> str:
    raw = (course_mapping or "").strip()
    if not raw:
        return ""
    parsed = _parse_mapping_literal(raw)
    if isinstance(parsed, dict):
        parts: list[str] = []
        experiments = _mapping_list(parsed.get("experiments") or parsed.get("experiment"))
        stages = _mapping_list(parsed.get("stages") or parsed.get("stage"))
        modules = _mapping_list(parsed.get("modules") or parsed.get("module"))
        concepts = _mapping_list(parsed.get("knowledge_points") or parsed.get("concepts") or parsed.get("concept"))
        specs = str(parsed.get("specs") or parsed.get("spec") or "").strip()
        if experiments:
            parts.append("实验 " + "、".join(f"`{item}`" for item in experiments[:4]))
        if stages:
            parts.append("阶段 " + "、".join(f"`{item}`" for item in stages[:3]))
        if modules:
            parts.append("模块 " + "、".join(f"`{item}`" for item in modules[:3]))
        if concepts:
            parts.append("关联知识点：" + "、".join(concepts[:6]))
        if specs and not parts:
            parts.append(specs)
        elif specs and len(specs) <= 80:
            parts.append(specs)
        return "；".join(parts) + "。" if parts else ""
    formatted = _format_course_mapping(raw)
    if formatted.startswith("{") or formatted.startswith("["):
        return ""
    return formatted


def _parse_mapping_literal(raw: str) -> object | None:
    if not ((raw.startswith("{") and raw.endswith("}")) or (raw.startswith("[") and raw.endswith("]"))):
        return None
    try:
        return ast.literal_eval(raw)
    except (SyntaxError, ValueError):
        return None


def _mapping_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, (list, tuple, set)):
        items = [str(item) for item in value]
    else:
        items = [str(value)]
    return [item.strip() for item in items if item and item.strip()]


def _filter_product_items(
    items: list[str],
    *,
    question: str,
    answer: TeachingAnswer,
    limit: int,
    drop_generic: bool,
) -> list[str]:
    cleaned_items = [_strip_sentence_end(" ".join(item.split())) for item in items if item and item.strip()]
    if drop_generic:
        cleaned_items = [
            item for item in cleaned_items if not any(marker in item for marker in GENERIC_VALIDATION_MARKERS)
        ]

    question_terms = _topic_terms(question)
    if question_terms:
        relevant = [item for item in cleaned_items if _contains_topic(item, question_terms)]
        if relevant:
            return _unique(relevant, limit)
        if len(cleaned_items) > 1:
            return []

    answer_terms = _topic_terms(
        "\n".join(
            [
                answer.direct_answer,
                answer.concept_explanation,
                answer.course_mapping,
                " ".join(_extract_answer_symbols(answer)),
            ]
        )
    )
    relevant = [item for item in cleaned_items if not answer_terms or _contains_topic(item, answer_terms)]
    return _unique(relevant, limit)


def _topic_terms(text: str) -> set[str]:
    lowered = (text or "").lower()
    terms: set[str] = set()
    for term in DOMAIN_TERMS:
        if term.lower() in lowered:
            terms.add(term.lower())
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_]{1,}|a[0-7]", text or ""):
        terms.add(token.lower())
    return {term for term in terms if len(term) >= 2 or term in {"a0", "a7"}}


def _contains_topic(text: str, terms: set[str]) -> bool:
    lowered = text.lower()
    return any(term in lowered for term in terms)


def _unique(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
        if len(result) >= limit:
            break
    return result


def run_demo(*, events_output: Path | None = None, limit: int | None = None) -> list[DemoEvent]:
    events: list[DemoEvent] = []
    started = time.perf_counter()
    header = "已连接操作系统课程知识库。下面演示的是学生侧体验：只显示进度和自然语言回答。"
    append_event(events, started, "system", header)
    print("OS-Assistant 自学助手演示", flush=True)
    print(header, flush=True)

    questions = DEMO_QUESTIONS[: limit or len(DEMO_QUESTIONS)]
    for title, question in questions:
        scenario = f"{title}"
        append_event(events, started, "system", scenario)
        print(f"\n--- {scenario} ---", flush=True)
        append_event(events, started, "user", question)
        print_block("user", question)
        answer = run_with_product_progress(
            lambda q=question: run_pipeline_teaching(q, variant="optimized", user_id="product-demo"),
            events=events,
            started=started,
        )
        final_text = product_answer(answer, question=question)
        append_event(events, started, "assistant", final_text)
        print_block("assistant", final_text)

    footer = "演示结束：学生看到的是自然语言讲解；检索和证据整理都在后台完成。"
    append_event(events, started, "system", footer)
    print(f"\n{footer}", flush=True)

    if events_output:
        events_output.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "title": "OS-Assistant product-style demo",
            "events": [asdict(event) for event in events],
        }
        events_output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Record a product-style OS-Assistant demo transcript.")
    parser.add_argument("--events-output", type=Path, default=None, help="Optional JSON events file for video rendering.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of demo questions.")
    args = parser.parse_args()
    run_demo(events_output=args.events_output, limit=args.limit)


if __name__ == "__main__":
    main()
