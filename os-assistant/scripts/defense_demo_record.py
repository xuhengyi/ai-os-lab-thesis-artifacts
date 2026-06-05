from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.index_manager import index_status
from src.pipeline import run_pipeline_teaching
from src.tools import retrieve_tool


WIKI_MANIFEST = ROOT / "docs" / "course_wiki" / "generated" / "operating-systems" / "manifest.json"


def section(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def compact_paths(items: list[dict], limit: int = 5) -> None:
    for item in items[:limit]:
        print(f"- {item.get('asset_type', '?'):<14} {item.get('path', '')}")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def show_health() -> None:
    section("1. Runtime / index status")
    status = index_status()
    manifest = status.get("manifest") or {}
    print(f"index.ready={status.get('ready')} stale={status.get('stale')}")
    print(
        "index.size="
        f"{manifest.get('docs')} docs / {manifest.get('chunks')} chunks "
        f"embedding={manifest.get('embedding_backend')}"
    )

    if WIKI_MANIFEST.exists():
        wiki = load_json(WIKI_MANIFEST)
        print(
            "generated_wiki="
            f"{wiki.get('page_count')} pages / {wiki.get('lab_count')} labs / "
            f"{wiki.get('source_count')} source files"
        )
        print(f"wiki.path={wiki.get('output_dir')}")
    else:
        print("generated_wiki=missing")

    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=3) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        print(f"http.healthz=ok status_code={resp.status}")
        print(f"http.index.ready={payload.get('index', {}).get('ready')}")
    except Exception as exc:
        print(f"http.healthz=skipped ({exc})")


def show_retrieval_comparison() -> None:
    section("2. Baseline vs wiki-agent retrieval")
    questions = [
        "vmspace 里 from_elf 和 portal 分别做什么？",
        "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
    ]
    for question in questions:
        print(f"\nQuestion: {question}")
        for variant in ("baseline", "optimized"):
            result = retrieve_tool(question, top_k=18, rerank_k=6, variant=variant)
            print(f"\n[{variant}] intent={result['intent']} learning_goal={result['learning_goal']}")
            compact_paths(result["retrieved"])


def show_hint_only_answer() -> None:
    section("3. Assignment-safe hint-only answer")
    question = "concurrency-base-novice 里 waittid 目标线程没退出时为什么不能直接返回失败？只给提示。"
    print(f"Question: {question}")
    started = time.perf_counter()
    answer = run_pipeline_teaching(question, variant="optimized", user_id="defense-demo")
    elapsed = time.perf_counter() - started
    print(f"elapsed={elapsed:.1f}s")
    print(f"route={answer.route} answer_mode={answer.answer_mode} confidence={answer.confidence}")
    print(f"direct_answer={answer.direct_answer}")
    print(f"concept_explanation={answer.concept_explanation}")
    print(f"implementation_mapping_count={len(answer.implementation_mapping)}")
    print("evidence_paths=")
    for item in answer.evidence[:3]:
        print(f"- {item.asset_type:<14} {item.path}")
    print("next_steps=")
    for step in answer.next_steps[:3]:
        print(f"- {step}")


def show_normal_answer() -> None:
    section("4. Normal concept + lab guidance answer")
    question = "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？"
    print(f"Question: {question}")
    started = time.perf_counter()
    answer = run_pipeline_teaching(question, variant="optimized", user_id="defense-demo")
    elapsed = time.perf_counter() - started
    print(f"elapsed={elapsed:.1f}s")
    print(f"route={answer.route} answer_mode={answer.answer_mode} confidence={answer.confidence}")
    print(f"direct_answer={answer.direct_answer}")
    print(f"course_mapping={answer.course_mapping}")
    print("implementation_mapping=")
    for item in answer.implementation_mapping[:2]:
        print(f"- {item.path} symbols={', '.join(item.symbols[:4]) or 'none'}")
    print("validation_steps=")
    for step in answer.validation_steps[:4]:
        print(f"- {step}")


def main() -> None:
    print("OS-Assistant defense demo recording")
    print("This recording intentionally prints only status, retrieval paths, and teaching-answer summaries.")
    show_health()
    show_retrieval_comparison()
    show_hint_only_answer()
    show_normal_answer()
    section("5. Demo conclusion")
    print("Result: basic self-study assistant demo is ready if network/model latency is acceptable.")
    print("Fallback: use this recording plus retrieval comparison if live model generation is slow.")


if __name__ == "__main__":
    main()
