from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import logging
import re
import time

from src.catalog import AssetCatalog, get_catalog
from src.cache import TTLCache
from src.errors import ConfigurationError
from src.generator import AnswerGenerator
from src.index_manager import ensure_index_ready, index_status
from src.intent import QueryIntentClassifier
from src.mcp_tools import MCPToolRunner, ToolPolicyEngine
from src.memory import MemoryManager
from src.pedagogy import COURSE_VERSION, is_beginner_question, wants_hint_only, wants_practice_mode
from src.retriever import ParentDocument, RetrievedChunk, Retriever
from src.reranker import Reranker
from src.rewriter import QueryRewriter
from src.schemas import (
    AnalyticsBucket,
    CatalogLabItem,
    CatalogLabsResponse,
    ClarifyState,
    ExecutionOutcome,
    InstructorAnalyticsResponse,
    MemoryTrace,
    PlannerDecision,
    PlanRevisionDecision,
    RetrievalAttemptTrace,
    RetrievalDecision,
    RetrievalPlan,
    SessionContextPatchRequest,
    SessionRecord,
    SessionState,
    TeachingAnswer,
    TeacherConfigPayload,
    ToolAuditRecord,
    ToolExecutionTrace,
    TurnRecord,
    UserLearningProfile,
    UserPreferenceMemory,
)
from src.session_store import SessionStore
from src.teacher_config import TeacherConfigStore

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    chunks: list[RetrievedChunk]
    parents: list[ParentDocument]
    trace: dict
    insufficient_evidence: bool = False
    recovery_actions: list[str] = field(default_factory=list)
    selected_attempt: int = 1
    used_chunk_context_fallback: bool = False
    tool_audits: list[ToolAuditRecord] = field(default_factory=list)
    selected_context_source: str = "none"
    attempt_trace: RetrievalAttemptTrace | None = None


@dataclass
class RetrievalAttemptResult:
    attempt_trace: RetrievalAttemptTrace
    route_outputs: list[dict]
    fused: list[RetrievedChunk]
    reranked: list[RetrievedChunk]
    parents: list[ParentDocument]
    recovery_actions: list[str] = field(default_factory=list)
    used_chunk_context_fallback: bool = False
    had_recovery: bool = False


@dataclass(frozen=True)
class AssistantProfile:
    name: str = "optimized"
    enable_memory: bool = True
    enable_memory_write: bool = True
    enable_preference_shortcut: bool = True
    enable_revision: bool = True
    enable_mcp: bool = True
    enable_query_rewrite: bool = True
    enable_multi_channel_retrieval: bool = True
    enable_reranker: bool = True
    enable_spec_anchor: bool = True
    force_plain_rag_route: bool = False


def resolve_assistant_profile(variant: str | None) -> AssistantProfile:
    normalized = (variant or "optimized").strip().lower()
    if normalized == "baseline":
        return AssistantProfile(
            name="baseline",
            enable_memory=False,
            enable_memory_write=False,
            enable_preference_shortcut=False,
            enable_revision=False,
            enable_mcp=False,
            enable_query_rewrite=False,
            enable_multi_channel_retrieval=False,
            enable_reranker=False,
            enable_spec_anchor=False,
            force_plain_rag_route=True,
        )
    return AssistantProfile(name="optimized")


EXPERIMENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "protected-control": ("userenvcall", "ecall", "syscall 分发", "a7", "a0..a5", "a0 到 a5"),
    "task-switch": ("sched_yield", "task switch", "任务切换", "调度", "yield"),
    "vmspace": ("from_elf", "portal", "elf", "用户地址空间", "页表", "satp"),
    "procflow": ("stdin", "console_getchar", "shell", "waitpid", "exec", "fork"),
    "concurrency": ("waittid", "condvar", "mutex", "semaphore", "线程同步", "阻塞唤醒"),
    "boot-runtime": ("trapframe", "trap return", "boot", "runtime", "__trap_handler", "hello, world", "正常退出"),
}

LAB_SAMPLE_PROMPTS: dict[str, tuple[str, ...]] = {
    "boot-runtime": (
        "boot-runtime 里 trapframe 和 trap return 分别负责什么？",
        "boot-runtime-base-novice 里为什么需要保存完整现场？",
        "我已经打印出 Hello, world! 了，但程序没有正常退出，先查哪里？",
    ),
    "protected-control": (
        "这门课里 syscall 分发为什么必须从 a7 取系统调用号？",
        "protected-control-base-novice 里 a0..a5 的参数是怎么传进内核的？",
        "ecall 进入内核后，先看哪几个文件和函数？",
    ),
    "task-switch": (
        "task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？",
        "调度切换前后，哪些状态必须同时更新？",
        "我调用 yield 以后能打印，但任务没有切走，按什么顺序排查？",
    ),
    "vmspace": (
        "线程和进程本质区别是什么？请结合这门课讲。",
        "vmspace 里 from_elf 和 portal 分别在做什么？",
        "为什么每个进程都像拥有自己的内存世界？",
    ),
    "procflow": (
        "procflow 里 fork / exec / waitpid 在这门课中怎么串起来？",
        "我输出 Hello, world! 了，但程序没有正常退出。",
        "stdin EOF 处理不对时，先看哪条测试链路？",
    ),
    "concurrency": (
        "concurrency-base-novice 里 waittid 为什么不能直接返回失败？",
        "互斥锁、条件变量、信号量在这门课里分别解决什么问题？",
        "线程退出后没唤醒等待者，最可能漏了哪几步？",
    ),
}


class PlannerAgent:
    def __init__(self, host: "TeachingAssistant") -> None:
        self.host = host

    def plan(
        self,
        message: str,
        session: SessionRecord,
        catalog: AssetCatalog,
        *,
        profile: AssistantProfile | None = None,
    ) -> tuple[SessionState, PlannerDecision]:
        profile = profile or resolve_assistant_profile("optimized")
        if profile.force_plain_rag_route:
            return self._plan_plain_rag(message, session, catalog, profile=profile)
        decision = self.host.intent_classifier.classify(message)
        next_state = session.state.model_copy(deep=True)
        next_state.intent = decision.intent
        next_state.learning_goal = decision.learning_goal
        next_state.latest_query = message
        next_state.active_user_id = session.user_id or ""
        next_state.course_version = session.state.course_version or COURSE_VERSION

        manual_context_active = session.state.context_source == "manual"
        if session.state.manual_task_type != "unknown":
            next_state.learning_goal = session.state.manual_task_type
            next_state.intent = self.host._intent_for_learning_goal(
                session.state.manual_task_type,
                fallback=next_state.intent,
            )
            next_state.context_source = "manual"
        next_state.answer_mode = self.host._select_answer_mode(message, next_state)  # type: ignore[assignment]

        recalled = self.host.memory_manager.load_active_preferences(session.user_id) if profile.enable_memory else []
        pending_writes = (
            self.host.memory_manager.extract_preferences(message, user_id=session.user_id)
            if profile.enable_memory_write
            else []
        )
        preference_only = profile.enable_preference_shortcut and self.host.memory_manager.is_preference_only(message, pending_writes)
        next_state.active_preferences = self.host.memory_manager.merge_preferences(recalled, pending_writes)

        scope = self.host._resolve_scope(message, catalog, intent=decision.intent)
        if manual_context_active and scope["context_source"] != "explicit":
            next_state.current_stage = session.state.current_stage
            next_state.current_artifact_kind = session.state.current_artifact_kind
            next_state.current_artifact_id = session.state.current_artifact_id
            next_state.context_source = "manual"
        else:
            if scope["stage"]:
                next_state.current_stage = scope["stage"]
            if scope["artifact_kind"]:
                next_state.current_artifact_kind = scope["artifact_kind"]
            if scope["artifact_id"]:
                next_state.current_artifact_id = scope["artifact_id"]
            if scope["context_source"] != "none":
                next_state.context_source = scope["context_source"]
            elif next_state.current_artifact_id or next_state.current_stage:
                next_state.context_source = "session"

        memory_trace = self.host.memory_manager.build_memory_trace(
            user_id=session.user_id,
            recalled=recalled,
            pending_writes=pending_writes,
            preference_only_update=preference_only,
        )

        if not preference_only:
            clarify = self.host._maybe_clarify(message, decision.intent, next_state, catalog)
        else:
            clarify = None

        if clarify is not None:
            retrieval_decision = RetrievalDecision(
                action="skip",
                reason=clarify.reason or "问题缺少关键上下文，当前先不执行检索。",
                selected_attempt=0,
            )
            planner_decision = PlannerDecision(
                route="clarify",
                intent=next_state.intent,
                learning_goal=next_state.learning_goal,
                reason=clarify.reason or decision.reason,
                retrieval_decision=retrieval_decision,
                strategy_reason="当前缺少关键上下文，先停在澄清分支而不是盲目检索。",
                strategy_factors=self._strategy_factors(next_state, recalled) + [f"profile:{profile.name}"],
                memory_applied=recalled,
                memory_trace=memory_trace,
                mcp_mode="disabled",
                clarify_state=clarify,
                selected_context_source="none",
            )
            return next_state, planner_decision

        if preference_only:
            retrieval_decision = RetrievalDecision(
                action="skip",
                reason="用户这轮只是在更新回答偏好，不需要检索。",
                selected_attempt=0,
            )
            planner_decision = PlannerDecision(
                route="retrieve",
                intent=next_state.intent,
                learning_goal=next_state.learning_goal,
                reason="explicit_preference_update",
                retrieval_decision=retrieval_decision,
                strategy_reason="检测到显式偏好更新，本轮直接写记忆并跳过检索。",
                strategy_factors=self._strategy_factors(next_state, recalled) + [f"profile:{profile.name}", "preference_update_only"],
                memory_applied=recalled,
                memory_trace=memory_trace,
                mcp_mode="disabled",
                preference_update_only=True,
                selected_context_source="none",
            )
            return next_state, planner_decision

        plan = self.host._build_plan(message, next_state, profile=profile)
        mcp_mode = self._select_mcp_mode(message, next_state, profile=profile)
        strategy_reason = plan.plan_reason
        if next_state.active_preferences:
            strategy_reason = f"{strategy_reason} 当前还应用了用户偏好约束。"

        planner_decision = PlannerDecision(
            route="summarize" if next_state.intent == "summary" else "retrieve",
            intent=next_state.intent,
            learning_goal=next_state.learning_goal,
            reason=decision.reason,
            retrieval_decision=RetrievalDecision(
                action="retrieve",
                reason="问题具备足够上下文，先执行本地检索。",
                selected_attempt=1,
            ),
            retrieval_plan=plan,
            strategy_reason=strategy_reason,
            strategy_factors=self._strategy_factors(next_state, recalled) + [f"profile:{profile.name}"],
            memory_applied=recalled,
            memory_trace=memory_trace,
            mcp_mode=mcp_mode,
            mcp_domains=list(self.host.tool_policy.settings.mcp_allowed_domains),
            selected_context_source="none",
        )
        return next_state, planner_decision

    def _plan_plain_rag(
        self,
        message: str,
        session: SessionRecord,
        catalog: AssetCatalog,
        *,
        profile: AssistantProfile,
    ) -> tuple[SessionState, PlannerDecision]:
        del catalog
        decision = self.host.intent_classifier._heuristic(message)
        next_state = session.state.model_copy(deep=True)
        next_state.intent = decision.intent
        next_state.learning_goal = decision.learning_goal
        next_state.latest_query = message
        next_state.active_user_id = session.user_id or ""
        next_state.active_preferences = {}
        next_state.course_version = session.state.course_version or COURSE_VERSION
        if session.state.manual_task_type != "unknown":
            next_state.learning_goal = session.state.manual_task_type
            next_state.intent = self.host._intent_for_learning_goal(session.state.manual_task_type, fallback=next_state.intent)
            next_state.context_source = "manual"
        next_state.answer_mode = self.host._select_answer_mode(message, next_state)  # type: ignore[assignment]

        plan = self.host._build_plan(message, next_state, profile=profile)
        planner_decision = PlannerDecision(
            route="summarize" if next_state.intent == "summary" else "retrieve",
            intent=next_state.intent,
            learning_goal=next_state.learning_goal,
            reason="plain_rag_baseline",
            retrieval_decision=RetrievalDecision(
                action="retrieve",
                reason="baseline uses a plain single-route local RAG retrieval path.",
                selected_attempt=1,
            ),
            retrieval_plan=plan,
            strategy_reason="Baseline is intentionally reduced to ordinary single-route dense retrieval without rewrite, fusion, rerank, memory, revision, or MCP.",
            strategy_factors=[f"profile:{profile.name}", "single_route_dense_rag"],
            memory_applied=[],
            memory_trace=MemoryTrace(active_user_id=session.user_id or "", extraction_reason="baseline_plain_rag"),
            mcp_mode="disabled",
            selected_context_source="none",
        )
        return next_state, planner_decision

    def revise(
        self,
        planner_decision: PlannerDecision,
        execution: RetrievalResult,
        *,
        profile: AssistantProfile | None = None,
    ) -> PlanRevisionDecision:
        profile = profile or resolve_assistant_profile("optimized")
        if not profile.enable_revision:
            return PlanRevisionDecision()
        if planner_decision.retrieval_plan is None or execution.attempt_trace is None:
            return PlanRevisionDecision()
        should_retry = self.host._should_retry_retrieval(execution.attempt_trace)
        tool_block_or_timeout = any(
            audit.status in {"blocked", "timeout", "failed"} and audit.tool_name in {"docs_search", "page_fetch"}
            for audit in execution.tool_audits
        )
        if not should_retry and not tool_block_or_timeout:
            return PlanRevisionDecision()

        updated_plan = self.host._build_relaxed_retry_plan(planner_decision.retrieval_plan)
        updated_mcp_mode = planner_decision.mcp_mode
        reason_parts = []
        if should_retry:
            reason_parts.append("初次本地证据偏弱")
        if tool_block_or_timeout:
            reason_parts.append("外部工具被阻断或超时")
        if (
            updated_mcp_mode == "local_only"
            and profile.enable_mcp
            and self.host.tool_policy.settings.mcp_enabled
            and self.host.teacher_config.load().allow_external_docs
        ):
            updated_mcp_mode = "local_plus_mcp"
            reason_parts.append("放宽后允许补外部只读文档")
        reason = "，".join(reason_parts) or "执行重规划"
        return PlanRevisionDecision(
            applied=True,
            reason=reason,
            updated_plan=updated_plan,
            updated_mcp_mode=updated_mcp_mode,
        )

    def _select_mcp_mode(self, message: str, state: SessionState, *, profile: AssistantProfile) -> str:
        if not profile.enable_mcp or not self.host.tool_policy.settings.mcp_enabled:
            return "disabled"
        if not self.host.teacher_config.load().allow_external_docs:
            return "disabled"
        lowered = message.lower()
        external_hints = ("官方文档", "docs", "rust", "python", "fastapi", "pydantic", "官网", "最新")
        if any(token in lowered or token in message for token in external_hints):
            return "local_plus_mcp"
        if not state.current_artifact_id and state.intent in {"concept_explain", "compare", "summary"}:
            return "local_only"
        return "local_only"

    @staticmethod
    def _strategy_factors(state: SessionState, recalled: list[UserPreferenceMemory]) -> list[str]:
        factors = [
            f"intent:{state.intent}",
            f"learning_goal:{state.learning_goal}",
        ]
        if state.current_stage:
            factors.append(f"stage:{state.current_stage}")
        if state.current_artifact_id:
            factors.append(f"artifact:{state.current_artifact_id}")
        for item in recalled:
            factors.append(f"memory:{item.key}={item.value}")
        return factors


