from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.assets import SUPPORTED_SUFFIXES
from src.config import CHROMA_DIR, COURSE_WIKI_DIR, PROCESSED_DOCS_DIR, get_settings
from src.embeddings import embedding_backend_name
from src.ingest import ingest_documents


MANIFEST_PATH = PROCESSED_DOCS_DIR / "index_manifest.json"


def compute_corpus_fingerprint() -> str:
    settings = get_settings()
    digest = hashlib.sha256()
    roots = [settings.new_os_lab_root, settings.upstream_os_repo_root, COURSE_WIKI_DIR]
    for root in roots:
        if not root.exists():
            continue
        files = sorted(path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES)
        for path in files:
            if "target" in path.parts or ".git" in path.parts:
                continue
            rel_path = path.relative_to(root)
            rel_text = str(rel_path)
            if root == COURSE_WIKI_DIR:
                pass
            elif root == settings.new_os_lab_root and (
                rel_text.startswith(("docs/", "profiles/", "scripts/", "templates/", "validators/"))
                or path.name in {"README.md", "debug-notes.md", "report-template.md"}
                or "teacher" in path.parts
            ):
                continue
            if root == settings.upstream_os_repo_root and rel_text.startswith(("docs/", "implementation_logs/", "prompts/")):
                continue
            rel = f"{root.name}/{path.relative_to(root)}"
            stat = path.stat()
            digest.update(str(rel).encode("utf-8"))
            digest.update(str(stat.st_size).encode("utf-8"))
            digest.update(str(stat.st_mtime_ns).encode("utf-8"))
    return digest.hexdigest()


def read_manifest() -> dict[str, Any] | None:
    if not MANIFEST_PATH.exists():
        return None
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_manifest(build_result: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    manifest = {
        "built_at": datetime.now(timezone.utc).isoformat(),
        "corpus_fingerprint": compute_corpus_fingerprint(),
        "collection_name": settings.collection_name,
        "embedding_model": settings.embedding_model,
        "embedding_backend": embedding_backend_name(),
        "docs": build_result.get("docs", 0),
        "parents": build_result.get("parents", 0),
        "chunks": build_result.get("chunks", 0),
        "asset_registry_path": build_result.get("asset_registry_path", ""),
        "chunks_path": build_result.get("chunks_path", ""),
        "parents_path": build_result.get("parents_path", ""),
        "index_ok": build_result.get("index_ok", False),
        "index_message": build_result.get("index_message", ""),
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def index_status() -> dict[str, Any]:
    settings = get_settings()
    manifest = read_manifest()
    chunks_path = PROCESSED_DOCS_DIR / "chunks.jsonl"
    parents_path = PROCESSED_DOCS_DIR / "parents.jsonl"
    assets_path = PROCESSED_DOCS_DIR / "asset_registry.jsonl"
    current_fingerprint = compute_corpus_fingerprint()
    ready = all(
        [
            manifest is not None,
            assets_path.exists(),
            assets_path.stat().st_size > 0,
            chunks_path.exists(),
            chunks_path.stat().st_size > 0,
            parents_path.exists(),
            parents_path.stat().st_size > 0,
            CHROMA_DIR.exists(),
        ]
    )
    stale = bool(
        manifest
        and (
            manifest.get("corpus_fingerprint") != current_fingerprint
            or manifest.get("embedding_model") != settings.embedding_model
        )
    )
    return {
        "ready": ready,
        "stale": stale,
        "manifest_exists": manifest is not None,
        "manifest": manifest,
        "current_corpus_fingerprint": current_fingerprint,
        "manifest_path": str(MANIFEST_PATH),
    }


def build_index(force_rebuild: bool = True) -> dict[str, Any]:
    result = ingest_documents(rebuild_index=True)
    manifest = write_manifest(result)
    return {"rebuild": force_rebuild, "build": result, "manifest": manifest}


def clear_index() -> dict[str, Any]:
    removed: list[str] = []
    for path in [
        PROCESSED_DOCS_DIR / "chunks.jsonl",
        PROCESSED_DOCS_DIR / "parents.jsonl",
        PROCESSED_DOCS_DIR / "asset_registry.jsonl",
        MANIFEST_PATH,
    ]:
        if path.exists():
            path.unlink()
            removed.append(str(path))

    if CHROMA_DIR.exists():
        shutil.rmtree(CHROMA_DIR)
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)
        removed.append(str(CHROMA_DIR))

    return {"removed": removed}


def ensure_index_ready(auto_build: bool = False) -> dict[str, Any]:
    status = index_status()
    if status["ready"]:
        return status
    if not auto_build:
        return status
    return build_index(force_rebuild=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Index lifecycle manager for the teaching assistant corpus")
    parser.add_argument("command", choices=["status", "build", "rebuild", "clear"])
    args = parser.parse_args()

    if args.command == "status":
        result = index_status()
    elif args.command in {"build", "rebuild"}:
        result = build_index(force_rebuild=args.command == "rebuild")
    else:
        result = clear_index()

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
