from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from src.bm25 import BM25Index, tokenize_for_bm25
from src.config import CHROMA_DIR, PROCESSED_DOCS_DIR, get_settings
from src.embeddings import embed_query


def _split_meta_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    text = str(value or "").strip()
    if not text:
        return []
    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item) for item in parsed if str(item)]
        except Exception:
            pass
    return [part for part in text.split() if part]


def metadata_signal(
    query: str,
    chunk: "RetrievedChunk",
    *,
    intent: str = "",
    stage_filters: list[str] | None = None,
    experiment_filters: list[str] | None = None,
) -> float:
    lowered = (query or "").lower()
    query_tokens = set(tokenize_for_bm25(query))
    signal = 0.0
    search_text = (chunk.search_text or chunk.text or "").lower()

    stage_filters = stage_filters or []
    experiment_filters = experiment_filters or []
    normalized_stage_filters = {item.lower() for item in stage_filters}
    normalized_experiment_filters = {item.lower() for item in experiment_filters}
    chunk_experiment = chunk.experiment.lower()
    chunk_stage = chunk.stage.lower()

    if normalized_experiment_filters:
        if chunk_experiment and chunk_experiment in normalized_experiment_filters:
            signal += 3.0
        elif chunk_experiment:
            signal -= 1.6
        elif chunk.asset_type in {"teaching_spec", "guide", "rubric"}:
            signal -= 0.35
    elif chunk.experiment and (chunk.experiment in experiment_filters or chunk_experiment in lowered):
        signal += 1.0

    mentions_repair = any(token in lowered for token in {"repair", "修复"})
    if chunk_experiment:
        if "repair" in chunk_experiment and not mentions_repair:
            signal -= 0.8
        if any(token in chunk_experiment for token in {"base", "novice"}) and not mentions_repair:
            signal += 0.25

    if normalized_stage_filters:
        if chunk_stage and chunk_stage in normalized_stage_filters:
            signal += 1.2
        elif chunk_stage:
            signal -= 0.8
    elif chunk.stage and (chunk.stage in stage_filters or chunk_stage in lowered):
        signal += 0.7

    symbol_hits = 0
    for symbol in chunk.symbol_names[:48]:
        symbol_l = symbol.lower()
        if len(symbol_l) >= 3 and symbol_l in lowered:
            symbol_hits += 1
    if symbol_hits:
        signal += min(1.0, 0.45 + 0.25 * (symbol_hits - 1))

    test_hits = 0
    for test_name in chunk.test_names[:24]:
        test_l = test_name.lower()
        if len(test_l) >= 3 and test_l in lowered:
            test_hits += 1
    if test_hits:
        signal += min(0.8, 0.35 + 0.2 * (test_hits - 1))

    meta_tokens = set(tokenize_for_bm25(f"{chunk.path} {chunk.chapter_or_module} {chunk.title}"))
    overlap = len(query_tokens.intersection(meta_tokens))
    if overlap:
        signal += min(0.8, overlap * 0.15)

    anchor_tokens: list[str] = []
    for token in re.findall(r"[a-z_][a-z0-9_]{2,}", lowered):
        if token not in {"novice", "base", "repair", "stage", "query", "question"}:
            anchor_tokens.append(token)
    for token in ("a7", "a0..a5", "sepc", "stdin", "eof", "pc", "portal"):
        if token in lowered:
            anchor_tokens.append(token)
    anchor_tokens = list(dict.fromkeys(anchor_tokens))
    anchor_hits = 0
    for token in anchor_tokens[:8]:
        if token in search_text or token in chunk.path.lower() or token in chunk.title.lower():
            anchor_hits += 1
    if anchor_hits:
        signal += min(2.0, 0.65 * anchor_hits)
    elif anchor_tokens and (normalized_experiment_filters or normalized_stage_filters):
        signal -= 0.8

    path_l = chunk.path.lower()
    if "waittid" in lowered:
        if "workspace/ch8/src/main.rs" in path_l or "rCore-single-with-tests/ch8/src/main.rs".lower() in path_l:
            signal += 2.2
        elif "syscall/src/user.rs" in path_l:
            signal -= 0.6
    if "sched_yield" in lowered or "yield" in lowered or "sched yield" in lowered:
        if "workspace/ch3/src/main.rs" in path_l or "ch3/src/task.rs" in path_l:
            signal += 1.6
    if "from_elf" in lowered or "portal" in lowered:
        if "workspace/ch6/src/main.rs" in path_l or "ch5/src/process.rs" in path_l or "ch4/src/process.rs" in path_l:
            signal += 1.8
    if "a7" in lowered or "a0..a5" in lowered or "syscall" in lowered or "ecall" in lowered:
        if "workspace/ch2/src/main.rs" in path_l or "ch2/src/main.rs" in path_l:
            signal += 1.6
        elif "syscall/src/user.rs" in path_l:
            signal += 0.8

    if intent in {"impl_locate", "bug_reason"}:
        if chunk.asset_type in {"workspace_code", "upstream_code"}:
            signal += 0.55
        elif chunk.asset_type == "test_case":
            signal += 0.45
        elif chunk.asset_type in {"guide", "lab_spec"}:
            signal += 0.2
    elif intent in {"summary", "concept_explain", "compare"}:
        if chunk.asset_type in {"teaching_spec", "lab_spec", "guide", "rubric"}:
            signal += 0.35

    return signal


