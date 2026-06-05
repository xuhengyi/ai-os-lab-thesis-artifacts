from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
RAW_DOCS_DIR = DATA_DIR / "raw_docs"
PROCESSED_DOCS_DIR = DATA_DIR / "processed_docs"
CHROMA_DIR = DATA_DIR / "chroma_db"
LOG_DIR = ROOT_DIR / "logs"
COURSE_WIKI_DIR = ROOT_DIR / "docs" / "course_wiki"

NEW_OS_LAB_ROOT = Path(os.getenv("NEW_OS_LAB_ROOT", str(ROOT_DIR.parent / "new-os-lab")))
UPSTREAM_OS_REPO_ROOT = Path(
    os.getenv("UPSTREAM_OS_REPO_ROOT", str(ROOT_DIR.parent / "rCore-single-with-tests"))
)
SESSION_DB_PATH = Path(os.getenv("SESSION_DB_PATH", str(DATA_DIR / "sessions.sqlite3")))
TEACHER_CONFIG_PATH = Path(os.getenv("TEACHER_CONFIG_PATH", str(DATA_DIR / "teacher_config.json")))


def _read_secret_file(path_text: str | None) -> str | None:
    if not path_text:
        return None
    path = Path(path_text).expanduser()
    if not path.is_absolute():
        path = ROOT_DIR / path
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped:
                return stripped
    except OSError:
        return None
    return None


def _llm_api_key() -> str | None:
    return (
        os.getenv("OPENAI_API_KEY")
        or os.getenv("DEEPSEEK_API_KEY")
        or _read_secret_file(os.getenv("OPENAI_API_KEY_FILE"))
        or _read_secret_file(os.getenv("DEEPSEEK_API_KEY_FILE"))
    )


