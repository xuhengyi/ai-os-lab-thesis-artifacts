from __future__ import annotations

import re

from src.config import get_settings
from src.schemas import QueryIntentDecision


COMPARE_PATTERNS = ("对比", "区别", "有什么不同", "差异", "比较")
SUMMARY_PATTERNS = ("总结", "概括", "梳理", "归纳", "要点")
BUG_PATTERNS = ("报错", "失败", "panic", "assert", "为什么错", "哪里错", "不通过", "卡住")
IMPL_PATTERNS = ("实现", "代码", "哪行", "哪个函数", "在哪个文件", "怎么对应", "落到哪里")
AMBIGUOUS_PATTERNS = (r"^这个.*", r"^那个.*", r"^它.*", r"^这块.*", r"^怎么做$", r"^为什么$")
IMPL_ANCHOR_PATTERNS = (
    r"\b[a-z_][a-z0-9_]{2,}\b",
    r"\ba7\b",
    r"\ba0\.\.a5\b",
    r"\bsepc\b",
    r"\bstdin\b",
    r"\beof\b",
    r"\bpc\b",
    r"\.rs\b",
    r"::",
)
IMPL_HINT_TOKENS = (
    "from_elf",
    "waittid",
    "console_getchar",
    "sched_yield",
    "portal",
    "trap return",
    "syscall abi",
    "userenvcall",
)


class QueryIntentClassifier:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self.settings.enable_remote_intent_classification:
            return None
        if not self.settings.openai_api_key:
            return None
        try:
            import instructor
            from openai import OpenAI

            raw = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url or None,
            )
            self._client = instructor.from_openai(raw)
            return self._client
        except Exception:
            return None

    def _heuristic(self, question: str) -> QueryIntentDecision:
        q = (question or "").strip()
        lowered = q.lower()
        if not q or len(q) <= 4 or any(re.match(pattern, q) for pattern in AMBIGUOUS_PATTERNS):
            return QueryIntentDecision(intent="clarify_needed", learning_goal="unknown", reason="问题过短或指代模糊，需要先澄清。")
        if any(keyword in q for keyword in SUMMARY_PATTERNS):
            return QueryIntentDecision(intent="summary", learning_goal="summary", reason="问题明显要求总结或归纳。")
        if any(keyword in q for keyword in COMPARE_PATTERNS):
            return QueryIntentDecision(intent="compare", learning_goal="comparison", reason="问题要求比较两个机制或对象。")
        if any(keyword in q for keyword in BUG_PATTERNS):
            return QueryIntentDecision(intent="bug_reason", learning_goal="debug", reason="问题聚焦错误原因或排障。")
        anchor_like = any(re.search(pattern, lowered) for pattern in IMPL_ANCHOR_PATTERNS) or any(
            token in lowered for token in IMPL_HINT_TOKENS
        )
        if "为什么不能" in q or "为什么必须" in q:
            if anchor_like:
                return QueryIntentDecision(intent="impl_locate", learning_goal="implementation", reason="问题在追问某个实现锚点为何必须这样做。")
        if any(keyword in q for keyword in IMPL_PATTERNS):
            return QueryIntentDecision(intent="impl_locate", learning_goal="implementation", reason="问题需要把概念映射到实现。")
        if anchor_like:
            return QueryIntentDecision(intent="impl_locate", learning_goal="implementation", reason="问题包含明确的函数/寄存器/实现锚点，应优先按实现定位处理。")
        return QueryIntentDecision(intent="concept_explain", learning_goal="concept", reason="默认视为概念理解型提问。")

    def classify(self, question: str) -> QueryIntentDecision:
        fallback = self._heuristic(question)
        if fallback.intent in {"summary", "clarify_needed"}:
            return fallback
        client = self._get_client()
        if client is None:
            return fallback

        system_prompt = (
            "你是操作系统实验课程问答系统的意图分类器。"
            "只输出 intent、learning_goal 和 reason。"
            "intent 只能是 concept_explain、impl_locate、bug_reason、compare、summary、clarify_needed。"
        )
        user_prompt = f"用户问题：{question}\n请根据它真正需要的帮助类型进行分类。"
        try:
            remote = client.chat.completions.create(
                model=self.settings.intent_model,
                temperature=0,
                max_retries=1,
                response_model=QueryIntentDecision,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            # Keep explicit code-anchor questions on the implementation/debug path even if the
            # remote classifier drifts back to a generic concept explanation.
            if fallback.intent in {"impl_locate", "bug_reason"} and remote.intent == "concept_explain":
                return fallback
            return remote
        except Exception:
            return fallback
