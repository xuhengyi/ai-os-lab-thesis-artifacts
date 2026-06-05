from __future__ import annotations

import json
from typing import Iterable

from src.config import get_settings
from src.errors import StrictModeUnavailableError
from src.retriever import RetrievedChunk, metadata_signal


class Reranker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._model = None
        self._tried_load = False
        self._client = None

    def _ensure_model(self) -> None:
        if self._tried_load:
            if self._model is None and self.settings.strict_llm_mode and not self.settings.allow_degraded_mode:
                raise StrictModeUnavailableError("cross-encoder reranker unavailable in strict mode")
            return

        self._tried_load = True
        try:
            from sentence_transformers import CrossEncoder

            try:
                self._model = CrossEncoder(self.settings.reranker_model, local_files_only=True)
            except Exception:
                self._model = CrossEncoder(self.settings.reranker_model)
        except Exception as exc:
            self._model = None
            if self.settings.strict_llm_mode and not self.settings.allow_degraded_mode:
                raise StrictModeUnavailableError(f"cross-encoder reranker unavailable: {exc}") from exc

    @staticmethod
    def _query_anchor_density(query: str) -> int:
        lowered = (query or "").lower()
        anchors = ("::", ".rs", "a7", "a0..a5", "sepc", "stdin", "portal", "from_elf", "waittid")
        score = sum(1 for token in anchors if token in lowered)
        score += sum(1 for token in lowered.split() if "_" in token and len(token) >= 4)
        return score

    def _should_use_cross_encoder(self, query: str, chunk_list: list[RetrievedChunk]) -> bool:
        mode = (self.settings.reranker_mode or "adaptive").strip().lower()
        if mode == "off":
            return False
        if mode == "cross_encoder":
            return True
        if len(chunk_list) <= 1:
            return False
        if len(chunk_list) > max(2, self.settings.reranker_cross_encoder_top_n_threshold):
            return False
        return self._query_anchor_density(query) <= 1

    def _heuristic_rerank(
        self,
        query: str,
        chunk_list: list[RetrievedChunk],
        top_n: int,
        *,
        intent: str = "",
        stage_filters: list[str] | None = None,
        experiment_filters: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        rescored: list[tuple[float, RetrievedChunk]] = []
        for rank, chunk in enumerate(chunk_list, start=1):
            signal = metadata_signal(
                query,
                chunk,
                intent=intent,
                stage_filters=stage_filters,
                experiment_filters=experiment_filters,
            )
            recency_bonus = 1.0 / rank
            rescored.append((float(chunk.score) + 0.9 * signal + 0.08 * recency_bonus, chunk))
        rescored.sort(key=lambda item: item[0], reverse=True)
        return [chunk.model_copy(update={"score": float(score)}) for score, chunk in rescored[: max(top_n, 1)]]

    def _get_llm_client(self):
        if self._client is not None:
            return self._client
        if not self.settings.enable_llm_rerank or not self.settings.openai_api_key:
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

    def rerank(
        self,
        query: str,
        chunks: Iterable[RetrievedChunk],
        top_n: int,
        *,
        intent: str = "",
        stage_filters: list[str] | None = None,
        experiment_filters: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        chunk_list = list(chunks)
        if not chunk_list:
            return []

        if not self._should_use_cross_encoder(query, chunk_list):
            reranked = self._heuristic_rerank(
                query,
                chunk_list,
                top_n,
                intent=intent,
                stage_filters=stage_filters,
                experiment_filters=experiment_filters,
            )
            if self._should_apply_llm_rerank(query, reranked):
                reranked = self._llm_rerank(query, reranked)
            return reranked[:top_n]

        self._ensure_model()
        if self._model is None:
            reranked = self._heuristic_rerank(
                query,
                chunk_list,
                top_n,
                intent=intent,
                stage_filters=stage_filters,
                experiment_filters=experiment_filters,
            )
            if reranked:
                return reranked[:top_n]
            raise StrictModeUnavailableError("cross-encoder reranker unavailable in strict mode")

        pairs = [[query, chunk.text] for chunk in chunk_list]
        scores = self._model.predict(pairs)
        rescored = []
        for score, chunk in zip(scores, chunk_list):
            signal = metadata_signal(
                query,
                chunk,
                intent=intent,
                stage_filters=stage_filters,
                experiment_filters=experiment_filters,
            )
            rescored.append((float(score) + 0.8 * signal, chunk))
        ranked = sorted(rescored, key=lambda item: item[0], reverse=True)
        reranked = [
            chunk.model_copy(update={"score": float(score)})
            for score, chunk in ranked[: max(top_n, 1)]
        ]
        if self._should_apply_llm_rerank(query, reranked):
            reranked = self._llm_rerank(query, reranked)
        return reranked[:top_n]

    def _should_apply_llm_rerank(self, query: str, ranked: list[RetrievedChunk]) -> bool:
        if not self.settings.enable_llm_rerank or len(ranked) < 2:
            return False
        margin = ranked[0].score - ranked[1].score
        mixed_sources = len({chunk.asset_type for chunk in ranked[:4]}) >= 2
        query_explicit_mapping = any(keyword in query.lower() for keyword in ["spec", "实现", "对应", "映射", "落到"])
        return margin <= self.settings.llm_rerank_margin_threshold or mixed_sources or query_explicit_mapping

    def _llm_rerank(self, query: str, ranked: list[RetrievedChunk]) -> list[RetrievedChunk]:
        client = self._get_llm_client()
        if client is None:
            return ranked

        candidates = []
        for idx, chunk in enumerate(ranked[:6], start=1):
            candidates.append(
                {
                    "rank": idx,
                    "asset_id": chunk.asset_id,
                    "asset_type": chunk.asset_type,
                    "path": chunk.path,
                    "snippet": chunk.text[:320],
                }
            )

        system_prompt = (
            "You are a strict reranker for an OS teaching assistant. "
            "Prefer evidence that best explains the user's learning question, especially spec-to-implementation mapping. "
            "Return JSON only: {\"ordered_asset_ids\": [\"...\"]}."
        )
        user_prompt = f"Query: {query}\nCandidates:\n{json.dumps(candidates, ensure_ascii=False)}"
        try:
            response = client.chat.completions.create(
                model=self.settings.llm_rerank_model,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            payload = json.loads(response.choices[0].message.content or "{}")
            ordered_asset_ids = payload.get("ordered_asset_ids", [])
            if not isinstance(ordered_asset_ids, list) or not ordered_asset_ids:
                return ranked
            by_asset = {chunk.asset_id: chunk for chunk in ranked}
            reordered = [by_asset[asset_id] for asset_id in ordered_asset_ids if asset_id in by_asset]
            seen = {chunk.asset_id for chunk in reordered}
            reordered.extend(chunk for chunk in ranked if chunk.asset_id not in seen)
            return reordered
        except Exception:
            return ranked