@dataclass(frozen=True)
class Settings:
    embedding_backend: str = os.getenv("EMBEDDING_BACKEND", "local")
    embedding_model: str = os.getenv(
        "EMBEDDING_MODEL",
        "BAAI/bge-m3",
    )
    reranker_model: str = os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-base")
    intent_model: str = os.getenv("INTENT_MODEL", "qwen-flash-2025-07-28")
    rewrite_model: str = os.getenv("REWRITE_MODEL", "qwen-flash-2025-07-28")
    answer_model: str = os.getenv("ANSWER_MODEL", "qwen-flash-2025-07-28")
    answer_fallback_model: str = os.getenv("ANSWER_FALLBACK_MODEL", "")
    llm_rerank_model: str = os.getenv("LLM_RERANK_MODEL", "qwen-flash-2025-07-28")
    answer_timeout_seconds: float = float(os.getenv("ANSWER_TIMEOUT_SECONDS", "45"))
    answer_max_retries: int = int(os.getenv("ANSWER_MAX_RETRIES", "2"))
    answer_parent_context_chars: int = int(os.getenv("ANSWER_PARENT_CONTEXT_CHARS", "1800"))
    answer_trace_char_budget: int = int(os.getenv("ANSWER_TRACE_CHAR_BUDGET", "420"))
    answer_evidence_limit: int = int(os.getenv("ANSWER_EVIDENCE_LIMIT", "4"))
    answer_evidence_snippet_chars: int = int(os.getenv("ANSWER_EVIDENCE_SNIPPET_CHARS", "180"))

    strict_llm_mode: bool = os.getenv("STRICT_LLM_MODE", "1") == "1"
    allow_degraded_mode: bool = os.getenv("ALLOW_DEGRADED_MODE", "0") == "1"
    enable_llm_rerank: bool = os.getenv("ENABLE_LLM_RERANK", "0") == "1"
    enable_remote_intent_classification: bool = os.getenv("ENABLE_REMOTE_INTENT_CLASSIFICATION", "0") == "1"
    enable_remote_query_rewrite: bool = os.getenv("ENABLE_REMOTE_QUERY_REWRITE", "0") == "1"
    answer_use_raw_json: bool = os.getenv("ANSWER_USE_RAW_JSON", "1") == "1"
    llm_rerank_margin_threshold: float = float(os.getenv("LLM_RERANK_MARGIN_THRESHOLD", "0.08"))
    reranker_mode: str = os.getenv("RERANKER_MODE", "adaptive")
    reranker_cross_encoder_top_n_threshold: int = int(os.getenv("RERANKER_CROSS_ENCODER_TOP_N_THRESHOLD", "6"))
    auto_build_index_on_request: bool = os.getenv("AUTO_BUILD_INDEX_ON_REQUEST", "0") == "1"

    retrieval_cache_ttl_seconds: float = float(os.getenv("RETRIEVAL_CACHE_TTL_SECONDS", "900"))
    retrieval_cache_max_items: int = int(os.getenv("RETRIEVAL_CACHE_MAX_ITEMS", "256"))
    answer_cache_ttl_seconds: float = float(os.getenv("ANSWER_CACHE_TTL_SECONDS", "900"))
    answer_cache_max_items: int = int(os.getenv("ANSWER_CACHE_MAX_ITEMS", "256"))
    followup_anchor_limit: int = int(os.getenv("FOLLOWUP_ANCHOR_LIMIT", "6"))
    followup_reference_window: int = int(os.getenv("FOLLOWUP_REFERENCE_WINDOW", "2"))

    collection_name: str = os.getenv("CHROMA_COLLECTION", "os_teaching_assets")

    chunking_strategy: str = os.getenv("CHUNKING_STRATEGY", "semantic")
    chunk_size: int = int(os.getenv("CHUNK_SIZE", "700"))
    chunk_overlap: int = int(os.getenv("CHUNK_OVERLAP", "120"))
    hashing_embedding_dim: int = int(os.getenv("HASHING_EMBEDDING_DIM", "512"))
    semantic_buffer_size: int = int(os.getenv("SEMANTIC_BUFFER_SIZE", "1"))
    semantic_breakpoint_percentile: int = int(os.getenv("SEMANTIC_BREAKPOINT_PERCENTILE", "90"))
    semantic_min_chunk_chars: int = int(os.getenv("SEMANTIC_MIN_CHUNK_CHARS", "180"))
    semantic_max_chunk_chars: int = int(os.getenv("SEMANTIC_MAX_CHUNK_CHARS", "420"))
    code_chunk_size: int = int(os.getenv("CODE_CHUNK_SIZE", "160"))
    code_chunk_overlap: int = int(os.getenv("CODE_CHUNK_OVERLAP", "24"))
    max_source_chars: int = int(os.getenv("MAX_SOURCE_CHARS", "120000"))
    embedding_max_input_chars: int = int(os.getenv("EMBEDDING_MAX_INPUT_CHARS", "3200"))
    max_pdf_pages: int = int(os.getenv("MAX_PDF_PAGES", "40"))
    embedding_encode_batch_size: int = int(os.getenv("EMBEDDING_ENCODE_BATCH_SIZE", "16"))
    index_add_batch_size: int = int(os.getenv("INDEX_ADD_BATCH_SIZE", "32"))
    chroma_hnsw_batch_size: int = int(os.getenv("CHROMA_HNSW_BATCH_SIZE", "16"))
    chroma_hnsw_sync_threshold: int = int(os.getenv("CHROMA_HNSW_SYNC_THRESHOLD", "64"))
    chroma_hnsw_num_threads: int = int(os.getenv("CHROMA_HNSW_NUM_THREADS", "4"))

    top_k: int = int(os.getenv("TOP_K", "24"))
    rerank_k: int = int(os.getenv("RERANK_K", "8"))
    dense_recall_k: int = int(os.getenv("DENSE_RECALL_K", "32"))
    sparse_recall_k: int = int(os.getenv("SPARSE_RECALL_K", "32"))
    symbol_recall_k: int = int(os.getenv("SYMBOL_RECALL_K", "24"))
    rrf_k: int = int(os.getenv("RRF_K", "60"))
    parent_context_docs: int = int(os.getenv("PARENT_CONTEXT_DOCS", "4"))
    bm25_k1: float = float(os.getenv("BM25_K1", "1.5"))
    bm25_b: float = float(os.getenv("BM25_B", "0.75"))

    temperature: float = float(os.getenv("TEMPERATURE", "0.1"))
    seed: int = int(os.getenv("SEED", "42"))

    openai_api_key: str | None = _llm_api_key()
    openai_base_url: str | None = os.getenv("OPENAI_BASE_URL")
    embedding_api_key: str | None = os.getenv("EMBEDDING_API_KEY") or os.getenv("OPENAI_API_KEY")
    embedding_base_url: str | None = os.getenv("EMBEDDING_BASE_URL") or os.getenv("OPENAI_BASE_URL")
    mcp_enabled: bool = os.getenv("MCP_ENABLED", "1") == "1"
    mcp_allowed_domains: tuple[str, ...] = tuple(
        domain.strip().lower()
        for domain in os.getenv(
            "MCP_ALLOWED_DOMAINS",
            "docs.python.org,docs.rs,doc.rust-lang.org,fastapi.tiangolo.com,pydantic.dev",
        ).split(",")
        if domain.strip()
    )
    mcp_timeout_seconds: float = float(os.getenv("MCP_TIMEOUT_SECONDS", "8"))
    mcp_max_response_bytes: int = int(os.getenv("MCP_MAX_RESPONSE_BYTES", "200000"))
    mcp_max_redirects: int = int(os.getenv("MCP_MAX_REDIRECTS", "3"))
    mcp_search_top_k: int = int(os.getenv("MCP_SEARCH_TOP_K", "5"))

    new_os_lab_root: Path = NEW_OS_LAB_ROOT
    upstream_os_repo_root: Path = UPSTREAM_OS_REPO_ROOT
    session_db_path: Path = SESSION_DB_PATH
    teacher_config_path: Path = TEACHER_CONFIG_PATH


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    COURSE_WIKI_DIR.mkdir(parents=True, exist_ok=True)
    SESSION_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    TEACHER_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    return Settings()
