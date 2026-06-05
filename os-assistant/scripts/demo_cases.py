from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.assistant import TeachingAssistant
from src.pipeline import run_pipeline_teaching


DEMO_QUESTIONS = [
    "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值",
    "vmspace 里 from_elf 和 portal 分别在做什么？",
    "这门课里 syscall 分发为什么必须从 a7 取系统调用号？",
    "concurrency-base-novice 里 waittid 为什么不能直接返回失败？",
]


def print_retrieval(limit: int) -> None:
    assistant = TeachingAssistant()
    for question in DEMO_QUESTIONS[:limit]:
        preview = assistant.preview_retrieval(question)
        result = preview["result"]
        print(f"\n## {question}")
        if result is None:
            print("route=clarify")
            continue
        print(f"intent={preview['planner_decision'].intent}")
        print(f"actions={preview['trace'].get('recovery_actions', [])}")
        for idx, chunk in enumerate(result.chunks[:8], start=1):
            print(f"{idx}. {chunk.asset_type} | {chunk.experiment or '-'} | {chunk.path}")


def print_answers(limit: int) -> None:
    for question in DEMO_QUESTIONS[:limit]:
        answer = run_pipeline_teaching(question, user_id="demo-runbook")
        print(f"\n## {question}")
        print(f"summary: {answer.summary}")
        print(f"direct: {answer.direct_answer}")
        print(f"concept: {answer.concept_explanation}")
        if answer.implementation_mapping:
            print("implementation:")
            for item in answer.implementation_mapping[:2]:
                symbols = ", ".join(item.symbols[:3]) or "-"
                tests = ", ".join(item.tests[:2]) or "-"
                print(f"- {item.path} | symbols={symbols} | tests={tests}")
        if answer.validation_steps:
            print("validation:")
            for step in answer.validation_steps[:3]:
                print(f"- {step}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OS-Assistant demo cases.")
    parser.add_argument("--answers", action="store_true", help="Call the LLM and print final teaching answers.")
    parser.add_argument("--limit", type=int, default=len(DEMO_QUESTIONS), help="Number of demo questions to run.")
    args = parser.parse_args()

    limit = max(1, min(args.limit, len(DEMO_QUESTIONS)))
    if args.answers:
        print_answers(limit)
    else:
        print_retrieval(limit)


if __name__ == "__main__":
    main()
