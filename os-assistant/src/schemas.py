from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


RouteType = Literal["retrieve", "summarize", "clarify"]
ConfidenceType = Literal["low", "medium", "high"]
QueryStyleType = Literal["list", "detail", "general"]
QueryIntentType = Literal["concept_explain", "impl_locate", "bug_reason", "compare", "summary", "clarify_needed"]
LearningGoalType = Literal["concept", "implementation", "debug", "comparison", "summary", "unknown"]
AnswerModeType = Literal[
    "default",
    "explain_simple",
    "locate_code",
    "hint_only",
    "learning_path",
    "debug_workflow",
    "practice",
]
AssignmentPolicyType = Literal["normal", "minimal_hint"]
ScopeArtifactKindType = Literal["experiment", "stage", "none"]
AssetType = Literal["teaching_spec", "lab_spec", "workspace_code", "upstream_code", "test_case", "guide", "rubric", "external_doc"]
SourceRootType = Literal["new_os_lab", "upstream_repo", "legacy_raw_docs", "external_web"]
VisibilityType = Literal["student_visible", "teacher_hidden", "mixed"]
EvidenceKindType = Literal["spec", "code", "test", "guide", "rubric"]
MessageRoleType = Literal["system", "user", "assistant"]
SessionStatusType = Literal["active", "closed"]
RetrievalActionType = Literal["skip", "retrieve", "retrieve_after_retry"]
ToolExecutionStatusType = Literal["success", "failed", "skipped"]
ToolPolicyStatusType = Literal["allowed", "blocked", "unavailable"]
ToolAuditStatusType = Literal["success", "failed", "blocked", "skipped", "timeout"]
MCPModeType = Literal["disabled", "local_only", "local_plus_mcp"]
ScopeSourceType = Literal["none", "session", "explicit", "inferred"]
ContextSourceType = Literal["none", "session", "explicit", "inferred", "manual", "mixed"]
PreferenceKeyType = Literal[
    "language",
    "answer_verbosity",
    "teaching_order",
    "evidence_preference",
    "scope_granularity",
    "followup_style",
]


class RouterDecision(BaseModel):
    route: RouteType
    reason: str = Field(min_length=2, max_length=300)


class QueryStyleDecision(BaseModel):
    style: QueryStyleType
    reason: str = Field(min_length=2, max_length=300)


class QueryIntentDecision(BaseModel):
    intent: QueryIntentType
    learning_goal: LearningGoalType = "unknown"
    reason: str = Field(min_length=2, max_length=400)


class ScopeResolutionDecision(BaseModel):
    stage: str = ""
    experiment: str = ""
    artifact_kind: ScopeArtifactKindType = "none"
    artifact_id: str = ""
    confidence: ConfidenceType = "low"
    reason: str = Field(min_length=2, max_length=300)


class DocumentAsset(BaseModel):
    asset_id: str = Field(min_length=1)
    asset_type: AssetType
    source_root: SourceRootType
    stage: str = ""
    experiment: str = ""
    concept_atom_ids: list[str] = Field(default_factory=list)
    chapter_or_module: str = ""
    path: str = Field(min_length=1)
    language: str = ""
    symbol_names: list[str] = Field(default_factory=list)
    test_names: list[str] = Field(default_factory=list)
    visibility: VisibilityType = "student_visible"
    evidence_kind: EvidenceKindType
    title: str = Field(min_length=1)
    summary: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    source_id: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    quote: str = Field(min_length=1)


class EvidenceItem(BaseModel):
    asset_id: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    asset_type: AssetType
    evidence_kind: EvidenceKindType
    title: str = ""
    snippet: str = Field(min_length=1)
    relevance_reason: str = Field(min_length=1)
    focus_hint: str = ""
    follow_up_prompt: str = ""
    score: float = 0.0
    symbol_names: list[str] = Field(default_factory=list)
    test_names: list[str] = Field(default_factory=list)


class ImplementationReference(BaseModel):
    asset_id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    module: str = ""
    symbols: list[str] = Field(default_factory=list)
    tests: list[str] = Field(default_factory=list)
    explanation: str = Field(min_length=1)


class ContextInference(BaseModel):
    stage: str = ""
    experiment: str = ""
    artifact_kind: ScopeArtifactKindType = "none"
    artifact_id: str = ""
    task_type: LearningGoalType = "unknown"
    source: ContextSourceType = "none"
    confidence: ConfidenceType = "low"
    rationale: str = ""


