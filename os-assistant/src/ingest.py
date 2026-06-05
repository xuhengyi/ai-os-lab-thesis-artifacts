from __future__ import annotations

import argparse
import gc
import json
from dataclasses import dataclass
from pathlib import Path

from src.assets import SUPPORTED_SUFFIXES, asset_json, discover_asset_documents, searchable_text, split_asset_document
from src.config import CHROMA_DIR, PROCESSED_DOCS_DIR, get_settings
from src.embeddings import embed_passages
from src.schemas import DocumentAsset


@dataclass
class ChunkRecord:
    asset: DocumentAsset
    parent_id: str
    chunk_id: str
    text: str
    search_text: str

    def to_metadata(self) -> dict[str, str | float]:
        return {
            "asset_id": self.asset.asset_id,
            "asset_type": self.asset.asset_type,
            "source_root": self.asset.source_root,
            "source_id": self.asset.asset_id,
            "parent_id": self.parent_id,
            "chunk_id": self.chunk_id,
            "title": self.asset.title,
            "section": self.asset.chapter_or_module,
            "path": self.asset.path,
            "source_format": self.asset.language,
            "stage": self.asset.stage,
            "experiment": self.asset.experiment,
            "chapter_or_module": self.asset.chapter_or_module,
            "visibility": self.asset.visibility,
            "evidence_kind": self.asset.evidence_kind,
            "symbol_names": " ".join(self.asset.symbol_names),
            "test_names": " ".join(self.asset.test_names),
            "concept_atom_ids": " ".join(self.asset.concept_atom_ids),
        }

    def to_row(self) -> dict[str, object]:
        row = self.asset.model_dump()
        row.update(
            {
                "source_id": self.asset.asset_id,
                "parent_id": self.parent_id,
                "chunk_id": self.chunk_id,
                "title": self.asset.title,
                "section": self.asset.chapter_or_module,
                "text": self.text,
                "search_text": self.search_text,
                "source_format": self.asset.language,
            }
        )
        return row


@dataclass
class ParentRecord:
    asset: DocumentAsset
    text: str

    def to_row(self) -> dict[str, object]:
        row = self.asset.model_dump()
        row.update(
            {
                "source_id": self.asset.asset_id,
                "parent_id": self.asset.asset_id,
                "title": self.asset.title,
                "section": self.asset.chapter_or_module,
                "text": self.text,
                "source_format": self.asset.language,
            }
        )
        return row


def build_parent_records() -> list[ParentRecord]:
    return [ParentRecord(asset=doc.asset, text=doc.text) for doc in discover_asset_documents()]


def build_chunk_records() -> list[ChunkRecord]:
    records: list[ChunkRecord] = []
    for doc in discover_asset_documents():
        chunks = split_asset_document(doc)
        for idx, chunk_text in enumerate(chunks):
            records.append(
                ChunkRecord(
                    asset=doc.asset,
                    parent_id=doc.asset.asset_id,
                    chunk_id=f"{doc.asset.asset_id}::{idx:04d}",
                    text=chunk_text,
                    search_text=searchable_text(doc.asset, chunk_text),
                )
            )
    return records


def persist_assets(assets: list[DocumentAsset], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        for asset in assets:
            f.write(asset_json(asset) + "\n")


def persist_chunks(records: list[ChunkRecord], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec.to_row(), ensure_ascii=False) + "\n")


def persist_parents(records: list[ParentRecord], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec.to_row(), ensure_ascii=False) + "\n")


def index_chunks(records: list[ChunkRecord]) -> tuple[bool, str]:
    settings = get_settings()
    try:
        import chromadb
    except Exception as exc:
        return False, f"chromadb unavailable: {exc}"

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(name=settings.collection_name)
    except Exception:
        pass

    collection = client.get_or_create_collection(
        name=settings.collection_name,
        metadata={
            "hnsw:space": "cosine",
            "hnsw:batch_size": settings.chroma_hnsw_batch_size,
            "hnsw:sync_threshold": settings.chroma_hnsw_sync_threshold,
            "hnsw:num_threads": settings.chroma_hnsw_num_threads,
        },
    )

    batch_size = settings.index_add_batch_size
    for i in range(0, len(records), batch_size):
        batch = records[i : i + batch_size]
        ids = [record.chunk_id for record in batch]
        docs = [record.text for record in batch]
        metas = [record.to_metadata() for record in batch]
        embs = embed_passages([record.search_text for record in batch])
        collection.add(
            ids=ids,
            documents=docs,
            metadatas=metas,
            embeddings=embs,
        )
        del batch, ids, docs, metas, embs
        gc.collect()
    return True, f"indexed {len(records)} chunks to collection={settings.collection_name}"


def ingest_documents(rebuild_index: bool = True) -> dict[str, str | int | bool]:
    asset_docs = discover_asset_documents()
    assets = [doc.asset for doc in asset_docs]
    parents = [ParentRecord(asset=doc.asset, text=doc.text) for doc in asset_docs]
    records: list[ChunkRecord] = []
    for doc in asset_docs:
        chunks = split_asset_document(doc)
        for idx, chunk_text in enumerate(chunks):
            records.append(
                ChunkRecord(
                    asset=doc.asset,
                    parent_id=doc.asset.asset_id,
                    chunk_id=f"{doc.asset.asset_id}::{idx:04d}",
                    text=chunk_text,
                    search_text=searchable_text(doc.asset, chunk_text),
                )
            )

    chunks_path = PROCESSED_DOCS_DIR / "chunks.jsonl"
    parents_path = PROCESSED_DOCS_DIR / "parents.jsonl"
    assets_path = PROCESSED_DOCS_DIR / "asset_registry.jsonl"
    persist_assets(assets, assets_path)
    persist_chunks(records, chunks_path)
    persist_parents(parents, parents_path)

    index_ok = False
    index_message = "skip index"
    if rebuild_index:
        index_ok, index_message = index_chunks(records)

    return {
        "docs": len(asset_docs),
        "parents": len(parents),
        "chunks": len(records),
        "asset_registry_path": str(assets_path),
        "chunks_path": str(chunks_path),
        "parents_path": str(parents_path),
        "index_ok": index_ok,
        "index_message": index_message,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest structured OS teaching assets and build the index")
    parser.add_argument("--no-index", action="store_true", help="Only build processed files")
    args = parser.parse_args()

    result = ingest_documents(rebuild_index=not args.no_index)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
