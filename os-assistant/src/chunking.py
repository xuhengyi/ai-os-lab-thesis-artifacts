from __future__ import annotations

import math
import re
from typing import Literal

import numpy as np

from src.embeddings import embed_texts


ChunkingStrategy = Literal["fixed", "semantic"]


def _clean_text(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_markdown_sections(text: str) -> list[str]:
    lines = text.splitlines()
    sections: list[str] = []
    current: list[str] = []

    for raw_line in lines:
        line = raw_line.rstrip()
        if re.match(r"^\s{0,3}#{1,6}\s+", line) and current:
            section = "\n".join(current).strip()
            if section:
                sections.append(section)
            current = [line]
            continue
        current.append(line)

    if current:
        section = "\n".join(current).strip()
        if section:
            sections.append(section)

    return sections or [text]


def split_fixed_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    chunk_overlap = min(chunk_overlap, max(0, chunk_size - 1))
    text = _clean_text(text)
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = end - chunk_overlap
    return chunks


def _split_sentences(text: str) -> list[str]:
    normalized = _clean_text(text)
    if not normalized:
        return []

    rough_parts = re.split(r"\n\s*\n", normalized)
    sentences: list[str] = []

    for part in rough_parts:
        part = part.strip()
        if not part:
            continue
        pieces = re.split(r"(?<=[。！？!?；;])\s+|(?<=\.)\s+(?=[A-Z#])", part)
        for piece in pieces:
            sentence = re.sub(r"\s+", " ", piece).strip()
            if sentence:
                sentences.append(sentence)

    return sentences


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return max(-1.0, min(1.0, dot / (left_norm * right_norm)))


def _combine_with_buffer(sentences: list[str], buffer_size: int) -> list[str]:
    combined: list[str] = []
    for idx in range(len(sentences)):
        start = max(0, idx - buffer_size)
        end = min(len(sentences), idx + buffer_size + 1)
        combined.append(" ".join(sentences[start:end]))
    return combined


def _merge_small_chunks(chunks: list[str], min_chunk_chars: int, max_chunk_chars: int) -> list[str]:
    merged: list[str] = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        if merged and len(chunk) < min_chunk_chars:
            candidate = f"{merged[-1]}\n{chunk}".strip()
            if len(candidate) <= max_chunk_chars:
                merged[-1] = candidate
                continue
        merged.append(chunk)
    return merged


def _split_semantic_section(
    section: str,
    buffer_size: int,
    breakpoint_percentile_threshold: int,
    min_chunk_chars: int,
    max_chunk_chars: int,
) -> list[str]:
    section = section.strip()
    if not section:
        return []
    if len(section) <= max_chunk_chars:
        return [section]

    sentences = _split_sentences(section)
    if len(sentences) <= 2:
        return split_fixed_text(section, chunk_size=max_chunk_chars, chunk_overlap=min_chunk_chars // 4)

    combined_sentences = _combine_with_buffer(sentences, buffer_size=buffer_size)
    embeddings = embed_texts(combined_sentences)
    distances = [
        1.0 - _cosine_similarity(embeddings[idx], embeddings[idx + 1])
        for idx in range(len(embeddings) - 1)
    ]
    if not distances:
        return [section]

    threshold = float(np.percentile(distances, breakpoint_percentile_threshold))

    chunks: list[str] = []
    current: list[str] = [sentences[0]]
    current_len = len(sentences[0])

    for idx in range(1, len(sentences)):
        sentence = sentences[idx]
        projected_len = current_len + 1 + len(sentence)
        semantic_break = distances[idx - 1] >= threshold and current_len >= min_chunk_chars
        hard_limit = projected_len > max_chunk_chars and current_len >= min_chunk_chars

        if semantic_break or hard_limit:
            chunks.append(" ".join(current).strip())
            current = [sentence]
            current_len = len(sentence)
        else:
            current.append(sentence)
            current_len = projected_len

    if current:
        chunks.append(" ".join(current).strip())

    if len(chunks) >= 2 and len(chunks[-1]) < min_chunk_chars:
        candidate = f"{chunks[-2]}\n{chunks[-1]}".strip()
        if len(candidate) <= max_chunk_chars:
            chunks[-2] = candidate
            chunks.pop()

    return _merge_small_chunks(chunks, min_chunk_chars=min_chunk_chars, max_chunk_chars=max_chunk_chars)


def split_semantic_text(
    text: str,
    buffer_size: int,
    breakpoint_percentile_threshold: int,
    min_chunk_chars: int,
    max_chunk_chars: int,
) -> list[str]:
    text = _clean_text(text)
    if not text:
        return []

    if len(text) <= int(max_chunk_chars * 1.5):
        return _split_semantic_section(
            section=text,
            buffer_size=buffer_size,
            breakpoint_percentile_threshold=breakpoint_percentile_threshold,
            min_chunk_chars=min_chunk_chars,
            max_chunk_chars=max_chunk_chars,
        )

    sections = _split_markdown_sections(text)
    chunks: list[str] = []
    for section in sections:
        chunks.extend(
            _split_semantic_section(
                section=section,
                buffer_size=buffer_size,
                breakpoint_percentile_threshold=breakpoint_percentile_threshold,
                min_chunk_chars=min_chunk_chars,
                max_chunk_chars=max_chunk_chars,
            )
        )

    return _merge_small_chunks(chunks, min_chunk_chars=min_chunk_chars, max_chunk_chars=max_chunk_chars)


def split_text(
    text: str,
    strategy: ChunkingStrategy,
    chunk_size: int,
    chunk_overlap: int,
    semantic_buffer_size: int,
    semantic_breakpoint_percentile: int,
    semantic_min_chunk_chars: int,
    semantic_max_chunk_chars: int,
) -> list[str]:
    if strategy == "semantic":
        return split_semantic_text(
            text=text,
            buffer_size=max(0, semantic_buffer_size),
            breakpoint_percentile_threshold=min(99, max(50, semantic_breakpoint_percentile)),
            min_chunk_chars=max(80, semantic_min_chunk_chars),
            max_chunk_chars=max(semantic_min_chunk_chars + 80, semantic_max_chunk_chars),
        )
    return split_fixed_text(text=text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
