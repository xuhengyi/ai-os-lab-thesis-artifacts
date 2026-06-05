from __future__ import annotations

import re

from src.config import get_settings
from src.errors import StrictModeUnavailableError


class QueryRewriter:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        if not self.settings.enable_remote_query_rewrite:
            return None
        if not self.settings.openai_api_key:
            return None
        try:
            from openai import OpenAI

            self._client = OpenAI(
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url or None,
            )
            return self._client
        except Exception:
            return None

    @staticmethod
    def _heuristic_rewrite(query: str) -> str:
        text = query.strip()
        text = re.sub(r"[？?]+$", "", text)
        text = re.sub(r"请问|麻烦|帮我|一下|有没有", "", text)
        replacements = {
            "实现": "实现 代码 模块 函数 路径",
            "测试": "tests api_tests 验证用例",
            "spec": "spec 实验规范 教学知识点",
            "知识点": "知识点 spec 教学视图",
        }
        for k, v in replacements.items():
            if k in text and v not in text:
                text = f"{text} {v}".strip()
        return re.sub(r"\s+", " ", text).strip() or query

    def rewrite(self, query: str, *, allow_expansion: bool = True) -> str:
        query = query.strip()
        if not query:
            return query
        if not allow_expansion:
            return self._heuristic_rewrite(query)
        client = self._get_client()
        if client is None:
            return self._heuristic_rewrite(query)

        system_prompt = (
            "你是检索查询改写器。请把用户问题改写为更适合课程 spec + code + tests 检索的单句查询，"
            "保留原意并补出核心术语，不要回答问题。"
        )
        user_prompt = f"原问题：{query}\n只输出改写后的检索查询。"
        try:
            response = client.chat.completions.create(
                model=self.settings.rewrite_model,
                temperature=0,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            rewritten = response.choices[0].message.content or ""
            rewritten = re.sub(r"\s+", " ", rewritten).strip()
            return self._heuristic_rewrite(rewritten) if rewritten else self._heuristic_rewrite(query)
        except Exception:
            return self._heuristic_rewrite(query)