class LearningPathStep(BaseModel):
    title: str = Field(min_length=1)
    stage: str = ""
    experiment: str = ""
    goal: str = ""
    why_this_now: str = ""
    first_action: str = ""
    sample_prompt: str = ""


class PracticeQuestion(BaseModel):
    prompt: str = Field(min_length=1)
    expected_focus: str = ""
    hint: str = ""


class TeachingAnswer(BaseModel):
    route: RouteType
    direct_answer: str = Field(min_length=1)
    concept_explanation: str = Field(min_length=1)
    summary: str = ""
    course_mapping: str = ""
    answer_mode: AnswerModeType = "default"
    confidence_explanation: str = ""
    course_version: str = ""
    implementation_mapping: list[ImplementationReference] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    common_misunderstandings: list[str] = Field(default_factory=list)
    misconceptions: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    validation_steps: list[str] = Field(default_factory=list)
    debug_checks: list[str] = Field(default_factory=list)
    learning_path: list[LearningPathStep] = Field(default_factory=list)
    practice_questions: list[PracticeQuestion] = Field(default_factory=list)
    context_inference: ContextInference = Field(default_factory=ContextInference)
    degraded_reason: str = ""
    confidence: ConfidenceType = "low"
    needs_clarification: bool = False
    clarification_question: str | None = None
    session_actions: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_clarification_contract(self) -> "TeachingAnswer":
        if self.route == "clarify":
            if not self.needs_clarification:
                raise ValueError("clarify route must set needs_clarification=True")
            if not self.clarification_question:
                raise ValueError("clarify route must set clarification_question")
        return self


class AnswerResponse(BaseModel):
    route: RouteType
    answer: str = Field(min_length=1)
    citations: list[Citation] = Field(default_factory=list)
    confidence: ConfidenceType = "low"
    needs_clarification: bool = False
    clarification_question: str | None = None

    @model_validator(mode="after")
    def validate_clarification_contract(self) -> "AnswerResponse":
        if self.route == "clarify":
            if not self.needs_clarification:
                raise ValueError("clarify route must set needs_clarification=True")
            if not self.clarification_question:
                raise ValueError("clarify route must set clarification_question")
        else:
            if self.needs_clarification:
                raise ValueError("retrieve/summarize route must not set needs_clarification=True")
        return self


class ClarifyState(BaseModel):
    unresolved_slots: list[str] = Field(default_factory=list)
    slot_values: dict[str, str] = Field(default_factory=dict)
    candidate_hints: list[str] = Field(default_factory=list)
    circuit_open: bool = False
    reason: str = ""


class RetrievalDecision(BaseModel):
    action: RetrievalActionType
    reason: str = Field(min_length=2, max_length=400)
    selected_attempt: int = Field(default=0, ge=0)
    recovery_actions: list[str] = Field(default_factory=list)


class ToolExecutionTrace(BaseModel):
    name: str = Field(min_length=1)
    status: ToolExecutionStatusType
    hit_count: int = Field(default=0, ge=0)
    error: str = ""
    recovery_action: str = ""


class RetrievalPlan(BaseModel):
    intent: QueryIntentType
    learning_goal: LearningGoalType = "unknown"
    original_query: str = Field(min_length=1)
    canonical_query: str = Field(min_length=1)
    plan_reason: str = Field(min_length=2, max_length=400)
    top_k: int = Field(ge=1, le=64)
    rerank_k: int = Field(ge=1, le=32)
    recall_channels: list[str] = Field(default_factory=list)
    channel_weights: dict[str, float] = Field(default_factory=dict)
    stage_filters: list[str] = Field(default_factory=list)
    experiment_filters: list[str] = Field(default_factory=list)
    target_experiments: list[str] = Field(default_factory=list)
    asset_type_filters: list[str] = Field(default_factory=list)
    parent_limit: int = Field(default=4, ge=1, le=12)
    requires_llm_rerank: bool = False
    prompt_context_mode: str = "teaching"
    scope_source: ScopeSourceType = "none"
    scope_locked: bool = False


class RetrievalAttemptTrace(BaseModel):
    attempt: int = Field(ge=1)
    reason: str = Field(min_length=2, max_length=300)
    plan: RetrievalPlan
    tool_statuses: list[ToolExecutionTrace] = Field(default_factory=list)
    reranked_count: int = Field(default=0, ge=0)
    parent_count: int = Field(default=0, ge=0)