class ExecutorAgent:
    def __init__(self, host: "TeachingAssistant") -> None:
        self.host = host

    def execute(
        self,
        planner_decision: PlannerDecision,
        *,
        attempt: int,
        profile: AssistantProfile | None = None,
    ) -> RetrievalResult:
        profile = profile or resolve_assistant_profile("optimized")
        if planner_decision.retrieval_plan is None:
            return RetrievalResult(chunks=[], parents=[], trace={}, selected_attempt=attempt)

        local_attempt = self.host._execute_retrieval_attempt(
            planner_decision.retrieval_plan,
            "planner_primary" if attempt == 1 else "planner_revision",
            attempt=attempt,
            profile=profile,
        )
        chunks = list(local_attempt.reranked)
        parents = list(local_attempt.parents)
        recovery_actions = list(local_attempt.recovery_actions)
        tool_audits: list[ToolAuditRecord] = []
        selected_context_source = "local_rag" if chunks or parents else "none"

        external_chunks: list[RetrievedChunk] = []
        external_parents: list[ParentDocument] = []
        if profile.enable_mcp and planner_decision.mcp_mode == "local_plus_mcp":
            ext_chunks, ext_parents, ext_audits, ext_recovery = self._run_mcp_enrichment(
                planner_decision,
                local_attempt,
                attempt=attempt,
            )
            external_chunks.extend(ext_chunks)
            external_parents.extend(ext_parents)
            tool_audits.extend(ext_audits)
            recovery_actions.extend(ext_recovery)
            if ext_chunks or ext_parents:
                selected_context_source = "hybrid_context" if (chunks or parents) else "mcp_search"

        chunks.extend(external_chunks)
        parents.extend(external_parents)
        recovery_actions = self.host._unique_preserving_order(recovery_actions)
        trace = {
            "plan": planner_decision.retrieval_plan.model_dump(),
            "attempt": local_attempt.attempt_trace.model_dump(),
            "selected_context_source": selected_context_source,
            "mcp_mode": planner_decision.mcp_mode,
            "used_mcp": bool(external_chunks or external_parents),
            "recovery_actions": recovery_actions,
            "recall_routes": [
                {
                    "route_name": output["route_name"],
                    "hits": [
                        {
                            "chunk_id": chunk.chunk_id,
                            "asset_id": chunk.asset_id,
                            "asset_type": chunk.asset_type,
                            "path": chunk.path,
                            "score": chunk.score,
                        }
                        for chunk in output["hits"]
                    ],
                }
                for output in local_attempt.route_outputs
            ],
            "fused": [
                {
                    "chunk_id": chunk.chunk_id,
                    "asset_id": chunk.asset_id,
                    "asset_type": chunk.asset_type,
                    "path": chunk.path,
                    "score": chunk.score,
                }
                for chunk in local_attempt.fused
            ],
            "reranked": [
                {
                    "chunk_id": chunk.chunk_id,
                    "asset_id": chunk.asset_id,
                    "asset_type": chunk.asset_type,
                    "path": chunk.path,
                    "score": chunk.score,
                }
                for chunk in local_attempt.reranked
            ],
            "selected_contexts": [
                {
                    "parent_id": parent.parent_id,
                    "asset_id": parent.asset_id,
                    "asset_type": parent.asset_type,
                    "path": parent.path,
                    "score": parent.score,
                    "text": parent.text[:900],
                }
                for parent in parents
            ],
            "fused_ids": [chunk.chunk_id for chunk in local_attempt.fused],
            "reranked_ids": [chunk.chunk_id for chunk in chunks],
            "parent_ids": [parent.parent_id for parent in parents],
            "tool_audits": [audit.model_dump() for audit in tool_audits],
        }
        return RetrievalResult(
            chunks=chunks,
            parents=parents,
            trace=trace,
            insufficient_evidence=len(chunks) == 0,
            recovery_actions=recovery_actions,
            selected_attempt=attempt,
            used_chunk_context_fallback=local_attempt.used_chunk_context_fallback,
            tool_audits=tool_audits,
            selected_context_source=selected_context_source,
            attempt_trace=local_attempt.attempt_trace,
        )

    def _run_mcp_enrichment(
        self,
        planner_decision: PlannerDecision,
        local_attempt: RetrievalAttemptResult,
        *,
        attempt: int,
    ) -> tuple[list[RetrievedChunk], list[ParentDocument], list[ToolAuditRecord], list[str]]:
        del attempt
        chunks: list[RetrievedChunk] = []
        parents: list[ParentDocument] = []
        audits: list[ToolAuditRecord] = []
        recovery_actions: list[str] = []
        query = planner_decision.retrieval_plan.canonical_query if planner_decision.retrieval_plan else ""
        domains = planner_decision.mcp_domains or list(self.host.tool_policy.settings.mcp_allowed_domains)

        search_policy = self.host.tool_policy.evaluate_docs_search(query, domains)
        if search_policy.status != "allowed":
            audits.append(
                ToolAuditRecord(
                    tool_name="docs_search",
                    status="blocked" if search_policy.status == "blocked" else "skipped",
                    args={"query": query, "domains": domains},
                    policy=search_policy.model_dump(),
                    outcome={"reason": search_policy.reason},
                )
            )
            recovery_actions.append("tool_policy_blocked")
            return chunks, parents, audits, recovery_actions

        try:
            search_results = self.host.mcp_runner.docs_search(
                search_policy.normalized_args.get("query", query),
                domains=list(search_policy.normalized_args.get("domains", domains)),
                top_k=int(search_policy.normalized_args.get("top_k", self.host.tool_policy.settings.mcp_search_top_k)),
            )
            audits.append(
                ToolAuditRecord(
                    tool_name="docs_search",
                    status="success",
                    args=search_policy.normalized_args,
                    policy=search_policy.model_dump(),
                    outcome={"result_count": len(search_results)},
                )
            )
        except Exception as exc:
            audits.append(
                ToolAuditRecord(
                    tool_name="docs_search",
                    status="timeout" if "timed out" in str(exc).lower() else "failed",
                    args=search_policy.normalized_args,
                    policy=search_policy.model_dump(),
                    outcome={"error": str(exc)},
                )
            )
            recovery_actions.append("tool_timeout_recovered")
            return chunks, parents, audits, recovery_actions

        if not search_results:
            return chunks, parents, audits, recovery_actions

        weak_local = local_attempt.attempt_trace.reranked_count < 2
        for index, item in enumerate(search_results[:2], start=1):
            snippet_chunk, snippet_parent = self._search_snippet_artifacts(item, index=index)
            if weak_local:
                chunks.append(snippet_chunk)
                parents.append(snippet_parent)

            fetch_policy = self.host.tool_policy.evaluate_page_fetch(str(item.get("url", "")), search_result_url=True)
            if fetch_policy.status != "allowed":
                audits.append(
                    ToolAuditRecord(
                        tool_name="page_fetch",
                        status="blocked",
                        args={"url": item.get("url", "")},
                        policy=fetch_policy.model_dump(),
                        outcome={"reason": fetch_policy.reason},
                    )
                )
                recovery_actions.append("tool_policy_blocked")
                continue

            try:
                page = self.host.mcp_runner.page_fetch(str(item.get("url", "")))
            except Exception as exc:
                audits.append(
                    ToolAuditRecord(
                        tool_name="page_fetch",
                        status="timeout" if "timed out" in str(exc).lower() else "failed",
                        args=fetch_policy.normalized_args,
                        policy=fetch_policy.model_dump(),
                        outcome={"error": str(exc)},
                    )
                )
                recovery_actions.append("tool_timeout_recovered")
                continue

            sanitized, blocked, blocked_reason = self.host.tool_policy.sanitize_page_text(str(page.get("text", "")))
            if blocked:
                audits.append(
                    ToolAuditRecord(
                        tool_name="page_fetch",
                        status="blocked",
                        args=fetch_policy.normalized_args,
                        policy=fetch_policy.model_dump(),
                        outcome={"reason": blocked_reason or "source_blocked_injection"},
                    )
                )
                recovery_actions.append("source_blocked_injection")
                continue

            audits.append(
                ToolAuditRecord(
                    tool_name="page_fetch",
                    status="success",
                    args=fetch_policy.normalized_args,
                    policy=fetch_policy.model_dump(),
                    outcome={"url": page.get("url", ""), "title": page.get("title", "")},
                )
            )
            chunk, parent = self._page_artifacts(page, index=index)
            chunks.append(chunk)
            parents.append(parent)
        return chunks, parents, audits, self.host._unique_preserving_order(recovery_actions)

    @staticmethod
    def _search_snippet_artifacts(item: dict, *, index: int) -> tuple[RetrievedChunk, ParentDocument]:
        domain = str(item.get("domain", "external"))
        base_id = f"web-search::{domain}::{index}"
        text = str(item.get("snippet", "")).strip() or str(item.get("title", "")).strip()
        chunk = RetrievedChunk(
            asset_id=f"asset::{base_id}",
            asset_type="external_doc",
            source_root="external_web",
            source_id=f"asset::{base_id}",
            parent_id=f"parent::{base_id}",
            chunk_id=f"chunk::{base_id}",
            title=str(item.get("title", domain)),
            section="search_snippet",
            text=text[:900],
            search_text=text[:900],
            path=str(item.get("url", "")),
            evidence_kind="guide",
            chapter_or_module=domain,
            score=0.6,
        )
        parent = ParentDocument(
            asset_id=chunk.asset_id,
            asset_type="external_doc",
            source_root="external_web",
            source_id=chunk.source_id,
            parent_id=chunk.parent_id,
            title=chunk.title,
            section="search_snippet",
            text=text[:900],
            path=chunk.path,
            evidence_kind="guide",
            chapter_or_module=domain,
            score=chunk.score,
        )
        return chunk, parent

    @staticmethod
    def _page_artifacts(page: dict, *, index: int) -> tuple[RetrievedChunk, ParentDocument]:
        parsed = re.sub(r"[^a-z0-9]+", "-", str(page.get("url", "")).lower()).strip("-")[:80] or f"external-{index}"
        base_id = f"web-page::{parsed}"
        text = str(page.get("text", "")).strip()[:1800]
        chunk = RetrievedChunk(
            asset_id=f"asset::{base_id}",
            asset_type="external_doc",
            source_root="external_web",
            source_id=f"asset::{base_id}",
            parent_id=f"parent::{base_id}",
            chunk_id=f"chunk::{base_id}",
            title=str(page.get("title", "External Doc")),
            section="page_fetch",
            text=text[:900],
            search_text=text,
            path=str(page.get("url", "")),
            evidence_kind="guide",
            chapter_or_module="external_web",
            score=0.72,
        )
        parent = ParentDocument(
            asset_id=chunk.asset_id,
            asset_type="external_doc",
            source_root="external_web",
            source_id=chunk.source_id,
            parent_id=chunk.parent_id,
            title=chunk.title,
            section="page_fetch",
            text=text,
            path=chunk.path,
            evidence_kind="guide",
            chapter_or_module="external_web",
            score=chunk.score,
        )
        return chunk, parent


