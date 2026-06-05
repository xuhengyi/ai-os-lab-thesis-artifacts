from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.assistant import TeachingAssistant
from src.catalog import AssetCatalog
from src.schemas import QueryIntentDecision, RetrievalPlan
from src.retriever import ParentDocument, RetrievedChunk
from src.session_store import SessionStore


def _make_chunk(chunk_id: str, *, asset_type: str = "workspace_code", text: str = "chunk") -> RetrievedChunk:
    return RetrievedChunk(
        asset_id=f"asset::{chunk_id}",
        asset_type=asset_type,
        source_id=f"asset::{chunk_id}",
        parent_id=f"parent::{chunk_id}",
        chunk_id=chunk_id,
        title=f"title::{chunk_id}",
        section="section",
        text=text,
        path=f"/tmp/{chunk_id}.rs",
        chapter_or_module="module",
        evidence_kind="code",
        symbol_names=["symbol_a"],
    )


def _make_parent(parent_id: str, *, asset_type: str = "workspace_code", path: str | None = None, text: str | None = None) -> ParentDocument:
    return ParentDocument(
        asset_id=f"asset::{parent_id}",
        asset_type=asset_type,
        source_id=f"asset::{parent_id}",
        parent_id=parent_id,
        title=f"title::{parent_id}",
        section="section",
        text=text or f"context::{parent_id}",
        path=path or f"/tmp/{parent_id}.rs",
        chapter_or_module="module",
        evidence_kind="code",
    )


def _make_plan(*, stage_filters: list[str] | None = None, experiment_filters: list[str] | None = None) -> RetrievalPlan:
    return RetrievalPlan(
        intent="impl_locate",
        learning_goal="implementation",
        original_query="portal mapping",
        canonical_query="portal mapping vmspace from_elf",
        plan_reason="test plan",
        top_k=8,
        rerank_k=4,
        recall_channels=["dense_spec", "dense_code", "bm25_all", "symbol_test_recall"],
        channel_weights={"dense_spec": 1.0, "dense_code": 1.0, "bm25_all": 1.0, "symbol_test_recall": 1.0},
        stage_filters=stage_filters or [],
        experiment_filters=experiment_filters or [],
        asset_type_filters=[],
        parent_limit=3,
        requires_llm_rerank=False,
    )


class _PassThroughReranker:
    def rerank(self, query, chunks, top_n, **kwargs):  # noqa: ANN001, D401
        return list(chunks)[:top_n]


