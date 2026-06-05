from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.assistant import TeachingAssistant
from src.catalog import AssetCatalog
from src.schemas import QueryIntentDecision, SessionState, TeachingAnswer
from src.session_store import SessionStore


class _PassThroughRetriever:
    def search_dense(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, asset_types, stages, experiments
        return []

    def search_sparse(self, query, top_k=None, stages=None, experiments=None):
        del query, top_k, stages, experiments
        return []

    def search_symbol_test(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, asset_types, stages, experiments
        return []

    def weighted_rrf(self, route_outputs, *, top_k, route_weights, rrf_k=None):
        del route_outputs, top_k, route_weights, rrf_k
        return []

    def apply_domain_boosts(self, query, chunks, **kwargs):
        del query, kwargs
        return chunks

    def get_parent_documents(self, chunks, limit_docs=None):
        del chunks, limit_docs
        return []


class PersistenceSafetyTests(unittest.TestCase):
    def test_trace_serializer_handles_datetime_and_object(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            store = SessionStore(Path(tempdir) / "sessions.sqlite3")
            session = store.create_session()
            answer = TeachingAnswer(
                route="retrieve",
                direct_answer="结论。",
                concept_explanation="解释。",
                confidence="medium",
            )
            state = SessionState()

            turn = store.append_turn(
                session.session_id,
                user_message="test",
                answer=answer,
                state=state,
                trace={
                    "when": datetime(2026, 4, 10, tzinfo=timezone.utc),
                    "path": Path("/tmp/demo.rs"),
                    "opaque": object(),
                },
                tool_audits=[],
            )

            self.assertIn("when", turn.retrieval_trace)
            loaded = store.list_turns(session.session_id)[0]
            self.assertEqual(loaded.retrieval_trace["path"], "/tmp/demo.rs")
            self.assertIn("2026-04-10", loaded.retrieval_trace["when"])
            self.assertIsInstance(loaded.retrieval_trace["opaque"], str)

    def test_memory_failure_does_not_break_response(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            assistant = TeachingAssistant()
            assistant.store = SessionStore(Path(tempdir) / "sessions.sqlite3")
            assistant.memory_manager.store = assistant.store
            assistant._ensure_index = lambda: AssetCatalog([])  # type: ignore[method-assign]
            assistant.intent_classifier.classify = lambda message: QueryIntentDecision(  # type: ignore[method-assign]
                intent="concept_explain",
                learning_goal="concept",
                reason=f"heuristic::{message}",
            )
            assistant.memory_manager.persist_preferences = lambda **kwargs: (_ for _ in ()).throw(RuntimeError("memory boom"))  # type: ignore[method-assign]
            assistant.retriever = _PassThroughRetriever()

            session = assistant.create_session(user_id="student-memory")
            turn = assistant.handle_message(session.session_id, "以后回答简短一点")

            self.assertEqual(turn.retrieval_trace["retrieval_decision"]["action"], "skip")
            self.assertIn("write_error", turn.retrieval_trace["memory_trace"])
            self.assertIn("memory boom", turn.retrieval_trace["memory_trace"]["write_error"])


if __name__ == "__main__":
    unittest.main()