class TeachingAssistant:
    def __init__(self) -> None:
        self.store = SessionStore()
        self.settings = self.store.settings
        self.intent_classifier = QueryIntentClassifier()
        self.rewriter = QueryRewriter()
        self.retriever = Retriever()
        self.reranker = Reranker()
        self.generator = AnswerGenerator()
        self.memory_manager = MemoryManager(self.store)
        self.teacher_config = TeacherConfigStore()
        self.tool_policy = ToolPolicyEngine()
        self.mcp_runner = MCPToolRunner()
        self.planner = PlannerAgent(self)
        self.executor = ExecutorAgent(self)
        self.retrieval_cache = TTLCache(
            ttl_seconds=self.settings.retrieval_cache_ttl_seconds,
            max_items=self.settings.retrieval_cache_max_items,
        )
        self.answer_cache = TTLCache(
            ttl_seconds=self.settings.answer_cache_ttl_seconds,
            max_items=self.settings.answer_cache_max_items,
        )
        self.warmup_status = {"attempted": False, "ok": False, "message": "not_started"}

    def _ensure_index(self) -> AssetCatalog:
        status = ensure_index_ready(auto_build=self.settings.auto_build_index_on_request)
        if not status.get("ready"):
            raise ConfigurationError(
                "index not ready: run `make build` in RAG_v2_usable before serving requests, "
                "or enable AUTO_BUILD_INDEX_ON_REQUEST=1 for automatic bootstrap"
            )
        if status.get("build"):
            get_catalog.cache_clear()
        return get_catalog()

    def runtime_status(self) -> dict:
        status = index_status()
        teacher_config = self.teacher_config.load()
        return {
            "index": status,
            "warmup": self.warmup_status,
            "caches": {
                "retrieval": self.retrieval_cache.snapshot(),
                "answer": self.answer_cache.snapshot(),
            },
            "models": {
                "answer_model": self.settings.answer_model,
                "answer_fallback_model": self.settings.answer_fallback_model,
                "intent_model": self.settings.intent_model,
                "rewrite_model": self.settings.rewrite_model,
                "embedding_model": self.settings.embedding_model,
                "reranker_model": self.settings.reranker_model,
                "reranker_mode": self.settings.reranker_mode,
            },
            "feature_flags": {
                "auto_build_index_on_request": self.settings.auto_build_index_on_request,
                "enable_remote_intent_classification": self.settings.enable_remote_intent_classification,
                "enable_remote_query_rewrite": self.settings.enable_remote_query_rewrite,
                "answer_use_raw_json": self.settings.answer_use_raw_json,
            },
            "teacher_config": teacher_config.model_dump(),
        }

    def prewarm(self) -> dict[str, object]:
        self.warmup_status = {"attempted": True, "ok": False, "message": "warming"}
        try:
            self._ensure_index()
            self.retriever.search_dense("portal mapping kernel", top_k=1)
            self.retriever.search_sparse("portal mapping kernel", top_k=1)
            self.warmup_status = {"attempted": True, "ok": True, "message": "retrieval stack warmed"}
        except Exception as exc:
            self.warmup_status = {"attempted": True, "ok": False, "message": str(exc)}
        return self.warmup_status

    def create_session(
        self,
        initial_message: str | None = None,
        *,
        user_id: str | None = None,
        variant: str = "optimized",
    ) -> SessionRecord:
        session = self.store.create_session(user_id=user_id)
        teacher_config = self.teacher_config.load()
        if not session.state.course_version:
            session = self.store.save_session(
                session.model_copy(
                    update={
                        "state": session.state.model_copy(
                            update={
                                "course_version": teacher_config.default_course_version or COURSE_VERSION,
                                "answer_mode": teacher_config.default_answer_mode,
                            }
                        )
                    }
                )
            )
        if initial_message:
            self.handle_message(session.session_id, initial_message, variant=variant)
            return self.store.get_session(session.session_id)
        return session

    def get_session(self, session_id: str) -> SessionRecord:
        return self.store.get_session(session_id)

    def list_turns(self, session_id: str) -> list[TurnRecord]:
        return self.store.list_turns(session_id)

    def get_trace(self, session_id: str, turn_id: str):
        return self.store.get_trace(session_id, turn_id)

    def list_sessions(self, *, limit: int = 20) -> list[SessionRecord]:
        return self.store.list_sessions(limit=limit)

    def get_teacher_config(self) -> TeacherConfigPayload:
        return self.teacher_config.load()

    def update_teacher_config(self, payload: TeacherConfigPayload) -> TeacherConfigPayload:
        return self.teacher_config.save(payload)

    def list_user_memories(self, user_id: str) -> list[UserPreferenceMemory]:
        return self.store.list_user_memories(user_id, active_only=True)

    def get_user_learning_profile(self, user_id: str) -> UserLearningProfile:
        sessions = [session for session in self.store.list_sessions(limit=500) if session.user_id == user_id]
        turns: list[TurnRecord] = []
        for session in sessions:
            turns.extend(self.store.list_turns(session.session_id))

        visited_labs = self._unique_preserving_order(
            [
                turn.assistant_answer.context_inference.experiment
                or turn.session_state_snapshot.current_artifact_id
                or turn.session_state_snapshot.current_stage
                for turn in turns
                if (
                    turn.assistant_answer.context_inference.experiment
                    or turn.session_state_snapshot.current_artifact_id
                    or turn.session_state_snapshot.current_stage
                )
            ]
        )
        recent_answer_modes = self._unique_preserving_order(
            [turn.assistant_answer.answer_mode for turn in turns if turn.assistant_answer.answer_mode]
        )[:6]
        misconception_hotspots = self._unique_preserving_order(
            [item for turn in turns for item in turn.assistant_answer.misconceptions[:2]]
        )[:6]
        preferences = {item.key: item.value for item in self.store.list_user_memories(user_id, active_only=True)}
        recommended_next_modes: list[str] = []
        if "practice" not in recent_answer_modes:
            recommended_next_modes.append("practice")
        if preferences.get("answer_verbosity") != "concise":
            recommended_next_modes.append("explain_simple")
        if any("不要只看" in item for item in misconception_hotspots):
            recommended_next_modes.append("debug_workflow")

        course_version = turns[-1].assistant_answer.course_version if turns else self.teacher_config.load().default_course_version
        return UserLearningProfile(
            user_id=user_id,
            course_version=course_version,
            preferences=preferences,
            visited_labs=visited_labs,
            recent_answer_modes=recent_answer_modes,
            misconception_hotspots=misconception_hotspots,
            recommended_next_modes=self._unique_preserving_order(recommended_next_modes),
        )

    def patch_session_context(self, session_id: str, payload: SessionContextPatchRequest) -> SessionRecord:
        session = self.store.get_session(session_id)
        state = session.state.model_copy(deep=True)
        if payload.clear_manual_context:
            state.context_source = "session" if (state.current_stage or state.current_artifact_id) else "none"
            state.manual_task_type = "unknown"
            state.manual_answer_mode = "default"
            updated = session.model_copy(update={"state": state})
            return self.store.save_session(updated)

        any_manual_field = False
        if payload.current_stage is not None:
            state.current_stage = payload.current_stage
            any_manual_field = True
        if payload.current_artifact_kind is not None:
            state.current_artifact_kind = payload.current_artifact_kind
            any_manual_field = True
        if payload.current_artifact_id is not None:
            state.current_artifact_id = payload.current_artifact_id
            if payload.current_artifact_id and not payload.current_artifact_kind:
                state.current_artifact_kind = "experiment"
            any_manual_field = True
        if payload.task_type is not None:
            state.manual_task_type = payload.task_type
            state.learning_goal = payload.task_type
            state.intent = self._intent_for_learning_goal(payload.task_type, fallback=state.intent)
            any_manual_field = True
        if payload.answer_mode is not None:
            state.manual_answer_mode = payload.answer_mode
            state.answer_mode = payload.answer_mode
            any_manual_field = True
        if payload.course_version is not None:
            state.course_version = payload.course_version
            any_manual_field = True

        if any_manual_field:
            state.context_source = "manual"

        updated = session.model_copy(update={"state": state})
        return self.store.save_session(updated)

    def get_catalog_labs(self) -> CatalogLabsResponse:
        catalog = self._ensure_index()
        grouped: dict[tuple[str, str], dict[str, object]] = {}
        for asset in catalog.assets:
            if not asset.experiment and not asset.stage:
                continue
            key = (asset.experiment, asset.stage)
            entry = grouped.setdefault(
                key,
                {
                    "experiment": asset.experiment,
                    "stage": asset.stage,
                    "title": "",
                    "description": "",
                    "source_counts": Counter(),
                    "concept_atoms": [],
                },
            )
            source_counts = entry["source_counts"]
            if isinstance(source_counts, Counter):
                source_counts[asset.asset_type] += 1
            if not entry["title"] and asset.title:
                entry["title"] = asset.title
            if not entry["description"] and asset.summary:
                entry["description"] = asset.summary
            atoms = entry["concept_atoms"]
            if isinstance(atoms, list):
                atoms.extend(asset.concept_atom_ids[:4])

        labs: list[CatalogLabItem] = []
        for (_, _), item in sorted(
            grouped.items(),
            key=lambda pair: (pair[0][1] or "", pair[0][0] or ""),
        ):
            experiment = str(item["experiment"])
            stage = str(item["stage"])
            title = str(item["title"] or experiment or stage or "课程资料")
            description = str(item["description"] or f"{title} 的 spec、代码和测试入口。")
            source_counts = item["source_counts"]
            atoms = list(dict.fromkeys(item["concept_atoms"]))[:6] if isinstance(item["concept_atoms"], list) else []
            prompts = list(LAB_SAMPLE_PROMPTS.get(experiment, ()))
            if not prompts:
                prompts = [
                    f"{title} 里这个概念在这门课中对应什么？",
                    f"{title} 里应该先看哪个文件和函数？",
                    f"{title} 卡住时应该按什么顺序排查？",
                ]
            labs.append(
                CatalogLabItem(
                    experiment=experiment,
                    stage=stage,
                    title=title,
                    description=description,
                    source_counts=dict(source_counts) if isinstance(source_counts, Counter) else {},
                    sample_prompts=prompts,
                    concept_atoms=atoms,
                )
            )

        overall_prompts: list[str] = []
        for experiment in catalog.experiments():
            overall_prompts.extend(LAB_SAMPLE_PROMPTS.get(experiment, ()))
        if not overall_prompts:
            overall_prompts = [
                "我完全不会操作系统，这门课应该怎么开始？",
                "线程和进程本质区别是什么？请结合这门课讲。",
                "我输出 Hello, world! 了，但程序没有正常退出。",
            ]

        return CatalogLabsResponse(
            stages=catalog.stages(),
            labs=labs,
            sample_prompts=self._unique_preserving_order(overall_prompts)[:12],
        )

    def get_instructor_analytics(self) -> InstructorAnalyticsResponse:
        sessions = self.store.list_sessions(limit=500)
        turns: list[TurnRecord] = []
        for session in sessions:
            turns.extend(self.store.list_turns(session.session_id))

        def cluster_label(turn: TurnRecord) -> str:
            answer_mode = turn.assistant_answer.answer_mode
            if answer_mode == "learning_path":
                return "beginner_onboarding"
            experiment = (
                turn.assistant_answer.context_inference.experiment
                or turn.session_state_snapshot.current_artifact_id
            )
            goal = turn.session_state_snapshot.learning_goal or "unknown"
            if experiment:
                return f"{experiment}:{goal}"
            if answer_mode != "default":
                return f"mode:{answer_mode}"
            return goal

        question_types = Counter(
            turn.session_state_snapshot.learning_goal or "unknown"
            for turn in turns
        )
        question_clusters = Counter(cluster_label(turn) for turn in turns)
        labs_with_confusion = Counter(
            (
                turn.assistant_answer.context_inference.experiment
                or turn.session_state_snapshot.current_artifact_id
                or turn.session_state_snapshot.current_stage
                or "unscoped"
            )
            for turn in turns
            if turn.assistant_answer.route == "clarify"
            or turn.assistant_answer.confidence == "low"
            or "degraded_mode_answer" in turn.assistant_answer.session_actions
        )
        misconceptions = Counter()
        degradation_events = Counter()
        for turn in turns:
            for item in turn.assistant_answer.misconceptions or turn.assistant_answer.common_misunderstandings:
                misconceptions[item] += 1
            for item in turn.assistant_answer.session_actions:
                if item in {
                    "degraded_mode_answer",
                    "channel_failure_recovered",
                    "planner_revised",
                    "chunk_context_fallback",
                    "tool_timeout_recovered",
                    "tool_policy_blocked",
                }:
                    degradation_events[item] += 1

        def buckets(counter: Counter, *, limit: int = 8) -> list[AnalyticsBucket]:
            return [AnalyticsBucket(label=str(label), count=int(count)) for label, count in counter.most_common(limit)]

        return InstructorAnalyticsResponse(
            total_sessions=len(sessions),
            total_turns=len(turns),
            question_types=buckets(question_types),
            question_clusters=buckets(question_clusters),
            labs_with_confusion=buckets(labs_with_confusion),
            misconceptions=buckets(misconceptions),
            degradation_events=buckets(degradation_events),
        )

    @staticmethod
    def _intent_for_learning_goal(goal: str, *, fallback: str = "concept_explain") -> str:
        mapping = {
            "concept": "concept_explain",
            "implementation": "impl_locate",
            "debug": "bug_reason",
            "comparison": "compare",
            "summary": "summary",
            "unknown": fallback,
        }
        return mapping.get(goal, fallback)

    def _select_answer_mode(self, message: str, state: SessionState) -> str:
        if state.manual_answer_mode and state.manual_answer_mode != "default":
            return state.manual_answer_mode
        teacher_config = self.teacher_config.load()
        lowered = (message or "").lower()
        if wants_practice_mode(message):
            return "practice"
        if wants_hint_only(message):
            return "hint_only"
        if is_beginner_question(message):
            return "learning_path"
        if teacher_config.assignment_policy == "minimal_hint" and state.learning_goal in {"implementation", "debug"}:
            return "hint_only"
        if state.learning_goal == "debug":
            return "debug_workflow"
        if state.learning_goal == "implementation" and any(token in lowered for token in ("哪个函数", "哪个文件", "落到哪里", "定位代码", "code")):
            return "locate_code"
        if state.learning_goal == "concept" and any(token in message for token in ("简单", "通俗", "小白", "入门", "容易懂")):
            return "explain_simple"
        return "default"

    def handle_message(self, session_id: str, message: str, *, variant: str = "optimized") -> TurnRecord:
        turn_started = time.perf_counter()
        profile = resolve_assistant_profile(variant)
        catalog = self._ensure_index()
        session = self.store.get_session(session_id)
        planner_started = time.perf_counter()
        next_state, planner_decision = self.planner.plan(message, session, catalog, profile=profile)
        plan_ms = (time.perf_counter() - planner_started) * 1000
        next_state.last_retrieval_decision = planner_decision.retrieval_decision
        next_state.last_retrieval_plan = planner_decision.retrieval_plan
        next_state.last_plan_revision_reason = ""
        next_state.session_summary = self._summarize_session(next_state, message)

        if planner_decision.route == "clarify":
            clarify = planner_decision.clarify_state or ClarifyState(reason=planner_decision.reason)
            next_state.latest_route = "clarify"
            next_state.clarify_round += 1
            next_state.clarify_state = clarify
            next_state.last_failure_reason = clarify.reason
            retrieval_trace = self._compose_trace(
                planner_decision=planner_decision,
                result=None,
                revision=None,
                selected_attempt=0,
                selected_context_source="none",
                attempts=[],
                tool_audits=[],
                recovery_actions=[],
                profile=profile,
            )
            answer = self.generator.generate_teaching_answer(
                question=message,
                route="clarify",
                session_state=next_state,
                chunks=[],
                context_docs=[],
                retrieval_trace=retrieval_trace,
            )
            retrieval_trace = self._with_runtime_metadata(
                retrieval_trace,
                started_at=turn_started,
                plan_ms=plan_ms,
            )
            return self._append_turn_with_memory(
                session=session,
                user_message=message,
                answer=answer,
                state=next_state,
                trace=retrieval_trace,
                tool_audits=[],
                pending_writes=planner_decision.memory_trace.wrote,
                profile=profile,
            )

        if planner_decision.preference_update_only:
            next_state.latest_route = "retrieve"
            next_state.last_failure_reason = ""
            next_state.clarify_state = ClarifyState()
            next_state.clarify_round = 0
            answer = self._preference_ack_answer(next_state, planner_decision)
            retrieval_trace = self._compose_trace(
                planner_decision=planner_decision,
                result=None,
                revision=None,
                selected_attempt=0,
                selected_context_source="none",
                attempts=[],
                tool_audits=[],
                recovery_actions=[],
                profile=profile,
            )
            retrieval_trace = self._with_runtime_metadata(
                retrieval_trace,
                started_at=turn_started,
                plan_ms=plan_ms,
            )
            return self._append_turn_with_memory(
                session=session,
                user_message=message,
                answer=answer,
                state=next_state,
                trace=retrieval_trace,
                tool_audits=[],
                pending_writes=planner_decision.memory_trace.wrote,
                profile=profile,
            )

        retrieval_started = time.perf_counter()
        initial_result = self.executor.execute(planner_decision, attempt=1, profile=profile)
        revision = self.planner.revise(planner_decision, initial_result, profile=profile)
        final_result = initial_result
        selected_attempt = 1
        attempts = [initial_result.attempt_trace] if initial_result.attempt_trace else []
        all_tool_audits = list(initial_result.tool_audits)
        all_recovery_actions = list(initial_result.recovery_actions)
        if revision.applied and planner_decision.retrieval_plan is not None:
            revised_decision = planner_decision.model_copy(
                update={
                    "retrieval_plan": revision.updated_plan,
                    "mcp_mode": revision.updated_mcp_mode,
                }
            )
            retry_result = self.executor.execute(revised_decision, attempt=2, profile=profile)
            if retry_result.attempt_trace is not None:
                attempts.append(retry_result.attempt_trace)
            all_tool_audits.extend(retry_result.tool_audits)
            all_recovery_actions.extend(["relaxed_retry"])
            all_recovery_actions.extend(retry_result.recovery_actions)
            final_result = self._select_best_execution_result(initial_result, retry_result)
            selected_attempt = final_result.selected_attempt
            if selected_attempt == 2:
                planner_decision = revised_decision
        all_recovery_actions = self._unique_preserving_order(all_recovery_actions)
        retrieval_ms = (time.perf_counter() - retrieval_started) * 1000

        final_retrieval_decision = planner_decision.retrieval_decision.model_copy(
            update={
                "action": "retrieve_after_retry" if selected_attempt == 2 else "retrieve",
                "reason": revision.reason if (revision and revision.applied and selected_attempt == 2) else planner_decision.retrieval_decision.reason,
                "selected_attempt": selected_attempt,
                "recovery_actions": all_recovery_actions,
            }
        )
        planner_decision = planner_decision.model_copy(
            update={
                "retrieval_decision": final_retrieval_decision,
                "selected_context_source": final_result.selected_context_source,
            }
        )
        next_state.last_retrieval_decision = final_retrieval_decision
        next_state.last_retrieval_plan = planner_decision.retrieval_plan
        next_state.last_plan_revision_reason = revision.reason if revision.applied else ""

        if final_result.insufficient_evidence:
            next_state.low_evidence_streak += 1
            next_state.last_failure_reason = "insufficient_evidence"
            fallback_clarify = self._insufficient_evidence_clarify(message, next_state, catalog, final_result.trace)
            next_state.latest_route = "clarify"
            next_state.clarify_round += 1
            next_state.clarify_state = fallback_clarify
            next_state.session_summary = self._summarize_session(next_state, message)
            retrieval_trace = self._compose_trace(
                planner_decision=planner_decision,
                result=final_result,
                revision=revision,
                selected_attempt=selected_attempt,
                selected_context_source=final_result.selected_context_source,
                attempts=attempts,
                tool_audits=all_tool_audits,
                recovery_actions=all_recovery_actions,
                route_override="clarify",
                reason_override="insufficient_evidence",
                profile=profile,
            )
            answer = self.generator.generate_teaching_answer(
                question=message,
                route="clarify",
                session_state=next_state,
                chunks=[],
                context_docs=[],
                retrieval_trace=retrieval_trace,
            )
            retrieval_trace = self._with_runtime_metadata(
                retrieval_trace,
                started_at=turn_started,
                plan_ms=plan_ms,
                retrieval_ms=retrieval_ms,
            )
            return self._append_turn_with_memory(
                session=session,
                user_message=message,
                answer=answer,
                state=next_state,
                trace=retrieval_trace,
                tool_audits=final_result.tool_audits,
                pending_writes=planner_decision.memory_trace.wrote,
                profile=profile,
            )

        route = planner_decision.route
        next_state.latest_route = route
        next_state.last_failure_reason = ""
        next_state.session_summary = self._summarize_session(next_state, message)
        base_trace = self._compose_trace(
            planner_decision=planner_decision,
            result=final_result,
            revision=revision,
            selected_attempt=selected_attempt,
            selected_context_source=final_result.selected_context_source,
            attempts=attempts,
            tool_audits=all_tool_audits,
            recovery_actions=all_recovery_actions,
            profile=profile,
        )
        answer_cache_key = self._answer_cache_key(
            question=message,
            route=route,
            session_state=next_state,
            result=final_result,
            profile=profile,
        )
        answer_cached = self.answer_cache.get(answer_cache_key)
        answer_cache_hit = answer_cached is not None
        answer_started = time.perf_counter()
        if answer_cached is not None:
            answer = answer_cached
        else:
            answer = self.generator.generate_teaching_answer(
                question=message,
                route=route,
                session_state=next_state,
                chunks=final_result.chunks,
                context_docs=final_result.parents,
                retrieval_trace=base_trace,
            )
            self.answer_cache.set(answer_cache_key, answer)
        answer_ms = (time.perf_counter() - answer_started) * 1000
        if answer.confidence == "low":
            next_state.confidence_streak = 0
            next_state.low_evidence_streak += 1
        else:
            next_state.confidence_streak += 1
            next_state.low_evidence_streak = 0
        next_state.clarify_state = ClarifyState()
        next_state.clarify_round = 0
        next_state = self._update_focus_state(
            state=next_state,
            result=final_result,
            answer=answer,
        )
        next_state.session_summary = self._summarize_session(next_state, message)
        trace = self._with_runtime_metadata(
            base_trace,
            started_at=turn_started,
            plan_ms=plan_ms,
            retrieval_ms=retrieval_ms,
            answer_ms=answer_ms,
            answer_cache_hit=answer_cache_hit,
        )
        return self._append_turn_with_memory(
            session=session,
            user_message=message,
            answer=answer,
            state=next_state,
            trace=trace,
            tool_audits=all_tool_audits,
            pending_writes=planner_decision.memory_trace.wrote,
            profile=profile,
        )

    def preview_retrieval(
        self,
        query: str,
        *,
        user_id: str | None = None,
        top_k: int | None = None,
        rerank_k: int | None = None,
        variant: str = "optimized",
    ) -> dict:
        preview_started = time.perf_counter()
        profile = resolve_assistant_profile(variant)
        catalog = self._ensure_index()
        now = datetime.now(timezone.utc)
        session = SessionRecord(
            session_id="preview",
            status="active",
            state=SessionState(active_user_id=user_id or "", course_version=COURSE_VERSION),
            created_at=now,
            updated_at=now,
            user_id=user_id,
        )
        next_state, planner_decision = self.planner.plan(query, session, catalog, profile=profile)
        if planner_decision.retrieval_plan is not None:
            planner_decision = planner_decision.model_copy(
                update={
                    "retrieval_plan": planner_decision.retrieval_plan.model_copy(
                        update={
                            "top_k": top_k or planner_decision.retrieval_plan.top_k,
                            "rerank_k": rerank_k or planner_decision.retrieval_plan.rerank_k,
                        }
                    )
                }
            )
        if planner_decision.route == "clarify" or planner_decision.preference_update_only:
            return {
                "state": next_state,
                "planner_decision": planner_decision,
                "result": None,
                "trace": self._compose_trace(
                    planner_decision=planner_decision,
                    result=None,
                    revision=None,
                    selected_attempt=0,
                    selected_context_source="none",
                    attempts=[],
                    tool_audits=[],
                    recovery_actions=[],
                    profile=profile,
                ),
            }
        cache_key = self._retrieval_cache_key(planner_decision.retrieval_plan, profile=profile) if planner_decision.retrieval_plan else ""
        cached_preview = self.retrieval_cache.get(cache_key) if cache_key else None
        retrieval_cache_hit = cached_preview is not None
        if cached_preview is not None:
            result = cached_preview["result"]
            revision = PlanRevisionDecision.model_validate(cached_preview["revision"])
            attempts = [RetrievalAttemptTrace.model_validate(item) for item in cached_preview["attempts"]]
            all_tool_audits = [ToolAuditRecord.model_validate(item) for item in cached_preview["tool_audits"]]
            all_recovery_actions = list(cached_preview["recovery_actions"])
            if revision.applied and result.selected_attempt == 2 and revision.updated_plan is not None:
                planner_decision = planner_decision.model_copy(
                    update={"retrieval_plan": revision.updated_plan, "mcp_mode": revision.updated_mcp_mode}
                )
        else:
            result = self.executor.execute(planner_decision, attempt=1, profile=profile)
            revision = self.planner.revise(planner_decision, result, profile=profile)
            attempts = [result.attempt_trace] if result.attempt_trace else []
            all_tool_audits = list(result.tool_audits)
            all_recovery_actions = list(result.recovery_actions)
            if revision.applied and planner_decision.retrieval_plan is not None:
                revised = planner_decision.model_copy(
                    update={"retrieval_plan": revision.updated_plan, "mcp_mode": revision.updated_mcp_mode}
                )
                retry_result = self.executor.execute(revised, attempt=2, profile=profile)
                if retry_result.attempt_trace is not None:
                    attempts.append(retry_result.attempt_trace)
                all_tool_audits.extend(retry_result.tool_audits)
                all_recovery_actions.extend(["relaxed_retry"])
                all_recovery_actions.extend(retry_result.recovery_actions)
                result = self._select_best_execution_result(result, retry_result)
                if result.selected_attempt == 2:
                    planner_decision = revised
            all_recovery_actions = self._unique_preserving_order(all_recovery_actions)
            if cache_key:
                self.retrieval_cache.set(
                    cache_key,
                    {
                        "result": result,
                        "revision": revision.model_dump(mode="json"),
                        "attempts": [item.model_dump(mode="json") for item in attempts],
                        "tool_audits": [item.model_dump(mode="json") for item in all_tool_audits],
                        "recovery_actions": all_recovery_actions,
                    },
                )
        planner_decision = planner_decision.model_copy(
            update={
                "retrieval_decision": planner_decision.retrieval_decision.model_copy(
                    update={
                        "action": "retrieve_after_retry" if result.selected_attempt == 2 else "retrieve",
                        "selected_attempt": result.selected_attempt,
                        "recovery_actions": all_recovery_actions,
                    }
                ),
                "selected_context_source": result.selected_context_source,
            }
        )
        trace = self._compose_trace(
            planner_decision=planner_decision,
            result=result,
            revision=revision,
            selected_attempt=result.selected_attempt,
            selected_context_source=result.selected_context_source,
            attempts=attempts,
            tool_audits=all_tool_audits,
            recovery_actions=all_recovery_actions,
            profile=profile,
        )
        trace = self._with_runtime_metadata(
            trace,
            started_at=preview_started,
            plan_ms=0.0,
            retrieval_ms=0.0,
            retrieval_cache_hit=retrieval_cache_hit,
        )
        return {"state": next_state, "planner_decision": planner_decision, "result": result, "trace": trace}

    def _append_turn_with_memory(
        self,
        *,
        session: SessionRecord,
        user_message: str,
        answer: TeachingAnswer,
        state: SessionState,
        trace: dict,
        tool_audits: list[ToolAuditRecord],
        pending_writes: list[UserPreferenceMemory],
        profile: AssistantProfile,
    ) -> TurnRecord:
        turn = self.store.append_turn(
            session.session_id,
            user_message=user_message,
            answer=answer,
            state=state,
            trace=trace,
            tool_audits=tool_audits,
        )
        persisted = (
            []
        )
        if profile.enable_memory_write:
            try:
                persisted = self.memory_manager.persist_preferences(
                    user_id=session.user_id,
                    pending_writes=pending_writes,
                    source_turn_id=turn.turn_id,
                )
            except Exception as exc:
                logger.warning("memory persistence failed for session %s turn %s: %s", turn.session_id, turn.turn_id, exc)
                updated_trace = dict(trace)
                memory_trace = dict(updated_trace.get("memory_trace", {}))
                memory_trace["write_error"] = str(exc)
                updated_trace["memory_trace"] = memory_trace
                try:
                    self.store.update_turn_trace(turn.session_id, turn.turn_id, updated_trace)
                except Exception:
                    pass
                return turn.model_copy(update={"retrieval_trace": updated_trace})
        if not persisted:
            return turn
        updated_trace = dict(trace)
        memory_trace = MemoryTrace.model_validate(updated_trace.get("memory_trace", {}))
        memory_trace = memory_trace.model_copy(
            update={
                "wrote": persisted,
                "wrote_count": len(persisted),
            }
        )
        updated_trace["memory_trace"] = memory_trace.model_dump(mode="json")
        self.store.update_turn_trace(turn.session_id, turn.turn_id, updated_trace)
        turn = turn.model_copy(update={"retrieval_trace": updated_trace})
        return turn

    def _compose_trace(
        self,
        *,
        planner_decision: PlannerDecision,
        result: RetrievalResult | None,
        revision: PlanRevisionDecision | None,
        selected_attempt: int,
        selected_context_source: str,
        attempts: list[RetrievalAttemptTrace],
        tool_audits: list[ToolAuditRecord],
        recovery_actions: list[str],
        profile: AssistantProfile,
        route_override: str | None = None,
        reason_override: str | None = None,
    ) -> dict:
        planner_trace = {
            "assistant_profile": profile.name,
            "decision_time": planner_decision.decision_time.isoformat(),
            "decision_source": planner_decision.decision_source,
            "selected_context_source": selected_context_source,
            "strategy_reason": planner_decision.strategy_reason,
            "strategy_factors": planner_decision.strategy_factors,
            "route": planner_decision.route,
            "reason": planner_decision.reason,
            "mcp_mode": planner_decision.mcp_mode,
            "memory_applied": [item.model_dump(mode="json") for item in planner_decision.memory_applied],
            "revision": revision.model_dump(mode="json") if revision else PlanRevisionDecision().model_dump(mode="json"),
        }
        if planner_decision.retrieval_plan is not None:
            planner_trace["retrieval_plan"] = planner_decision.retrieval_plan.model_dump(mode="json")
        base = {
            "assistant_profile": profile.name,
            "route": route_override or planner_decision.route,
            "reason": reason_override or planner_decision.reason,
            "plan": planner_decision.retrieval_plan.model_dump(mode="json") if planner_decision.retrieval_plan else {},
            "attempts": [item.model_dump(mode="json") for item in attempts],
            "selected_attempt": selected_attempt,
            "retrieval_decision": planner_decision.retrieval_decision.model_dump(mode="json"),
            "recovery_actions": recovery_actions,
            "used_chunk_context_fallback": result.used_chunk_context_fallback if result else False,
            "planner_trace": planner_trace,
            "executor_trace": result.trace if result else {},
            "memory_trace": planner_decision.memory_trace.model_dump(mode="json"),
            "tool_audits": [audit.model_dump(mode="json") for audit in tool_audits],
            "strategy_reason": planner_decision.strategy_reason,
            "strategy_factors": planner_decision.strategy_factors,
        }
        if result:
            base.update(
                {
                    "recall_routes": result.trace.get("recall_routes", []),
                    "fused": result.trace.get("fused", []),
                    "reranked": result.trace.get("reranked", []),
                    "selected_contexts": result.trace.get("selected_contexts", []),
                    "fused_ids": result.trace.get("fused_ids", []),
                    "reranked_ids": result.trace.get("reranked_ids", []),
                    "parent_ids": result.trace.get("parent_ids", []),
                }
            )
        return base

    def _with_runtime_metadata(
        self,
        trace: dict,
        *,
        started_at: float,
        plan_ms: float,
        retrieval_ms: float = 0.0,
        answer_ms: float = 0.0,
        answer_cache_hit: bool = False,
        retrieval_cache_hit: bool = False,
    ) -> dict:
        updated = dict(trace)
        updated["performance"] = {
            "plan_ms": round(plan_ms, 2),
            "retrieval_ms": round(retrieval_ms, 2),
            "answer_ms": round(answer_ms, 2),
            "end_to_end_ms": round((time.perf_counter() - started_at) * 1000, 2),
        }
        updated["cache"] = {
            "answer_cache_hit": answer_cache_hit,
            "retrieval_cache_hit": retrieval_cache_hit,
        }
        return updated

    def _preference_ack_answer(self, state: SessionState, planner_decision: PlannerDecision) -> TeachingAnswer:
        writes = planner_decision.memory_trace.wrote
        details = "；".join(f"{item.key}={item.value}" for item in writes) or "后续回答偏好"
        scope_note = "后续跨 session 会复用这些偏好。" if state.active_user_id else "当前没有 user_id，所以只在当前 session 内生效。"
        return TeachingAnswer(
            route="retrieve",
            direct_answer=f"我记住了：{details}。",
            concept_explanation=f"这轮没有检索知识库，因为你是在更新回答偏好。{scope_note}",
            implementation_mapping=[],
            evidence=[],
            common_misunderstandings=[],
            next_steps=[],
            confidence="high" if state.active_user_id else "medium",
            needs_clarification=False,
            clarification_question=None,
            session_actions=self._unique_preserving_order(["skip_retrieval", "memory_recalled", "memory_written"]),
        )

    def _select_best_execution_result(self, initial: RetrievalResult, retry: RetrievalResult) -> RetrievalResult:
        initial_score = (len(initial.chunks), len(initial.parents), 1 if initial.selected_context_source != "none" else 0)
        retry_score = (len(retry.chunks), len(retry.parents), 1 if retry.selected_context_source != "none" else 0)
        return retry if retry_score > initial_score else initial

    def _resolve_scope(self, message: str, catalog: AssetCatalog, *, intent: str = "concept_explain") -> dict[str, str]:
        lowered = message.lower()
        stage = next((item for item in catalog.stages() if item.lower() in lowered), "")
        experiment = next((item for item in catalog.experiments() if item.lower() in lowered), "")
        context_source = "explicit" if (stage or experiment) else "none"
        should_infer = self._should_infer_scope(message, intent)
        if not experiment and should_infer:
            experiment = self._infer_experiment_from_keywords(lowered)
            if experiment:
                context_source = "inferred"
        if experiment and not stage:
            stage = next((asset.stage for asset in catalog.assets if asset.experiment == experiment and asset.stage), "")
        artifact_kind = ""
        artifact_id = ""
        if experiment:
            artifact_kind = "experiment"
            artifact_id = experiment
        elif stage:
            artifact_kind = "stage"
            artifact_id = stage
        return {
            "stage": stage,
            "artifact_kind": artifact_kind,
            "artifact_id": artifact_id,
            "context_source": context_source,
        }

    @staticmethod
    def _extract_explicit_experiments(message: str) -> list[str]:
        lowered = message.lower()
        matched: list[str] = []
        for experiment in EXPERIMENT_KEYWORDS:
            if experiment in lowered:
                matched.append(experiment)
        return matched

    @staticmethod
    def _scope_source(
        *,
        explicit_experiments: list[str],
        state: SessionState,
    ) -> str:
        if explicit_experiments:
            return "explicit"
        if state.current_artifact_id or state.current_stage:
            return "session"
        return "none"

    @staticmethod
    def _should_infer_scope(message: str, intent: str) -> bool:
        if intent in {"impl_locate", "bug_reason"}:
            return True
        lowered = message.lower()
        anchor_patterns = (
            r"::",
            r"\.rs\b",
            r"\b[a-z0-9]+_[a-z0-9_]+\b",
            r"\ba7\b",
            r"\ba0\.\.a5\b",
            r"\ba0\.\.a[0-7]\b",
            r"\bsepc\b",
            r"\bportal\b",
            r"\bwaittid\b",
            r"\btrapframe\b",
        )
        return any(re.search(pattern, lowered) for pattern in anchor_patterns)

    def _infer_experiment_from_keywords(self, lowered_message: str) -> str:
        best_experiment = ""
        best_score = 0
        for experiment, keywords in EXPERIMENT_KEYWORDS.items():
            score = sum(1 for keyword in keywords if keyword in lowered_message)
            if score > best_score:
                best_experiment = experiment
                best_score = score
        return best_experiment

    def _maybe_clarify(self, message: str, intent: str, state: SessionState, catalog: AssetCatalog) -> ClarifyState | None:
        unresolved: list[str] = []
        lowered = message.lower()
        code_like = any(token in lowered for token in ["fn ", "struct ", "impl ", "::", "src/", "tests/", ".rs", "报错", "panic"])
        has_scope = bool(state.current_artifact_id or state.current_stage)
        has_followup_focus = self._has_followup_focus(state)
        vague_reference = any(token in message for token in ["这个", "那个", "它", "这块"])
        weak_fix_request = any(token in message for token in ["怎么改", "哪里错", "不对", "有问题"])
        vague = len(message.strip()) <= 6 or (vague_reference and not has_scope)
        concrete_debug_signal = (
            intent == "bug_reason"
            and any(token in lowered for token in ["hello, world", "输出", "退出", "卡住", "panic", "不通过", "没有正常退出", "hang"])
            and len(message.strip()) >= 12
        )

        if (intent == "clarify_needed" or vague) and not has_followup_focus:
            unresolved.append("target_scope")
        if weak_fix_request and not has_scope and not code_like and not has_followup_focus:
            unresolved.extend(["stage_or_experiment", "code_or_error_context"])
        if (
            intent in {"impl_locate", "bug_reason"}
            and not concrete_debug_signal
            and not code_like
            and not state.current_artifact_id
            and not has_followup_focus
        ):
            unresolved.extend(["stage_or_experiment", "code_or_error_context"])

        if not unresolved:
            return None

        candidate_hints = catalog.candidate_hints(message)
        circuit_open = state.clarify_round >= 2 or state.low_evidence_streak >= 2
        if circuit_open:
            reason = "已经连续多轮缺少关键上下文，停止继续追问并给出候选范围。"
        elif "code_or_error_context" in unresolved:
            reason = "请补充你对应的实验/阶段，以及你已经看到的代码位置、函数名或报错信息。"
        else:
            reason = "请先说明你在学哪个阶段/实验，或者直接给出你卡住的概念名/模块名。"
        return ClarifyState(
            unresolved_slots=sorted(set(unresolved)),
            slot_values=state.clarify_state.slot_values,
            candidate_hints=candidate_hints,
            circuit_open=circuit_open,
            reason=reason,
        )

    def _insufficient_evidence_clarify(
        self,
        message: str,
        state: SessionState,
        catalog: AssetCatalog,
        trace: dict,
    ) -> ClarifyState:
        del trace
        candidate_hints = catalog.candidate_hints(message)
        circuit_open = state.clarify_round >= 2 or state.low_evidence_streak >= 2
        reason = "当前检索到的证据还不足以把 spec、代码和 tests 串起来。请补充更具体的实验/模块/函数或报错。"
        if circuit_open:
            reason = "我已经两次没有拿到足够证据，不继续盲目追问。请从候选实验/模块中选一个，或直接贴代码位置。"
        return ClarifyState(
            unresolved_slots=["stronger_scope_or_code_anchor"],
            slot_values=state.clarify_state.slot_values,
            candidate_hints=candidate_hints,
            circuit_open=circuit_open,
            reason=reason,
        )

    def _build_plan(
        self,
        message: str,
        state: SessionState,
        *,
        profile: AssistantProfile | None = None,
    ) -> RetrievalPlan:
        profile = profile or resolve_assistant_profile("optimized")
        intent = state.intent
        if profile.force_plain_rag_route:
            original_query = message.strip()
            return RetrievalPlan(
                intent=intent,
                learning_goal=state.learning_goal,
                original_query=original_query,
                canonical_query=original_query,
                plan_reason="Baseline plain RAG: raw query + single dense retrieval over the full corpus without rewrite or metadata-assisted fusion.",
                top_k=12,
                rerank_k=4,
                recall_channels=["dense_all"],
                channel_weights={"dense_all": 1.0},
                stage_filters=[],
                experiment_filters=[],
                target_experiments=[],
                asset_type_filters=[],
                parent_limit=3,
                requires_llm_rerank=False,
                scope_source="none",
                scope_locked=False,
            )
        if intent == "concept_explain":
            top_k, rerank_k, parent_limit = 24, 8, 4
            weights = {"dense_spec": 1.4, "dense_code": 0.9, "bm25_all": 1.0, "symbol_test_recall": 0.8}
            plan_reason = "概念理解型问题，优先教学 spec / lab spec 召回，再补充代码和 tests 证据。"
        elif intent in {"impl_locate", "bug_reason"}:
            top_k, rerank_k, parent_limit = 36, 10, 5
            weights = {"dense_spec": 0.8, "dense_code": 1.4, "bm25_all": 1.0, "symbol_test_recall": 1.3}
            plan_reason = "实现定位或排障问题，优先代码、tests 和符号召回，再用 spec 补齐解释。"
        else:
            top_k, rerank_k, parent_limit = 24, 8, 5
            weights = {"dense_spec": 1.2, "dense_code": 1.0, "bm25_all": 1.0, "symbol_test_recall": 0.9}
            plan_reason = "比较或总结问题，平衡 spec 与 code 证据，避免只依赖单一渠道。"

        allow_rewrite_expansion = bool(
            state.current_stage
            or state.current_artifact_id
            or intent in {"impl_locate", "bug_reason", "compare"}
        )
        explicit_experiments = (
            [state.current_artifact_id]
            if state.current_artifact_kind == "experiment"
            and state.current_artifact_id
            and state.current_artifact_id.lower() in message.lower()
            else self._extract_explicit_experiments(message)
        )
        experiment_filters = explicit_experiments or (
            [state.current_artifact_id]
            if state.current_artifact_kind == "experiment" and state.current_artifact_id
            else []
        )
        original_query = message.strip()
        canonical_input = self._canonical_query(original_query, state)
        canonical_query = (
            self.rewriter.rewrite(canonical_input, allow_expansion=allow_rewrite_expansion)
            if profile.enable_query_rewrite
            else canonical_input
        )
        requires_llm_rerank = intent in {"impl_locate", "compare", "bug_reason"}
        stage_filters = [state.current_stage] if state.current_stage else []
        scope_source = self._scope_source(explicit_experiments=explicit_experiments, state=state)
        scope_locked = bool(explicit_experiments)
        if stage_filters or experiment_filters:
            plan_reason = f"{plan_reason} 当前问题已带阶段/实验过滤。"
        if scope_locked:
            plan_reason = f"{plan_reason} 用户问题显式锚定了实验范围，检索与重试保持该锚定。"
        if state.active_preferences:
            plan_reason = f"{plan_reason} 已应用用户回答偏好。"
        return RetrievalPlan(
            intent=intent,
            learning_goal=state.learning_goal,
            original_query=original_query,
            canonical_query=canonical_query,
            plan_reason=plan_reason,
            top_k=top_k,
            rerank_k=rerank_k,
            recall_channels=["dense_spec", "dense_code", "bm25_all", "symbol_test_recall"],
            channel_weights=weights,
            stage_filters=stage_filters,
            experiment_filters=experiment_filters,
            target_experiments=experiment_filters,
            asset_type_filters=[],
            parent_limit=parent_limit,
            requires_llm_rerank=requires_llm_rerank,
            scope_source=scope_source,  # type: ignore[arg-type]
            scope_locked=scope_locked,
        )

    def _canonical_query(self, message: str, state: SessionState) -> str:
        parts = [message]
        if state.current_stage and state.current_stage not in message:
            parts.append(state.current_stage)
        if state.current_artifact_id and state.current_artifact_id not in message:
            parts.append(state.current_artifact_id)
        if self._looks_like_followup_reference(message) and self._has_followup_focus(state):
            anchors = self._focus_anchors(state)
            if anchors:
                parts.append(" ".join(anchors[: self.settings.followup_anchor_limit]))
        if state.learning_goal == "implementation":
            parts.append("实现 代码 函数 模块 tests")
        elif state.learning_goal == "concept":
            parts.append("知识点 spec 实验原理")
        elif state.learning_goal == "debug":
            parts.append("报错 原因 tests 失败")
        return " ".join(part for part in parts if part).strip()

    @staticmethod
    def _looks_like_followup_reference(message: str) -> bool:
        text = (message or "").strip()
        lowered = text.lower()
        return (
            len(text) <= 24
            or any(token in text for token in ("这个", "那个", "它", "这里", "这块", "上面", "前面", "刚才"))
            or lowered.startswith(("why ", "how about ", "then ", "what about "))
        )

    @staticmethod
    def _has_followup_focus(state: SessionState) -> bool:
        return bool(state.last_focus_paths or state.last_focus_symbols or state.last_focus_tests or state.current_artifact_id)

    def _focus_anchors(self, state: SessionState) -> list[str]:
        anchors = list(state.last_focus_symbols) + list(state.last_focus_tests)
        anchors.extend(path.rsplit("/", 1)[-1] for path in state.last_focus_paths)
        if state.last_focus_experiment:
            anchors.append(state.last_focus_experiment)
        if state.last_focus_stage:
            anchors.append(state.last_focus_stage)
        return self._unique_preserving_order([item for item in anchors if item])

    @staticmethod
    def _unique_preserving_order(items: list[str]) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []
        for item in items:
            if not item or item in seen:
                continue
            seen.add(item)
            ordered.append(item)
        return ordered

    @staticmethod
    def _cache_key(payload: dict) -> str:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)

    def _retrieval_cache_key(self, plan: RetrievalPlan, *, profile: AssistantProfile) -> str:
        return self._cache_key(
            {
                "profile": profile.name,
                "intent": plan.intent,
                "learning_goal": plan.learning_goal,
                "canonical_query": plan.canonical_query,
                "original_query": plan.original_query,
                "stage_filters": plan.stage_filters,
                "experiment_filters": plan.experiment_filters,
                "top_k": plan.top_k,
                "rerank_k": plan.rerank_k,
                "parent_limit": plan.parent_limit,
                "channels": plan.recall_channels,
            }
        )

    def _answer_cache_key(
        self,
        *,
        question: str,
        route: str,
        session_state: SessionState,
        result: RetrievalResult,
        profile: AssistantProfile,
    ) -> str:
        return self._cache_key(
            {
                "profile": profile.name,
                "question": question,
                "route": route,
                "answer_mode": session_state.answer_mode,
                "course_version": session_state.course_version,
                "preferences": session_state.active_preferences,
                "chunk_ids": [chunk.chunk_id for chunk in result.chunks[:8]],
                "parent_ids": [parent.parent_id for parent in result.parents[:4]],
                "selected_context_source": result.selected_context_source,
            }
        )

    def _update_focus_state(
        self,
        *,
        state: SessionState,
        result: RetrievalResult,
        answer: TeachingAnswer,
    ) -> SessionState:
        focus_paths = [mapping.path for mapping in answer.implementation_mapping[:3]]
        if not focus_paths:
            focus_paths = [chunk.path for chunk in result.chunks[:3] if chunk.path]
        focus_symbols: list[str] = []
        for mapping in answer.implementation_mapping[:3]:
            focus_symbols.extend(mapping.symbols[:3])
        if not focus_symbols:
            for chunk in result.chunks[:3]:
                focus_symbols.extend(chunk.symbol_names[:3])
        focus_tests: list[str] = []
        for mapping in answer.implementation_mapping[:3]:
            focus_tests.extend(mapping.tests[:3])
        if not focus_tests:
            for chunk in result.chunks[:3]:
                focus_tests.extend(chunk.test_names[:3])
        focus_experiment = next((chunk.experiment for chunk in result.chunks if chunk.experiment), state.current_artifact_id)
        focus_stage = next((chunk.stage for chunk in result.chunks if chunk.stage), state.current_stage)
        answer_digest = answer.direct_answer.strip()[:120]
        return state.model_copy(
            update={
                "last_focus_paths": self._unique_preserving_order(focus_paths)[: self.settings.followup_anchor_limit],
                "last_focus_symbols": self._unique_preserving_order(focus_symbols)[: self.settings.followup_anchor_limit],
                "last_focus_tests": self._unique_preserving_order(focus_tests)[: self.settings.followup_anchor_limit],
                "last_focus_experiment": focus_experiment,
                "last_focus_stage": focus_stage,
                "last_answer_digest": answer_digest,
            }
        )

    def _execute_retrieval_attempt(
        self,
        plan: RetrievalPlan,
        attempt_reason: str,
        *,
        attempt: int,
        profile: AssistantProfile | None = None,
    ) -> RetrievalAttemptResult:
        profile = profile or resolve_assistant_profile("optimized")
        filters = {"stages": plan.stage_filters or None, "experiments": plan.experiment_filters or None}
        route_outputs: list[dict] = []
        tool_statuses: list[ToolExecutionTrace] = []
        recovery_actions: list[str] = []
        had_recovery = False

        if not profile.enable_multi_channel_retrieval or plan.recall_channels == ["dense_all"]:
            recall_specs = [
                (
                    "dense_all",
                    lambda: self.retriever.search_dense(
                        plan.canonical_query,
                        top_k=plan.top_k,
                        asset_types=plan.asset_type_filters or None,
                        **filters,
                    ),
                ),
            ]
        else:
            recall_specs = [
                (
                    "dense_spec",
                    lambda: self.retriever.search_dense(
                        plan.canonical_query,
                        top_k=plan.top_k,
                        asset_types=["teaching_spec", "lab_spec", "guide", "rubric"],
                        **filters,
                    ),
                ),
                (
                    "dense_code",
                    lambda: self.retriever.search_dense(
                        plan.canonical_query,
                        top_k=plan.top_k,
                        asset_types=["workspace_code", "upstream_code", "test_case"],
                        **filters,
                    ),
                ),
                (
                    "bm25_all",
                    lambda: self.retriever.search_sparse(plan.canonical_query, top_k=plan.top_k, **filters),
                ),
                (
                    "symbol_test_recall",
                    lambda: self.retriever.search_symbol_test(
                        plan.canonical_query,
                        top_k=plan.top_k,
                        asset_types=["workspace_code", "upstream_code", "test_case"],
                        **filters,
                    ),
                ),
            ]

        for route_name, runner in recall_specs:
            try:
                hits = runner()
                route_outputs.append({"route_name": route_name, "hits": hits})
                tool_statuses.append(
                    ToolExecutionTrace(name=route_name, status="success", hit_count=len(hits))
                )
            except Exception as exc:
                had_recovery = True
                route_outputs.append({"route_name": route_name, "hits": []})
                recovery_actions.append("continue_without_channel")
                tool_statuses.append(
                    ToolExecutionTrace(
                        name=route_name,
                        status="failed",
                        hit_count=0,
                        error=str(exc),
                        recovery_action="continue_without_channel",
                    )
                )

        fused_candidates = self.retriever.weighted_rrf(
            route_outputs,
            top_k=max(plan.top_k * 3, 80),
            route_weights=plan.channel_weights,
        )
        fused_candidates = self.retriever.apply_domain_boosts(
            plan.canonical_query,
            fused_candidates,
            intent=plan.intent,
            stage_filters=plan.stage_filters,
            experiment_filters=plan.experiment_filters,
        )
        fused = fused_candidates[: plan.top_k]

        if fused and profile.enable_reranker:
            try:
                reranked = self.reranker.rerank(
                    plan.canonical_query,
                    fused,
                    top_n=min(plan.rerank_k, len(fused)),
                    intent=plan.intent,
                    stage_filters=plan.stage_filters,
                    experiment_filters=plan.experiment_filters,
                )
                tool_statuses.append(
                    ToolExecutionTrace(name="reranker", status="success", hit_count=len(reranked))
                )
            except Exception as exc:
                had_recovery = True
                reranked = fused[: min(plan.rerank_k, len(fused))]
                recovery_actions.append("fallback_fused_order")
                tool_statuses.append(
                    ToolExecutionTrace(
                        name="reranker",
                        status="failed",
                        hit_count=len(reranked),
                        error=str(exc),
                        recovery_action="fallback_fused_order",
                    )
                )
        else:
            reranked = fused[: min(plan.rerank_k, len(fused))] if fused else []
            tool_statuses.append(
                ToolExecutionTrace(name="reranker", status="skipped", hit_count=len(reranked))
            )

        reranked, injected_spec_anchor = (
            self._ensure_spec_anchor(plan, fused_candidates, reranked) if profile.enable_spec_anchor else (reranked, False)
        )
        if injected_spec_anchor:
            recovery_actions.append("preserve_spec_anchor")
            tool_statuses.append(
                ToolExecutionTrace(
                    name="spec_anchor",
                    status="success",
                    hit_count=1,
                    recovery_action="preserve_spec_anchor",
                )
            )
        reranked, diversified_context = self._diversify_reranked_context(plan, fused_candidates, reranked)
        if diversified_context:
            recovery_actions.append("diversify_context")
            tool_statuses.append(
                ToolExecutionTrace(
                    name="context_diversifier",
                    status="success",
                    hit_count=len(reranked),
                    recovery_action="diversify_context",
                )
            )

        used_chunk_context_fallback = False
        if reranked:
            try:
                parents = self.retriever.get_parent_documents(reranked, limit_docs=plan.parent_limit)
                if parents:
                    tool_statuses.append(
                        ToolExecutionTrace(name="parent_context", status="success", hit_count=len(parents))
                    )
                else:
                    had_recovery = True
                    used_chunk_context_fallback = True
                    recovery_actions.append("use_chunk_context_only")
                    tool_statuses.append(
                        ToolExecutionTrace(
                            name="parent_context",
                            status="failed",
                            hit_count=0,
                            error="no parent contexts found",
                            recovery_action="use_chunk_context_only",
                        )
                    )
            except Exception as exc:
                had_recovery = True
                used_chunk_context_fallback = True
                parents = []
                recovery_actions.append("use_chunk_context_only")
                tool_statuses.append(
                    ToolExecutionTrace(
                        name="parent_context",
                        status="failed",
                        hit_count=0,
                        error=str(exc),
                        recovery_action="use_chunk_context_only",
                    )
                )
        else:
            parents = []
            tool_statuses.append(
                ToolExecutionTrace(name="parent_context", status="skipped", hit_count=0)
            )

        attempt_trace = RetrievalAttemptTrace(
            attempt=attempt,
            reason=attempt_reason,
            plan=plan,
            tool_statuses=tool_statuses,
            reranked_count=len(reranked),
            parent_count=len(parents),
        )
        return RetrievalAttemptResult(
            attempt_trace=attempt_trace,
            route_outputs=route_outputs,
            fused=fused,
            reranked=reranked,
            parents=parents,
            recovery_actions=self._unique_preserving_order(recovery_actions),
            used_chunk_context_fallback=used_chunk_context_fallback,
            had_recovery=had_recovery,
        )

    @staticmethod
    def _should_retry_retrieval(attempt_trace: RetrievalAttemptTrace) -> bool:
        recall_channels = {"dense_spec", "dense_code", "bm25_all", "symbol_test_recall"}
        recall_statuses = [item for item in attempt_trace.tool_statuses if item.name in recall_channels]
        all_recall_zero = bool(recall_statuses) and all(item.hit_count == 0 for item in recall_statuses)
        has_scope_filters = bool(attempt_trace.plan.stage_filters or attempt_trace.plan.experiment_filters)
        if attempt_trace.plan.scope_locked and attempt_trace.reranked_count > 0:
            return False
        return (
            attempt_trace.reranked_count == 0
            or all_recall_zero
            or (has_scope_filters and attempt_trace.reranked_count < 2)
        )

    @staticmethod
    def _build_relaxed_retry_plan(plan: RetrievalPlan) -> RetrievalPlan:
        update = {
            "canonical_query": plan.original_query,
            "top_k": min(plan.top_k + 8, 40),
            "rerank_k": min(plan.rerank_k + 4, 12),
            "parent_limit": min(plan.parent_limit + 1, 6),
        }
        if plan.scope_locked:
            update["plan_reason"] = f"{plan.plan_reason} 初次证据偏弱，但保留显式实验锚定，仅放宽召回规模重试。"
        else:
            update["plan_reason"] = f"{plan.plan_reason} 初次证据偏弱，放宽过滤并改回原问题重试。"
            update["stage_filters"] = []
            update["experiment_filters"] = []
            update["target_experiments"] = []
            update["scope_source"] = "none"
        return plan.model_copy(update=update)

    @staticmethod
    def _ensure_spec_anchor(
        plan: RetrievalPlan,
        fused: list[RetrievedChunk],
        reranked: list[RetrievedChunk],
    ) -> tuple[list[RetrievedChunk], bool]:
        if plan.intent not in {"impl_locate", "bug_reason"}:
            return reranked, False
        spec_types = {"teaching_spec", "lab_spec", "guide", "rubric"}
        if any(chunk.asset_type in spec_types for chunk in reranked):
            return reranked, False
        anchor = next((chunk for chunk in fused if chunk.asset_type in spec_types), None)
        if anchor is None:
            return reranked, False

        updated = list(reranked)
        if len(updated) >= plan.rerank_k and updated:
            updated = updated[:-1]
        updated.insert(1 if updated else 0, anchor)

        deduped: list[RetrievedChunk] = []
        seen_chunk_ids: set[str] = set()
        for chunk in updated:
            if chunk.chunk_id in seen_chunk_ids:
                continue
            seen_chunk_ids.add(chunk.chunk_id)
            deduped.append(chunk)
            if len(deduped) >= plan.rerank_k:
                break
        return deduped, True

    @staticmethod
    def _chunk_family(chunk: RetrievedChunk) -> str:
        if chunk.asset_type in {"teaching_spec", "lab_spec", "guide", "rubric"}:
            return "spec"
        if chunk.asset_type in {"workspace_code", "upstream_code"}:
            return "code"
        if chunk.asset_type == "test_case":
            return "test"
        return chunk.asset_type

    @classmethod
    def _diversify_reranked_context(
        cls,
        plan: RetrievalPlan,
        fused: list[RetrievedChunk],
        reranked: list[RetrievedChunk],
    ) -> tuple[list[RetrievedChunk], bool]:
        if not reranked:
            return reranked, False

        limit = max(1, plan.rerank_k)
        selected: list[RetrievedChunk] = []
        seen_chunk_ids: set[str] = set()
        parent_counts: Counter[str] = Counter()
        path_counts: Counter[str] = Counter()

        def add(chunk: RetrievedChunk, *, force: bool = False) -> bool:
            if chunk.chunk_id in seen_chunk_ids:
                return False
            family = cls._chunk_family(chunk)
            parent_key = chunk.parent_id or chunk.asset_id
            path_key = chunk.path or chunk.asset_id
            if not force:
                parent_cap = 2 if family in {"code", "test"} else 3
                path_cap = 2 if family in {"code", "test"} else 3
                if parent_counts[parent_key] >= parent_cap or path_counts[path_key] >= path_cap:
                    return False
            selected.append(chunk)
            seen_chunk_ids.add(chunk.chunk_id)
            parent_counts[parent_key] += 1
            path_counts[path_key] += 1
            return True

        for chunk in reranked:
            add(chunk)
            if len(selected) >= limit:
                break

        candidates = list(reranked) + [chunk for chunk in fused if chunk.chunk_id not in seen_chunk_ids]
        candidate_families = {cls._chunk_family(chunk) for chunk in candidates}
        required_families = ["spec"]
        if plan.intent in {"impl_locate", "bug_reason"}:
            required_families.append("code")
            if "test" in candidate_families:
                required_families.append("test")

        def force_insert(chunk: RetrievedChunk, index: int) -> None:
            nonlocal selected
            selected = [item for item in selected if item.chunk_id != chunk.chunk_id]
            selected.insert(min(index, len(selected)), chunk)
            del selected[limit:]

        for family in required_families:
            if any(cls._chunk_family(chunk) == family for chunk in selected):
                continue
            replacement = next((chunk for chunk in candidates if cls._chunk_family(chunk) == family), None)
            if replacement is None:
                continue
            index = 0 if family == "code" else 1 if family == "spec" else min(3, len(selected))
            force_insert(replacement, index)
            seen_chunk_ids.add(replacement.chunk_id)

        if len(selected) < limit:
            for chunk in candidates:
                add(chunk)
                if len(selected) >= limit:
                    break

        original_ids = [chunk.chunk_id for chunk in reranked[:limit]]
        selected_ids = [chunk.chunk_id for chunk in selected[:limit]]
        return selected[:limit], selected_ids != original_ids

    @staticmethod
    def _select_best_attempt(
        initial_attempt: RetrievalAttemptResult,
        retry_attempt: RetrievalAttemptResult,
    ) -> RetrievalAttemptResult:
        initial_score = (
            initial_attempt.attempt_trace.reranked_count,
            initial_attempt.attempt_trace.parent_count,
        )
        retry_score = (
            retry_attempt.attempt_trace.reranked_count,
            retry_attempt.attempt_trace.parent_count,
        )
        if retry_score > initial_score:
            return retry_attempt
        if initial_attempt.attempt_trace.reranked_count == 0 and retry_attempt.attempt_trace.reranked_count > 0:
            return retry_attempt
        return initial_attempt

    def _run_retrieval(self, plan: RetrievalPlan) -> RetrievalResult:
        initial_attempt = self._execute_retrieval_attempt(plan, "primary_plan", attempt=1)
        attempts = [initial_attempt.attempt_trace]
        retry_attempt: RetrievalAttemptResult | None = None
        if self._should_retry_retrieval(initial_attempt.attempt_trace):
            retry_plan = self._build_relaxed_retry_plan(plan)
            retry_attempt = self._execute_retrieval_attempt(retry_plan, "relaxed_retry", attempt=2)
            attempts.append(retry_attempt.attempt_trace)

        selected_attempt_result = (
            self._select_best_attempt(initial_attempt, retry_attempt) if retry_attempt is not None else initial_attempt
        )
        selected_attempt = selected_attempt_result.attempt_trace.attempt

        recovery_actions = list(initial_attempt.recovery_actions)
        if retry_attempt is not None:
            recovery_actions.append("relaxed_retry")
            recovery_actions.extend(retry_attempt.recovery_actions)
        recovery_actions = self._unique_preserving_order(recovery_actions)

        retrieval_decision = RetrievalDecision(
            action="retrieve_after_retry" if selected_attempt == 2 else "retrieve",
            reason=(
                "初次检索证据偏弱，已放宽范围并自动重试。"
                if selected_attempt == 2
                else "问题具备足够上下文，执行检索。"
            ),
            selected_attempt=selected_attempt,
            recovery_actions=recovery_actions,
        )
        trace = {
            "plan": selected_attempt_result.attempt_trace.plan.model_dump(),
            "attempts": [item.model_dump() for item in attempts],
            "selected_attempt": selected_attempt,
            "retrieval_decision": retrieval_decision.model_dump(),
            "recovery_actions": recovery_actions,
            "used_chunk_context_fallback": selected_attempt_result.used_chunk_context_fallback,
            "recall_routes": [
                {
                    "route_name": output["route_name"],
                    "hits": [
                        {
                            "chunk_id": chunk.chunk_id,
                            "asset_id": chunk.asset_id,
                            "asset_type": chunk.asset_type,
                            "path": chunk.path,
                            "score": chunk.score,
                        }
                        for chunk in output["hits"]
                    ],
                }
                for output in selected_attempt_result.route_outputs
            ],
            "fused": [
                {
                    "chunk_id": chunk.chunk_id,
                    "asset_id": chunk.asset_id,
                    "asset_type": chunk.asset_type,
                    "path": chunk.path,
                    "score": chunk.score,
                }
                for chunk in selected_attempt_result.fused
            ],
            "reranked": [
                {
                    "chunk_id": chunk.chunk_id,
                    "asset_id": chunk.asset_id,
                    "asset_type": chunk.asset_type,
                    "path": chunk.path,
                    "score": chunk.score,
                }
                for chunk in selected_attempt_result.reranked
            ],
            "selected_contexts": [
                {
                    "parent_id": parent.parent_id,
                    "asset_id": parent.asset_id,
                    "asset_type": parent.asset_type,
                    "path": parent.path,
                    "score": parent.score,
                    "text": parent.text[:900],
                }
                for parent in selected_attempt_result.parents
            ],
            "fused_ids": [chunk.chunk_id for chunk in selected_attempt_result.fused],
            "reranked_ids": [chunk.chunk_id for chunk in selected_attempt_result.reranked],
            "parent_ids": [parent.parent_id for parent in selected_attempt_result.parents],
        }
        insufficient_evidence = len(selected_attempt_result.reranked) == 0
        return RetrievalResult(
            chunks=selected_attempt_result.reranked,
            parents=selected_attempt_result.parents,
            trace=trace,
            insufficient_evidence=insufficient_evidence,
            recovery_actions=recovery_actions,
            selected_attempt=selected_attempt,
            used_chunk_context_fallback=selected_attempt_result.used_chunk_context_fallback,
            attempt_trace=selected_attempt_result.attempt_trace,
        )

    def _summarize_session(self, state: SessionState, latest_message: str) -> str:
        preference_summary = ",".join(f"{key}={value}" for key, value in state.active_preferences.items()) or "none"
        focus_summary = ",".join(self._focus_anchors(state)[:4]) or "none"
        parts = [
            f"intent={state.intent}",
            f"learning_goal={state.learning_goal}",
            f"stage={state.current_stage or 'unknown'}",
            f"artifact={state.current_artifact_id or 'unknown'}",
            f"preferences={preference_summary}",
            f"focus={focus_summary}",
            f"low_evidence_streak={state.low_evidence_streak}",
            f"latest={latest_message[:120]}",
        ]
        return "; ".join(parts)