class _RetryRetriever:
    def search_dense(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, asset_types
        if stages or experiments:
            return []
        return [_make_chunk("retry-hit")]

    def search_sparse(self, query, top_k=None, stages=None, experiments=None):
        del query, top_k
        return [] if (stages or experiments) else [_make_chunk("retry-sparse", asset_type="guide", text="guide")]

    def search_symbol_test(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, asset_types, stages, experiments
        return []

    def weighted_rrf(self, route_outputs, *, top_k, route_weights, rrf_k=None):
        del top_k, route_weights, rrf_k
        chunks: list[RetrievedChunk] = []
        for output in route_outputs:
            chunks.extend(output.get("hits", []))
        return chunks

    def apply_domain_boosts(self, query, chunks, **kwargs):
        del query, kwargs
        return chunks

    def get_parent_documents(self, chunks, limit_docs=None):
        del limit_docs
        return [_make_parent("retry-parent")] if chunks else []


class _ChannelFailureRetriever(_RetryRetriever):
    def search_dense(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, stages, experiments
        if asset_types == ["teaching_spec", "lab_spec", "guide", "rubric"]:
            raise RuntimeError("dense spec boom")
        return [_make_chunk("code-hit")]


class _RerankerFailureRetriever(_RetryRetriever):
    def search_dense(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, asset_types, stages, experiments
        return [_make_chunk("fused-hit")]

    def search_sparse(self, query, top_k=None, stages=None, experiments=None):
        del query, top_k, stages, experiments
        return []


class _SpecAnchorRetriever:
    def search_dense(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, stages, experiments
        if asset_types == ["teaching_spec", "lab_spec", "guide", "rubric"]:
            return [_make_chunk("spec-hit", asset_type="lab_spec", text="spec anchor")]
        return [_make_chunk("code-hit", asset_type="workspace_code", text="code anchor")]

    def search_sparse(self, query, top_k=None, stages=None, experiments=None):
        del query, top_k, stages, experiments
        return []

    def search_symbol_test(self, query, top_k=None, asset_types=None, stages=None, experiments=None):
        del query, top_k, asset_types, stages, experiments
        return []

    def weighted_rrf(self, route_outputs, *, top_k, route_weights, rrf_k=None):
        del top_k, route_weights, rrf_k
        chunks: list[RetrievedChunk] = []
        for output in route_outputs:
            chunks.extend(output.get("hits", []))
        return chunks

    def apply_domain_boosts(self, query, chunks, **kwargs):
        del query, kwargs
        return chunks

    def get_parent_documents(self, chunks, limit_docs=None):
        del limit_docs
        parents: list[ParentDocument] = []
        for chunk in chunks:
            suffix = "md" if chunk.asset_type == "lab_spec" else "rs"
            parents.append(
                _make_parent(
                    chunk.parent_id,
                    asset_type=chunk.asset_type,
                    path=f"/tmp/{chunk.parent_id}.{suffix}",
                    text=f"context::{chunk.parent_id}",
                )
            )
        return parents


class _FailingReranker:
    def rerank(self, query, chunks, top_n, **kwargs):  # noqa: ANN001, D401
        del query, chunks, top_n, kwargs
        raise RuntimeError("reranker boom")


class _CodeOnlyReranker:
    def rerank(self, query, chunks, top_n, **kwargs):  # noqa: ANN001, D401
        del query, top_n, kwargs
        return [chunk for chunk in chunks if chunk.asset_type == "workspace_code"]


class AssistantResilienceTests(unittest.TestCase):
    def _make_assistant(self) -> tuple[TeachingAssistant, tempfile.TemporaryDirectory[str]]:
        tempdir = tempfile.TemporaryDirectory()
        assistant = TeachingAssistant()
        assistant.store = SessionStore(Path(tempdir.name) / "sessions.sqlite3")
        assistant.memory_manager.store = assistant.store
        return assistant, tempdir

    def test_clarify_trace_marks_skip_retrieval(self) -> None:
        assistant, tempdir = self._make_assistant()
        self.addCleanup(tempdir.cleanup)

        assistant._ensure_index = lambda: AssetCatalog([])  # type: ignore[method-assign]
        assistant.intent_classifier.classify = lambda message: QueryIntentDecision(  # type: ignore[method-assign]
            intent="clarify_needed",
            learning_goal="unknown",
            reason=f"ambiguous::{message}",
        )

        session = assistant.create_session()
        turn = assistant.handle_message(session.session_id, "这个怎么改")

        self.assertEqual(turn.assistant_answer.route, "clarify")
        self.assertEqual(turn.retrieval_trace["retrieval_decision"]["action"], "skip")
        self.assertEqual(turn.retrieval_trace["selected_attempt"], 0)

    def test_relaxed_retry_can_win_attempt_selection(self) -> None:
        assistant, tempdir = self._make_assistant()
        self.addCleanup(tempdir.cleanup)

        assistant.retriever = _RetryRetriever()
        assistant.reranker = _PassThroughReranker()

        result = assistant._run_retrieval(_make_plan(stage_filters=["stage-a"], experiment_filters=["exp-a"]))

        self.assertEqual(result.trace["selected_attempt"], 2)
        self.assertEqual(result.trace["retrieval_decision"]["action"], "retrieve_after_retry")
        self.assertEqual(result.trace["plan"]["stage_filters"], [])
        self.assertIn("relaxed_retry", result.trace["recovery_actions"])

    def test_channel_failure_is_recorded_and_recovered(self) -> None:
        assistant, tempdir = self._make_assistant()
        self.addCleanup(tempdir.cleanup)

        assistant.retriever = _ChannelFailureRetriever()
        assistant.reranker = _PassThroughReranker()

        result = assistant._run_retrieval(_make_plan())

        self.assertTrue(result.chunks)
        statuses = result.trace["attempts"][0]["tool_statuses"]
        dense_spec = next(item for item in statuses if item["name"] == "dense_spec")
        self.assertEqual(dense_spec["status"], "failed")
        self.assertEqual(dense_spec["recovery_action"], "continue_without_channel")
        self.assertIn("continue_without_channel", result.trace["recovery_actions"])

    def test_reranker_failure_falls_back_to_fused_order(self) -> None:
        assistant, tempdir = self._make_assistant()
        self.addCleanup(tempdir.cleanup)

        assistant.retriever = _RerankerFailureRetriever()
        assistant.reranker = _FailingReranker()

        result = assistant._run_retrieval(_make_plan())

        self.assertTrue(result.chunks)
        statuses = result.trace["attempts"][0]["tool_statuses"]
        reranker = next(item for item in statuses if item["name"] == "reranker")
        self.assertEqual(reranker["status"], "failed")
        self.assertEqual(reranker["recovery_action"], "fallback_fused_order")
        self.assertIn("fallback_fused_order", result.trace["recovery_actions"])

    def test_impl_locate_preserves_spec_anchor_when_rerank_is_code_only(self) -> None:
        assistant, tempdir = self._make_assistant()
        self.addCleanup(tempdir.cleanup)

        assistant.retriever = _SpecAnchorRetriever()
        assistant.reranker = _CodeOnlyReranker()

        result = assistant._run_retrieval(_make_plan())

        self.assertTrue(any(chunk.asset_type == "lab_spec" for chunk in result.chunks))
        self.assertIn("preserve_spec_anchor", result.trace["recovery_actions"])


if __name__ == "__main__":
    unittest.main()
