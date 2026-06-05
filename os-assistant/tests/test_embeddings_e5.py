from __future__ import annotations

import os
import unittest
from types import SimpleNamespace

from src.embeddings import EmbeddingBackend


class EmbeddingE5FormattingTests(unittest.TestCase):
    def test_e5_formats_query_and_passage_prefixes(self) -> None:
        original = os.environ.get("EMBEDDING_MODEL")
        try:
            os.environ["EMBEDDING_MODEL"] = "intfloat/multilingual-e5-small"
            backend = EmbeddingBackend()
            backend.settings = SimpleNamespace(
                embedding_model="intfloat/multilingual-e5-small",
                embedding_max_input_chars=3200,
            )
            queries = backend._format_inputs(["portal 为什么要映射"], for_query=True)
            passages = backend._format_inputs(["from_elf 需要补 portal 映射"], for_query=False)
            self.assertEqual(queries[0], "query: portal 为什么要映射")
            self.assertEqual(passages[0], "passage: from_elf 需要补 portal 映射")
        finally:
            if original is None:
                os.environ.pop("EMBEDDING_MODEL", None)
            else:
                os.environ["EMBEDDING_MODEL"] = original

    def test_non_e5_keeps_text_unchanged(self) -> None:
        original = os.environ.get("EMBEDDING_MODEL")
        try:
            os.environ["EMBEDDING_MODEL"] = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
            backend = EmbeddingBackend()
            backend.settings = SimpleNamespace(
                embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                embedding_max_input_chars=3200,
            )
            queries = backend._format_inputs(["portal 为什么要映射"], for_query=True)
            self.assertEqual(queries[0], "portal 为什么要映射")
        finally:
            if original is None:
                os.environ.pop("EMBEDDING_MODEL", None)
            else:
                os.environ["EMBEDDING_MODEL"] = original


if __name__ == "__main__":
    unittest.main()
