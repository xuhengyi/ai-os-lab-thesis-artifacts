from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import yaml

from src.config import COURSE_WIKI_DIR


TEXT_SUFFIXES = {".md", ".txt", ".rst", ".toml", ".yaml", ".yml", ".json"}
CODE_SUFFIXES = {
    ".py",
    ".rs",
    ".c",
    ".h",
    ".hpp",
    ".cpp",
    ".cc",
    ".java",
    ".go",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".sh",
    ".s",
    ".S",
}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | CODE_SUFFIXES
SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "target",
    "dist",
    "build",
    ".venv",
    "venv",
    "data",
    "logs",
}
STOP_TERMS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "into",
    "return",
    "should",
    "must",
    "course",
    "实验",
    "课程",
    "学生",
    "实现",
    "代码",
    "文档",
    "材料",
    "home",
    "graduation",
    "xu",
    "hy22",
    "xu-hy22",
    "new-os-lab",
    "generated",
    "workspace",
    "source",
    "sources",
    "src",
    "docs",
    "base",
    "novice",
    "repair",
    "fast_but_shallow",
    "some",
    "none",
    "lab-spec",
    "lab-spec.md",
    "guide.md",
    "rubric.md",
    "main.rs",
    "readme.md",
}
KNOWN_OS_LABS = (
    "boot-runtime",
    "protected-control",
    "task-switch",
    "vmspace",
    "procflow",
    "concurrency",
)
ROLE_ORDER = {"material": 0, "lab_doc": 1, "code": 2, "test": 3}


@dataclass
class SourceFile:
    path: Path
    role: str
    text: str
    rel_path: str
    lab_key: str
    headings: list[str] = field(default_factory=list)
    symbols: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    todos: list[str] = field(default_factory=list)
    invariants: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)

    @property
    def title(self) -> str:
        if self.headings:
            return self.headings[0]
        return self.path.stem.replace("_", " ").replace("-", " ")


@dataclass
class LabCluster:
    key: str
    files: list[SourceFile] = field(default_factory=list)

    @property
    def title(self) -> str:
        return self.key.replace("-", " ").replace("_", " ").title()

    def by_role(self, role: str) -> list[SourceFile]:
        return [item for item in self.files if item.role == role]

    def top_terms(self, limit: int = 12) -> list[str]:
        counter: Counter[str] = Counter()
        for item in self.files:
            for term in item.terms:
                if term.lower() in STOP_TERMS:
                    continue
                counter[term] += 1
            for symbol in item.symbols[:20]:
                if symbol.lower() in STOP_TERMS:
                    continue
                counter[symbol] += 2
        return [term for term, _ in counter.most_common(limit)]


def slugify(text: str) -> str:
    lowered = text.lower().strip()
    lowered = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", lowered)
    lowered = re.sub(r"-{2,}", "-", lowered).strip("-")
    return lowered or "course"


def _is_hidden_or_skipped(path: Path) -> bool:
    return any(part in SKIP_DIRS or part.startswith(".") and part != "." for part in path.parts)


def _iter_files(paths: Iterable[Path], *, max_files: int) -> list[Path]:
    discovered: list[Path] = []
    for root in paths:
        if not root.exists():
            continue
        if root.is_file():
            candidates = [root]
        else:
            candidates = sorted(path for path in root.rglob("*") if path.is_file())
        for path in candidates:
            if len(discovered) >= max_files:
                return discovered
            if _is_hidden_or_skipped(path):
                continue
            if path.suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            discovered.append(path)
    return discovered


def _read_text(path: Path, *, max_chars: int) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore").replace("\r", "\n")
    except OSError:
        return ""
    text = text.strip()
    return text[:max_chars]


def _common_root(paths: list[Path]) -> Path:
    if not paths:
        return Path.cwd()
    try:
        return Path(os.path.commonpath([str(path) for path in paths]))
    except Exception:
        return paths[0].parent


