from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def tokenize_for_bm25(text: str) -> list[str]:
    lowered = re.sub(r"\s+", " ", (text or "").lower()).strip()
    words = re.findall(r"[a-z0-9_]+", lowered)
    zh = re.findall(r"[\u4e00-\u9fff]", lowered)
    zh_bigrams = ["".join(zh[i : i + 2]) for i in range(len(zh) - 1)] if len(zh) > 1 else zh
    return words + zh_bigrams


class BM25Index:
    def __init__(self, rows: list[dict[str, Any]], k1: float = 1.5, b: float = 0.75) -> None:
        self.rows = rows
        self.k1 = k1
        self.b = b
        self.doc_freqs: list[Counter[str]] = []
        self.doc_lengths: list[int] = []
        self.idf: dict[str, float] = {}
        self.avgdl = 0.0
        self._build()

    @classmethod
    def from_jsonl(cls, path: Path, k1: float = 1.5, b: float = 0.75) -> "BM25Index":
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                rows.append(json.loads(line))
        return cls(rows=rows, k1=k1, b=b)

    def _build(self) -> None:
        doc_count = len(self.rows)
        if doc_count == 0:
            return

        df: defaultdict[str, int] = defaultdict(int)
        total_len = 0

        for row in self.rows:
            tokens = tokenize_for_bm25(str(row.get("search_text", row.get("text", ""))))
            counts = Counter(tokens)
            self.doc_freqs.append(counts)
            doc_len = sum(counts.values())
            self.doc_lengths.append(doc_len)
            total_len += doc_len
            for token in counts:
                df[token] += 1

        self.avgdl = total_len / doc_count if doc_count else 0.0
        for token, freq in df.items():
            self.idf[token] = math.log(1 + (doc_count - freq + 0.5) / (freq + 0.5))

    def search(self, query: str, top_k: int = 10) -> list[tuple[float, dict[str, Any]]]:
        query_tokens = tokenize_for_bm25(query)
        if not query_tokens or not self.rows:
            return []

        results: list[tuple[float, dict[str, Any]]] = []
        for idx, row in enumerate(self.rows):
            tf = self.doc_freqs[idx]
            dl = self.doc_lengths[idx] or 1
            score = 0.0
            for token in query_tokens:
                if token not in tf:
                    continue
                freq = tf[token]
                denom = freq + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1.0))
                score += self.idf.get(token, 0.0) * (freq * (self.k1 + 1)) / denom
            if score > 0:
                results.append((score, row))

        results.sort(key=lambda item: item[0], reverse=True)
        return results[:top_k]
