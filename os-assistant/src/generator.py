from __future__ import annotations

import json
import logging
import re
from typing import Iterable

from src.config import get_settings
from src.errors import StrictModeUnavailableError
from src.pedagogy import (
    COURSE_VERSION,
    STARTER_PATH,
    debug_workflow_for,
    is_beginner_question,
    misconceptions_for,
    practice_questions_for,
    safe_hints_for,
)
from src.retriever import ParentDocument, RetrievedChunk, format_context, format_parent_context
from src.schemas import (
    AnswerResponse,
    ContextInference,
    EvidenceItem,
    ImplementationReference,
    LearningPathStep,
    PracticeQuestion,
    SessionState,
    TeachingAnswer,
    teaching_to_legacy_answer,
)

logger = logging.getLogger(__name__)

_SPEC_ASSET_TYPES = {"teaching_spec", "lab_spec", "guide", "rubric", "external_doc"}
_CODE_ASSET_TYPES = {"workspace_code", "upstream_code", "test_case"}


class AnswerGenerator:
    _RAW_JSON_MODELS = {
        "qwen2.5-7b-instruct",
        "qwen2.5-32b-instruct",
        "qwen2.5-72b-instruct",
        "qwen-max-latest",
        "qwen-max-0428",
    }
    _PLACEHOLDER_FRAGMENTS = (
        "the direct answer to the student's question",
        "explanation of the concept based on the provided evidence",
        "path/to/implementation",
        "snippet from the teaching spec",
        "relevance to the student's question",
        "how the implementation relates to the concept and evidence",
    )

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None
        self._raw_client = None

    def _answer_models(self) -> list[str]:
        models = [self.settings.answer_model.strip(), self.settings.answer_fallback_model.strip()]
        ordered: list[str] = []
        for model in models:
            if model and model not in ordered:
                ordered.append(model)
        return ordered

    def _get_raw_client(self):
        if self._raw_client is not None:
            return self._raw_client
        if not self.settings.openai_api_key:
            if self.settings.allow_degraded_mode:
                return None
            raise StrictModeUnavailableError("answer model unavailable: OPENAI_API_KEY is missing")

        try:
            from openai import OpenAI

            self._raw_client = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url or None,
                max_retries=0,
            )
            return self._raw_client
        except Exception as exc:
            if self.settings.allow_degraded_mode:
                return None
            raise StrictModeUnavailableError(f"answer model unavailable: {exc}") from exc

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import instructor
            raw = self._get_raw_client()
            if raw is None:
                return None
            self._client = instructor.from_openai(raw)
            return self._client
        except Exception as exc:
            if self.settings.allow_degraded_mode:
                return None
            raise StrictModeUnavailableError(f"answer model unavailable: {exc}") from exc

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
    def _default_evidence(chunks: list[RetrievedChunk], limit: int = 5) -> list[EvidenceItem]:
        items: list[EvidenceItem] = []
        seen_keys: set[tuple[str, str]] = set()
        for chunk in chunks[:limit]:
            dedupe_key = (chunk.asset_id, chunk.path)
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)
            items.append(
                EvidenceItem(
                    asset_id=chunk.asset_id,
                    chunk_id=chunk.chunk_id,
                    path=chunk.path,
                    asset_type=chunk.asset_type,  # type: ignore[arg-type]
                    evidence_kind=chunk.evidence_kind or "code",  # type: ignore[arg-type]
                    title=chunk.title,
                    snippet=chunk.text.strip().replace("\n", " ")[:260],
                    relevance_reason=f"来自 {chunk.asset_type}，与当前问题和检索计划高相关。",
                    focus_hint=AnswerGenerator._focus_hint_for_chunk(chunk),
                    follow_up_prompt=AnswerGenerator._follow_up_prompt_for_chunk(chunk),
                    score=chunk.score,
                    symbol_names=chunk.symbol_names,
                    test_names=chunk.test_names,
                )
            )
        return items

    @staticmethod
    def _truncate_text(text: str, limit: int) -> str:
        normalized = re.sub(r"\s+", " ", text or "").strip()
        if limit <= 0 or len(normalized) <= limit:
            return normalized
        return normalized[: max(0, limit - 1)].rstrip() + "…"

    @staticmethod
    def _focus_hint_for_chunk(chunk: RetrievedChunk) -> str:
        if chunk.symbol_names:
            return f"先看 `{chunk.symbol_names[0]}` 附近的行为边界和状态更新。"
        if chunk.test_names:
            return f"先对照 `{chunk.test_names[0]}` 的预期输入输出。"
        if chunk.asset_type in {"teaching_spec", "lab_spec", "guide", "rubric"}:
            return "先看这段对行为约束、边界条件和完成标准的描述。"
        location = chunk.chapter_or_module or chunk.path.rsplit("/", 1)[-1]
        return f"先看 `{location}` 里与当前问题最接近的段落。"

    @staticmethod
    def _follow_up_prompt_for_chunk(chunk: RetrievedChunk) -> str:
        if chunk.symbol_names:
            return f"可以继续问：`{chunk.symbol_names[0]}` 为什么必须这样实现？"
        if chunk.test_names:
            return f"可以继续问：`{chunk.test_names[0]}` 在验证什么行为？"
        target = chunk.path.rsplit("/", 1)[-1] or chunk.title
        return f"可以继续问：`{target}` 这一段和当前问题是什么关系？"

    def _preference_prompt(self, session_state: SessionState) -> str:
        prefs = session_state.active_preferences
        if not prefs:
            return "无额外偏好。"
        mappings = {
            "language": "回答语言",
            "answer_verbosity": "详略偏好",
            "teaching_order": "讲解顺序",
            "evidence_preference": "证据密度",
            "scope_granularity": "粒度偏好",
            "followup_style": "后续建议风格",
        }
        return "；".join(f"{mappings.get(key, key)}={value}" for key, value in prefs.items())

    def _build_evidence_dossier(
        self,
        *,
        question: str,
        chunks: list[RetrievedChunk],
        context_docs: list[ParentDocument],
        evidence_items: list[EvidenceItem],
        mappings: list[ImplementationReference],
    ) -> str:
        lines: list[str] = []
        lines.append(f"Question anchors: {', '.join(self._question_anchor_terms(question)[:6]) or 'none'}")
        if mappings:
            lines.append("Implementation map:")
            for mapping in mappings[:3]:
                lines.append(
                    f"- path={mapping.path}; module={mapping.module or 'unknown'}; "
                    f"symbols={','.join(mapping.symbols[:4]) or 'none'}; tests={','.join(mapping.tests[:4]) or 'none'}"
                )

        grouped: list[tuple[str, list[RetrievedChunk]]] = [
            ("Knowledge/spec", [chunk for chunk in chunks if chunk.asset_type in _SPEC_ASSET_TYPES]),
            ("Code", [chunk for chunk in chunks if chunk.asset_type in _CODE_ASSET_TYPES]),
        ]
        if any(item.asset_type == "test_case" for item in chunks):
            grouped.append(("Tests", [chunk for chunk in chunks if chunk.asset_type == "test_case"]))

        used_ids: set[str] = set()
        for title, group in grouped:
            picked = [chunk for chunk in group if chunk.chunk_id not in used_ids][:2]
            if not picked:
                continue
            lines.append(f"{title}:")
            for chunk in picked:
                used_ids.add(chunk.chunk_id)
                snippet = self._truncate_text(chunk.text, 360)
                lines.append(
                    f"- asset_type={chunk.asset_type}; path={chunk.path}; module={chunk.chapter_or_module or 'unknown'}; "
                    f"symbols={','.join(chunk.symbol_names[:4]) or 'none'}; tests={','.join(chunk.test_names[:4]) or 'none'}; "
                    f"snippet={snippet}"
                )

        if context_docs:
            lines.append("Parent context:")
            for parent in context_docs[:3]:
                lines.append(
                    f"- asset_type={parent.asset_type}; path={parent.path}; snippet={self._truncate_text(parent.text, 420)}"
                )

        if evidence_items:
            lines.append("Selected evidence:")
            for item in evidence_items[:4]:
                lines.append(
                    f"- path={item.path}; kind={item.evidence_kind}; snippet={item.snippet}; reason={item.relevance_reason}"
                )
        return "\n".join(lines)

    @classmethod
    def _default_mapping(
        cls,
        chunks: list[RetrievedChunk],
        limit: int = 3,
        *,
        question: str = "",
    ) -> list[ImplementationReference]:
        mappings: list[ImplementationReference] = []
        anchor_terms = cls._question_anchor_terms(question)
        candidates = [chunk for chunk in chunks if chunk.asset_type in {"workspace_code", "upstream_code", "test_case"}]
        seen_paths: set[str] = set()

        def mapping_score(chunk: RetrievedChunk) -> tuple[int, float]:
            lowered = " ".join(
                [
                    chunk.path.lower(),
                    chunk.chapter_or_module.lower(),
                    " ".join(symbol.lower() for symbol in chunk.symbol_names[:12]),
                    " ".join(test.lower() for test in chunk.test_names[:12]),
                    chunk.text[:220].lower(),
                ]
            )
            anchor_hits = sum(1 for term in anchor_terms if term and term in lowered)
            return (anchor_hits, float(chunk.score))

        candidates.sort(key=mapping_score, reverse=True)
        for chunk in candidates:
            if chunk.path in seen_paths:
                continue
            seen_paths.add(chunk.path)
            mappings.append(
                ImplementationReference(
                    asset_id=chunk.asset_id,
                    path=chunk.path,
                    module=chunk.chapter_or_module,
                    symbols=chunk.symbol_names[:6],
                    tests=chunk.test_names[:6],
                    explanation=f"该片段位于 {chunk.chapter_or_module or chunk.path}，是概念在实现中的直接落点。",
                )
                )
            if len(mappings) >= limit:
                break
        return mappings

    @classmethod
    def _contains_placeholder(cls, text: str) -> bool:
        lowered = (text or "").lower()
        return any(fragment in lowered for fragment in cls._PLACEHOLDER_FRAGMENTS)

    @staticmethod
    def _first_grounded_line(text: str) -> str:
        normalized = re.sub(r"\s+", " ", text or "").strip()
        normalized = re.sub(r"^#+\s*", "", normalized)
        normalized = normalized.replace("`", "")
        if not normalized:
            return ""
        sentences = re.split(r"(?<=[。！？.!?])\s+", normalized)
        for sentence in sentences:
            sentence = sentence.strip(" -")
            if len(sentence) >= 18:
                return sentence[:220]
        return normalized[:220]

    def _compact_trace_for_prompt(self, retrieval_trace: dict | None) -> str:
        if not isinstance(retrieval_trace, dict):
            return "{}"
        plan = retrieval_trace.get("plan", {})
        decision = retrieval_trace.get("retrieval_decision", {})
        compact = {
            "retrieval_decision": {
                "action": decision.get("action", ""),
                "selected_attempt": decision.get("selected_attempt", 0),
            },
            "plan": {
                "intent": plan.get("intent", ""),
                "learning_goal": plan.get("learning_goal", ""),
                "canonical_query": plan.get("canonical_query", ""),
                "stage_filters": plan.get("stage_filters", []),
                "experiment_filters": plan.get("experiment_filters", []),
                "target_experiments": plan.get("target_experiments", []),
                "scope_locked": plan.get("scope_locked", False),
            },
            "selected_context_source": retrieval_trace.get("selected_context_source", "none"),
            "selected_attempt": retrieval_trace.get("selected_attempt", 0),
            "recovery_actions": retrieval_trace.get("recovery_actions", []),
        }
        payload = json.dumps(compact, ensure_ascii=False)
        return self._truncate_text(payload, self.settings.answer_trace_char_budget)

    @staticmethod
    def _question_anchor_terms(question: str) -> list[str]:
        lowered = (question or "").lower()
        anchors: list[str] = []
        for token in re.findall(r"[a-z_][a-z0-9_]{2,}", lowered):
            if token not in {"novice", "base", "repair", "stage", "experiment"}:
                anchors.append(token)
        for token in ("a7", "a0..a5", "sepc", "stdin", "eof", "portal", "pc"):
            if token in lowered:
                anchors.append(token)
        return list(dict.fromkeys(anchors))

    def _grounded_rewrite_answer(
        self,
        *,
        route: str,
        question: str,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
        context_docs: list[ParentDocument],
        evidence_items: list[EvidenceItem],
        mappings: list[ImplementationReference],
    ) -> TeachingAnswer:
        if route == "clarify":
            return self._clarify_answer("", session_state)

        sources = [parent.text for parent in context_docs if parent.text] or [chunk.text for chunk in chunks if chunk.text]
        grounded_lines = [self._first_grounded_line(text) for text in sources]
        grounded_lines = [line for line in grounded_lines if line]
        direct = grounded_lines[0] if grounded_lines else "当前证据只支持一个保守结论。"
        concept_parts = grounded_lines[:2] if grounded_lines else ["需要回到当前证据继续核对实现和规范。"]
        next_steps: list[str] = []
        if mappings:
            next_steps.append(f"接着回看 {mappings[0].path} 对照实现与规范。")
        answer = TeachingAnswer(
            route=route,  # type: ignore[arg-type]
            direct_answer=direct,
            concept_explanation=" ".join(concept_parts),
            implementation_mapping=mappings,
            evidence=evidence_items,
            common_misunderstandings=[],
            next_steps=next_steps[:3],
            confidence="medium" if evidence_items else "low",
            needs_clarification=False,
            clarification_question=None,
            session_actions=[],
        )
        return self._attach_mapping_summary(
            answer=answer,
            question=question,
            session_state=session_state,
        )

    @staticmethod
    def _format_mapping_summary(mapping: ImplementationReference) -> str:
        parts = [f"实现落点可先看 `{mapping.path}`"]
        if mapping.symbols:
            parts.append(f"重点函数/符号是 `{mapping.symbols[0]}`")
        elif mapping.module:
            parts.append(f"对应模块是 `{mapping.module}`")
        if mapping.tests:
            parts.append(f"相关测试可对照 `{mapping.tests[0]}`")
        return "，".join(parts) + "。"

    @classmethod
    def _needs_mapping_summary(
        cls,
        *,
        question: str,
        session_state: SessionState,
        mappings: list[ImplementationReference],
    ) -> bool:
        if not mappings:
            return False
        if session_state.learning_goal == "implementation" or session_state.intent in {"impl_locate", "bug_reason"}:
            return True
        anchor_terms = cls._question_anchor_terms(question)
        if any("_" in term for term in anchor_terms):
            return True
        if any(term in {"stdin", "portal", "waittid", "sepc", "a7", "a0..a5", "pc", "ecall"} for term in anchor_terms):
            return True
        return False

    @classmethod
    def _parse_json_object(cls, content: str) -> dict:
        text = (content or "").strip()
        if not text:
            raise ValueError("empty response body")
        try:
            payload = json.loads(text)
            if isinstance(payload, dict):
                return payload
        except Exception:
            pass
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            payload = json.loads(text[start : end + 1])
            if isinstance(payload, dict):
                return payload
        raise ValueError("response did not contain a valid JSON object")

    def _compact_parent_context(self, context_docs: list[ParentDocument], chunks: list[RetrievedChunk]) -> str:
        if context_docs:
            items: list[str] = []
            remaining = self.settings.answer_parent_context_chars
            for doc in context_docs[:3]:
                header = f"[{doc.asset_type}] {doc.path or doc.title}"
                body = self._truncate_text(doc.text, min(remaining, 1100))
                block = f"{header}: {body}"
                if len(block) > remaining:
                    block = self._truncate_text(block, remaining)
                items.append(block)
                remaining -= len(block)
                if remaining <= 120:
                    break
            return "\n".join(items)

        items = []
        remaining = self.settings.answer_parent_context_chars
        for chunk in chunks[:5]:
            header = f"[{chunk.asset_type}] {chunk.path or chunk.title}"
            body = self._truncate_text(chunk.text, min(remaining, 650))
            block = f"{header}: {body}"
            if len(block) > remaining:
                block = self._truncate_text(block, remaining)
            items.append(block)
            remaining -= len(block)
            if remaining <= 120:
                break
        return "\n".join(items)

    def _compact_evidence_items(self, evidence_items: list[EvidenceItem]) -> list[EvidenceItem]:
        compacted: list[EvidenceItem] = []
        for item in evidence_items[: self.settings.answer_evidence_limit]:
            compacted.append(
                item.model_copy(
                    update={
                        "snippet": self._truncate_text(item.snippet, self.settings.answer_evidence_snippet_chars),
                        "relevance_reason": self._truncate_text(item.relevance_reason, 90),
                    }
                )
            )
        return compacted

    def _scope_guardrails(self, question: str, retrieval_trace: dict | None) -> str:
        anchors = self._question_anchor_terms(question)
        plan = retrieval_trace.get("plan", {}) if isinstance(retrieval_trace, dict) else {}
        experiments = plan.get("target_experiments") or plan.get("experiment_filters") or []
        notes: list[str] = []
        if experiments:
            notes.append(f"目标实验范围：{', '.join(str(item) for item in experiments[:4])}")
        anchored = [term for term in anchors if term in {"portal", "from_elf", "waittid", "console_getchar", "sched_yield", "a7", "a0..a5", "sepc", "stdin", "pc"}]
        if anchored:
            notes.append(f"问题中的实现锚点：{', '.join(anchored[:6])}")
        if "portal" in anchors or "from_elf" in anchors:
            notes.append("这里的 portal / from_elf 指实验内的地址空间与装载实现，不是网络端口或远程资源门户。")
        return "\n".join(notes) or "无额外范围约束。"

    def _build_answer_prompts(
        self,
        *,
        question: str,
        session_state: SessionState,
        retrieval_trace: dict | None,
        context_block: str,
        evidence_items: list[EvidenceItem],
        evidence_dossier: str,
    ) -> list[str]:
        session_summary = self._truncate_text(session_state.session_summary or "无历史摘要", 280)
        unresolved = ", ".join(session_state.clarify_state.unresolved_slots[:4]) or "无"
        compact_trace = self._compact_trace_for_prompt(retrieval_trace)
        scope_guardrails = self._scope_guardrails(question, retrieval_trace)
        preference_block = self._preference_prompt(session_state)
        answer_mode = session_state.answer_mode or "default"
        course_version = session_state.course_version or COURSE_VERSION
        evidence_block = "\n".join(
            f"- asset_id={item.asset_id}; path={item.path}; snippet={item.snippet}; reason={item.relevance_reason}"
            for item in evidence_items
        ) or "无"

        primary = (
            f"Session summary:\n{session_summary}\n\n"
            f"Unresolved slots:\n{unresolved}\n\n"
            f"Latest user turn:\n{question}\n\n"
            f"Answer mode:\n{answer_mode}\n\n"
            f"Course version:\n{course_version}\n\n"
            f"User preferences:\n{preference_block}\n\n"
            f"Scope guardrails:\n{scope_guardrails}\n\n"
            f"Compact retrieval trace:\n{compact_trace}\n\n"
            f"Evidence dossier:\n{evidence_dossier or '无'}\n\n"
            f"Retrieved context:\n{context_block or '无'}\n\n"
            f"Evidence candidates:\n{evidence_block}\n\n"
            "要求：\n"
            "1) route 只能是 retrieve、summarize、clarify 之一。\n"
            "2) 直接回答学生当前问题，不要泛化成别的实验。\n"
            "3) 用接近授课老师的口吻：先用 1-2 句给结论，再解释机制，再明确落到这门课的 path / symbol / test，最后给下一步。\n"
            "4) implementation_mapping 必须优先引用给定证据中的代码或测试 path。\n"
            "5) concept_explanation 要显式把知识点和实现联系起来，而不是分开各说各的。\n"
            "6) 如果 evidence 里同时有 spec 和 code，至少各引用一条。\n"
            "7) 回答要能用于真实 demo：默认 350-650 中文字；locate_code / hint_only 可更短；不要写空泛套话。\n"
            "8) 如果 implementation_mapping 不为空，direct_answer 或 concept_explanation 里至少要点出一个具体 path、symbol 或 test。\n"
            "9) 不要把代码锚点词当成通用英文词去发挥。证据不足时保守，不要臆造。"
            "\n10) evidence 必须只使用给定候选证据。"
            "\n11) 如果是实现或调试问题，要给 validation_steps 或 debug_checks。"
            "\n12) 输出 answer_mode、confidence_explanation、course_version；如果是 beginner / practice / hint-only 模式，按对应模式组织答案。"
            "\n13) 优先把“老师会怎么讲”压缩成可执行结构：概念机制、代码落点、为什么容易错、如何验证。"
        )
        retry = (
            f"Question:\n{question}\n\n"
            f"Answer mode:\n{answer_mode}\n\n"
            f"Course version:\n{course_version}\n\n"
            f"User preferences:\n{preference_block}\n\n"
            f"Scope guardrails:\n{scope_guardrails}\n\n"
            f"Evidence dossier:\n{evidence_dossier}\n\n"
            f"Evidence only:\n{evidence_block}\n\n"
            "只根据上述 evidence 输出 JSON。\n"
            "route 只能是 retrieve、summarize、clarify。\n"
            "不要解释 JSON 规则，不要输出 Markdown，不要输出额外文本。"
        )
        return [primary, retry]

    @classmethod
    def _mapping_anchor_score(cls, mapping: ImplementationReference, *, question: str) -> tuple[int, int, int]:
        anchor_terms = cls._question_anchor_terms(question)
        lowered = " ".join(
            [
                mapping.path.lower(),
                mapping.module.lower(),
                " ".join(symbol.lower() for symbol in mapping.symbols[:8]),
                " ".join(test.lower() for test in mapping.tests[:8]),
            ]
        )
        anchor_hits = sum(1 for term in anchor_terms if term and term in lowered)
        path_score = int("/src/" in mapping.path or mapping.path.endswith(".rs"))
        test_score = int(bool(mapping.tests))
        return (anchor_hits, path_score, test_score)

    @classmethod
    def _prefer_best_mappings(
        cls,
        *,
        mappings: list[ImplementationReference],
        fallback_mappings: list[ImplementationReference],
        question: str,
    ) -> list[ImplementationReference]:
        if not fallback_mappings:
            return mappings
        ranked_current = sorted(
            mappings,
            key=lambda item: cls._mapping_anchor_score(item, question=question),
            reverse=True,
        )
        ranked_fallback = sorted(
            fallback_mappings,
            key=lambda item: cls._mapping_anchor_score(item, question=question),
            reverse=True,
        )
        if not ranked_current:
            return ranked_fallback
        if cls._mapping_anchor_score(ranked_fallback[0], question=question) > cls._mapping_anchor_score(
            ranked_current[0],
            question=question,
        ):
            return ranked_fallback
        return ranked_current

    def _attach_mapping_summary(
        self,
        *,
        answer: TeachingAnswer,
        question: str,
        session_state: SessionState,
    ) -> TeachingAnswer:
        if answer.route == "clarify" or not answer.implementation_mapping:
            return answer
        if not self._needs_mapping_summary(
            question=question,
            session_state=session_state,
            mappings=answer.implementation_mapping,
        ):
            return answer
        combined = f"{answer.direct_answer}\n{answer.concept_explanation}".lower()
        mapping = answer.implementation_mapping[0]
        path_hit = mapping.path.lower() in combined
        basename_hit = mapping.path.rsplit("/", 1)[-1].lower() in combined
        test_hit = any(test.lower() in combined for test in mapping.tests[:2])
        if path_hit or basename_hit or test_hit:
            return answer

        note = self._format_mapping_summary(mapping)
        concept = answer.concept_explanation.strip()
        if note not in concept:
            concept = f"{concept} {note}".strip()
        return answer.model_copy(update={"concept_explanation": concept})

    @staticmethod
    def _context_confidence(
        *,
        stage: str,
        experiment: str,
        source: str,
    ) -> str:
        if source in {"manual", "explicit"} and (stage or experiment):
            return "high"
        if experiment or stage:
            return "medium"
        return "low"

    def _context_inference(
        self,
        *,
        question: str,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
    ) -> ContextInference:
        del question
        inferred_experiment = next((chunk.experiment for chunk in chunks if chunk.experiment), "")
        inferred_stage = next((chunk.stage for chunk in chunks if chunk.stage), "")
        experiment = session_state.current_artifact_id if session_state.current_artifact_kind == "experiment" else inferred_experiment
        stage = session_state.current_stage or inferred_stage
        artifact_kind = session_state.current_artifact_kind or ("experiment" if experiment else "stage" if stage else "none")
        artifact_id = session_state.current_artifact_id or experiment or stage
        source = session_state.context_source or ("inferred" if (inferred_stage or inferred_experiment) else "none")
        rationale = "当前上下文来自已保存会话状态。"
        if source == "manual":
            rationale = "当前上下文来自用户手动修正。"
        elif source == "explicit":
            rationale = "当前上下文由问题中的显式实验/阶段锚点推断。"
        elif source == "inferred":
            rationale = "当前上下文由问题中的代码锚点和检索证据推断。"
        return ContextInference(
            stage=stage,
            experiment=experiment,
            artifact_kind=artifact_kind,  # type: ignore[arg-type]
            artifact_id=artifact_id,
            task_type=session_state.learning_goal,
            source=source,  # type: ignore[arg-type]
            confidence=self._context_confidence(stage=stage, experiment=experiment, source=source),  # type: ignore[arg-type]
            rationale=rationale,
        )

    def _course_mapping_text(
        self,
        *,
        answer: TeachingAnswer,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
    ) -> str:
        if answer.route == "clarify":
            return "先把当前阶段、实验或代码位置说清楚，我才能把概念准确映射到这门课的具体实验。"
        context = self._context_inference(question="", session_state=session_state, chunks=chunks)
        if context.experiment:
            return f"在这门课里，这个问题主要落在 `{context.experiment}` 实验；先把概念和该实验的 spec、代码、tests 对齐。"
        if context.stage:
            return f"在这门课里，这个问题当前更接近 `{context.stage}` 阶段；先确认这一阶段的目标行为和完成标准。"
        if answer.implementation_mapping:
            return f"在这门课里，可以先从 `{answer.implementation_mapping[0].path}` 这个实现落点把概念和代码串起来。"
        return "在这门课里，先用 teaching spec 建立概念，再回到对应 lab spec 和实现代码验证。"

    def _validation_steps(
        self,
        *,
        answer: TeachingAnswer,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
    ) -> list[str]:
        steps: list[str] = []
        mapping = answer.implementation_mapping[0] if answer.implementation_mapping else None
        tests: list[str] = []
        if mapping:
            tests.extend(mapping.tests[:2])
            target = mapping.symbols[0] if mapping.symbols else mapping.path
            steps.append(f"回看 `{mapping.path}`，确认 `{target}` 的实现和 spec 描述一致。")
        for chunk in chunks[:4]:
            tests.extend(chunk.test_names[:2])
        tests = self._unique_preserving_order(tests)
        if tests:
            steps.append(f"对照或运行 `{tests[0]}`，确认当前行为符合预期。")
        if session_state.learning_goal == "concept":
            steps.append("再把这个概念映射到当前实验中的一个具体文件或函数，确认你知道它落在哪里。")
        if not steps:
            steps.append("回到最相关的 spec、代码和测试证据，逐条核对边界条件。")
        return steps[:3]

    def _debug_checks(
        self,
        *,
        question: str,
        answer: TeachingAnswer,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
    ) -> list[str]:
        lowered = question.lower()
        if session_state.learning_goal != "debug" and session_state.intent != "bug_reason" and not any(
            token in lowered for token in ("报错", "panic", "退出", "失败", "不对", "卡住", "hang")
        ):
            return []
        checks: list[str] = []
        mapping = answer.implementation_mapping[0] if answer.implementation_mapping else None
        if mapping:
            focus = mapping.symbols[0] if mapping.symbols else mapping.path
            checks.append(f"先检查 `{focus}` 所在路径是否既更新状态，也走到了正确的返回/唤醒/切换分支。")
        tests = self._unique_preserving_order(
            [test for chunk in chunks[:4] for test in chunk.test_names[:2]]
        )
        if tests:
            checks.append(f"再对照 `{tests[0]}` 的预期现象，确认实际输出是少了哪一步。")
        checks.append("最后核对 spec 中的完成条件，不要只根据表面输出判断已经正确。")
        return checks[:3]

    def _default_misconceptions(
        self,
        *,
        question: str,
        session_state: SessionState,
    ) -> list[str]:
        del question
        if session_state.learning_goal == "implementation":
            return ["不要把行为要求理解成单点赋值，很多实验还要求同步推进状态、调度或资源关系。"]
        if session_state.learning_goal == "debug":
            return ["不要只盯着现象输出；还要同时核对退出路径、状态推进和相关测试。"]
        if session_state.learning_goal == "comparison":
            return ["不要把通用 OS 概念直接等同于这门课里的某个具体 API 或实验步骤。"]
        return ["不要把通用操作系统概念和这门课的具体实验实现混为一谈。"]

    @staticmethod
    def _summary_text(answer: TeachingAnswer) -> str:
        return re.split(r"(?<=[。！？.!?])\s+", answer.direct_answer.strip())[0][:140]

    @staticmethod
    def _resolved_experiment(*, answer: TeachingAnswer, session_state: SessionState, chunks: list[RetrievedChunk]) -> str:
        if answer.context_inference.experiment:
            return answer.context_inference.experiment
        if session_state.current_artifact_kind == "experiment" and session_state.current_artifact_id:
            return session_state.current_artifact_id
        return next((chunk.experiment for chunk in chunks if chunk.experiment), "")

    def _confidence_explanation(
        self,
        *,
        answer: TeachingAnswer,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
        retrieval_trace: dict | None,
        context_inference: ContextInference,
    ) -> str:
        evidence = answer.evidence or self._default_evidence(chunks)
        evidence_kinds = {item.evidence_kind for item in evidence}
        if answer.confidence == "high":
            return (
                f"当前问题范围{('明确且已手动锁定' if context_inference.source == 'manual' else '比较明确')}，"
                f"并且证据同时覆盖 {', '.join(sorted(evidence_kinds)[:3]) or '关键材料'}，所以可以给出较高置信度结论。"
            )
        if answer.confidence == "medium":
            return (
                "当前证据足以支持主要结论，但还缺少更强的直接锚点或更完整的 tests / 上下文，所以保持中等置信度。"
            )
        if isinstance(retrieval_trace, dict) and retrieval_trace.get("recovery_actions"):
            return "当前检索或后处理链路经历了降级恢复，系统返回的是更保守的判断，因此置信度偏低。"
        if session_state.context_source in {"none", "session"} and not context_inference.experiment:
            return "当前问题还没有足够明确的实验锚点，系统只能基于较弱上下文给出保守回答。"
        return "当前证据仍偏弱或存在多种可能解释，所以系统刻意压低了置信度，避免把你带偏。"

    def _learning_path_steps(self, *, mode: str) -> list[LearningPathStep]:
        if mode != "learning_path":
            return []
        return list(STARTER_PATH)

    def _practice_questions(self, *, experiment: str, mode: str) -> list[PracticeQuestion]:
        if mode != "practice":
            return []
        return practice_questions_for(experiment)

    def _mode_adjust_answer(
        self,
        *,
        answer: TeachingAnswer,
        question: str,
        session_state: SessionState,
        experiment: str,
        learning_path: list[LearningPathStep],
        practice_questions: list[PracticeQuestion],
    ) -> TeachingAnswer:
        mode = session_state.answer_mode or "default"
        if mode == "learning_path":
            first_step = learning_path[0] if learning_path else None
            return answer.model_copy(
                update={
                    "direct_answer": "先不要急着追单一实现细节；你现在更需要一条从概念到实验的入门路径。",
                    "summary": "先建立一条从 boot/runtime 到 task-switch 再到 vmspace 的学习路径。",
                    "concept_explanation": "这门课最容易卡住的地方不是单个函数，而是不知道先建立哪层心智模型。先学边界，再学受保护控制流，再学调度，再接地址空间。",
                    "course_mapping": "你的问题当前更适合进入学习路径模式：先建立课程骨架，再回到具体实验提问。",
                    "implementation_mapping": [],
                    "next_steps": [first_step.first_action] if first_step else answer.next_steps,
                    "validation_steps": [],
                    "debug_checks": [],
                }
            )
        if mode == "locate_code" and answer.implementation_mapping:
            mapping = answer.implementation_mapping[0]
            direct = f"代码先看 `{mapping.path}`" + (f" 的 `{mapping.symbols[0]}`" if mapping.symbols else "") + "。"
            return answer.model_copy(update={"direct_answer": direct, "summary": direct})
        if mode == "hint_only":
            hints = safe_hints_for(experiment)
            direct = hints[0] if hints else "我先只给最小提示，不直接展开完整解法。"
            concept = hints[1] if len(hints) > 1 else "先把问题缩到真正的行为约束，再决定改哪段代码。"
            return answer.model_copy(
                update={
                    "direct_answer": direct,
                    "summary": direct,
                    "concept_explanation": concept,
                    "implementation_mapping": [],
                    "validation_steps": [],
                    "debug_checks": [],
                    "next_steps": self._unique_preserving_order(hints or ["先自己写出你怀疑的两个状态转换，再回来核对。"])[:3],
                }
            )
        if mode == "debug_workflow":
            workflow = debug_workflow_for(experiment)
            if workflow:
                return answer.model_copy(update={"debug_checks": workflow, "next_steps": workflow[:2]})
        if mode == "practice":
            next_steps = answer.next_steps or []
            if practice_questions:
                next_steps = self._unique_preserving_order(
                    ["先自己回答下面的 self-check 问题，再回来看正式解释。"] + next_steps
                )[:3]
            return answer.model_copy(update={"next_steps": next_steps})
        if mode == "explain_simple":
            simple = answer.direct_answer
            if "在这门课里" not in simple:
                simple = f"{answer.direct_answer} 先把它理解成这门课里的一个受约束系统行为。"
            return answer.model_copy(update={"summary": simple[:140], "direct_answer": simple})
        return answer

    @staticmethod
    def _path_or_default(chunks: list[RetrievedChunk], needle: str, default: str) -> str:
        return next((chunk.path for chunk in chunks if needle in chunk.path), default)

    def _apply_course_anchor_overrides(
        self,
        *,
        answer: TeachingAnswer,
        question: str,
        chunks: list[RetrievedChunk],
    ) -> TeachingAnswer:
        mode = answer.answer_mode or "default"
        if mode in {"hint_only", "learning_path", "practice"} or answer.route == "clarify":
            return answer

        lowered = question.lower()
        updates: dict[str, object] = {}

        if "sched_yield" in lowered or "sched yield" in lowered or "yield" in lowered and "task-switch" in lowered:
            path = self._path_or_default(
                chunks,
                "task-switch-base-novice/workspace/ch3/src/main.rs",
                "generated/task-switch-base-novice/workspace/ch3/src/main.rs",
            )
            updates.update(
                {
                    "direct_answer": (
                        "`SCHED_YIELD` 不能只写回返回值，因为它既是一次 syscall 收尾，也是一次主动让出 CPU 的调度事件。"
                        "更严谨地说，yield 分支应写回 `a0`、推进 `sepc` / `move_next()`，并产生 `SchedulingEvent::Yield`；"
                        "真正选择下一个 runnable task 应由外层 trap / 调度循环消费这个事件来完成。"
                    ),
                    "concept_explanation": (
                        f"在这门课里，落点是 `{path}` 的 `SyscallId::SCHED_YIELD` 分支。"
                        "普通 syscall 通常也要写回返回值并推进 `sepc`，否则会反复执行同一条 `ecall`；yield 除了这些 syscall 收尾动作，"
                        "还必须告诉调度器“当前任务没有退出，只是主动让出 CPU”。推荐实现形态是：在 `SCHED_YIELD` 分支写回 `a0`，"
                        "调用一次 `move_next()`，然后返回/产生 `SchedulingEvent::Yield`；如果课程框架把 syscall 收尾统一放在 match 之后，"
                        "则分支只设置返回值和 yield 事件，避免二次推进 PC。参考实现是 `rCore-single-with-tests/ch3/src/task.rs:59-62`："
                        "`TaskControlBlock::handle_syscall` 对 yield 写回 `a0`、调用 `move_next()`，再返回 `SchedulingEvent::Yield`。"
                        "外层 trap loop 在 `rCore-single-with-tests/ch3/src/main.rs:68-76` 消费该事件，看到 `Event::Yield` 后才进入后续轮转逻辑。"
                        f"待修改 scaffold 可从 `{path}:171-178` 对照：`SCHED_YIELD` 的 TODO 位于 yield 分支，普通 syscall 的写回和 `move_next()` 在后面的默认分支。"
                    ),
                    "validation_steps": [
                        f"回看 `{path}:171-178`，确认 `SCHED_YIELD` 分支完成写回 `a0`、推进 PC，并返回/产生 yield 事件；不要把它说成普通 syscall 返回。",
                        "对照 `rCore-single-with-tests/ch3/src/task.rs:59-62`，确认参考实现是 `a0`、`move_next()`、`SchedulingEvent::Yield` 三步。",
                        "对照 `rCore-single-with-tests/ch3/src/main.rs:68-76`，确认真正选择下一个任务的是外层 trap / 调度循环，而不是 syscall 分支内部直接上下文切换。",
                        "运行多任务输出样例，预期现象是多个任务交替推进，而不是当前任务独占 CPU。",
                    ],
                    "debug_checks": [
                        "忘记推进 `sepc` / `move_next()` 会导致同一条 `ecall` 被重复执行。",
                        "把当前任务标记为 `Exited` / `Finished` 会让 yield 变成退出，任务之后不会再被调度。",
                        "在 `handle_syscall` 内部直接做上下文切换，会破坏“syscall 产生事件，外层调度消费事件”的分层。",
                        "如果统一收尾已经推进过 PC，分支里再 `move_next()` 会跳过下一条用户指令。",
                        "返回了 `SchedulingEvent::Yield` 但外层循环没有消费，表现上仍然不会轮转。",
                        "外层确实消费了 yield 但仍回到当前任务时，再看 runnable 队列或 `current` index 是否推进。",
                    ],
                    "misconceptions": [
                        "`SCHED_YIELD` 不是把返回值设为 `0` 就结束；它还要保留当前任务并产生调度事件。",
                        "普通 syscall 也通常要推进 `sepc`，不能把“继续当前任务”理解成只写 `a0`。",
                        "参考实现里的 `Event::Yield` 表示当前任务未退出，真正轮转发生在外层调度循环。",
                    ],
                }
            )

        elif "from_elf" in lowered or "portal" in lowered:
            path = self._path_or_default(
                chunks,
                "vmspace-base-novice/workspace/ch6/src/main.rs",
                "generated/vmspace-base-novice/workspace/ch6/src/main.rs",
            )
            updates.update(
                {
                    "direct_answer": (
                        "`from_elf` 负责把 ELF 的 `PT_LOAD` 段、用户栈和初始上下文装进新的用户地址空间；"
                        "portal 是用户态/内核态切换时共享的一页跳板映射，必须把内核页表里 `PORTAL_VPN` 的 leaf PTE 复制到用户地址空间。"
                    ),
                    "concept_explanation": (
                        f"这题的代码落点是 `{path}` 的 `Process::from_elf`。"
                        "`from_elf` 先解析 ELF 类型和 RISC-V machine，再逐个 program header 建页映射，最后设置用户栈和 `ForeignContext`。"
                        "但只映射 ELF 段和栈还不够；`rust_main` 已经初始化 `MultislotPortal` 并把 portal 放进内核地址空间，"
                        "学生要补的是在初始进程地址空间里复制同一页 portal 映射。"
                        "同文件 `Process::fork` 里的 `copy_leaf_pte_from(kernel_space, VPN::new(PORTAL_VPN))` 就是很直接的参考。"
                    ),
                    "validation_steps": [
                        f"回看 `{path}`，确认 `Process::from_elf` 在建立用户栈之后复制 portal leaf PTE。",
                        "对照同文件 `Process::fork` 的 portal 复制逻辑，确认 fork 和初始进程地址空间语义一致。",
                        "运行用户程序进入/返回内核路径，若缺 portal，通常会在用户态进入或 trap return 链路上失败。",
                    ],
                }
            )

        elif "a7" in lowered and ("syscall" in lowered or "ecall" in lowered or "系统调用" in question):
            path = self._path_or_default(
                chunks,
                "protected-control-base-novice/workspace/ch2/src/main.rs",
                "generated/protected-control-base-novice/workspace/ch2/src/main.rs",
            )
            updates.update(
                {
                    "direct_answer": (
                        "必须从 `a7` 取系统调用号，是因为用户态 wrapper 按 RISC-V syscall ABI 把 id 放进 `a7`，"
                        "把参数放进 `a0..a5`；内核 trap 处理必须读取同一套寄存器约定，否则分发依据就错了。"
                    ),
                    "concept_explanation": (
                        f"课程里的实现落点是 `{path}` 的 `UserEnvCall` 分支。"
                        "用户侧可对照 `rCore-single-with-tests/syscall/src/user.rs`：`native::syscall0..syscall6` 都用 `in(\"a7\") id.0` 发起 `ecall`。"
                        "内核侧应从 `ctx.a(7)` 读 `SyscallId`，从 `ctx.a(0)..ctx.a(5)` 组参数，调用 `syscall::handle`；"
                        "非 `EXIT` 返回时再把 `ret` 写回 `a0` 并推进 `sepc`。这就是受保护控制流的完整闭环。"
                    ),
                    "validation_steps": [
                        f"在 `{path}` 中检查 `ctx.a(7)`、`ctx.a(0)..ctx.a(5)`、`ctx.a_mut(0)` 和 `move_next()` 是否同时出现。",
                        "对照 `rCore-single-with-tests/syscall/src/user.rs` 的 `ecall` wrapper，确认用户侧和内核侧 ABI 对齐。",
                    ],
                }
            )

        elif "waittid" in lowered:
            path = self._path_or_default(
                chunks,
                "concurrency-base-novice/workspace/ch8/src/main.rs",
                "generated/concurrency-base-novice/workspace/ch8/src/main.rs",
            )
            updates.update(
                {
                    "direct_answer": (
                        "`waittid` 不能在目标线程尚未退出时直接返回失败；那是一个合法等待状态。"
                        "正确语义是登记等待者，让当前线程进入 blocked 路径，等目标线程退出时带着退出码唤醒它。"
                    ),
                    "concept_explanation": (
                        f"代码落点是 `{path}` 的 `fn waittid`、`waittid_waiters`、`wake_waittid_waiters` 和调度循环里的 `make_current_blocked()`。"
                        "如果目标 tid 不存在或等待自身，才是错误；如果目标存在但未退出，应把当前线程登记到目标线程的等待队列，"
                        "返回阻塞哨兵让调度器切走。目标线程退出时再取出等待者，用 `wake_thread_with_ret` 把退出码写回被唤醒线程。"
                    ),
                    "validation_steps": [
                        f"回看 `{path}`，确认 `waittid` 未完成时会登记 `waittid_waiters` 并触发 blocked 路径。",
                        "检查 `wake_waittid_waiters` 是否在目标线程退出时取出等待者并写回退出码。",
                        "运行 waittid 相关用户测试，预期等待线程不会误判失败，而是在目标退出后继续。",
                    ],
                    "debug_checks": [
                        "如果 waittid 立即返回错误，先区分 tid 不存在、等待自身、目标存在但未退出三种情况。",
                        "再检查 `next_block` / `make_current_blocked()` 是否和 waittid 的返回哨兵连上。",
                    ],
                }
            )

        if not updates:
            return answer
        if "summary" not in updates:
            updates["summary"] = self._summary_text(answer.model_copy(update=updates))
        return answer.model_copy(update=updates)

    def _degraded_reason_text(self, *, answer: TeachingAnswer, retrieval_trace: dict | None) -> str:
        if answer.degraded_reason:
            return answer.degraded_reason
        if "degraded_mode_answer" in answer.session_actions:
            return "本轮已切换到保守降级回答，原因通常是模型或高级后处理链路暂时不可用。"
        if isinstance(retrieval_trace, dict):
            for attempt in retrieval_trace.get("attempts") or []:
                for tool in attempt.get("tool_statuses") or []:
                    status = str(tool.get("status", ""))
                    if status in {"failed", "timeout", "blocked"}:
                        return "本轮有部分检索或工具链路失败，系统已自动降级但仍返回了可用答案。"
        return ""

    def _enrich_student_answer(
        self,
        *,
        answer: TeachingAnswer,
        question: str,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
        retrieval_trace: dict | None,
    ) -> TeachingAnswer:
        misconceptions = answer.misconceptions or answer.common_misunderstandings or self._default_misconceptions(
            question=question,
            session_state=session_state,
        )
        context_inference = self._context_inference(question=question, session_state=session_state, chunks=chunks)
        mode = session_state.answer_mode or "default"
        experiment = context_inference.experiment or self._resolved_experiment(answer=answer, session_state=session_state, chunks=chunks)
        misconceptions = misconceptions_for(experiment) or misconceptions
        learning_path = answer.learning_path or self._learning_path_steps(mode=mode)
        practice_questions = answer.practice_questions or self._practice_questions(experiment=experiment, mode=mode)
        if answer.route == "clarify":
            clarified = answer.model_copy(
                update={
                    "summary": answer.summary or self._summary_text(answer),
                    "course_mapping": answer.course_mapping or self._course_mapping_text(
                        answer=answer,
                        session_state=session_state,
                        chunks=chunks,
                    ),
                    "answer_mode": mode,
                    "course_version": session_state.course_version or COURSE_VERSION,
                    "misconceptions": self._unique_preserving_order(misconceptions),
                    "common_misunderstandings": self._unique_preserving_order(answer.common_misunderstandings or misconceptions),
                    "learning_path": learning_path,
                    "practice_questions": practice_questions,
                    "context_inference": context_inference,
                    "degraded_reason": self._degraded_reason_text(answer=answer, retrieval_trace=retrieval_trace),
                }
            )
            return clarified.model_copy(
                update={
                    "confidence_explanation": self._confidence_explanation(
                        answer=clarified,
                        session_state=session_state,
                        chunks=chunks,
                        retrieval_trace=retrieval_trace,
                        context_inference=context_inference,
                    )
                }
            )
        course_mapping = answer.course_mapping or self._course_mapping_text(
            answer=answer,
            session_state=session_state,
            chunks=chunks,
        )
        validation_steps = answer.validation_steps or self._validation_steps(
            answer=answer,
            session_state=session_state,
            chunks=chunks,
        )
        debug_checks = answer.debug_checks or self._debug_checks(
            question=question,
            answer=answer,
            session_state=session_state,
            chunks=chunks,
        )
        next_steps = answer.next_steps or validation_steps[:1]
        enriched = answer.model_copy(
            update={
                "summary": answer.summary or self._summary_text(answer),
                "course_mapping": course_mapping,
                "answer_mode": mode,
                "course_version": session_state.course_version or COURSE_VERSION,
                "misconceptions": self._unique_preserving_order(misconceptions),
                "common_misunderstandings": self._unique_preserving_order(answer.common_misunderstandings or misconceptions),
                "validation_steps": validation_steps,
                "debug_checks": debug_checks,
                "next_steps": self._unique_preserving_order(next_steps),
                "learning_path": learning_path,
                "practice_questions": practice_questions,
                "context_inference": context_inference,
                "degraded_reason": self._degraded_reason_text(answer=answer, retrieval_trace=retrieval_trace),
            }
        )
        mode_adjusted = self._mode_adjust_answer(
            answer=enriched,
            question=question,
            session_state=session_state,
            experiment=experiment,
            learning_path=learning_path,
            practice_questions=practice_questions,
        )
        anchored = self._apply_course_anchor_overrides(
            answer=mode_adjusted,
            question=question,
            chunks=chunks,
        )
        return mode_adjusted.model_copy(
            update={
                "confidence_explanation": self._confidence_explanation(
                    answer=anchored,
                    session_state=session_state,
                    chunks=chunks,
                    retrieval_trace=retrieval_trace,
                    context_inference=context_inference,
                )
            }
        ) if anchored is mode_adjusted else anchored.model_copy(
            update={
                "confidence_explanation": self._confidence_explanation(
                    answer=anchored,
                    session_state=session_state,
                    chunks=chunks,
                    retrieval_trace=retrieval_trace,
                    context_inference=context_inference,
                )
            }
        )

    def _sanitize_generated_answer(
        self,
        *,
        response: TeachingAnswer,
        route: str,
        question: str,
        session_state: SessionState,
        chunks: list[RetrievedChunk],
        context_docs: list[ParentDocument],
    ) -> TeachingAnswer:
        valid_asset_ids = {chunk.asset_id for chunk in chunks}
        valid_chunk_ids = {chunk.chunk_id for chunk in chunks}
        valid_paths = {chunk.path for chunk in chunks}
        valid_mapping_asset_ids = {
            chunk.asset_id for chunk in chunks if chunk.asset_type in {"workspace_code", "upstream_code", "test_case"}
        }
        valid_mapping_paths = {
            chunk.path for chunk in chunks if chunk.asset_type in {"workspace_code", "upstream_code", "test_case"}
        }
        evidence_items = [
            item
            for item in response.evidence
            if item.asset_id in valid_asset_ids and item.chunk_id in valid_chunk_ids and item.path in valid_paths
            and not self._contains_placeholder(item.snippet)
            and not self._contains_placeholder(item.relevance_reason)
        ]
        if not evidence_items:
            evidence_items = self._default_evidence(chunks)
        deduped_evidence: list[EvidenceItem] = []
        seen_evidence: set[tuple[str, str]] = set()
        for item in evidence_items:
            key = (item.asset_id, item.path)
            if key in seen_evidence:
                continue
            seen_evidence.add(key)
            deduped_evidence.append(item)
        evidence_items = deduped_evidence

        mappings = [
            item
            for item in response.implementation_mapping
            if item.asset_id in valid_mapping_asset_ids and item.path in valid_mapping_paths
            and not self._contains_placeholder(item.path)
            and not self._contains_placeholder(item.explanation)
        ]
        fallback_mappings = self._default_mapping(chunks, question=question)
        mappings = self._prefer_best_mappings(
            mappings=mappings,
            fallback_mappings=fallback_mappings,
            question=question,
        )
        deduped_mappings: list[ImplementationReference] = []
        seen_mapping_paths: set[str] = set()
        for item in mappings:
            if item.path in seen_mapping_paths:
                continue
            seen_mapping_paths.add(item.path)
            deduped_mappings.append(item)
        mappings = deduped_mappings

        cleaned = response.model_copy(
            update={
                "route": route,
                "evidence": evidence_items,
                "implementation_mapping": mappings,
            }
        )
        answer_text = f"{cleaned.direct_answer}\n{cleaned.concept_explanation}".lower()
        anchor_terms = self._question_anchor_terms(question)
        missing_anchor_focus = bool(anchor_terms) and not any(term in answer_text for term in anchor_terms[:6])
        if (
            self._contains_placeholder(cleaned.direct_answer)
            or self._contains_placeholder(cleaned.concept_explanation)
            or cleaned.direct_answer.strip() == ""
            or cleaned.concept_explanation.strip() == ""
            or missing_anchor_focus
        ):
            rewritten = self._grounded_rewrite_answer(
                route=route,
                question=question,
                session_state=session_state,
                chunks=chunks,
                context_docs=context_docs,
                evidence_items=evidence_items,
                mappings=mappings,
            )
            return self._attach_mapping_summary(
                answer=rewritten,
                question=question,
                session_state=session_state,
            )
        return self._attach_mapping_summary(
            answer=cleaned,
            question=question,
            session_state=session_state,
        )

    @staticmethod
    def _normalize_route(route: str, *, fallback_route: str) -> str:
        normalized = str(route or "").strip().lower()
        if normalized in {"retrieve", "summarize", "clarify"}:
            return normalized
        route_map = {
            "concept_explain": "retrieve",
            "impl_locate": "retrieve",
            "bug_reason": "retrieve",
            "compare": "summarize",
            "summary": "summarize",
            "clarify_needed": "clarify",
        }
        return route_map.get(normalized, fallback_route)

    @staticmethod
    def _coerce_string_list(value: object, *, dict_key: str | None = None) -> list[str]:
        if isinstance(value, list):
            items: list[str] = []
            for item in value:
                if isinstance(item, str):
                    text = item.strip()
                    if text:
                        items.append(text)
                elif dict_key and isinstance(item, dict):
                    text = str(item.get(dict_key, "")).strip()
                    if text:
                        items.append(text)
                elif item is not None:
                    text = str(item).strip()
                    if text:
                        items.append(text)
            return items
        if isinstance(value, str):
            text = value.strip()
            return [text] if text else []
        return []

    @staticmethod
    def _coerce_confidence(value: object) -> str:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"low", "medium", "high"}:
                return normalized
            if normalized in {"0", "1", "2", "3", "4"}:
                return "low"
            if normalized in {"5", "6", "7"}:
                return "medium"
            if normalized in {"8", "9", "10"}:
                return "high"
        if isinstance(value, (int, float)):
            numeric = float(value)
            if numeric >= 8.0:
                return "high"
            if numeric >= 5.0:
                return "medium"
            return "low"
        return "medium"

    @staticmethod
    def _coerce_answer_mode(value: object) -> str:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {
                "default",
                "explain_simple",
                "locate_code",
                "hint_only",
                "learning_path",
                "debug_workflow",
                "practice",
            }:
                return normalized
        return "default"

    def _coerce_teaching_answer_payload(
        self,
        payload: dict,
        *,
        fallback_route: str,
        chunks: list[RetrievedChunk],
    ) -> TeachingAnswer:
        chunk_by_asset = {chunk.asset_id: chunk for chunk in chunks}
        chunk_by_chunk_id = {chunk.chunk_id: chunk for chunk in chunks}
        chunk_by_path = {chunk.path: chunk for chunk in chunks}

        route = self._normalize_route(str(payload.get("route", "")), fallback_route=fallback_route)
        evidence_payload = []
        for item in payload.get("evidence", []) or []:
            chunk = None
            if isinstance(item, dict):
                chunk = (
                    chunk_by_chunk_id.get(str(item.get("chunk_id", "")))
                    or chunk_by_asset.get(str(item.get("asset_id", "")))
                    or chunk_by_path.get(str(item.get("path", "")))
                )
            elif isinstance(item, str):
                token = item.strip()
                chunk = (
                    chunk_by_chunk_id.get(token)
                    or chunk_by_asset.get(token)
                    or chunk_by_path.get(token)
                    or next(
                        (
                            candidate
                            for candidate in chunks
                            if token in candidate.path or token in candidate.asset_id or token in candidate.chunk_id
                        ),
                        None,
                    )
                )
            if chunk is None:
                continue
            merged = {
                "asset_id": chunk.asset_id,
                "chunk_id": chunk.chunk_id,
                "path": chunk.path,
                "asset_type": chunk.asset_type,
                "evidence_kind": chunk.evidence_kind or "code",
                "title": str(item.get("title") or chunk.title) if isinstance(item, dict) else chunk.title,
                "snippet": str(item.get("snippet") or chunk.text[:260]) if isinstance(item, dict) else chunk.text[:260],
                "relevance_reason": (
                    str(item.get("relevance_reason") or "该证据与当前问题直接相关。")
                    if isinstance(item, dict)
                    else "该证据与当前问题直接相关。"
                ),
                "focus_hint": (
                    str(item.get("focus_hint") or self._focus_hint_for_chunk(chunk))
                    if isinstance(item, dict)
                    else self._focus_hint_for_chunk(chunk)
                ),
                "follow_up_prompt": (
                    str(item.get("follow_up_prompt") or self._follow_up_prompt_for_chunk(chunk))
                    if isinstance(item, dict)
                    else self._follow_up_prompt_for_chunk(chunk)
                ),
                "score": float(item.get("score") or chunk.score or 0.0) if isinstance(item, dict) else float(chunk.score or 0.0),
                "symbol_names": list(item.get("symbol_names") or chunk.symbol_names[:8]) if isinstance(item, dict) else chunk.symbol_names[:8],
                "test_names": list(item.get("test_names") or chunk.test_names[:8]) if isinstance(item, dict) else chunk.test_names[:8],
            }
            evidence_payload.append(merged)

        mapping_payload = []
        for item in payload.get("implementation_mapping", []) or []:
            chunk = None
            if isinstance(item, dict):
                chunk = (
                    chunk_by_asset.get(str(item.get("asset_id", "")))
                    or chunk_by_path.get(str(item.get("path", "")))
                )
            elif isinstance(item, str):
                token = item.strip()
                chunk = (
                    chunk_by_asset.get(token)
                    or chunk_by_path.get(token)
                    or next((candidate for candidate in chunks if token in candidate.path or token in candidate.asset_id), None)
                )
            if chunk is None:
                continue
            merged = {
                "asset_id": chunk.asset_id,
                "path": chunk.path,
                "module": str(item.get("module") or chunk.chapter_or_module or "") if isinstance(item, dict) else chunk.chapter_or_module or "",
                "symbols": list(item.get("symbols") or chunk.symbol_names[:6]) if isinstance(item, dict) else chunk.symbol_names[:6],
                "tests": list(item.get("tests") or chunk.test_names[:6]) if isinstance(item, dict) else chunk.test_names[:6],
                "explanation": (
                    str(item.get("explanation") or f"该片段位于 {chunk.chapter_or_module or chunk.path}，是概念在实现中的直接落点。")
                    if isinstance(item, dict)
                    else f"该片段位于 {chunk.chapter_or_module or chunk.path}，是概念在实现中的直接落点。"
                ),
            }
            mapping_payload.append(merged)

        needs_clarification = bool(payload.get("needs_clarification", False))
        clarification_question = payload.get("clarification_question")
        if route == "clarify" and (not needs_clarification or not clarification_question):
            route = fallback_route

        learning_path_payload = []
        for item in payload.get("learning_path", []) or []:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            if not title:
                continue
            learning_path_payload.append(
                {
                    "title": title,
                    "stage": str(item.get("stage", "")).strip(),
                    "experiment": str(item.get("experiment", "")).strip(),
                    "goal": str(item.get("goal", "")).strip(),
                    "why_this_now": str(item.get("why_this_now", "")).strip(),
                    "first_action": str(item.get("first_action", "")).strip(),
                    "sample_prompt": str(item.get("sample_prompt", "")).strip(),
                }
            )

        practice_payload = []
        for item in payload.get("practice_questions", []) or []:
            if not isinstance(item, dict):
                continue
            prompt = str(item.get("prompt", "")).strip()
            if not prompt:
                continue
            practice_payload.append(
                {
                    "prompt": prompt,
                    "expected_focus": str(item.get("expected_focus", "")).strip(),
                    "hint": str(item.get("hint", "")).strip(),
                }
            )

        return TeachingAnswer.model_validate(
            {
                "route": route,
                "direct_answer": str(payload.get("direct_answer") or "当前证据支持一个保守结论。"),
                "concept_explanation": str(payload.get("concept_explanation") or "需要回到当前证据继续核对实现和规范。"),
                "answer_mode": self._coerce_answer_mode(payload.get("answer_mode")),
                "confidence_explanation": str(payload.get("confidence_explanation") or ""),
                "course_version": str(payload.get("course_version") or ""),
                "implementation_mapping": mapping_payload,
                "evidence": evidence_payload,
                "common_misunderstandings": self._coerce_string_list(payload.get("common_misunderstandings")),
                "misconceptions": self._coerce_string_list(payload.get("misconceptions")),
                "next_steps": self._coerce_string_list(payload.get("next_steps")),
                "summary": str(payload.get("summary") or ""),
                "course_mapping": str(payload.get("course_mapping") or ""),
                "validation_steps": self._coerce_string_list(payload.get("validation_steps")),
                "debug_checks": self._coerce_string_list(payload.get("debug_checks")),
                "learning_path": learning_path_payload,
                "practice_questions": practice_payload,
                "degraded_reason": str(payload.get("degraded_reason") or ""),
                "confidence": self._coerce_confidence(payload.get("confidence")),
                "needs_clarification": needs_clarification if route == "clarify" else False,
                "clarification_question": clarification_question if route == "clarify" else None,
                "session_actions": self._coerce_string_list(payload.get("session_actions"), dict_key="action"),
            }
        )

    def _should_use_raw_json_answer(self) -> bool:
        return self.settings.answer_use_raw_json or self.settings.answer_model.strip().lower() in self._RAW_JSON_MODELS

    def _generate_via_raw_json(
        self,
        *,
        system_prompt: str,
        user_prompts: list[str],
        fallback_route: str,
        chunks: list[RetrievedChunk],
    ) -> TeachingAnswer:
        raw = self._get_raw_client()
        if raw is None:
            raise StrictModeUnavailableError("answer model unavailable in strict mode")
        schema_note = (
            "只输出一个 JSON object，字段必须包含："
            "route, direct_answer, concept_explanation, summary, course_mapping, implementation_mapping, evidence, "
            "common_misunderstandings, misconceptions, next_steps, validation_steps, debug_checks, "
            "answer_mode, confidence_explanation, course_version, learning_path, practice_questions, "
            "confidence, needs_clarification, clarification_question, session_actions, degraded_reason。"
            "其中 route 只能取 retrieve、summarize、clarify。"
        )
        last_exc: Exception | None = None
        models = self._answer_models() or [self.settings.answer_model]
        attempt_count = max(1, min(self.settings.answer_max_retries, len(user_prompts)))
        for model in models:
            for attempt in range(attempt_count):
                user_prompt = user_prompts[min(attempt, len(user_prompts) - 1)]
                try:
                    response = raw.chat.completions.create(
                        model=model,
                        temperature=self.settings.temperature,
                        response_format={"type": "json_object"},
                        timeout=self.settings.answer_timeout_seconds,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"{user_prompt}\n\n{schema_note}"},
                        ],
                    )
                    content = response.choices[0].message.content or ""
                    payload = self._parse_json_object(content)
                    return self._coerce_teaching_answer_payload(
                        payload,
                        fallback_route=fallback_route,
                        chunks=chunks,
                    )
                except Exception as exc:
                    last_exc = exc
                    logger.warning(
                        "answer generation attempt %s/%s failed for model %s: %s",
                        attempt + 1,
                        attempt_count,
                        model,
                        exc,
                    )
        detail = f"answer generation request failed against models {models}"
        if last_exc is not None:
            detail = f"{detail}: {last_exc}"
        raise StrictModeUnavailableError(detail)

    @staticmethod
    def _clarify_answer(question: str, session_state: SessionState) -> TeachingAnswer:
        clarify = session_state.clarify_state
        if clarify.circuit_open:
            hints = "、".join(clarify.candidate_hints[:4]) or "对应实验/阶段"
            question_text = f"当前上下文仍不足。你可以先说明你在学 {hints} 中的哪一部分，或者贴出具体代码位置/报错。"
            direct = "我先不继续猜测，避免把你带偏。"
            actions = ["explain_why_context_needed", "offer_candidate_modules", "stop_clarify_loop"]
        else:
            question_text = clarify.reason or "请补充你正在学的阶段/实验，以及你想理解的是概念还是实现。"
            direct = "当前问题还缺少关键上下文，我先帮你把问题收窄。"
            actions = ["request_missing_context"]
        return TeachingAnswer(
            route="clarify",
            direct_answer=direct,
            concept_explanation="为了把 spec、代码和 tests 讲清楚，我需要先知道你现在对应的阶段、实验或实现位置。",
            implementation_mapping=[],
            evidence=[],
            common_misunderstandings=[],
            next_steps=clarify.candidate_hints[:4],
            confidence="low",
            needs_clarification=True,
            clarification_question=question_text,
            session_actions=actions,
        )

    @staticmethod
    def _trace_session_actions(retrieval_trace: dict | None) -> list[str]:
        if not isinstance(retrieval_trace, dict):
            return []

        actions: list[str] = []
        decision = retrieval_trace.get("retrieval_decision", {})
        if isinstance(decision, dict):
            action = str(decision.get("action", "")).strip()
            if action == "skip":
                actions.append("skip_retrieval")
            elif action == "retrieve_after_retry":
                actions.append("replanned_retrieval")

        memory_trace = retrieval_trace.get("memory_trace", {})
        if isinstance(memory_trace, dict):
            if int(memory_trace.get("recalled_count", 0) or 0) > 0:
                actions.append("memory_recalled")
            if int(memory_trace.get("wrote_count", 0) or 0) > 0:
                actions.append("memory_written")

        planner_trace = retrieval_trace.get("planner_trace", {})
        if isinstance(planner_trace, dict):
            revision = planner_trace.get("revision", {})
            if isinstance(revision, dict) and revision.get("applied"):
                actions.append("planner_revised")

        attempts = retrieval_trace.get("attempts", [])
        if isinstance(attempts, list):
            for attempt in attempts:
                if not isinstance(attempt, dict):
                    continue
                for tool in attempt.get("tool_statuses", []):
                    if not isinstance(tool, dict):
                        continue
                    if str(tool.get("status", "")) == "failed" and str(tool.get("name", "")) in {
                        "dense_spec",
                        "dense_code",
                        "bm25_all",
                        "symbol_test_recall",
                        "reranker",
                    }:
                        actions.append("channel_failure_recovered")
                        break

        recovery_actions = retrieval_trace.get("recovery_actions", [])
        if (
            retrieval_trace.get("used_chunk_context_fallback")
            or (isinstance(recovery_actions, list) and "use_chunk_context_only" in recovery_actions)
        ):
            actions.append("chunk_context_fallback")

        tool_audits = retrieval_trace.get("tool_audits", [])
        if isinstance(tool_audits, list):
            for audit in tool_audits:
                if not isinstance(audit, dict):
                    continue
                tool_name = str(audit.get("tool_name", ""))
                status = str(audit.get("status", ""))
                if tool_name in {"docs_search", "page_fetch"} and status == "success":
                    actions.append("mcp_search_used")
                if status == "blocked":
                    actions.append("tool_policy_blocked")
                if status == "timeout":
                    actions.append("tool_timeout_recovered")
                outcome = audit.get("outcome", {})
                if isinstance(outcome, dict) and "injection" in str(outcome.get("reason", "")):
                    actions.append("source_blocked_injection")

        return actions

    def _apply_trace_annotations(self, answer: TeachingAnswer, retrieval_trace: dict | None) -> TeachingAnswer:
        if not isinstance(retrieval_trace, dict):
            return answer

        extra_actions = self._trace_session_actions(retrieval_trace)
        recovery_actions = retrieval_trace.get("recovery_actions", [])
        should_cap_confidence = bool(recovery_actions) or bool(retrieval_trace.get("used_chunk_context_fallback"))
        confidence = answer.confidence
        if should_cap_confidence and answer.confidence == "high":
            confidence = "medium"

        return answer.model_copy(
            update={
                "confidence": confidence,
                "session_actions": self._unique_preserving_order(answer.session_actions + extra_actions),
            }
        )

    def _degraded_answer(
        self,
        *,
        question: str,
        route: str,
        chunks: list[RetrievedChunk],
        session_state: SessionState,
    ) -> TeachingAnswer:
        if route == "clarify":
            return self._clarify_answer(question, session_state)
        evidence = self._default_evidence(chunks)
        mappings = self._default_mapping(chunks)
        direct = "当前运行在降级模式下，我只能基于证据片段给出保守说明。"
        concept = evidence[0].snippet if evidence else "没有足够证据。"
        return TeachingAnswer(
            route=route,  # type: ignore[arg-type]
            direct_answer=direct,
            concept_explanation=concept,
            implementation_mapping=mappings,
            evidence=evidence,
            common_misunderstandings=["降级模式下未使用完整 LLM 讲解，回答会更保守。"] if evidence else [],
            next_steps=["补全模型配置后重试，以获得更完整的教学解释。"],
            confidence="low",
            needs_clarification=False,
            clarification_question=None,
            session_actions=["degraded_mode_answer"],
        )

    def generate_teaching_answer(
        self,
        *,
        question: str,
        route: str,
        session_state: SessionState,
        chunks: Iterable[RetrievedChunk],
        context_docs: Iterable[ParentDocument] | None = None,
        retrieval_trace: dict | None = None,
    ) -> TeachingAnswer:
        chunk_list = list(chunks)
        context_list = list(context_docs or [])
        if route == "clarify":
            answer = self._apply_trace_annotations(self._clarify_answer(question, session_state), retrieval_trace)
            return self._enrich_student_answer(
                answer=answer,
                question=question,
                session_state=session_state,
                chunks=chunk_list,
                retrieval_trace=retrieval_trace,
            )

        client = self._get_client()
        if client is None:
            answer = self._apply_trace_annotations(
                self._degraded_answer(question=question, route=route, chunks=chunk_list, session_state=session_state),
                retrieval_trace,
            )
            return self._enrich_student_answer(
                answer=answer,
                question=question,
                session_state=session_state,
                chunks=chunk_list,
                retrieval_trace=retrieval_trace,
            )

        evidence_items = self._default_evidence(chunk_list)
        evidence_items = self._compact_evidence_items(evidence_items)
        mappings = self._default_mapping(chunk_list, question=question)
        context_block = self._compact_parent_context(context_list, chunk_list)
        evidence_dossier = self._build_evidence_dossier(
            question=question,
            chunks=chunk_list,
            context_docs=context_list,
            evidence_items=evidence_items,
            mappings=mappings,
        )
        user_prompts = self._build_answer_prompts(
            question=question,
            session_state=session_state,
            retrieval_trace=retrieval_trace,
            context_block=context_block,
            evidence_items=evidence_items,
            evidence_dossier=evidence_dossier,
        )
        system_prompt = (
            "你是操作系统实验课程的教学助手。"
            "你的职责是像授课老师一样融合知识点 spec、实验 spec、课程 wiki、代码实现和 tests，给学生一个教学解释型回答。"
            "禁止编造没有出现在证据中的实现细节。"
            "如果用户问题已经显式锚定到某个实验或模块，不要把回答漂移到别的实验。"
        )

        try:
            if self._should_use_raw_json_answer():
                response = self._generate_via_raw_json(
                    system_prompt=system_prompt,
                    user_prompts=user_prompts,
                    fallback_route=route,
                    chunks=chunk_list,
                )
            else:
                response = client.chat.completions.create(
                    model=self._answer_models()[0],
                    temperature=self.settings.temperature,
                    max_retries=2,
                    response_model=TeachingAnswer,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompts[0]},
                    ],
                )
        except StrictModeUnavailableError:
            if self.settings.allow_degraded_mode:
                answer = self._apply_trace_annotations(
                    self._degraded_answer(question=question, route=route, chunks=chunk_list, session_state=session_state),
                    retrieval_trace,
                )
                return self._enrich_student_answer(
                    answer=answer,
                    question=question,
                    session_state=session_state,
                    chunks=chunk_list,
                    retrieval_trace=retrieval_trace,
                )
            raise
        except Exception as exc:
            if self.settings.allow_degraded_mode:
                answer = self._apply_trace_annotations(
                    self._degraded_answer(question=question, route=route, chunks=chunk_list, session_state=session_state),
                    retrieval_trace,
                )
                return self._enrich_student_answer(
                    answer=answer,
                    question=question,
                    session_state=session_state,
                    chunks=chunk_list,
                    retrieval_trace=retrieval_trace,
                )
            raise StrictModeUnavailableError("answer generation request failed against the configured model provider") from exc
        response = self._sanitize_generated_answer(
            response=response,
            route=route,
            question=question,
            session_state=session_state,
            chunks=chunk_list,
            context_docs=context_list,
        )
        response = self._apply_trace_annotations(response, retrieval_trace)
        return self._enrich_student_answer(
            answer=response,
            question=question,
            session_state=session_state,
            chunks=chunk_list,
            retrieval_trace=retrieval_trace,
        )

    def generate(
        self,
        *,
        question: str,
        route: str,
        session_state: SessionState,
        chunks: Iterable[RetrievedChunk],
        context_docs: Iterable[ParentDocument] | None = None,
        retrieval_trace: dict | None = None,
    ) -> AnswerResponse:
        teaching = self.generate_teaching_answer(
            question=question,
            route=route,
            session_state=session_state,
            chunks=chunks,
            context_docs=context_docs,
            retrieval_trace=retrieval_trace,
        )
        return teaching_to_legacy_answer(teaching)
