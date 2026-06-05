from __future__ import annotations

import unittest
from types import SimpleNamespace

from src.retriever import ParentDocument, RetrievedChunk
from src.tools import retrieve_tool


def _chunk(chunk_id: str, *, asset_type: str, text: str, path: str) -> RetrievedChunk:
    return RetrievedChunk(
        asset_id=f"asset::{chunk_id}",
        asset_type=asset_type,
        source_id=f"asset::{chunk_id}",
        parent_id=f"parent::{chunk_id}",
        chunk_id=chunk_id,
        title=f"title::{chunk_id}",
        section="section",
        text=text,
        path=path,
        chapter_or_module="module",
        evidence_kind="code",
        symbol_names=[],
    )


def _parent(parent_id: str, *, asset_type: str, text: str, path: str) -> ParentDocument:
    return ParentDocument(
        asset_id=f"asset::{parent_id}",
        asset_type=asset_type,
        source_id=f"asset::{parent_id}",
        parent_id=parent_id,
        title=f"title::{parent_id}",
        section="section",
        text=text,
        path=path,
        chapter_or_module="module",
        evidence_kind="code",
    )


class _FakeAssistant:
    def __init__(self, intent: str, parents: list[ParentDocument], chunks: list[RetrievedChunk]) -> None:
        self.intent = intent
        self.parents = parents
        self.chunks = chunks

    def preview_retrieval(self, query, user_id=None, top_k=24, rerank_k=8, variant="optimized"):  # noqa: ANN001
        del query, user_id, top_k, rerank_k, variant
        planner = SimpleNamespace(
            intent=self.intent,
            learning_goal="implementation" if self.intent == "impl_locate" else "concept",
            strategy_reason="test",
            strategy_factors=[],
            memory_applied=[],
            mcp_mode="disabled",
            mcp_domains=[],
            retrieval_plan=SimpleNamespace(canonical_query="canonical"),
        )
        result = SimpleNamespace(parents=self.parents, chunks=self.chunks)
        trace = {
            "plan": {"canonical_query": "canonical"},
            "retrieval_decision": {"action": "retrieve"},
            "attempts": [],
            "recovery_actions": [],
            "tool_audits": [],
            "fused_ids": [chunk.chunk_id for chunk in self.chunks],
            "reranked_ids": [chunk.chunk_id for chunk in self.chunks],
            "parent_ids": [parent.parent_id for parent in self.parents],
        }
        return {"planner_decision": planner, "result": result, "trace": trace}


class RetrieveToolContextTests(unittest.TestCase):
    def test_impl_locate_contexts_keep_spec_and_code(self) -> None:
        assistant = _FakeAssistant(
            "impl_locate",
            parents=[
                _parent("code-parent", asset_type="workspace_code", text="fn waittid() { wakeup }", path="/tmp/user.rs"),
            ],
            chunks=[
                _chunk("code-chunk", asset_type="workspace_code", text="fn waittid() { wakeup }", path="/tmp/user.rs"),
                _chunk("spec-chunk", asset_type="lab_spec", text="waittid should block until target exits", path="/tmp/spec.md"),
            ],
        )

        result = retrieve_tool("waittid 的阻塞与唤醒语义应该去看哪里", assistant=assistant)

        self.assertGreaterEqual(len(result["contexts"]), 2)
        joined = "\n".join(result["contexts"])
        self.assertIn("waittid should block until target exits", joined)
        self.assertIn("fn waittid()", joined)

    def test_concept_contexts_prefer_spec_before_code(self) -> None:
        assistant = _FakeAssistant(
            "concept_explain",
            parents=[
                _parent("guide-parent", asset_type="guide", text="portal 是用户态和内核态之间的跳板页", path="/tmp/guide.md"),
                _parent("code-parent", asset_type="workspace_code", text="map(PORTAL_VPN)", path="/tmp/main.rs"),
            ],
            chunks=[
                _chunk("spec-chunk", asset_type="lab_spec", text="portal mapping is required for minimal execution", path="/tmp/spec.md"),
                _chunk("code-chunk", asset_type="workspace_code", text="map(PORTAL_VPN)", path="/tmp/main.rs"),
            ],
        )

        result = retrieve_tool("portal 映射为什么是最小执行环境的一部分", assistant=assistant)

        self.assertTrue(result["contexts"])
        self.assertIn("portal", result["contexts"][0].lower())
        self.assertNotEqual(result["contexts"][0], "map(PORTAL_VPN)")


if __name__ == "__main__":
    unittest.main()
