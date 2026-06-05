from __future__ import annotations

import re

from src.schemas import MemoryTrace, UserPreferenceMemory


class MemoryManager:
    _CONTENT_HINTS = (
        "为什么",
        "怎么",
        "区别",
        "对比",
        "总结",
        "概括",
        "实现",
        "代码",
        "函数",
        "文件",
        "报错",
        "panic",
        "测试",
        "spec",
        "模块",
        "实验",
        "阶段",
    )

    def __init__(self, store) -> None:  # noqa: ANN001
        self.store = store

    def load_active_preferences(self, user_id: str | None, *, limit: int = 5) -> list[UserPreferenceMemory]:
        if not user_id:
            return []
        return self.store.list_user_memories(user_id, active_only=True, limit=limit)

    def extract_preferences(self, message: str, *, user_id: str | None = None) -> list[UserPreferenceMemory]:
        text = (message or "").strip()
        lowered = text.lower()
        extracted: list[UserPreferenceMemory] = []

        def remember(key: str, value: str, confidence: float = 0.95) -> None:
            extracted.append(
                UserPreferenceMemory(
                    user_id=user_id or "",
                    key=key,  # type: ignore[arg-type]
                    value=value,
                    confidence=confidence,
                )
            )

        if any(token in text for token in ("中文", "汉语")):
            remember("language", "zh")
        elif any(token in lowered for token in ("english", "英文")):
            remember("language", "en")

        if any(token in text for token in ("简短一点", "简洁一点", "短一点", "精炼一点")):
            remember("answer_verbosity", "concise")
        elif any(token in text for token in ("详细一点", "展开一点", "讲细一点", "多讲一点", "详细展开")):
            remember("answer_verbosity", "detailed")

        if any(token in text for token in ("先讲概念再讲代码", "先说原理再说实现", "先概念后代码")):
            remember("teaching_order", "concept_then_code")
        elif any(token in text for token in ("先讲代码再讲概念", "先看实现再讲原理", "先实现后概念")):
            remember("teaching_order", "code_then_concept")
        elif any(token in text for token in ("先给结论", "先说结论")):
            remember("teaching_order", "conclusion_then_explain")

        if any(token in text for token in ("多给证据", "多引用证据", "最好带证据", "给我证据")):
            remember("evidence_preference", "evidence_heavy")
        elif any(token in text for token in ("少贴引用", "少给证据", "别贴太多引用")):
            remember("evidence_preference", "light_evidence")

        if any(token in text for token in ("讲细一点", "细粒度一点", "拆细一点", "到函数级")):
            remember("scope_granularity", "fine")
        elif any(token in text for token in ("先讲大概", "高层一点", "先整体", "别太细")):
            remember("scope_granularity", "coarse")

        if any(token in text for token in ("最后给我下一步", "给我下一步建议", "给练习建议")):
            remember("followup_style", "with_next_steps")
        elif any(token in text for token in ("别给下一步", "不用下一步", "别留作业")):
            remember("followup_style", "no_followup")

        deduped: dict[str, UserPreferenceMemory] = {}
        for item in extracted:
            deduped[item.key] = item
        return list(deduped.values())

    def is_preference_only(self, message: str, extracted: list[UserPreferenceMemory]) -> bool:
        if not extracted:
            return False
        text = (message or "").strip()
        cleaned = text
        for token in (
            "以后",
            "下次",
            "默认",
            "请用",
            "回答时",
            "讲解时",
            "先讲概念再讲代码",
            "先说原理再说实现",
            "简短一点",
            "简洁一点",
            "详细一点",
            "展开一点",
            "中文",
            "英文",
            "多给证据",
            "少贴引用",
            "讲细一点",
            "高层一点",
            "最后给我下一步",
            "别给下一步",
            "，",
            ",",
            "。",
        ):
            cleaned = cleaned.replace(token, " ")
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if any(token in cleaned for token in self._CONTENT_HINTS):
            return False
        return len(cleaned) <= 6

    def build_memory_trace(
        self,
        *,
        user_id: str | None,
        recalled: list[UserPreferenceMemory],
        pending_writes: list[UserPreferenceMemory],
        preference_only_update: bool,
    ) -> MemoryTrace:
        reason = ""
        if pending_writes:
            reason = "detected_explicit_user_preferences"
        elif recalled:
            reason = "recalled_cross_session_preferences"
        return MemoryTrace(
            active_user_id=user_id or "",
            recalled=recalled,
            wrote=pending_writes,
            recalled_count=len(recalled),
            wrote_count=len(pending_writes),
            preference_only_update=preference_only_update,
            extraction_reason=reason,
        )

    @staticmethod
    def merge_preferences(
        recalled: list[UserPreferenceMemory],
        pending_writes: list[UserPreferenceMemory],
    ) -> dict[str, str]:
        merged = {item.key: item.value for item in recalled}
        merged.update({item.key: item.value for item in pending_writes})
        return merged

    def persist_preferences(
        self,
        *,
        user_id: str | None,
        pending_writes: list[UserPreferenceMemory],
        source_turn_id: str,
    ) -> list[UserPreferenceMemory]:
        if not user_id or not pending_writes:
            return []
        persisted: list[UserPreferenceMemory] = []
        for item in pending_writes:
            persisted.append(
                self.store.save_user_memory(
                    item.model_copy(
                        update={
                            "user_id": user_id,
                            "source_turn_id": source_turn_id,
                        }
                    )
                )
            )
        return persisted