class RetrievedChunk(BaseModel):
    asset_id: str
    asset_type: str
    source_root: str = ""
    source_id: str
    parent_id: str = ""
    chunk_id: str
    title: str
    section: str
    text: str
    search_text: str = ""
    path: str
    source_format: str = ""
    stage: str = ""
    experiment: str = ""
    chapter_or_module: str = ""
    visibility: str = ""
    evidence_kind: str = ""
    symbol_names: list[str] = Field(default_factory=list)
    test_names: list[str] = Field(default_factory=list)
    concept_atom_ids: list[str] = Field(default_factory=list)
    score: float = Field(default=0.0)


class ParentDocument(BaseModel):
    asset_id: str
    asset_type: str
    source_root: str = ""
    source_id: str
    parent_id: str
    title: str
    section: str
    text: str
    path: str
    source_format: str = ""
    stage: str = ""
    experiment: str = ""
    chapter_or_module: str = ""
    visibility: str = ""
    evidence_kind: str = ""
    symbol_names: list[str] = Field(default_factory=list)
    test_names: list[str] = Field(default_factory=list)
    concept_atom_ids: list[str] = Field(default_factory=list)
    score: float = Field(default=0.0)


class Retriever:
    _bm25_index: BM25Index | None = None
    _bm25_mtime_ns: int | None = None
    _chunk_rows: list[dict[str, Any]] | None = None
    _chunk_rows_mtime_ns: int | None = None
    _parent_map: dict[str, ParentDocument] | None = None
    _parent_map_mtime_ns: int | None = None
    _chroma_client = None
    _chroma_collection = None
    _chroma_collection_key: tuple[str, str] | None = None

    def __init__(self) -> None:
        self.settings = get_settings()

    def _row_to_chunk(self, row: dict[str, Any], score: float = 0.0) -> RetrievedChunk:
        return RetrievedChunk(
            asset_id=str(row.get("asset_id", row.get("source_id", "unknown"))),
            asset_type=str(row.get("asset_type", "unknown")),
            source_root=str(row.get("source_root", "")),
            source_id=str(row.get("source_id", row.get("asset_id", "unknown"))),
            parent_id=str(row.get("parent_id", row.get("source_id", "unknown"))),
            chunk_id=str(row.get("chunk_id", "unknown-0000")),
            title=str(row.get("title", row.get("source_id", "unknown"))),
            section=str(row.get("section", row.get("title", ""))),
            text=str(row.get("text", "")),
            search_text=str(row.get("search_text", row.get("text", ""))),
            path=str(row.get("path", "")),
            source_format=str(row.get("source_format", "")),
            stage=str(row.get("stage", "")),
            experiment=str(row.get("experiment", "")),
            chapter_or_module=str(row.get("chapter_or_module", "")),
            visibility=str(row.get("visibility", "")),
            evidence_kind=str(row.get("evidence_kind", "")),
            symbol_names=_split_meta_list(row.get("symbol_names", [])),
            test_names=_split_meta_list(row.get("test_names", [])),
            concept_atom_ids=_split_meta_list(row.get("concept_atom_ids", [])),
            score=float(score),
        )

    def _load_chunk_rows(self) -> tuple[list[dict[str, Any]], Path]:
        chunk_file = PROCESSED_DOCS_DIR / "chunks.jsonl"
        if not chunk_file.exists():
            return [], chunk_file

        mtime_ns = chunk_file.stat().st_mtime_ns
        if Retriever._chunk_rows is not None and Retriever._chunk_rows_mtime_ns == mtime_ns:
            return Retriever._chunk_rows, chunk_file

        rows: list[dict[str, Any]] = []
        with chunk_file.open("r", encoding="utf-8") as f:
            for line in f:
                rows.append(json.loads(line))
        Retriever._chunk_rows = rows
        Retriever._chunk_rows_mtime_ns = mtime_ns
        return rows, chunk_file

    def _get_bm25_index(self) -> BM25Index | None:
        rows, chunk_file = self._load_chunk_rows()
        if not rows or not chunk_file.exists():
            return None

        mtime_ns = chunk_file.stat().st_mtime_ns
        if Retriever._bm25_index is not None and Retriever._bm25_mtime_ns == mtime_ns:
            return Retriever._bm25_index

        Retriever._bm25_index = BM25Index(
            rows=rows,
            k1=self.settings.bm25_k1,
            b=self.settings.bm25_b,
        )
        Retriever._bm25_mtime_ns = mtime_ns
        return Retriever._bm25_index

    @staticmethod
    def _match_filters(
        row_or_chunk: dict[str, Any] | RetrievedChunk,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> bool:
        if isinstance(row_or_chunk, RetrievedChunk):
            asset_type = row_or_chunk.asset_type
            stage = row_or_chunk.stage
            experiment = row_or_chunk.experiment
        else:
            asset_type = str(row_or_chunk.get("asset_type", ""))
            stage = str(row_or_chunk.get("stage", ""))
            experiment = str(row_or_chunk.get("experiment", ""))

        if asset_types and asset_type not in asset_types:
            return False
        if stages and stage not in stages:
            return False
        if experiments and experiment not in experiments:
            return False
        return True

    def _query_chroma(
        self,
        query: str,
        top_k: int,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        try:
            import chromadb
        except Exception:
            return []

        query_n = max(top_k * 3, 48)
        try:
            collection_key = (str(CHROMA_DIR), self.settings.collection_name)
            if Retriever._chroma_collection is None or Retriever._chroma_collection_key != collection_key:
                Retriever._chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
                Retriever._chroma_collection = Retriever._chroma_client.get_collection(self.settings.collection_name)
                Retriever._chroma_collection_key = collection_key
            collection = Retriever._chroma_collection
            result = collection.query(
                query_embeddings=[embed_query(query)],
                n_results=query_n,
                include=["documents", "metadatas", "distances"],
            )
        except Exception:
            return []

        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        chunks: list[RetrievedChunk] = []
        for doc, meta, distance in zip(docs, metas, distances):
            meta = meta or {}
            if not self._match_filters(meta, asset_types=asset_types, stages=stages, experiments=experiments):
                continue
            row = dict(meta)
            row["text"] = doc
            score = 1.0 - float(distance or 0.0)
            chunks.append(self._row_to_chunk(row, score=score))
            if len(chunks) >= top_k:
                break
        return chunks

    def _query_bm25(
        self,
        query: str,
        top_k: int,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        index = self._get_bm25_index()
        if index is None:
            return []

        rows = index.search(query, top_k=max(top_k * 4, 64))
        results: list[RetrievedChunk] = []
        for score, row in rows:
            if not self._match_filters(row, asset_types=asset_types, stages=stages, experiments=experiments):
                continue
            results.append(self._row_to_chunk(row, score=float(score)))
            if len(results) >= top_k:
                break
        return results

    def _symbol_test_recall(
        self,
        query: str,
        top_k: int,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        rows, _ = self._load_chunk_rows()
        if not rows:
            return []
        query_tokens = set(tokenize_for_bm25(query))
        if not query_tokens:
            return []
        lowered_query = query.lower()
        strong_anchors = [
            token
            for token in re.findall(r"[a-z_][a-z0-9_]{2,}", lowered_query)
            if "_" in token
            or token
            in {
                "waittid",
                "sched_yield",
                "yield",
                "portal",
                "from_elf",
                "stdin",
                "sepc",
                "ecall",
                "syscall",
            }
        ]
        for token in ("a7", "a0..a5"):
            if token in lowered_query:
                strong_anchors.append(token)
        strong_anchors = list(dict.fromkeys(strong_anchors))

        scored: list[RetrievedChunk] = []
        for row in rows:
            if not self._match_filters(row, asset_types=asset_types, stages=stages, experiments=experiments):
                continue
            text_l = str(row.get("text", "")).lower()
            path_l = str(row.get("path", "")).lower()
            search_text_l = str(row.get("search_text", row.get("text", ""))).lower()
            if strong_anchors and not any(
                token in text_l or token in path_l or token in search_text_l for token in strong_anchors
            ):
                continue
            search_tokens = set(tokenize_for_bm25(search_text_l))
            overlap = len(query_tokens.intersection(search_tokens))
            if overlap <= 0:
                continue
            exact_text_hits = sum(1 for token in strong_anchors if token in text_l)
            chunk = self._row_to_chunk(row, score=float(overlap + 4 * exact_text_hits))
            scored.append(chunk)
        scored.sort(key=lambda chunk: chunk.score, reverse=True)
        return scored[:top_k]

    def search_dense(
        self,
        query: str,
        top_k: int | None = None,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        top_k = top_k or self.settings.dense_recall_k
        query = query.strip()
        if not query:
            return []
        return self._query_chroma(query, top_k, asset_types=asset_types, stages=stages, experiments=experiments)

    def search_sparse(
        self,
        query: str,
        top_k: int | None = None,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        top_k = top_k or self.settings.sparse_recall_k
        query = query.strip()
        if not query:
            return []
        return self._query_bm25(query, top_k, asset_types=asset_types, stages=stages, experiments=experiments)

    def search_symbol_test(
        self,
        query: str,
        top_k: int | None = None,
        *,
        asset_types: list[str] | None = None,
        stages: list[str] | None = None,
        experiments: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        top_k = top_k or self.settings.symbol_recall_k
        query = query.strip()
        if not query:
            return []
        return self._symbol_test_recall(query, top_k, asset_types=asset_types, stages=stages, experiments=experiments)

    def weighted_rrf(
        self,
        route_outputs: list[dict[str, Any]],
        *,
        top_k: int,
        route_weights: dict[str, float],
        rrf_k: int | None = None,
    ) -> list[RetrievedChunk]:
        rrf_k = rrf_k or self.settings.rrf_k
        fused: dict[str, RetrievedChunk] = {}
        for output in route_outputs:
            route_name = str(output.get("route_name", ""))
            hits: list[RetrievedChunk] = list(output.get("hits", []))
            weight = float(route_weights.get(route_name, 1.0))
            for rank, hit in enumerate(hits, start=1):
                fused_score = weight / (rrf_k + rank)
                if hit.chunk_id not in fused:
                    fused[hit.chunk_id] = hit.model_copy(update={"score": fused_score})
                else:
                    fused[hit.chunk_id] = fused[hit.chunk_id].model_copy(update={"score": fused[hit.chunk_id].score + fused_score})
        ranked = sorted(fused.values(), key=lambda chunk: chunk.score, reverse=True)
        return ranked[:top_k]

    def apply_domain_boosts(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        *,
        intent: str = "",
        stage_filters: list[str] | None = None,
        experiment_filters: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        if not chunks:
            return []

        boosted: list[RetrievedChunk] = []
        for chunk in chunks:
            signal = metadata_signal(
                query,
                chunk,
                intent=intent,
                stage_filters=stage_filters,
                experiment_filters=experiment_filters,
            )
            boosted.append(chunk.model_copy(update={"score": chunk.score + 0.15 * signal}))
        boosted.sort(key=lambda item: item.score, reverse=True)
        return boosted

    def _load_parent_map(self) -> dict[str, ParentDocument]:
        parents_path = PROCESSED_DOCS_DIR / "parents.jsonl"
        if not parents_path.exists():
            return {}

        mtime_ns = parents_path.stat().st_mtime_ns
        if Retriever._parent_map is not None and Retriever._parent_map_mtime_ns == mtime_ns:
            return Retriever._parent_map

        parent_map: dict[str, ParentDocument] = {}
        with parents_path.open("r", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                parent = ParentDocument(
                    asset_id=str(row.get("asset_id", row.get("source_id", "unknown"))),
                    asset_type=str(row.get("asset_type", "unknown")),
                    source_root=str(row.get("source_root", "")),
                    source_id=str(row.get("source_id", row.get("asset_id", "unknown"))),
                    parent_id=str(row.get("parent_id", row.get("source_id", "unknown"))),
                    title=str(row.get("title", row.get("source_id", "unknown"))),
                    section=str(row.get("section", row.get("title", ""))),
                    text=str(row.get("text", "")),
                    path=str(row.get("path", "")),
                    source_format=str(row.get("source_format", "")),
                    stage=str(row.get("stage", "")),
                    experiment=str(row.get("experiment", "")),
                    chapter_or_module=str(row.get("chapter_or_module", "")),
                    visibility=str(row.get("visibility", "")),
                    evidence_kind=str(row.get("evidence_kind", "")),
                    symbol_names=_split_meta_list(row.get("symbol_names", [])),
                    test_names=_split_meta_list(row.get("test_names", [])),
                    concept_atom_ids=_split_meta_list(row.get("concept_atom_ids", [])),
                )
                parent_map[parent.parent_id] = parent
        Retriever._parent_map = parent_map
        Retriever._parent_map_mtime_ns = mtime_ns
        return parent_map

    def get_parent_documents(
        self,
        chunks: list[RetrievedChunk],
        limit_docs: int | None = None,
    ) -> list[ParentDocument]:
        limit_docs = limit_docs or self.settings.parent_context_docs
        if not chunks:
            return []

        parent_map = self._load_parent_map()
        ranked_parent_ids: list[str] = []
        parent_scores: dict[str, float] = {}

        for rank, chunk in enumerate(chunks, start=1):
            parent_id = chunk.parent_id or chunk.asset_id
            if parent_id not in ranked_parent_ids:
                ranked_parent_ids.append(parent_id)
            parent_scores[parent_id] = max(parent_scores.get(parent_id, 0.0), 1.0 / rank)

        parents: list[ParentDocument] = []
        for parent_id in ranked_parent_ids:
            parent = parent_map.get(parent_id)
            if parent is None:
                continue
            parents.append(parent.model_copy(update={"score": parent_scores.get(parent_id, 0.0)}))
            if len(parents) >= limit_docs:
                break
        return parents


def format_context(chunks: list[RetrievedChunk], max_context_chars: int = 3600) -> str:
    parts: list[str] = []
    used = 0
    for idx, chunk in enumerate(chunks, start=1):
        snippet = chunk.text.strip().replace("\n", " ")
        block = (
            f"[{idx}] asset_id={chunk.asset_id}; asset_type={chunk.asset_type}; "
            f"path={chunk.path}; module={chunk.chapter_or_module}; snippet={snippet}"
        )
        if used + len(block) > max_context_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n".join(parts)


def format_parent_context(parents: list[ParentDocument], max_context_chars: int = 5000) -> str:
    parts: list[str] = []
    used = 0
    for idx, parent in enumerate(parents, start=1):
        snippet = parent.text.strip().replace("\n", " ")
        block = (
            f"[{idx}] asset_id={parent.asset_id}; asset_type={parent.asset_type}; "
            f"path={parent.path}; module={parent.chapter_or_module}; text={snippet}"
        )
        if used + len(block) > max_context_chars:
            break
        parts.append(block)
        used += len(block)
    return "\n".join(parts)