class UserPreferenceMemory(BaseModel):
    memory_id: str = ""
    user_id: str = ""
    key: PreferenceKeyType
    value: str = Field(min_length=1)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source_turn_id: str = ""
    created_at: datetime = Field(default_factory=_utcnow)
    last_seen_at: datetime = Field(default_factory=_utcnow)
    archived: bool = False


class MemoryTrace(BaseModel):
    active_user_id: str = ""
    recalled: list[UserPreferenceMemory] = Field(default_factory=list)
    wrote: list[UserPreferenceMemory] = Field(default_factory=list)
    recalled_count: int = Field(default=0, ge=0)
    wrote_count: int = Field(default=0, ge=0)
    preference_only_update: bool = False
    extraction_reason: str = ""


class ToolPolicyDecision(BaseModel):
    tool_name: str = Field(min_length=1)
    status: ToolPolicyStatusType
    reason: str = Field(min_length=2, max_length=400)
    normalized_args: dict[str, Any] = Field(default_factory=dict)


class ToolAuditRecord(BaseModel):
    audit_id: str = ""
    tool_name: str = Field(min_length=1)
    status: ToolAuditStatusType
    args: dict[str, Any] = Field(default_factory=dict)
    policy: dict[str, Any] = Field(default_factory=dict)
    outcome: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=_utcnow)


class PlannerDecision(BaseModel):
    route: RouteType
    intent: QueryIntentType
    learning_goal: LearningGoalType = "unknown"
    reason: str = Field(min_length=2, max_length=400)
    retrieval_decision: RetrievalDecision
    retrieval_plan: RetrievalPlan | None = None
    strategy_reason: str = ""
    strategy_factors: list[str] = Field(default_factory=list)
    memory_applied: list[UserPreferenceMemory] = Field(default_factory=list)
    memory_trace: MemoryTrace = Field(default_factory=MemoryTrace)
    mcp_mode: MCPModeType = "disabled"
    mcp_domains: list[str] = Field(default_factory=list)
    preference_update_only: bool = False
    clarify_state: ClarifyState | None = None
    decision_time: datetime = Field(default_factory=_utcnow)
    decision_source: str = "planner_agent"
    selected_context_source: str = "none"


class PlanRevisionDecision(BaseModel):
    applied: bool = False
    reason: str = ""
    updated_plan: RetrievalPlan | None = None
    updated_mcp_mode: MCPModeType = "disabled"


class ExecutionOutcome(BaseModel):
    selected_context_source: str = "none"
    insufficient_evidence: bool = False
    reranked_count: int = Field(default=0, ge=0)
    parent_count: int = Field(default=0, ge=0)
    used_mcp: bool = False
    had_recovery: bool = False
    recovery_actions: list[str] = Field(default_factory=list)
    tool_audits: list[ToolAuditRecord] = Field(default_factory=list)
    executor_trace: dict[str, Any] = Field(default_factory=dict)


class SessionState(BaseModel):
    intent: QueryIntentType = "clarify_needed"
    learning_goal: LearningGoalType = "unknown"
    answer_mode: AnswerModeType = "default"
    current_stage: str = ""
    current_artifact_kind: str = ""
    current_artifact_id: str = ""
    course_version: str = ""
    context_source: ContextSourceType = "none"
    manual_task_type: LearningGoalType = "unknown"
    manual_answer_mode: AnswerModeType = "default"
    clarify_round: int = 0
    confidence_streak: int = 0
    low_evidence_streak: int = 0
    last_failure_reason: str = ""
    last_retrieval_plan: RetrievalPlan | None = None
    last_retrieval_decision: RetrievalDecision | None = None
    clarify_state: ClarifyState = Field(default_factory=ClarifyState)
    session_summary: str = ""
    latest_query: str = ""
    latest_route: RouteType = "clarify"
    active_user_id: str = ""
    active_preferences: dict[str, str] = Field(default_factory=dict)
    last_plan_revision_reason: str = ""
    last_focus_paths: list[str] = Field(default_factory=list)
    last_focus_symbols: list[str] = Field(default_factory=list)
    last_focus_tests: list[str] = Field(default_factory=list)
    last_focus_experiment: str = ""
    last_focus_stage: str = ""
    last_answer_digest: str = ""


class TurnRecord(BaseModel):
    turn_id: str = Field(min_length=1)
    session_id: str = Field(min_length=1)
    turn_index: int = Field(ge=0)
    user_message: str = Field(min_length=1)
    assistant_answer: TeachingAnswer
    session_state_snapshot: SessionState
    retrieval_trace: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SessionRecord(BaseModel):
    session_id: str = Field(min_length=1)
    status: SessionStatusType = "active"
    state: SessionState = Field(default_factory=SessionState)
    created_at: datetime
    updated_at: datetime
    user_id: str | None = None


