from __future__ import annotations

import unittest

from src.generator import AnswerGenerator
from src.retriever import RetrievedChunk
from src.schemas import ImplementationReference, SessionState, TeachingAnswer


class GeneratorMappingSummaryTests(unittest.TestCase):
    def test_attach_mapping_summary_for_code_anchored_question(self) -> None:
        generator = AnswerGenerator()
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="waittid 不能直接失败，因为目标线程可能还没退出。",
            concept_explanation="它需要先建立等待关系，再由退出路径负责唤醒。",
            implementation_mapping=[
                ImplementationReference(
                    asset_id="asset::waittid",
                    path="workspace/ch8/src/main.rs",
                    module="ch8",
                    symbols=["waittid"],
                    tests=["api_tests.rs"],
                    explanation="waittid 的实现落点。",
                )
            ],
            evidence=[],
            common_misunderstandings=[],
            next_steps=[],
            confidence="medium",
            session_actions=[],
        )
        state = SessionState(intent="impl_locate", learning_goal="implementation")

        updated = generator._attach_mapping_summary(
            answer=answer,
            question="concurrency-base-novice 里 waittid 为什么不能直接返回失败",
            session_state=state,
        )

        self.assertIn("workspace/ch8/src/main.rs", updated.concept_explanation)
        self.assertIn("waittid", updated.concept_explanation)

    def test_skip_mapping_summary_for_general_concept_question(self) -> None:
        generator = AnswerGenerator()
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="地址空间给每个进程提供独立视图。",
            concept_explanation="程序面对的是虚拟地址而不是直接面对物理内存。",
            implementation_mapping=[
                ImplementationReference(
                    asset_id="asset::memory",
                    path="workspace/ch6/src/main.rs",
                    module="ch6",
                    symbols=["MemorySet"],
                    tests=[],
                    explanation="地址空间实现落点。",
                )
            ],
            evidence=[],
            common_misunderstandings=[],
            next_steps=[],
            confidence="medium",
            session_actions=[],
        )
        state = SessionState(intent="concept_explain", learning_goal="concept")

        updated = generator._attach_mapping_summary(
            answer=answer,
            question="为什么每个进程都像拥有自己的内存世界",
            session_state=state,
        )

        self.assertNotIn("workspace/ch6/src/main.rs", updated.concept_explanation)

    def test_coerce_loose_json_payload_from_fast_model(self) -> None:
        generator = AnswerGenerator()
        chunks = [
            RetrievedChunk(
                asset_id="asset::main",
                asset_type="workspace_code",
                source_id="asset::main",
                parent_id="parent::main",
                chunk_id="chunk::main",
                title="main",
                section="section",
                text="fn sched_yield() {}",
                path="generated/task-switch-base-novice/workspace/ch3/src/main.rs",
                chapter_or_module="ch3",
                evidence_kind="code",
                symbol_names=["sched_yield"],
            )
        ]

        answer = generator._coerce_teaching_answer_payload(
            {
                "route": "clarify",
                "direct_answer": "SCHED_YIELD 不能只写回返回值。",
                "concept_explanation": "它必须推进调度状态。",
                "implementation_mapping": ["generated/task-switch-base-novice/workspace/ch3/src/main.rs"],
                "evidence": ["asset::main"],
                "confidence": "medium",
                "needs_clarification": False,
                "clarification_question": "",
            },
            fallback_route="retrieve",
            chunks=chunks,
        )

        self.assertEqual(answer.route, "retrieve")
        self.assertEqual(answer.implementation_mapping[0].path, chunks[0].path)
        self.assertEqual(answer.evidence[0].asset_id, "asset::main")


if __name__ == "__main__":
    unittest.main()
