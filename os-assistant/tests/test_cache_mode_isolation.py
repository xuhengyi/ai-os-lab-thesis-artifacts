from __future__ import annotations

import unittest

from src.assistant import RetrievalResult, TeachingAssistant, resolve_assistant_profile
from src.retriever import ParentDocument, RetrievedChunk
from src.schemas import SessionState


def _chunk() -> RetrievedChunk:
    return RetrievedChunk(
        asset_id="asset::sched",
        asset_type="workspace_code",
        source_id="asset::sched",
        parent_id="parent::sched",
        chunk_id="chunk::sched",
        title="sched_yield",
        section="section",
        text="fn sched_yield() {}",
        path="generated/task-switch/workspace/ch3/src/main.rs",
        chapter_or_module="ch3",
        evidence_kind="code",
        symbol_names=["sched_yield"],
        experiment="task-switch",
        stage="stage3_task_switch",
    )


def _parent() -> ParentDocument:
    return ParentDocument(
        asset_id="asset::sched",
        asset_type="workspace_code",
        source_id="asset::sched",
        parent_id="parent::sched",
        title="sched_yield",
        section="section",
        text="context",
        path="generated/task-switch/workspace/ch3/src/main.rs",
        chapter_or_module="ch3",
        evidence_kind="code",
        experiment="task-switch",
        stage="stage3_task_switch",
    )


class CacheModeIsolationTests(unittest.TestCase):
    def test_answer_cache_key_differs_by_answer_mode(self) -> None:
        assistant = TeachingAssistant()
        result = RetrievalResult(
            chunks=[_chunk()],
            parents=[_parent()],
            trace={},
            selected_context_source="local_rag",
        )
        default_state = SessionState(answer_mode="default", course_version="student-os-assistant-2026.04")
        hint_state = SessionState(answer_mode="hint_only", course_version="student-os-assistant-2026.04")

        default_key = assistant._answer_cache_key(
            question="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
            route="retrieve",
            session_state=default_state,
            result=result,
            profile=resolve_assistant_profile("optimized"),
        )
        hint_key = assistant._answer_cache_key(
            question="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
            route="retrieve",
            session_state=hint_state,
            result=result,
            profile=resolve_assistant_profile("optimized"),
        )

        self.assertNotEqual(default_key, hint_key)

    def test_answer_cache_key_differs_by_course_version(self) -> None:
        assistant = TeachingAssistant()
        result = RetrievalResult(
            chunks=[_chunk()],
            parents=[_parent()],
            trace={},
            selected_context_source="local_rag",
        )
        spring_state = SessionState(answer_mode="default", course_version="spring-2026")
        fall_state = SessionState(answer_mode="default", course_version="fall-2026")

        spring_key = assistant._answer_cache_key(
            question="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
            route="retrieve",
            session_state=spring_state,
            result=result,
            profile=resolve_assistant_profile("optimized"),
        )
        fall_key = assistant._answer_cache_key(
            question="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
            route="retrieve",
            session_state=fall_state,
            result=result,
            profile=resolve_assistant_profile("optimized"),
        )

        self.assertNotEqual(spring_key, fall_key)


if __name__ == "__main__":
    unittest.main()