def _safe_relative(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _extract_headings(text: str) -> list[str]:
    headings: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*$", line)
        if match:
            headings.append(match.group(1).strip())
    return headings[:12]


def _extract_symbols(text: str, suffix: str) -> list[str]:
    patterns = [
        r"\b(?:fn|struct|enum|trait|mod|impl)\s+([A-Za-z_][A-Za-z0-9_]*)",
        r"\b(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)",
        r"\b(?:function|const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)",
        r"\b(?:public|private|protected)?\s*(?:static\s+)?(?:void|int|long|bool|char|double|float|String)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(",
    ]
    symbols: list[str] = []
    if suffix.lower() in CODE_SUFFIXES:
        for pattern in patterns:
            symbols.extend(re.findall(pattern, text))
    symbols.extend(re.findall(r"`([A-Za-z_][A-Za-z0-9_:\-.]{2,})`", text))
    return sorted(dict.fromkeys(symbols))[:80]


def _extract_tests(text: str, path: Path) -> list[str]:
    tests = re.findall(r"#\[(?:test|tokio::test)\]\s*\n\s*(?:async\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)", text)
    tests.extend(re.findall(r"\b(?:def|function)\s+(test_[A-Za-z0-9_]+)", text))
    if "test" in path.parts or "tests" in path.parts or path.stem.lower().startswith("test"):
        tests.append(path.stem)
    return sorted(dict.fromkeys(tests))[:50]


def _extract_lines(text: str, patterns: tuple[str, ...], *, limit: int) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = " ".join(raw_line.strip(" -*\t").split())
        if not line or len(line) < 8:
            continue
        lowered = line.lower()
        if any(pattern in lowered or pattern in line for pattern in patterns):
            lines.append(line[:240])
    return list(dict.fromkeys(lines))[:limit]


def _extract_terms(text: str, path: Path, *, limit: int = 24) -> list[str]:
    counter: Counter[str] = Counter()
    for token in re.findall(r"[A-Za-z][A-Za-z0-9_:\-]{2,}|[\u4e00-\u9fff]{2,8}", text):
        token = token.strip("_-")
        if not token:
            continue
        lowered = token.lower()
        if lowered in STOP_TERMS or len(lowered) > 48:
            continue
        if lowered.isdigit():
            continue
        counter[token] += 1
    for part in path.parts:
        for token in re.split(r"[^A-Za-z0-9_\-]+", part):
            if len(token) >= 3 and token.lower() not in STOP_TERMS:
                counter[token] += 3
    return [term for term, _ in counter.most_common(limit)]


def _is_good_concept_term(term: str) -> bool:
    lowered = term.lower().strip()
    if not lowered or lowered in STOP_TERMS:
        return False
    if "." in lowered or "/" in lowered:
        return False
    if re.fullmatch(r"ch\d+[a-z]?", lowered):
        return False
    if lowered.endswith(("-base-novice", "-repair-fast_but_shallow", "-repair-fast-but-shallow")):
        return False
    if any(piece in lowered for piece in ("base-novice", "repair-fast", "generated")):
        return False
    if len(lowered) > 36:
        return False
    return True


def _role_for(path: Path, requested_role: str) -> str:
    lowered = str(path).lower()
    if requested_role == "code":
        if "test" in lowered or "/tests/" in lowered:
            return "test"
        return "code"
    if requested_role == "lab_doc":
        return "lab_doc"
    if requested_role == "material":
        return "material"
    if "test" in lowered or "/tests/" in lowered:
        return "test"
    if path.suffix.lower() in CODE_SUFFIXES:
        return "code"
    if any(name in lowered for name in ("lab-spec", "guide", "rubric", "assignment", "exercise", "实验")):
        return "lab_doc"
    return "material"


def _experiment_name(package_name: str) -> str:
    parts = package_name.split("-")
    if len(parts) >= 3 and parts[-2] in {"base", "repair"}:
        return "-".join(parts[:-2])
    if len(parts) >= 4 and parts[-3] in {"base", "repair"}:
        return "-".join(parts[:-3])
    if len(parts) >= 2:
        return "-".join(parts[:2])
    return package_name


def _infer_lab_key(path: Path, text: str) -> str:
    lowered_path = str(path).lower()
    for lab in KNOWN_OS_LABS:
        if lab in lowered_path:
            return lab
    for part in path.parts:
        if re.fullmatch(r"ch\d+[a-z]?", part.lower()):
            return part.lower()
        if re.fullmatch(r"lab[-_]?\d+[a-z]?", part.lower()):
            return part.lower()
    for part in reversed(path.parts):
        lowered = part.lower()
        if "base-" in lowered or "repair-" in lowered:
            return _experiment_name(lowered)
    heading = next(iter(_extract_headings(text)), "")
    if heading:
        return slugify(heading)[:48]
    parent = path.parent.name
    if parent and parent not in {".", "src", "docs", "tests", "workspace"}:
        return slugify(parent)[:48]
    return "course-wide"


def _source_digest(files: list[SourceFile]) -> str:
    digest = hashlib.sha256()
    for item in sorted(files, key=lambda f: f.rel_path):
        digest.update(item.rel_path.encode("utf-8"))
        digest.update(str(len(item.text)).encode("utf-8"))
        digest.update(hashlib.sha256(item.text.encode("utf-8")).hexdigest().encode("utf-8"))
    return digest.hexdigest()


def load_sources(
    *,
    materials: list[Path],
    lab_docs: list[Path],
    lab_code: list[Path],
    max_files: int,
    max_chars_per_file: int,
) -> list[SourceFile]:
    role_roots = [
        ("material", materials),
        ("lab_doc", lab_docs),
        ("code", lab_code),
    ]
    all_paths = [path for _, roots in role_roots for root in roots for path in ([root] if root.is_file() else list(root.rglob("*")) if root.exists() else []) if path.is_file()]
    common_root = _common_root(all_paths)
    source_files: list[SourceFile] = []
    remaining = max_files
    for requested_role, roots in role_roots:
        paths = _iter_files(roots, max_files=max(remaining, 0))
        remaining -= len(paths)
        for path in paths:
            text = _read_text(path, max_chars=max_chars_per_file)
            if not text:
                continue
            role = _role_for(path, requested_role)
            rel_path = _safe_relative(path, common_root)
            source_files.append(
                SourceFile(
                    path=path,
                    role=role,
                    text=text,
                    rel_path=rel_path,
                    lab_key=_infer_lab_key(path, text),
                    headings=_extract_headings(text),
                    symbols=_extract_symbols(text, path.suffix),
                    tests=_extract_tests(text, path),
                    todos=_extract_lines(text, ("todo", "fixme", "待完成", "补全", "实现", "fill", "wire"), limit=12),
                    invariants=_extract_lines(
                        text,
                        ("must", "should", "required", "invariant", "必须", "应该", "需要", "不能", "不得", "保证", "语义"),
                        limit=12,
                    ),
                    terms=_extract_terms(text, Path(rel_path)),
                )
            )
    return sorted(
        source_files,
        key=lambda item: (item.lab_key, ROLE_ORDER.get(item.role, 99), item.rel_path),
    )


def cluster_sources(files: list[SourceFile]) -> list[LabCluster]:
    grouped: dict[str, LabCluster] = {}
    for item in files:
        grouped.setdefault(item.lab_key, LabCluster(key=item.lab_key)).files.append(item)
    return sorted(grouped.values(), key=lambda cluster: (cluster.key == "course-wide", cluster.key))


def _frontmatter(payload: dict[str, object]) -> str:
    return "---\n" + yaml.safe_dump(payload, allow_unicode=True, sort_keys=False).strip() + "\n---\n\n"


def _bullet(items: Iterable[str], *, fallback: str = "暂无明确条目。", limit: int = 12) -> str:
    cleaned = [item for item in dict.fromkeys(item.strip() for item in items if item and item.strip()) if item]
    if not cleaned:
        return f"- {fallback}\n"
    return "".join(f"- {item}\n" for item in cleaned[:limit])


def _file_anchor(item: SourceFile) -> str:
    details: list[str] = []
    if item.symbols:
        details.append("symbols=" + ", ".join(item.symbols[:5]))
    if item.tests:
        details.append("tests=" + ", ".join(item.tests[:4]))
    suffix = f" ({'; '.join(details)})" if details else ""
    return f"`{item.rel_path}` [{item.role}]{suffix}"


def _hint_ladder(cluster: LabCluster) -> list[str]:
    terms = cluster.top_terms(6)
    focus = terms[0] if terms else cluster.key
    code_files = cluster.by_role("code")
    lab_docs = cluster.by_role("lab_doc")
    target = code_files[0].rel_path if code_files else (lab_docs[0].rel_path if lab_docs else cluster.key)
    return [
        f"先用自己的话说出 `{focus}` 要保持的状态或语义，不急着改代码。",
        f"再回到 `{target}`，只标出输入、状态变化、输出三类位置。",
        "如果还是卡住，只比较 spec 中的完成条件和当前实现中缺失的一个状态推进点。",
        "最后才写最小改动，并用测试或样例验证现象是否真的闭环。",
    ]


def _write_lab_page(output_dir: Path, course_name: str, cluster: LabCluster, *, source_digest: str) -> dict[str, object]:
    lab_dir = output_dir / "labs"
    lab_dir.mkdir(parents=True, exist_ok=True)
    page_path = lab_dir / f"{slugify(cluster.key)}.md"
    top_terms = cluster.top_terms(16)
    invariants = [line for item in cluster.files for line in item.invariants]
    todos = [line for item in cluster.files for line in item.todos]
    headings = [heading for item in cluster.files for heading in item.headings[:3]]
    source_files = [_file_anchor(item) for item in cluster.files[:24]]
    code_anchors = [_file_anchor(item) for item in cluster.files if item.role in {"code", "test"}]
    lab_doc_anchors = [_file_anchor(item) for item in cluster.files if item.role == "lab_doc"]

    content = _frontmatter(
        {
            "course": course_name,
            "wiki_kind": "lab",
            "lab": cluster.key,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_digest": source_digest,
            "answer_policy": "socratic_hint_first",
        }
    )
    content += f"# {cluster.title} 实验导学\n\n"
    content += "## 学习定位\n\n"
    content += (
        f"这一页把 `{cluster.key}` 相关的课程资料、实验文档、代码和测试压缩成一张可导航的导学卡。"
        "回答学生问题时先引用本页和下方源文件锚点，再决定是否回到原始材料。\n\n"
    )
    content += "## 关键概念\n\n"
    content += _bullet(top_terms, fallback="从源文件中没有抽取到稳定概念。")
    content += "\n## 教学目标与章节线索\n\n"
    content += _bullet(headings, fallback="没有显式章节标题，可先按源文件路径定位。")
    content += "\n## 实验不变量\n\n"
    content += _bullet(invariants, fallback="没有显式 must/should 约束；请回到 lab spec 和测试判断完成标准。")
    content += "\n## 代码和测试锚点\n\n"
    content += _bullet(code_anchors, fallback="没有发现代码或测试文件。")
    content += "\n## 实验文档锚点\n\n"
    content += _bullet(lab_doc_anchors, fallback="没有发现独立实验文档。")
    content += "\n## 常见卡点信号\n\n"
    content += _bullet(todos, fallback="没有显式 TODO；从失败测试、边界条件和状态迁移开始排查。")
    content += "\n## Socratic hint ladder\n\n"
    content += _bullet(_hint_ladder(cluster), limit=6)
    content += "\n## 验证顺序\n\n"
    content += _bullet(
        [
            "先确认问题属于概念理解、代码定位、调试排错还是自测练习。",
            "再用实验不变量核对学生当前说法，不直接给完整实现。",
            "最后要求学生用一个测试、样例输出或状态变化来验证自己的判断。",
        ]
    )
    content += "\n## Source anchors\n\n"
    content += _bullet(source_files, fallback="没有可引用源文件。", limit=30)
    page_path.write_text(content, encoding="utf-8")
    return {"kind": "lab", "lab": cluster.key, "path": str(page_path), "terms": top_terms[:10], "source_count": len(cluster.files)}


def _write_concept_pages(output_dir: Path, course_name: str, clusters: list[LabCluster], *, source_digest: str) -> list[dict[str, object]]:
    concept_dir = output_dir / "concepts"
    concept_dir.mkdir(parents=True, exist_ok=True)
    concept_to_labs: dict[str, list[LabCluster]] = defaultdict(list)
    for cluster in clusters:
        for term in cluster.top_terms(10):
            if len(term) < 3 or not _is_good_concept_term(term):
                continue
            concept_to_labs[term].append(cluster)

    records: list[dict[str, object]] = []
    for term, related in sorted(concept_to_labs.items(), key=lambda pair: (-len(pair[1]), pair[0].lower()))[:32]:
        page_path = concept_dir / f"{slugify(term)}.md"
        labs = [cluster.key for cluster in related]
        anchors = []
        for cluster in related[:5]:
            for item in cluster.files[:4]:
                anchors.append(f"`{item.rel_path}` -> [[../labs/{slugify(cluster.key)}|{cluster.key}]]")
        content = _frontmatter(
            {
                "course": course_name,
                "wiki_kind": "concept",
                "concept": term,
                "related_labs": labs,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "source_digest": source_digest,
                "answer_policy": "cite_then_hint",
            }
        )
        content += f"# {term}\n\n"
        content += "## 在本课程中的位置\n\n"
        content += f"`{term}` 不是孤立定义；它在本课程中主要连接这些实验："
        content += "、".join(f"[[../labs/{slugify(lab)}|{lab}]]" for lab in labs[:8]) + "。\n\n"
        content += "## 讲解策略\n\n"
        content += _bullet(
            [
                "先让学生解释它在当前实验中保护的状态、资源或接口边界。",
                "再把概念落到一个具体 path、symbol、test 或完成条件。",
                "如果学生在做作业，实现细节采用 hint ladder，不直接给最终代码。",
            ]
        )
        content += "\n## 常见追问\n\n"
        content += _bullet(
            [
                f"`{term}` 在哪个实验中第一次变得必要？",
                f"`{term}` 对应的代码锚点和测试锚点分别是什么？",
                f"如果误解 `{term}`，最可能出现什么调试现象？",
            ]
        )
        content += "\n## Source anchors\n\n"
        content += _bullet(anchors, fallback="没有可引用源文件。", limit=20)
        page_path.write_text(content, encoding="utf-8")
        records.append({"kind": "concept", "concept": term, "path": str(page_path), "related_labs": labs})
    return records


def _write_agent_guide(output_dir: Path, course_name: str, clusters: list[LabCluster], *, source_digest: str) -> dict[str, object]:
    page_path = output_dir / "agent-guide.md"
    labs = [cluster.key for cluster in clusters]
    content = _frontmatter(
        {
            "course": course_name,
            "wiki_kind": "agent_guide",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_digest": source_digest,
            "answer_policy": "assignment_safe_socratic",
        }
    )
    content += f"# {course_name} agent guide\n\n"
    content += "## 回答边界\n\n"
    content += _bullet(
        [
            "优先检索本 wiki 的 lab/concept 页面，再回到原始课程资料和代码。",
            "对知识点答疑：给概念机制、课程映射、源文件锚点和一个自测问题。",
            "对实验实现/调试：默认 hint-only，先问学生当前观察、失败测试、已经尝试的改动。",
            "禁止直接给完整作业代码、完整补丁或一步到位答案；除非用户明确说明这是教师备课或已完成后的代码审阅。",
            "每次回答至少带一个 path/symbol/test 证据锚点；证据不足时先澄清课程、实验或错误现象。",
        ]
    )
    content += "\n## Routing\n\n"
    content += _bullet(
        [
            "concept：定义、机制、类比、课程位置。",
            "locate_code：只指出文件/函数/测试，不展开最终实现。",
            "debug_workflow：按现象 -> 不变量 -> 锚点 -> 验证的顺序给排查路径。",
            "practice：先出题，要求学生回答后再反馈。",
            "learning_path：把实验按先修关系组织成 3-5 步路线。",
        ]
    )
    content += "\n## Course labs\n\n"
    content += _bullet([f"[[labs/{slugify(lab)}|{lab}]]" for lab in labs], fallback="没有识别到实验。")
    page_path.write_text(content, encoding="utf-8")
    return {"kind": "agent_guide", "path": str(page_path), "labs": labs}


def _write_index(output_dir: Path, course_name: str, records: list[dict[str, object]], files: list[SourceFile], *, source_digest: str) -> None:
    page_path = output_dir / "index.md"
    labs = [item for item in records if item.get("kind") == "lab"]
    concepts = [item for item in records if item.get("kind") == "concept"]
    content = _frontmatter(
        {
            "course": course_name,
            "wiki_kind": "index",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_digest": source_digest,
            "source_count": len(files),
            "answer_policy": "wiki_first",
        }
    )
    content += f"# {course_name} course wiki\n\n"
    content += "## Wiki-first 使用方式\n\n"
    content += (
        "这套 wiki 是从课程资料、实验文档、实验代码和测试中编译出的中间知识层。"
        "它不是替代原始资料，而是让 agent 在回答前先读结构化页面，再回到源文件核证。\n\n"
    )
    content += "## Lab pages\n\n"
    content += _bullet([f"[[labs/{slugify(str(item['lab']))}|{item['lab']}]] - {item['source_count']} source files" for item in labs])
    content += "\n## Concept pages\n\n"
    content += _bullet([f"[[concepts/{slugify(str(item['concept']))}|{item['concept']}]]" for item in concepts[:24]], fallback="没有生成概念页。")
    content += "\n## Source mix\n\n"
    role_counts = Counter(item.role for item in files)
    content += _bullet([f"{role}: {count}" for role, count in sorted(role_counts.items())])
    content += "\n## Maintenance\n\n"
    content += _bullet(
        [
            "课程资料或实验代码变化后重新运行 wiki 生成器。",
            "重新构建 OS-Assistant 索引，让 wiki 页面与原始代码同时进入检索。",
            "教师可手工编辑 wiki 页面；下一次生成前请保留人工修订或放入 curated 目录。",
        ]
    )
    page_path.write_text(content, encoding="utf-8")


def _write_graph(output_dir: Path, records: list[dict[str, object]]) -> None:
    nodes: list[dict[str, object]] = []
    edges: list[dict[str, object]] = []
    for item in records:
        kind = str(item.get("kind"))
        node_id = str(item.get("lab") or item.get("concept") or kind)
        nodes.append({"id": node_id, "kind": kind, "path": item.get("path", "")})
        if kind == "concept":
            for lab in item.get("related_labs", []) or []:
                edges.append({"source": node_id, "target": lab, "kind": "concept_to_lab"})
    (output_dir / "graph.json").write_text(
        json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def build_course_wiki(
    *,
    course_name: str,
    materials: list[Path],
    lab_docs: list[Path],
    lab_code: list[Path],
    output_dir: Path | None = None,
    max_files: int = 360,
    max_chars_per_file: int = 40000,
) -> dict[str, object]:
    if not course_name.strip():
        raise ValueError("course_name is required")
    files = load_sources(
        materials=materials,
        lab_docs=lab_docs,
        lab_code=lab_code,
        max_files=max_files,
        max_chars_per_file=max_chars_per_file,
    )
    if not files:
        raise ValueError("no source files found; provide course materials, lab docs, or lab code")

    course_slug = slugify(course_name)
    output_dir = output_dir or COURSE_WIKI_DIR / "generated" / course_slug
    if output_dir.exists() and output_dir.name == course_slug and output_dir.parent.name == "generated":
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    source_digest = _source_digest(files)
    clusters = cluster_sources(files)
    records: list[dict[str, object]] = []
    for cluster in clusters:
        records.append(_write_lab_page(output_dir, course_name, cluster, source_digest=source_digest))
    records.extend(_write_concept_pages(output_dir, course_name, clusters, source_digest=source_digest))
    records.append(_write_agent_guide(output_dir, course_name, clusters, source_digest=source_digest))
    _write_index(output_dir, course_name, records, files, source_digest=source_digest)
    _write_graph(output_dir, records)
    manifest = {
        "course_name": course_name,
        "course_slug": course_slug,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_digest": source_digest,
        "output_dir": str(output_dir),
        "source_count": len(files),
        "lab_count": len(clusters),
        "page_count": len(list(output_dir.rglob("*.md"))),
        "records": records,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _paths(values: list[str] | None) -> list[Path]:
    return [Path(value).expanduser().resolve() for value in values or []]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a structured course wiki from materials, lab docs, and lab code.")
    parser.add_argument("--course-name", required=True, help="Course name, e.g. Operating Systems")
    parser.add_argument("--materials", nargs="*", default=[], help="Course notes, slides converted to markdown/text, specs, or docs")
    parser.add_argument("--lab-docs", nargs="*", default=[], help="Experiment documents, lab specs, rubrics, guides")
    parser.add_argument("--lab-code", nargs="*", default=[], help="Experiment code, tests, starter code, or reference code")
    parser.add_argument("--output-dir", default="", help="Output directory. Defaults to docs/course_wiki/generated/<course-slug>")
    parser.add_argument("--max-files", type=int, default=360)
    parser.add_argument("--max-chars-per-file", type=int, default=40000)
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    manifest = build_course_wiki(
        course_name=args.course_name,
        materials=_paths(args.materials),
        lab_docs=_paths(args.lab_docs),
        lab_code=_paths(args.lab_code),
        output_dir=Path(args.output_dir).expanduser().resolve() if args.output_dir else None,
        max_files=args.max_files,
        max_chars_per_file=args.max_chars_per_file,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
