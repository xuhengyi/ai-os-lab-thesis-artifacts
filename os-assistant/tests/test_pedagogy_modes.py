from __future__ import annotations

import unittest

from src.generator import AnswerGenerator
from src.retriever import RetrievedChunk
from src.schemas import ImplementationReference, SessionState, TeachingAnswer


def _chunk(*, experiment: str = "task-switch", stage: str = "stage3_task_switch") -> RetrievedChunk:
    return RetrievedChunk(
        asset_id="asset::sched",
        asset_type="workspace_code",
        source_id="asset::sched",
        parent_id="parent::sched",
        chunk_id="chunk::sched",
        title="sched_yield",
        section="section",
        text="fn sched_yield() { /* ... */ }",
        path="generated/task-switch/workspace/ch3/src/main.rs",
        chapter_or_module="ch3",
        evidence_kind="code",
        symbol_names=["sched_yield"],
        experiment=experiment,
        stage=stage,
        test_names=["task_switch_tests"],
    )


class PedagogyModeTests(unittest.TestCase):
    def test_hint_only_mode_removes_direct_code_drop(self) -> None:
        generator = AnswerGenerator()
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="先看 sched_yield 的状态推进。",
            concept_explanation="调度器要看到状态变化。",
            implementation_mapping=[
                ImplementationReference(
                    asset_id="asset::sched",
                    path="generated/task-switch/workspace/ch3/src/main.rs",
                    module="ch3",
                    symbols=["sched_yield"],
                    tests=["task_switch_tests"],
                    explanation="调度实现落点。",
                )
            ],
            confidence="medium",
        )
        state = SessionState(
            learning_goal="implementation",
            answer_mode="hint_only",
            current_artifact_kind="experiment",
            current_artifact_id="task-switch",
            current_stage="stage3_task_switch",
        )

        enriched = generator._enrich_student_answer(
            answer=answer,
            question="只给提示，不要直接告诉我怎么改",
            session_state=state,
            chunks=[_chunk()],
            retrieval_trace={},
        )

        self.assertEqual(enriched.answer_mode, "hint_only")
        self.assertEqual(enriched.implementation_mapping, [])
        self.assertTrue(enriched.next_steps)
        self.assertFalse(any("main.rs" in step or "实现" in step for step in enriched.next_steps))
        self.assertTrue(enriched.confidence_explanation)

    def test_learning_path_mode_injects_beginner_path(self) -> None:
        generator = AnswerGenerator()
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="先理解课程骨架。",
            concept_explanation="先学边界，再学控制流。",
            confidence="medium",
        )
        state = SessionState(
            learning_goal="concept",
            answer_mode="learning_path",
        )

        enriched = generator._enrich_student_answer(
            answer=answer,
            question="我完全不会操作系统，这门课应该怎么开始？",
            session_state=state,
            chunks=[],
            retrieval_trace={},
        )

        self.assertEqual(enriched.answer_mode, "learning_path")
        self.assertTrue(enriched.learning_path)
        self.assertEqual(enriched.implementation_mapping, [])
        self.assertIn("学习路径", enriched.summary)

    def test_practice_mode_adds_self_check_questions(self) -> None:
        generator = AnswerGenerator()
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="先想清楚 waittid 的同步语义。",
            concept_explanation="它不是一次性查询，而是同步协议的一部分。",
            confidence="medium",
        )
        state = SessionState(
            learning_goal="debug",
            answer_mode="practice",
            current_artifact_kind="experiment",
            current_artifact_id="concurrency",
            current_stage="stage8_concurrency",
        )

        enriched = generator._enrich_student_answer(
            answer=answer,
            question="给我几个自测题",
            session_state=state,
            chunks=[_chunk(experiment="concurrency", stage="stage8_concurrency")],
            retrieval_trace={},
        )

        self.assertEqual(enriched.answer_mode, "practice")
        self.assertTrue(enriched.practice_questions)
        self.assertIn("self-check", " ".join(enriched.next_steps).lower())


if __name__ == "__main__":
    unittest.main()