class CreateSessionRequest(BaseModel):
    initial_message: str | None = None
    user_id: str | None = None
    variant: str | None = None


class CreateSessionResponse(BaseModel):
    session_id: str
    status: SessionStatusType
    state: SessionState
    user_id: str | None = None


class MessageRequest(BaseModel):
    message: str = Field(min_length=1)
    variant: str | None = None


class SessionContextPatchRequest(BaseModel):
    current_stage: str | None = None
    current_artifact_kind: ScopeArtifactKindType | None = None
    current_artifact_id: str | None = None
    task_type: LearningGoalType | None = None
    answer_mode: AnswerModeType | None = None
    course_version: str | None = None
    clear_manual_context: bool = False


class RetrieveRequest(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=24, ge=1, le=64)
    rerank_k: int = Field(default=8, ge=1, le=32)
    user_id: str | None = None
    variant: str | None = None


class SessionAction(BaseModel):
    action: str = Field(min_length=1)
    description: str = Field(min_length=1)


class CatalogLabItem(BaseModel):
    experiment: str = ""
    stage: str = ""
    title: str = ""
    description: str = ""
    source_counts: dict[str, int] = Field(default_factory=dict)
    sample_prompts: list[str] = Field(default_factory=list)
    concept_atoms: list[str] = Field(default_factory=list)


class CatalogLabsResponse(BaseModel):
    stages: list[str] = Field(default_factory=list)
    labs: list[CatalogLabItem] = Field(default_factory=list)
    sample_prompts: list[str] = Field(default_factory=list)


class AnalyticsBucket(BaseModel):
    label: str = Field(min_length=1)
    count: int = Field(default=0, ge=0)


class InstructorAnalyticsResponse(BaseModel):
    total_sessions: int = Field(default=0, ge=0)
    total_turns: int = Field(default=0, ge=0)
    question_types: list[AnalyticsBucket] = Field(default_factory=list)
    question_clusters: list[AnalyticsBucket] = Field(default_factory=list)
    labs_with_confusion: list[AnalyticsBucket] = Field(default_factory=list)
    misconceptions: list[AnalyticsBucket] = Field(default_factory=list)
    degradation_events: list[AnalyticsBucket] = Field(default_factory=list)


class TeacherConfigPayload(BaseModel):
    default_course_version: str = ""
    default_answer_mode: AnswerModeType = "default"
    assignment_policy: AssignmentPolicyType = "normal"
    allow_external_docs: bool = True


class UserLearningProfile(BaseModel):
    user_id: str
    course_version: str = ""
    preferences: dict[str, str] = Field(default_factory=dict)
    visited_labs: list[str] = Field(default_factory=list)
    recent_answer_modes: list[str] = Field(default_factory=list)
    misconception_hotspots: list[str] = Field(default_factory=list)
    recommended_next_modes: list[str] = Field(default_factory=list)


class TraceResponse(BaseModel):
    session_id: str
    turn_id: str
    retrieval_trace: dict[str, Any] = Field(default_factory=dict)
    session_state_snapshot: SessionState
    answer_text: str = ""
    contexts: list[str] = Field(default_factory=list)
    evidence_items: list[EvidenceItem] = Field(default_factory=list)
    planner_trace: dict[str, Any] = Field(default_factory=dict)
    executor_trace: dict[str, Any] = Field(default_factory=dict)
    memory_trace: dict[str, Any] = Field(default_factory=dict)
    tool_audits: list[ToolAuditRecord] = Field(default_factory=list)


def teaching_to_legacy_answer(answer: TeachingAnswer) -> AnswerResponse:
    citations = [
        Citation(
            source_id=item.asset_id,
            chunk_id=item.chunk_id,
            quote=item.snippet,
        )
        for item in answer.evidence[:5]
    ]
    answer_text = answer.direct_answer
    if answer.concept_explanation and answer.concept_explanation not in answer_text:
        answer_text = f"{answer.direct_answer}\n\n{answer.concept_explanation}".strip()
    return AnswerResponse(
        route=answer.route,
        answer=answer_text,
        citations=citations,
        confidence=answer.confidence,
        needs_clarification=answer.needs_clarification,
        clarification_question=answer.clarification_question,
    )
