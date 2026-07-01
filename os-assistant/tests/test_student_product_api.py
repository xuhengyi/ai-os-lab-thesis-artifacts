from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

import src.api as api_module
from src.catalog import AssetCatalog
from src.schemas import ContextInference, DocumentAsset, SessionState, TeachingAnswer
from src.session_store import SessionStore
from src.teacher_config import TeacherConfigStore


def _asset(
    *,
    asset_id: str,
    asset_type: str,
    evidence_kind: str,
    title: str,
    path: str,
    experiment: str = "",
    stage: str = "",
    summary: str = "",
    concept_atom_ids: list[str] | None = None,
) -> DocumentAsset:
    return DocumentAsset(
        asset_id=asset_id,
        asset_type=asset_type,  # type: ignore[arg-type]
        source_root="new_os_lab",
        stage=stage,
        experiment=experiment,
        concept_atom_ids=concept_atom_ids or [],
        chapter_or_module=stage or experiment,
        path=path,
        language="zh",
        symbol_names=[],
        test_names=[],
        visibility="student_visible",
        evidence_kind=evidence_kind,  # type: ignore[arg-type]
        title=title,
        summary=summary,
    )


class StudentProductApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.assistant = api_module.assistant
        self.original_store = self.assistant.store
        self.original_memory_store = self.assistant.memory_manager.store
        self.original_ensure_index = self.assistant._ensure_index
        self.original_prewarm = self.assistant.prewarm
        self.original_teacher_config = self.assistant.teacher_config
        self.original_handle_message = self.assistant.handle_message
        self.original_runtime_status = self.assistant.runtime_status

        self.assistant.store = SessionStore(Path(self.tempdir.name) / "sessions.sqlite3")
        self.assistant.memory_manager.store = self.assistant.store
        self.assistant.teacher_config = TeacherConfigStore(Path(self.tempdir.name) / "teacher_config.json")
        self.assistant.prewarm = lambda: {"attempted": True, "ok": True, "message": "stubbed"}  # type: ignore[assignment]
        self.assistant._ensure_index = lambda: AssetCatalog(  # type: ignore[method-assign]
            [
                _asset(
                    asset_id="lab::task-switch",
                    asset_type="lab_spec",
                    evidence_kind="spec",
                    title="任务切换实验说明",
                    path="labs/task-switch/spec.md",
                    experiment="task-switch",
                    stage="stage3_task_switch",
                    summary="解释调度切换、yield 与完成标准。",
                    concept_atom_ids=["sched", "yield"],
                ),
                _asset(
                    asset_id="code::task-switch",
                    asset_type="workspace_code",
                    evidence_kind="code",
                    title="任务切换代码",
                    path="generated/task-switch/workspace/ch3/src/main.rs",
                    experiment="task-switch",
                    stage="stage3_task_switch",
                ),
                _asset(
                    asset_id="lab::vmspace",
                    asset_type="lab_spec",
                    evidence_kind="spec",
                    title="地址空间实验说明",
                    path="labs/vmspace/spec.md",
                    experiment="vmspace",
                    stage="stage4_vmspace",
                    summary="解释 from_elf、portal 与地址空间抽象。",
                    concept_atom_ids=["from_elf", "portal"],
                ),
            ]
        )
        self.addCleanup(self._restore_assistant)
        self.client = TestClient(api_module.app)

    def _restore_assistant(self) -> None:
        self.assistant.store = self.original_store
        self.assistant.memory_manager.store = self.original_memory_store
        self.assistant._ensure_index = self.original_ensure_index  # type: ignore[method-assign]
        self.assistant.prewarm = self.original_prewarm  # type: ignore[assignment]
        self.assistant.teacher_config = self.original_teacher_config
        self.assistant.handle_message = self.original_handle_message  # type: ignore[method-assign]
        self.assistant.runtime_status = self.original_runtime_status  # type: ignore[method-assign]

    def test_root_serves_student_ui(self) -> None:
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("OS Assistant", response.text)
        self.assertIn("Evidence & Context", response.text)
        self.assertIn("Teaching Thread", response.text)
        self.assertIn("Teacher Dashboard", response.text)

    def test_instructor_dashboard_page_renders(self) -> None:
        response = self.client.get("/instructors")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Teaching Dashboard", response.text)
        self.assertIn("Question Types", response.text)

    def test_healthz_exposes_runtime_status(self) -> None:
        self.assistant.runtime_status = lambda: {  # type: ignore[assignment]
            "index": {"ready": True, "stale": False},
            "prewarm": {"attempted": True, "ok": True},
            "cache": {"retrieval_hits": 2, "answer_hits": 1},
            "models": {"answer_model": "stub-answer", "fallback_model": ""},
        }

        response = self.client.get("/healthz")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(payload["index"]["ready"])
        self.assertEqual(payload["cache"]["answer_hits"], 1)

    def test_catalog_endpoint_returns_labs_and_prompts(self) -> None:
        response = self.client.get("/v1/catalog/labs")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        experiments = [item["experiment"] for item in payload["labs"]]
        self.assertIn("task-switch", experiments)
        self.assertIn("vmspace", experiments)
        task_switch = next(item for item in payload["labs"] if item["experiment"] == "task-switch")
        self.assertTrue(task_switch["sample_prompts"])
        self.assertIn("stage3_task_switch", payload["stages"])

    def test_patch_session_context_persists_manual_override(self) -> None:
        created = self.client.post("/v1/sessions", json={})
        self.assertEqual(created.status_code, 200)
        session_id = created.json()["session_id"]

        patched = self.client.patch(
            f"/v1/sessions/{session_id}/context",
            json={
                "current_stage": "stage3_task_switch",
                "current_artifact_kind": "experiment",
                "current_artifact_id": "task-switch",
                "task_type": "debug",
                "answer_mode": "hint_only",
                "course_version": "spring-2026",
            },
        )

        self.assertEqual(patched.status_code, 200)
        payload = patched.json()
        self.assertEqual(payload["state"]["current_artifact_id"], "task-switch")
        self.assertEqual(payload["state"]["manual_task_type"], "debug")
        self.assertEqual(payload["state"]["manual_answer_mode"], "hint_only")
        self.assertEqual(payload["state"]["course_version"], "spring-2026")
        self.assertEqual(payload["state"]["context_source"], "manual")

    def test_message_endpoint_returns_turn_record(self) -> None:
        created = self.client.post("/v1/sessions", json={})
        self.assertEqual(created.status_code, 200)
        session_id = created.json()["session_id"]

        def _stub_handle_message(session_id_arg: str, message: str, variant: str = "optimized") -> object:
            self.assertEqual(session_id_arg, session_id)
            self.assertEqual(message, "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？")
            self.assertEqual(variant, "optimized")
            return {
                "turn_id": "turn-001",
                "session_id": session_id,
                "turn_index": 0,
                "user_message": message,
                "assistant_answer": {
                    "route": "retrieve",
                    "direct_answer": "先看调度事件，再看返回值。",
                    "concept_explanation": "这个问题需要同时看系统调用返回值和调度器状态转换。",
                    "summary": "不能只写回返回值，还要把 yield 语义传给调度器。",
                    "course_mapping": "这对应 task-switch 实验里的调度切换语义。",
                    "answer_mode": "debug_workflow",
                    "course_version": "teacher-2026",
                    "confidence": "medium",
                    "context_inference": {
                        "stage": "stage3_task_switch",
                        "experiment": "task-switch",
                        "artifact_kind": "experiment",
                        "artifact_id": "task-switch",
                        "task_type": "debug",
                        "source": "explicit",
                        "confidence": "high",
                        "rationale": "用户问题显式给出了实验和调试场景。",
                    },
                },
                "session_state_snapshot": {
                    "answer_mode": "debug_workflow",
                    "course_version": "teacher-2026",
                    "current_stage": "stage3_task_switch",
                    "current_artifact_kind": "experiment",
                    "current_artifact_id": "task-switch",
                    "context_source": "explicit",
                },
                "retrieval_trace": {"route": "retrieve"},
                "created_at": datetime.now(timezone.utc).isoformat(),
            }

        self.assistant.handle_message = _stub_handle_message  # type: ignore[assignment]

        response = self.client.post(
            f"/v1/sessions/{session_id}/messages",
            json={"message": "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["session_id"], session_id)
        self.assertEqual(payload["assistant_answer"]["answer_mode"], "debug_workflow")
        self.assertEqual(payload["assistant_answer"]["course_version"], "teacher-2026")
        self.assertEqual(payload["session_state_snapshot"]["current_artifact_id"], "task-switch")

    def test_instructor_config_can_roundtrip(self) -> None:
        initial = self.client.get("/v1/instructors/config")
        self.assertEqual(initial.status_code, 200)

        patched = self.client.patch(
            "/v1/instructors/config",
            json={
                "default_course_version": "teacher-2026",
                "default_answer_mode": "practice",
                "assignment_policy": "minimal_hint",
                "allow_external_docs": False,
            },
        )

        self.assertEqual(patched.status_code, 200)
        payload = patched.json()
        self.assertEqual(payload["default_course_version"], "teacher-2026")
        self.assertEqual(payload["default_answer_mode"], "practice")
        self.assertEqual(payload["assignment_policy"], "minimal_hint")
        self.assertFalse(payload["allow_external_docs"])

    def test_teacher_config_affects_new_session_defaults(self) -> None:
        self.client.patch(
            "/v1/instructors/config",
            json={
                "default_course_version": "teacher-2026",
                "default_answer_mode": "practice",
                "assignment_policy": "normal",
                "allow_external_docs": True,
            },
        )

        created = self.client.post("/v1/sessions", json={})

        self.assertEqual(created.status_code, 200)
        payload = created.json()
        self.assertEqual(payload["state"]["course_version"], "teacher-2026")
        self.assertEqual(payload["state"]["answer_mode"], "practice")

    def test_user_learning_profile_aggregates_sessions(self) -> None:
        session = self.assistant.create_session(user_id="student-42")
        state = SessionState(
            learning_goal="debug",
            answer_mode="practice",
            current_stage="stage3_task_switch",
            current_artifact_kind="experiment",
            current_artifact_id="task-switch",
            context_source="explicit",
        )
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="先检查调度状态推进。",
            concept_explanation="不能只看返回值，还要看调度路径。",
            summary="先检查调度状态推进。",
            course_mapping="问题落在 task-switch 实验。",
            answer_mode="practice",
            course_version="teacher-2026",
            practice_questions=[],
            misconceptions=["不要只看打印输出。"],
            common_misunderstandings=["不要只看打印输出。"],
            confidence="medium",
            context_inference=ContextInference(
                stage="stage3_task_switch",
                experiment="task-switch",
                artifact_kind="experiment",
                artifact_id="task-switch",
                task_type="debug",
                source="explicit",
                confidence="high",
                rationale="问题显式给出了实验范围。",
            ),
        )
        self.assistant.store.append_turn(
            session.session_id,
            user_message="yield 没切走",
            answer=answer,
            state=state,
            trace={"created_at": datetime.now(timezone.utc)},
            tool_audits=[],
        )

        response = self.client.get("/v1/users/student-42/profile")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["user_id"], "student-42")
        self.assertIn("task-switch", payload["visited_labs"])
        self.assertIn("practice", payload["recent_answer_modes"])

    def test_instructor_analytics_counts_confusion_and_degradation(self) -> None:
        session = self.assistant.store.create_session()
        state = SessionState(
            learning_goal="debug",
            current_stage="stage3_task_switch",
            current_artifact_kind="experiment",
            current_artifact_id="task-switch",
            context_source="explicit",
        )
        answer = TeachingAnswer(
            route="retrieve",
            direct_answer="先检查调度状态推进。",
            concept_explanation="不能只看返回值，还要看调度路径。",
            summary="先检查调度状态推进。",
            course_mapping="问题落在 task-switch 实验。",
            validation_steps=["对照 sched_yield 的相关测试。"],
            debug_checks=["确认调度器状态是否真的发生变化。"],
            misconceptions=["不要只看打印输出。"],
            common_misunderstandings=["不要只看打印输出。"],
            confidence="low",
            session_actions=["degraded_mode_answer"],
            context_inference=ContextInference(
                stage="stage3_task_switch",
                experiment="task-switch",
                artifact_kind="experiment",
                artifact_id="task-switch",
                task_type="debug",
                source="explicit",
                confidence="high",
                rationale="问题显式给出了实验范围。",
            ),
        )
        self.assistant.store.append_turn(
            session.session_id,
            user_message="yield 没切走",
            answer=answer,
            state=state,
            trace={"created_at": datetime.now(timezone.utc)},
            tool_audits=[],
        )

        response = self.client.get("/v1/instructors/analytics")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total_sessions"], 1)
        self.assertEqual(payload["total_turns"], 1)
        self.assertEqual(payload["question_types"][0]["label"], "debug")
        self.assertTrue(payload["question_clusters"])
        self.assertEqual(payload["labs_with_confusion"][0]["label"], "task-switch")
        self.assertEqual(payload["degradation_events"][0]["label"], "degraded_mode_answer")


if __name__ == "__main__":
    unittest.main()
