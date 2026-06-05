from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from src.config import PROCESSED_DOCS_DIR
from src.schemas import DocumentAsset


class AssetCatalog:
    def __init__(self, assets: list[DocumentAsset]) -> None:
        self.assets = assets
        self._by_experiment: dict[str, list[DocumentAsset]] = {}
        self._by_stage: dict[str, list[DocumentAsset]] = {}
        for asset in assets:
            if asset.experiment:
                self._by_experiment.setdefault(asset.experiment, []).append(asset)
            if asset.stage:
                self._by_stage.setdefault(asset.stage, []).append(asset)

    @classmethod
    def load(cls) -> "AssetCatalog":
        path = PROCESSED_DOCS_DIR / "asset_registry.jsonl"
        assets: list[DocumentAsset] = []
        if path.exists():
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    assets.append(DocumentAsset.model_validate(json.loads(line)))
        return cls(assets)

    def experiments(self) -> list[str]:
        return sorted(self._by_experiment.keys())

    def stages(self) -> list[str]:
        return sorted(self._by_stage.keys())

    def candidate_hints(self, query: str, limit: int = 4) -> list[str]:
        tokens = {token for token in query.lower().replace("-", " ").split() if token}
        scored: list[tuple[int, str]] = []
        for asset in self.assets:
            hay = " ".join(
                [
                    asset.title.lower(),
                    asset.path.lower(),
                    asset.experiment.lower(),
                    asset.stage.lower(),
                    asset.chapter_or_module.lower(),
                    " ".join(asset.concept_atom_ids).lower(),
                    " ".join(asset.symbol_names).lower(),
                ]
            )
            score = sum(1 for token in tokens if token in hay)
            if score > 0:
                label = asset.experiment or asset.stage or asset.chapter_or_module or asset.title
                scored.append((score, label))
        scored.sort(key=lambda item: item[0], reverse=True)
        dedup: list[str] = []
        for _, label in scored:
            if label not in dedup:
                dedup.append(label)
            if len(dedup) >= limit:
                break
        if dedup:
            return dedup
        return self.experiments()[:limit] or self.stages()[:limit]

    def scope_candidates(self, query: str, limit: int = 8) -> list[dict[str, str]]:
        tokens = {token for token in query.lower().replace("-", " ").split() if token}
        scored: list[tuple[int, dict[str, str]]] = []
        for asset in self.assets:
            hay = " ".join(
                [
                    asset.title.lower(),
                    asset.path.lower(),
                    asset.experiment.lower(),
                    asset.stage.lower(),
                    asset.chapter_or_module.lower(),
                    " ".join(asset.concept_atom_ids).lower(),
                    " ".join(asset.symbol_names).lower(),
                ]
            )
            score = sum(1 for token in tokens if token in hay)
            if score <= 0:
                continue
            scored.append(
                (
                    score,
                    {
                        "label": asset.experiment or asset.stage or asset.chapter_or_module or asset.title,
                        "experiment": asset.experiment,
                        "stage": asset.stage,
                        "asset_type": asset.asset_type,
                        "title": asset.title,
                        "path": asset.path,
                    },
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        dedup: list[dict[str, str]] = []
        seen: set[tuple[str, str, str]] = set()
        for _, item in scored:
            key = (item["experiment"], item["stage"], item["label"])
            if key in seen:
                continue
            seen.add(key)
            dedup.append(item)
            if len(dedup) >= limit:
                break
        if dedup:
            return dedup
        fallback: list[dict[str, str]] = []
        for label in self.experiments()[:limit]:
            fallback.append({"label": label, "experiment": label, "stage": "", "asset_type": "unknown", "title": label, "path": ""})
        if fallback:
            return fallback
        for label in self.stages()[:limit]:
            fallback.append({"label": label, "experiment": "", "stage": label, "asset_type": "unknown", "title": label, "path": ""})
        return fallback


@lru_cache(maxsize=1)
def get_catalog() -> AssetCatalog:
    return AssetCatalog.load()
