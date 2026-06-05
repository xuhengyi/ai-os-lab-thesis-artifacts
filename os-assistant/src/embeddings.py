from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from math import sqrt

from src.config import get_settings
from src.errors import StrictModeUnavailableError


class EmbeddingBackend:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._model = None
        self._client = None
        self._backend_name = "uninitialized"
        self._tried_load = False
        self._load_error: Exception | None = None

    @staticmethod
    def _normalize(vector: list[float]) -> list[float]:
        norm = sqrt(sum(value * value for value in vector))
        if norm <= 0:
            return vector
        return [value / norm for value in vector]

    def _prepare_inputs(self, texts: list[str]) -> list[str]:
        max_chars = max(0, int(self.settings.embedding_max_input_chars))
        if max_chars == 0:
            return [text or "" for text in texts]
        prepared: list[str] = []
        for text in texts:
            normalized = str(text or "")
            if len(normalized) > max_chars:
                normalized = normalized[:max_chars]
            prepared.append(normalized)
        return prepared

    def _uses_e5_prefixes(self) -> bool:
        return "e5" in self.settings.embedding_model.lower()

    def _format_inputs(self, texts: list[str], *, for_query: bool) -> list[str]:
        prepared = self._prepare_inputs(texts)
        if not self._uses_e5_prefixes():
            return prepared
        prefix = "query: " if for_query else "passage: "
        formatted: list[str] = []
        for text in prepared:
            stripped = text.strip()
            if stripped.lower().startswith(("query: ", "passage: ")):
                formatted.append(stripped)
            else:
                formatted.append(f"{prefix}{stripped}")
        return formatted

    def _embed_hashing(self, texts: list[str], *, for_query: bool = False) -> list[list[float]]:
        del for_query
        dim = max(64, int(self.settings.hashing_embedding_dim))
        vectors: list[list[float]] = []
        for text in self._prepare_inputs(texts):
            vector = [0.0] * dim
            for token in self._hashing_tokens(text):
                digest = hashlib.blake2b(token.encode("utf-8", errors="ignore"), digest_size=8).digest()
                bucket = int.from_bytes(digest[:4], "little") % dim
                sign = 1.0 if digest[4] & 1 else -1.0
                weight = 1.7 if any(ch in token for ch in "_:/.-") else 1.0
                vector[bucket] += sign * weight
            vectors.append(self._normalize(vector))
        return vectors

    @staticmethod
    def _hashing_tokens(text: str) -> list[str]:
        lowered = (text or "").lower()
        tokens: list[str] = []
        tokens.extend(re.findall(r"[a-z0-9_][a-z0-9_./:-]{1,}", lowered))
        cjk_chars = [ch for ch in lowered if "\u4e00" <= ch <= "\u9fff"]
        tokens.extend(cjk_chars)
        tokens.extend("".join(cjk_chars[i : i + 2]) for i in range(max(0, len(cjk_chars) - 1)))
        for token in list(tokens):
            if "_" in token:
                tokens.extend(part for part in token.split("_") if len(part) >= 2)
            if "/" in token:
                tokens.extend(part for part in token.split("/") if len(part) >= 2)
        return [token for token in tokens if token]

    def _ensure_model(self) -> None:
        if self._tried_load:
            if self._model is None and self.settings.strict_llm_mode and not self.settings.allow_degraded_mode:
                raise StrictModeUnavailableError(
                    f"embedding backend unavailable: {self._load_error or 'embedding backend not loaded'}"
                )
            return

        self._tried_load = True
        try:
            if self.settings.embedding_backend == "hashing":
                self._model = "hashing"
                self._backend_name = f"hashing:{self.settings.hashing_embedding_dim}"
            elif self.settings.embedding_backend == "openai_compatible":
                if not self.settings.embedding_api_key:
                    raise RuntimeError("EMBEDDING_API_KEY is missing")
                from openai import OpenAI

                self._client = OpenAI(
                    api_key=self.settings.embedding_api_key,
                    base_url=self.settings.embedding_base_url or None,
                )
                self._model = self._client
                self._backend_name = f"openai_compatible:{self.settings.embedding_model}"
            else:
                from sentence_transformers import SentenceTransformer

                try:
                    self._model = SentenceTransformer(self.settings.embedding_model, local_files_only=True)
                except Exception:
                    self._model = SentenceTransformer(self.settings.embedding_model)
                self._backend_name = self.settings.embedding_model
        except Exception as exc:
            self._model = None
            self._client = None
            self._backend_name = "unavailable"
            self._load_error = exc
            if self.settings.strict_llm_mode and not self.settings.allow_degraded_mode:
                raise StrictModeUnavailableError(f"embedding backend unavailable: {exc}") from exc

    def backend_name(self) -> str:
        self._ensure_model()
        return self._backend_name

    def embed_texts(self, texts: list[str], *, for_query: bool = False) -> list[list[float]]:
        self._ensure_model()
        if self._model is None:
            raise StrictModeUnavailableError("embedding backend unavailable in strict mode")
        if self.settings.embedding_backend == "hashing":
            return self._embed_hashing(texts, for_query=for_query)
        texts = self._format_inputs(texts, for_query=for_query)
        if self.settings.embedding_backend == "openai_compatible":
            if self._client is None:
                raise StrictModeUnavailableError("remote embedding client unavailable in strict mode")
            embeddings: list[list[float]] = []
            batch_size = max(1, self.settings.embedding_encode_batch_size)
            for idx in range(0, len(texts), batch_size):
                batch = texts[idx : idx + batch_size]
                response = self._client.embeddings.create(
                    model=self.settings.embedding_model,
                    input=batch,
                )
                data = sorted(response.data, key=lambda item: item.index)
                embeddings.extend(self._normalize(list(item.embedding)) for item in data)
            return embeddings
        embeddings = self._model.encode(
            texts,
            batch_size=self.settings.embedding_encode_batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        return embeddings.tolist()

    def embed_text(self, text: str, *, for_query: bool = False) -> list[float]:
        return self.embed_texts([text], for_query=for_query)[0]


@lru_cache(maxsize=1)
def get_embedding_backend() -> EmbeddingBackend:
    return EmbeddingBackend()


def embedding_backend_name() -> str:
    return get_embedding_backend().backend_name()


def embed_text(text: str) -> list[float]:
    return get_embedding_backend().embed_text(text)


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_embedding_backend().embed_texts(texts)


def embed_query(text: str) -> list[float]:
    return get_embedding_backend().embed_text(text, for_query=True)


def embed_queries(texts: list[str]) -> list[list[float]]:
    return get_embedding_backend().embed_texts(texts, for_query=True)


def embed_passage(text: str) -> list[float]:
    return get_embedding_backend().embed_text(text, for_query=False)


def embed_passages(texts: list[str]) -> list[list[float]]:
    return get_embedding_backend().embed_texts(texts, for_query=False)
