#!/usr/bin/env python3
"""Standalone function/macro extractor for Codex FM-style audits."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


EXCLUDE_DIRS = {".git", ".github", "target", "build", "fm_agent", "lightbug", "codex_fmstyle", "__pycache__"}
RUST_FN_RE = re.compile(
    r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?"
    r"(?:extern\s+(?:\"[^\"]+\"\s+)?)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
MACRO_RE = re.compile(r"^\s*macro_rules!\s+([A-Za-z_][A-Za-z0-9_]*)\b")
C_FN_RE = re.compile(
    r"^\s*(?:(?:static|inline|extern|const|volatile|unsigned|signed|long|short)\s+)*"
    r"(?:struct\s+[A-Za-z_][A-Za-z0-9_]*\s+|enum\s+[A-Za-z_][A-Za-z0-9_]*\s+|"
    r"[A-Za-z_][A-Za-z0-9_]*[\w\s\*]*\s+)"
    r"([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*(?:\{|$)"
)
ASM_LABEL_RE = re.compile(r"^([A-Za-z_.$][A-Za-z0-9_.$]*):\s*(?:#.*)?$")
CONTROL_KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof"}


@dataclass
class Unit:
    unit_id: str
    kind: str
    function_class: str
    path: str
    name: str
    start_line: int
    end_line: int
    signature: str
    context: str
    sha256: str
    aliases: list[str]
    alias_classes: list[str]
    entry_reasons: list[str]
    callers: list[dict[str, str]]
    callees: list[dict[str, str]]
    slice_context: str


def iter_rust_files(root: Path):
    for path in root.rglob("*.rs"):
        if not path.is_file():
            continue
        rel_parts = set(path.relative_to(root).parts)
        if rel_parts & EXCLUDE_DIRS:
            continue
        yield path


def iter_source_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix not in {".rs", ".c", ".h", ".S", ".s"}:
            continue
        rel_parts = set(path.relative_to(root).parts)
        if rel_parts & EXCLUDE_DIRS:
            continue
        yield path


def classify(rel: str) -> str:
    low = rel.lower()
    slash_low = f"/{low}"
    if low.endswith("build.rs"):
        return "build_script"
    if "/src/bin/" in slash_low:
        return "user_program"
    if "checker" in low or "systest" in low or "test" in low:
        return "test_or_checker"
    if "syscall/src/user.rs" in low or low.endswith("user/src/lib.rs"):
        return "syscall_wrapper"
    if any(token in slash_low for token in ["/ch2/", "/ch3/", "/ch4/", "/ch5/", "/ch6/", "/ch7/", "/ch8/"]):
        return "kernel_runtime"
    return "support_library"


def source_language(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix == ".rs":
        return "rust"
    if suffix in {".c", ".h"}:
        return "c"
    if suffix in {".s", ".S".lower()}:
        return "asm"
    return "text"


def code_fence_for_path(path: str) -> str:
    lang = source_language(path)
    return "" if lang == "text" else lang


def chapter_of(rel: str) -> str:
    m = re.search(r"(^|/)(ch[0-9]+)(/|$)", rel)
    return m.group(2) if m else ""


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def line_offsets(text: str) -> list[int]:
    offs = [0]
    for m in re.finditer("\n", text):
        offs.append(m.end())
    return offs


def line_to_offset(offsets: list[int], line_no: int) -> int:
    if line_no <= 1:
        return 0
    if line_no - 1 >= len(offsets):
        return offsets[-1]
    return offsets[line_no - 1]


def offset_to_line(offsets: list[int], off: int) -> int:
    lo, hi = 0, len(offsets)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if offsets[mid] <= off:
            lo = mid
        else:
            hi = mid
    return lo + 1


def find_block_end(text: str, start_off: int) -> int:
    brace = text.find("{", start_off)
    semi = text.find(";", start_off)
    if semi != -1 and (brace == -1 or semi < brace):
        return semi + 1
    if brace == -1:
        newline = text.find("\n", start_off)
        return len(text) if newline == -1 else newline
    depth = 0
    i = brace
    in_line_comment = False
    in_block_comment = False
    in_str = False
    escape = False
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                i += 1
            continue
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == '"':
            in_str = True
            i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


def collect_signature(lines: list[str], start_line: int, max_lines: int = 8) -> str:
    parts: list[str] = []
    for line_no in range(start_line, min(len(lines), start_line + max_lines - 1) + 1):
        stripped = lines[line_no - 1].strip()
        parts.append(stripped)
        if "{" in stripped or ";" in stripped:
            break
    return " ".join(parts)


def enclosing_context(lines: list[str], line_no: int) -> str:
    ctx: list[str] = []
    for i in range(max(0, line_no - 40), line_no - 1):
        s = lines[i].strip()
        if s.startswith("impl ") or s.startswith("pub trait ") or s.startswith("trait ") or s.startswith("mod "):
            ctx.append(f"L{i+1}: {s}")
    return "\n".join(ctx[-4:])


def looks_like_c_function(line: str) -> re.Match[str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "//", "/*", "*")):
        return None
    first = stripped.split(None, 1)[0].split("(", 1)[0]
    if first in CONTROL_KEYWORDS:
        return None
    if "typedef" in stripped or "__asm__" in stripped or "=" in stripped.split("(", 1)[0]:
        return None
    return C_FN_RE.match(line)


def extract_rust_file(root: Path, path: Path, ordinal_start: int) -> tuple[list[Unit], int]:
    rel = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    offsets = line_offsets(text)
    units: list[Unit] = []
    ordinal = ordinal_start
    for idx, line in enumerate(lines, 1):
        kind = None
        name = None
        if m := RUST_FN_RE.match(line):
            kind = "function"
            name = m.group(1)
        elif m := MACRO_RE.match(line):
            kind = "macro"
            name = m.group(1)
        if not kind or not name:
            continue
        start_off = line_to_offset(offsets, idx)
        end_off = find_block_end(text, start_off)
        end_line = offset_to_line(offsets, end_off)
        context_start = max(1, idx - 8)
        context_end = min(len(lines), end_line + 6)
        snippet = "\n".join(f"{ln:04d}: {lines[ln-1]}" for ln in range(context_start, context_end + 1))
        sig = line.strip()
        units.append(
            Unit(
                unit_id=f"FMU-{ordinal:04d}",
                kind=kind,
                function_class=classify(rel),
                path=rel,
                name=name,
                start_line=idx,
                end_line=end_line,
                signature=sig,
                context=enclosing_context(lines, idx) + ("\n\n" if enclosing_context(lines, idx) else "") + snippet,
                sha256=sha(text[start_off:end_off]),
                aliases=[f"{rel}:{idx}-{end_line}"],
                alias_classes=[classify(rel)],
                entry_reasons=[],
                callers=[],
                callees=[],
                slice_context="",
            )
        )
        ordinal += 1
    return units, ordinal


def extract_c_file(root: Path, path: Path, ordinal_start: int) -> tuple[list[Unit], int]:
    rel = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    offsets = line_offsets(text)
    units: list[Unit] = []
    ordinal = ordinal_start
    for idx, line in enumerate(lines, 1):
        m = looks_like_c_function(line)
        if not m:
            continue
        name = m.group(1)
        start_off = line_to_offset(offsets, idx)
        sig_text = "\n".join(lines[idx - 1 : min(len(lines), idx + 8)])
        brace_rel = sig_text.find("{")
        semi_rel = sig_text.find(";")
        if brace_rel == -1 or (semi_rel != -1 and semi_rel < brace_rel):
            continue
        end_off = find_block_end(text, start_off)
        end_line = offset_to_line(offsets, end_off)
        if end_line <= idx and "{" not in line:
            continue
        context_start = max(1, idx - 8)
        context_end = min(len(lines), end_line + 6)
        snippet = "\n".join(f"{ln:04d}: {lines[ln-1]}" for ln in range(context_start, context_end + 1))
        sig = collect_signature(lines, idx)
        units.append(
            Unit(
                unit_id=f"FMU-{ordinal:04d}",
                kind="function",
                function_class=classify(rel),
                path=rel,
                name=name,
                start_line=idx,
                end_line=end_line,
                signature=sig,
                context=snippet,
                sha256=sha(text[start_off:end_off]),
                aliases=[f"{rel}:{idx}-{end_line}"],
                alias_classes=[classify(rel)],
                entry_reasons=[],
                callers=[],
                callees=[],
                slice_context="",
            )
        )
        ordinal += 1
    return units, ordinal


def extract_asm_file(root: Path, path: Path, ordinal_start: int) -> tuple[list[Unit], int]:
    rel = path.relative_to(root).as_posix()
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    text_flags: list[bool] = []
    label_lines: list[tuple[int, str]] = []
    in_text = False
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith(".section"):
            in_text = ".text" in stripped
        elif stripped == ".text":
            in_text = True
        elif stripped.startswith(".bss") or stripped.startswith(".data") or stripped.startswith(".rodata"):
            in_text = False
        text_flags.append(in_text)
        m = ASM_LABEL_RE.match(stripped)
        if not m:
            continue
        label = m.group(1)
        if label[0].isdigit() or label.startswith("."):
            continue
        if not in_text:
            continue
        label_lines.append((idx, label))

    units: list[Unit] = []
    ordinal = ordinal_start
    label_starts = {idx for idx, _ in label_lines}
    for pos, (idx, label) in enumerate(label_lines):
        end_line = idx
        for line_no in range(idx + 1, len(lines) + 1):
            if line_no in label_starts:
                break
            if not text_flags[line_no - 1]:
                break
            end_line = line_no
        context_start = max(1, idx - 8)
        context_end = min(len(lines), end_line + 6)
        snippet = "\n".join(f"{ln:04d}: {lines[ln-1]}" for ln in range(context_start, context_end + 1))
        body = "\n".join(lines[idx - 1 : end_line])
        units.append(
            Unit(
                unit_id=f"FMU-{ordinal:04d}",
                kind="asm_label",
                function_class=classify(rel),
                path=rel,
                name=label,
                start_line=idx,
                end_line=end_line,
                signature=f"{label}:",
                context=snippet,
                sha256=sha(body),
                aliases=[f"{rel}:{idx}-{end_line}"],
                alias_classes=[classify(rel)],
                entry_reasons=[],
                callers=[],
                callees=[],
                slice_context="",
            )
        )
        ordinal += 1
    return units, ordinal


def extract_file(root: Path, path: Path, ordinal_start: int) -> tuple[list[Unit], int]:
    suffix = path.suffix.lower()
    if suffix == ".rs":
        return extract_rust_file(root, path, ordinal_start)
    if suffix in {".c", ".h"}:
        return extract_c_file(root, path, ordinal_start)
    if suffix in {".s", ".S".lower()}:
        return extract_asm_file(root, path, ordinal_start)
    return [], ordinal_start


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def unit_preference(unit: Unit) -> tuple[int, int, str]:
    path = unit.path
    nested_user = "/user/" in f"/{path}"
    return (1 if nested_user else 0, path.count("/"), path)


def dedupe_identical_units(units: list[Unit]) -> list[Unit]:
    groups: dict[tuple[str, str], list[Unit]] = {}
    for unit in units:
        groups.setdefault((unit.name, unit.sha256), []).append(unit)
    deduped: list[Unit] = []
    for items in groups.values():
        items = sorted(items, key=unit_preference)
        primary = items[0]
        aliases = []
        classes = []
        entry_reasons = []
        for item in items:
            aliases.extend(item.aliases)
            classes.extend(item.alias_classes)
            entry_reasons.extend(item.entry_reasons)
        primary.aliases = sorted(set(aliases))
        primary.alias_classes = sorted(set(classes))
        primary.entry_reasons = sorted(set(entry_reasons))
        deduped.append(primary)
    return sorted(deduped, key=lambda u: (u.path, u.start_line, u.name))


def compact_snippet(unit: Unit, limit: int = 1800) -> str:
    text = unit.context.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n..."


def unit_ref(unit: Unit) -> dict[str, str]:
    return {
        "unit_id": unit.unit_id,
        "name": unit.name,
        "file": unit.path,
        "lines": f"{unit.start_line}-{unit.end_line}",
        "signature": unit.signature,
        "class": unit.function_class,
    }


def score_related(src: Unit, dst: Unit) -> tuple[int, int, int, str]:
    same_chapter = chapter_of(src.path) and chapter_of(src.path) == chapter_of(dst.path)
    same_file = src.path == dst.path
    return (0 if same_file else 1, 0 if same_chapter else 1, dst.path.count("/"), dst.path)


def infer_entry_reasons(unit: Unit, syscall_targets: set[str], public_text_by_chapter: dict[str, str]) -> list[str]:
    reasons: list[str] = []
    name = unit.name
    if unit.function_class == "build_script":
        reasons.append("build-script/public-build-flow")
    if name in {"main", "rust_main", "kernel_main", "_start", "__trap_entry", "__restore_trap_frame", "trap_handler", "enter_task", "rust_trap", "handle_user_ecall"}:
        reasons.append("kernel-entry-or-trap-dispatch")
    if name.startswith("sys_") or name in syscall_targets:
        reasons.append("syscall-public-entry")
    ch = chapter_of(unit.path)
    if ch and ch in public_text_by_chapter and re.search(rf"\b{re.escape(name)}\b", public_text_by_chapter[ch]):
        reasons.append("mentioned-by-report-or-test")
    return sorted(set(reasons))


def enrich_call_slices(units: list[Unit], root: Path, public_text_by_chapter: dict[str, str]) -> None:
    syscall_targets: set[str] = set()
    for path in iter_source_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\b(sys_[A-Za-z0-9_]+)\s*\(", text):
            if "SYSCALL" in text[max(0, m.start() - 240) : m.start()] or "SYS_" in text[max(0, m.start() - 240) : m.start()]:
                syscall_targets.add(m.group(1))

    by_name: dict[str, list[Unit]] = {}
    for unit in units:
        by_name.setdefault(unit.name, []).append(unit)
        unit.entry_reasons = infer_entry_reasons(unit, syscall_targets, public_text_by_chapter)

    caller_map: dict[str, list[Unit]] = {unit.unit_id: [] for unit in units}
    callee_map: dict[str, list[Unit]] = {unit.unit_id: [] for unit in units}
    names = sorted(by_name, key=len, reverse=True)
    for unit in units:
        text = unit.context
        callees: list[Unit] = []
        for name in names:
            if name == unit.name:
                continue
            if re.search(rf"\b{re.escape(name)}\s*(?:::<[^>]+>)?\(", text) or re.search(rf"\b(?:call|j|jal)\s+{re.escape(name)}\b", text):
                candidates = sorted(by_name[name], key=lambda other: score_related(unit, other))
                if candidates:
                    callees.append(candidates[0])
        seen: set[str] = set()
        for callee in callees:
            if callee.unit_id in seen:
                continue
            seen.add(callee.unit_id)
            callee_map[unit.unit_id].append(callee)
            caller_map[callee.unit_id].append(unit)

    # Mark short public reachability without assuming a bug category.
    entry_units = [u for u in units if u.entry_reasons]
    for entry in entry_units:
        frontier = [(entry, 0)]
        seen = {entry.unit_id}
        while frontier:
            cur, depth = frontier.pop(0)
            if depth >= 2:
                continue
            for nxt in callee_map.get(cur.unit_id, [])[:12]:
                if nxt.unit_id in seen:
                    continue
                seen.add(nxt.unit_id)
                reason = f"reachable-from:{entry.name}@depth{depth + 1}"
                if reason not in nxt.entry_reasons:
                    nxt.entry_reasons.append(reason)
                frontier.append((nxt, depth + 1))

    for unit in units:
        callers = sorted(caller_map.get(unit.unit_id, []), key=lambda other: score_related(unit, other))[:6]
        callees = sorted(callee_map.get(unit.unit_id, []), key=lambda other: score_related(unit, other))[:8]
        unit.callers = [unit_ref(x) for x in callers]
        unit.callees = [unit_ref(x) for x in callees]
        slice_lines = [
            "entry/reachability reasons:",
            *(f"- {x}" for x in sorted(unit.entry_reasons)[:12]),
            "",
            "direct callers:",
            *(f"- {x.unit_id} `{x.name}` {x.path}:{x.start_line} `{x.signature}`" for x in callers[:6]),
            "",
            "direct callees:",
            *(f"- {x.unit_id} `{x.name}` {x.path}:{x.start_line} `{x.signature}`" for x in callees[:8]),
        ]
        if callers:
            slice_lines.extend(["", "caller snippets:"])
            for caller in callers[:2]:
                slice_lines.extend([f"### caller {caller.unit_id} `{caller.name}`", f"```{code_fence_for_path(caller.path)}", compact_snippet(caller, 1200), "```"])
        if callees:
            slice_lines.extend(["", "callee snippets:"])
            for callee in callees[:3]:
                slice_lines.extend([f"### callee {callee.unit_id} `{callee.name}`", f"```{code_fence_for_path(callee.path)}", compact_snippet(callee, 1200), "```"])
        unit.slice_context = "\n".join(slice_lines).strip()


def read_public_text_by_chapter(root: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for chapter_dir in sorted(root.glob("ch[0-9]*")):
        if not chapter_dir.is_dir():
            continue
        parts: list[str] = []
        for name in ["report.md", "test.sh", "Cargo.toml", "Makefile"]:
            path = chapter_dir / name
            if path.exists() and path.is_file():
                text = path.read_text(encoding="utf-8", errors="replace")
                parts.extend([f"## {chapter_dir.name}/{name}", text[:5000].strip(), ""])
        main_source = chapter_dir / "src" / "main.rs"
        if not main_source.exists():
            main_source = chapter_dir / "src" / "main.c"
        if main_source.exists():
            lines = main_source.read_text(encoding="utf-8", errors="replace").splitlines()
            relevant = []
            for i, line in enumerate(lines, 1):
                if "SYSCALL" in line or "SYS_" in line or re.search(r"\bsys_[A-Za-z0-9_]+\s*\(", line):
                    relevant.append(f"{i:04d}: {line}")
            if relevant:
                parts.extend([f"## {chapter_dir.name}/{main_source.relative_to(chapter_dir).as_posix()} syscall/build surface", "\n".join(relevant[:240]), ""])
        result[chapter_dir.name] = "\n".join(parts).strip()
    return result


def render_public_surface(root: Path, out: Path, public_text_by_chapter: dict[str, str]) -> None:
    lines = [
        "# Public Behavior Surface",
        "",
        "This file is generated from the target repository itself: chapter reports, tests, build metadata, syscall constants, and dispatch lines.",
        "It is not a historical bug list and must only be used to infer public behavior and reachability.",
        "",
        f"- root: `{root}`",
        "",
    ]
    for chapter, text in sorted(public_text_by_chapter.items()):
        if not text:
            continue
        lines.extend([f"## {chapter}", "", text[:14000], ""])
    out.joinpath("public-surface.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def render_batch(batch_id: int, units: list[Unit], out: Path) -> None:
    lines = [
        f"# Codex FM-Style Batch {batch_id:03d}",
        "",
        "Use `agent/codex-fmstyle/SKILL.md` as the controlling workflow.",
        "",
        "Do not read any historical benchmark, answer table, or historical bug list.",
        "Preserve function-level granularity: consider every unit below independently, while deduping shared root causes.",
        "",
        "## Units",
        "",
    ]
    for u in units:
        lines.extend(
            [
                f"### {u.unit_id} `{u.name}`",
                "",
                f"- kind: `{u.kind}`",
                f"- class: `{u.function_class}`",
                f"- file: `{u.path}`",
                f"- lines: `{u.start_line}-{u.end_line}`",
                f"- signature: `{u.signature}`",
                f"- exact duplicate aliases: `{len(u.aliases)}`",
                f"- alias classes: `{', '.join(u.alias_classes)}`",
                f"- entry/reachability reasons: `{', '.join(u.entry_reasons[:12]) or 'none'}`",
                "",
                "aliases:",
                *[f"- `{alias}`" for alias in u.aliases[:24]],
                *([] if len(u.aliases) <= 24 else [f"- ... {len(u.aliases) - 24} more aliases"]),
                "",
                f"```{code_fence_for_path(u.path)}",
                u.context[:12000],
                "```",
                "",
                "#### Entry Slice",
                "",
                "```text",
                u.slice_context[:9000],
                "```",
                "",
            ]
        )
    out.write_text("\n".join(lines), encoding="utf-8")


def render_overview(root: Path, out: Path, units: list[Unit], batch_size: int) -> None:
    by_class: dict[str, int] = {}
    for u in units:
        by_class[u.function_class] = by_class.get(u.function_class, 0) + 1
    lines = [
        "# Codex FM-Style Overview",
        "",
        "本目录是纯 Codex 的 FM-Agent 思路复现，不调用原始 FM-Agent 框架。",
        "本轮增强包含公开行为面抽取、入口可达性标注和一层调用 slice；这些上下文都来自当前目标仓库。",
        "",
        f"- root: `{root}`",
        f"- units: `{len(units)}`",
        f"- batch size: `{batch_size}`",
        f"- batches: `{(len(units) + batch_size - 1) // batch_size}`",
        "- no historical benchmark input: `true`",
        "",
        "## Function Classes",
        "",
    ]
    for key, val in sorted(by_class.items()):
        lines.append(f"- `{key}`: {val}")
    entry_units = [u for u in units if u.entry_reasons]
    lines.extend(["", "## Public/Reachable Units", ""])
    for u in entry_units[:120]:
        lines.append(f"- `{u.unit_id}` `{u.name}` {u.path}:{u.start_line} - {', '.join(u.entry_reasons[:4])}")
    if len(entry_units) > 120:
        lines.append(f"- ... {len(entry_units) - 120} more")
    out.joinpath("overview.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--max-units", type=int, default=0, help="0 means all")
    parser.add_argument("--no-dedupe-identical", action="store_true", help="keep exact duplicate function bodies")
    args = parser.parse_args()

    root = args.root.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    out.joinpath("batches").mkdir(exist_ok=True)
    out.joinpath("findings").mkdir(exist_ok=True)

    units: list[Unit] = []
    ordinal = 1
    for path in sorted(iter_source_files(root), key=lambda p: p.relative_to(root).as_posix()):
        file_units, ordinal = extract_file(root, path, ordinal)
        units.extend(file_units)
    raw_unit_count = len(units)
    if not args.no_dedupe_identical:
        units = dedupe_identical_units(units)
    if args.max_units > 0:
        units = units[: args.max_units]
    for idx, u in enumerate(units, 1):
        u.unit_id = f"FMU-{idx:04d}"

    public_text_by_chapter = read_public_text_by_chapter(root)
    enrich_call_slices(units, root, public_text_by_chapter)
    write_jsonl(out / "units.jsonl", [asdict(u) for u in units])
    batches = [units[i : i + args.batch_size] for i in range(0, len(units), args.batch_size)]
    for i, batch in enumerate(batches):
        render_batch(i, batch, out / "batches" / f"batch-{i:03d}.md")
    manifest = {
        "schema": "codex-fmstyle-index/v1",
        "root": str(root),
        "out": str(out),
        "unit_count": len(units),
        "raw_unit_count": raw_unit_count,
        "dedupe_identical": not args.no_dedupe_identical,
        "batch_size": args.batch_size,
        "batch_count": len(batches),
        "no_benchmark_input": True,
        "uses_fmagent_framework": False,
    }
    out.joinpath("manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    render_public_surface(root, out, public_text_by_chapter)
    render_overview(root, out, units, args.batch_size)
    print(json.dumps(manifest, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
