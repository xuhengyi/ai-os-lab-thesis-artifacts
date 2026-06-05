from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from src.chunking import split_text
from src.config import COURSE_WIKI_DIR, get_settings
from src.errors import ConfigurationError
from src.schemas import DocumentAsset


TEXT_SUFFIXES = {".txt", ".md", ".rs", ".toml", ".sh", ".yaml", ".yml"}
HTML_SUFFIXES = {".html", ".htm"}
PDF_SUFFIXES = {".pdf"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | HTML_SUFFIXES | PDF_SUFFIXES

RUST_BOUNDARY_RE = re.compile(
    r"^\s*(pub\s+)?(async\s+)?(fn|struct|enum|trait|impl|mod)\s+[A-Za-z0-9_]+|^\s*#\[(test|tokio::test)\]"
)
SYMBOL_RE = re.compile(r"\b(fn|struct|enum|trait|mod)\s+([A-Za-z0-9_]+)")
TEST_RE = re.compile(r"#\[(?:test|tokio::test)\]\s*[\r\n]+\s*(?:async\s+)?fn\s+([A-Za-z0-9_]+)")


@dataclass
class AssetDocument:
    asset: DocumentAsset
    text: str


def _read_text(path: Path, max_chars: int) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore").replace("\r", "\n").strip()
    if len(text) > max_chars:
        text = text[:max_chars]
    return text


def _extract_symbols(text: str) -> list[str]:
    return sorted({name for _, name in SYMBOL_RE.findall(text)})


def _extract_tests(text: str) -> list[str]:
    return sorted(set(TEST_RE.findall(text)))


def _path_bits(path: str) -> list[str]:
    lowered = path.lower()
    pieces = re.split(r"[^a-z0-9_]+", lowered)
    return [piece for piece in pieces if piece]


def _title_from_text(path: Path, text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip() or path.stem
    return path.stem


def _module_from_path(path: Path) -> str:
    parts = [part for part in path.parts if part not in {"src", "tests", "workspace"}]
    if not parts:
        return path.stem
    return "::".join(part.replace(".rs", "") for part in parts[-3:])


def _code_chunks(path: Path, text: str, chunk_size: int, overlap: int) -> list[str]:
    lines = text.splitlines()
    if not lines:
        return []

    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if RUST_BOUNDARY_RE.match(line) and current:
            blocks.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        blocks.append(current)

    chunks: list[str] = []
    for block in blocks:
        block_text = "\n".join(block).strip()
        if not block_text:
            continue
        header = f"// path: {path}\n"
        if len(block_text) <= chunk_size * 10:
            chunks.append(f"{header}{block_text}".strip())
            continue
        # Large files/functions still need splitting.
        code = block_text
        start = 0
        stride = max(chunk_size - overlap, 1)
        while start < len(code):
            piece = code[start : start + chunk_size]
            if piece.strip():
                chunks.append(f"{header}{piece}".strip())
            if start + chunk_size >= len(code):
                break
            start += stride
    return chunks


def _load_bridge_maps(root: Path) -> tuple[dict[str, list[str]], dict[str, str]]:
    bridge_map_path = root / "lab_specs" / "bridge-map.yaml"
    if not bridge_map_path.exists():
        return {}, {}

    payload = yaml.safe_load(bridge_map_path.read_text(encoding="utf-8")) or {}
    teaching_to_atoms: dict[str, list[str]] = {}
    experiment_to_stage: dict[str, str] = {}
    for atom in payload.get("concept_atoms", []):
        atom_id = str(atom.get("id", "")).strip()
        teaching_file = str(atom.get("teaching_file", "")).strip()
        stage = str(atom.get("stage", "")).strip()
        if teaching_file and atom_id:
            teaching_to_atoms.setdefault(teaching_file, []).append(atom_id)
        bridge = atom.get("current_bridge", {}) or {}
        for experiment in bridge.get("experiments", []) or []:
            if experiment and stage:
                experiment_to_stage[str(experiment)] = stage
    return teaching_to_atoms, experiment_to_stage


def _experiment_name(package_name: str) -> str:
    parts = package_name.split("-")
    if len(parts) >= 3 and parts[-2] in {"base", "repair"}:
        return "-".join(parts[:-2])
    if len(parts) >= 4 and parts[-3] in {"base", "repair"}:
        return "-".join(parts[:-3])
    if len(parts) >= 2:
        return "-".join(parts[:2])
    return package_name


def _make_asset(
    *,
    asset_id: str,
    asset_type: str,
    source_root: str,
    stage: str,
    experiment: str,
    concept_atom_ids: list[str],
    chapter_or_module: str,
    path: str,
    language: str,
    symbol_names: list[str],
    test_names: list[str],
    visibility: str,
    evidence_kind: str,
    title: str,
    summary: str = "",
    metadata: dict[str, str] | None = None,
) -> DocumentAsset:
    return DocumentAsset(
        asset_id=asset_id,
        asset_type=asset_type,  # type: ignore[arg-type]
        source_root=source_root,  # type: ignore[arg-type]
        stage=stage,
        experiment=experiment,
        concept_atom_ids=concept_atom_ids,
        chapter_or_module=chapter_or_module,
        path=path,
        language=language,
        symbol_names=symbol_names,
        test_names=test_names,
        visibility=visibility,  # type: ignore[arg-type]
        evidence_kind=evidence_kind,  # type: ignore[arg-type]
        title=title,
        summary=summary,
        metadata=metadata or {},
    )


def discover_asset_documents() -> list[AssetDocument]:
    settings = get_settings()
    lab_root = settings.new_os_lab_root
    upstream_root = settings.upstream_os_repo_root
    if not lab_root.exists():
        raise ConfigurationError(f"NEW_OS_LAB_ROOT not found: {lab_root}")
    if not upstream_root.exists():
        raise ConfigurationError(f"UPSTREAM_OS_REPO_ROOT not found: {upstream_root}")

    teaching_to_atoms, experiment_to_stage = _load_bridge_maps(lab_root)
    docs: list[AssetDocument] = []

    # Teaching specs.
    teaching_root = lab_root / "lab_specs" / "teaching"
    for path in sorted(teaching_root.glob("*.md")):
        if path.name == "README.md":
            continue
        rel = str(path.relative_to(lab_root))
        text = _read_text(path, settings.max_source_chars)
        asset = _make_asset(
            asset_id=f"teaching::{path.stem}",
            asset_type="teaching_spec",
            source_root="new_os_lab",
            stage="",
            experiment="",
            concept_atom_ids=sorted(set(teaching_to_atoms.get(rel, []))),
            chapter_or_module=path.stem,
            path=rel,
            language="zh",
            symbol_names=[],
            test_names=[],
            visibility="student_visible",
            evidence_kind="spec",
            title=_title_from_text(path, text),
        )
        docs.append(AssetDocument(asset=asset, text=text))

    # Curated course wiki pages. These pages are written as teacher-facing bridge notes:
    # concept -> experiment spec -> code path -> tests/debug symptoms.
    for path in sorted(COURSE_WIKI_DIR.rglob("*.md")):
        text = _read_text(path, settings.max_source_chars)
        if not text:
            continue
        stem = path.stem
        rel_to_wiki = str(path.relative_to(COURSE_WIKI_DIR))
        experiment = next((item for item in experiment_to_stage if item and item in f"{stem}/{rel_to_wiki}"), "")
        stage = experiment_to_stage.get(experiment, "")
        rel = str(path.relative_to(settings.new_os_lab_root.parent)) if path.is_relative_to(settings.new_os_lab_root.parent) else str(path)
        docs.append(
            AssetDocument(
                asset=_make_asset(
                    asset_id=f"course_wiki::{stem}",
                    asset_type="guide",
                    source_root="legacy_raw_docs",
                    stage=stage,
                    experiment=experiment,
                    concept_atom_ids=[],
                    chapter_or_module=experiment or stem,
                    path=rel,
                    language="zh",
                    symbol_names=_extract_symbols(text),
                    test_names=_extract_tests(text),
                    visibility="student_visible",
                    evidence_kind="guide",
                    title=_title_from_text(path, text),
                    summary=text[:240].replace("\n", " "),
                    metadata={"kind": "course_wiki"},
                ),
                text=text,
            )
        )

    # Generated experiment specs + workspace + generated tests.
    generated_root = lab_root / "generated"
    for package_dir in sorted(path for path in generated_root.iterdir() if path.is_dir()):
        package_name = package_dir.name
        experiment = _experiment_name(package_name)
        stage = experiment_to_stage.get(experiment, "")

        spec_path = package_dir / "lab-spec.md"
        if spec_path.exists():
            text = _read_text(spec_path, settings.max_source_chars)
            docs.append(
                AssetDocument(
                    asset=_make_asset(
                        asset_id=f"lab_spec::{package_name}",
                        asset_type="lab_spec",
                        source_root="new_os_lab",
                        stage=stage,
                        experiment=experiment,
                        concept_atom_ids=[],
                        chapter_or_module=experiment,
                        path=str(spec_path.relative_to(lab_root)),
                        language="zh",
                        symbol_names=[],
                        test_names=[],
                        visibility="student_visible",
                        evidence_kind="spec",
                        title=_title_from_text(spec_path, text),
                        metadata={"package": package_name},
                    ),
                    text=text,
                )
            )

        for filename, asset_type, evidence_kind in (
            ("guide.md", "guide", "guide"),
            ("rubric.md", "rubric", "rubric"),
        ):
            extra_path = package_dir / filename
            if not extra_path.exists():
                continue
            text = _read_text(extra_path, settings.max_source_chars)
            if not text:
                continue
            docs.append(
                AssetDocument(
                    asset=_make_asset(
                        asset_id=f"{asset_type}::{package_name}",
                        asset_type=asset_type,
                        source_root="new_os_lab",
                        stage=stage,
                        experiment=experiment,
                        concept_atom_ids=[],
                        chapter_or_module=experiment,
                        path=str(extra_path.relative_to(lab_root)),
                        language="zh",
                        symbol_names=[],
                        test_names=[],
                        visibility="student_visible",
                        evidence_kind=evidence_kind,
                        title=_title_from_text(extra_path, text),
                        metadata={"package": package_name},
                    ),
                    text=text,
                )
            )

        for path in sorted((package_dir / "workspace").rglob("*")):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            rel = str(path.relative_to(lab_root))
            text = _read_text(path, settings.max_source_chars)
            if not text:
                continue
            if path.match("*/workspace/openspec/specs/*/spec.md"):
                asset_type = "lab_spec"
                evidence_kind = "spec"
                symbol_names: list[str] = []
                test_names: list[str] = []
            else:
                asset_type = "workspace_code"
                evidence_kind = "code"
                symbol_names = _extract_symbols(text) if path.suffix.lower() == ".rs" else []
                test_names = _extract_tests(text) if path.suffix.lower() == ".rs" else []
            docs.append(
                AssetDocument(
                    asset=_make_asset(
                        asset_id=f"generated::{package_name}::{rel.replace('/', '::')}",
                        asset_type=asset_type,
                        source_root="new_os_lab",
                        stage=stage,
                        experiment=experiment,
                        concept_atom_ids=[],
                        chapter_or_module=_module_from_path(path),
                        path=rel,
                        language=path.suffix.lower().lstrip(".") or "text",
                        symbol_names=symbol_names,
                        test_names=test_names,
                        visibility="student_visible",
                        evidence_kind=evidence_kind,
                        title=_title_from_text(path, text),
                        metadata={"package": package_name},
                    ),
                    text=text,
                )
            )

        for path in sorted((package_dir / "tests").rglob("*")):
            if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            rel = str(path.relative_to(lab_root))
            text = _read_text(path, settings.max_source_chars)
            if not text:
                continue
            test_names = _extract_tests(text) if path.suffix.lower() == ".rs" else [path.stem]
            docs.append(
                AssetDocument(
                    asset=_make_asset(
                        asset_id=f"generated_test::{package_name}::{rel.replace('/', '::')}",
                        asset_type="test_case",
                        source_root="new_os_lab",
                        stage=stage,
                        experiment=experiment,
                        concept_atom_ids=[],
                        chapter_or_module=_module_from_path(path),
                        path=rel,
                        language=path.suffix.lower().lstrip(".") or "text",
                        symbol_names=[],
                        test_names=test_names,
                        visibility="student_visible",
                        evidence_kind="test",
                        title=_title_from_text(path, text),
                        metadata={"package": package_name},
                    ),
                    text=text,
                )
            )

    # Upstream code and tests.
    for path in sorted(upstream_root.rglob("*")):
        if not path.is_file():
            continue
        if any(part.startswith(".git") or part == "target" for part in path.parts):
            continue
        rel = str(path.relative_to(upstream_root))
        suffix = path.suffix.lower()
        if suffix not in TEXT_SUFFIXES:
            continue
        if rel.startswith(("docs/", "implementation_logs/", "prompts/")):
            continue
        text = _read_text(path, settings.max_source_chars)
        if not text:
            continue
        if "/tests/" in rel or rel.startswith("tests/"):
            asset_type = "test_case"
            evidence_kind = "test"
            test_names = _extract_tests(text) if suffix == ".rs" else [path.stem]
            symbol_names = []
        else:
            asset_type = "upstream_code"
            evidence_kind = "code"
            symbol_names = _extract_symbols(text) if suffix == ".rs" else []
            test_names = []
        docs.append(
            AssetDocument(
                asset=_make_asset(
                    asset_id=f"upstream::{rel.replace('/', '::')}",
                    asset_type=asset_type,
                    source_root="upstream_repo",
                    stage="",
                    experiment="",
                    concept_atom_ids=[],
                    chapter_or_module=_module_from_path(path),
                    path=rel,
                    language=suffix.lstrip(".") or "text",
                    symbol_names=symbol_names,
                    test_names=test_names,
                    visibility="mixed",
                    evidence_kind=evidence_kind,
                    title=_title_from_text(path, text),
                ),
                text=text,
            )
        )
    return docs


def split_asset_document(doc: AssetDocument) -> list[str]:
    settings = get_settings()
    asset = doc.asset
    if asset.asset_type in {"workspace_code", "upstream_code", "test_case"} or doc.asset.language in {"rs", "toml", "sh"}:
        return _code_chunks(Path(asset.path), doc.text, settings.code_chunk_size * 8, settings.code_chunk_overlap * 8)
    return split_text(
        text=doc.text,
        strategy="semantic" if settings.chunking_strategy == "semantic" else "fixed",
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        semantic_buffer_size=settings.semantic_buffer_size,
        semantic_breakpoint_percentile=settings.semantic_breakpoint_percentile,
        semantic_min_chunk_chars=settings.semantic_min_chunk_chars,
        semantic_max_chunk_chars=settings.semantic_max_chunk_chars,
    )


def searchable_text(asset: DocumentAsset, chunk_text: str) -> str:
    keywords = []
    keywords.extend(asset.symbol_names)
    keywords.extend(asset.test_names)
    keywords.extend(asset.concept_atom_ids)
    keywords.extend(_path_bits(asset.path))
    if asset.stage:
        keywords.append(asset.stage)
    if asset.experiment:
        keywords.append(asset.experiment)
    if asset.chapter_or_module:
        keywords.append(asset.chapter_or_module)
    if asset.title:
        keywords.append(asset.title)
    return " ".join([chunk_text, " ".join(keywords)]).strip()


def asset_json(asset: DocumentAsset) -> str:
    return json.dumps(asset.model_dump(), ensure_ascii=False)
