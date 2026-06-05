#!/usr/bin/env python3
"""Create a compact OS-oriented profile for an FM-style audit run."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


EXCLUDE_DIRS = {
    ".git",
    ".github",
    "target",
    "build",
    "out",
    "repro",
    "codex_fmstyle",
    "agent",
    "prompts",
    "__pycache__",
}
SOURCE_SUFFIXES = {".rs", ".c", ".h", ".S", ".s", ".asm", ".ld", ".toml", ".mk", ".cmake"}
TEXT_SUFFIXES = SOURCE_SUFFIXES | {".md", ".txt", ".yml", ".yaml", ".json", ".sh", ".py", "Makefile"}


def iter_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if set(rel.parts) & EXCLUDE_DIRS:
            continue
        yield path


def read_text(path: Path, limit: int = 160_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def language_of(path: Path) -> str:
    suffix = path.suffix
    name = path.name
    if suffix == ".rs":
        return "rust"
    if suffix in {".c", ".h"}:
        return "c"
    if suffix in {".S", ".s", ".asm"}:
        return "asm"
    if suffix == ".ld":
        return "linker"
    if suffix in {".toml", ".cmake"} or name in {"Makefile", "makefile"}:
        return "build_metadata"
    if suffix in {".md", ".txt"}:
        return "docs"
    if suffix in {".sh", ".py"}:
        return "scripts"
    return "other"


def marker_counts(texts: dict[str, str]) -> dict[str, int]:
    patterns = {
        "qemu": r"\bqemu-system-|qemu\b",
        "riscv": r"riscv|sstatus|satp|scause|sepc|stvec|sbi",
        "no_std": r"#\!\[no_std\]|no_std",
        "syscall": r"\bSYS_[A-Z0-9_]+|sys_[a-zA-Z0-9_]+\s*\(|ecall",
        "trap": r"trap|exception|interrupt|__trap|trap_handler",
        "vm": r"page_table|pagetable|pte|vpn|ppn|sv39|mmap|sbrk|address space",
        "fs_fd": r"\bfd\b|file descriptor|open\(|read\(|write\(|pipe|inode|fs",
        "process": r"\bfork\b|\bexec\b|\bwait\b|process|task",
        "thread_sync": r"thread|mutex|semaphore|condvar|spinlock|yield",
        "signal": r"signal|sigaction|sigreturn|SIG[A-Z]+",
        "scheduler": r"sched|timer|timeslice|time slice|priority",
        "teaching_os": r"rCore|teaching|tutorial|chapter|ch[0-9]|lab",
        "build_metadata": r"Cargo\.toml|Makefile|CMakeLists\.txt|build\.rs|linker|\.ld|rustsbi|fs\.img",
    }
    counts: dict[str, int] = {}
    combined = "\n".join(texts.values())
    for name, pattern in patterns.items():
        counts[name] = len(re.findall(pattern, combined, flags=re.I))
    return counts


def detect_commands(root: Path, texts: dict[str, str]) -> list[str]:
    commands: list[str] = []
    if (root / "Cargo.toml").exists():
        commands.extend(["cargo check", "cargo test"])
    if (root / "Makefile").exists():
        commands.extend(["make", "make test"])
    if (root / "CMakeLists.txt").exists():
        commands.append("cmake -S . -B build && cmake --build build")
    combined = "\n".join(texts.values())
    for line in combined.splitlines():
        stripped = line.strip()
        if not stripped or len(stripped) > 180:
            continue
        if any(token in stripped for token in ["cargo qemu", "qemu-system-", "run_all_tests", "verify-chapter"]):
            commands.append(stripped.strip("`"))
    seen = set()
    out = []
    for cmd in commands:
        if cmd not in seen:
            seen.add(cmd)
            out.append(cmd)
    return out[:20]


def find_public_entry_hints(texts: dict[str, str]) -> list[str]:
    hints: list[str] = []
    patterns = [
        r"\bpub\s+fn\s+([A-Za-z_][A-Za-z0-9_]*)",
        r"\bfn\s+(rust_main|kernel_main|trap_handler|handle_user_ecall|sys_[A-Za-z0-9_]+)",
        r"\b(?:void|int|long|usize|isize)\s+(sys_[A-Za-z0-9_]+)\s*\(",
        r"^([A-Za-z_.$][A-Za-z0-9_.$]*):",
    ]
    for rel, text in texts.items():
        for pattern in patterns:
            for match in re.finditer(pattern, text, flags=re.M):
                name = match.group(1)
                if len(hints) < 160:
                    hints.append(f"{rel}:{name}")
    return sorted(set(hints))[:120]


def profile(root: Path) -> dict:
    language_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    texts: dict[str, str] = {}
    for path in iter_files(root):
        rel = path.relative_to(root).as_posix()
        lang = language_of(path)
        language_counts[lang] += 1
        if path.suffix in SOURCE_SUFFIXES or path.name == "Makefile":
            source_counts[lang] += 1
        if path.suffix in TEXT_SUFFIXES or path.name in {"Makefile", "README"}:
            texts[rel] = read_text(path, 40_000)
    markers = marker_counts(texts)
    focus = []
    for marker, label in [
        ("syscall", "syscall/API/ABI"),
        ("vm", "user memory and page-table invariants"),
        ("fs_fd", "file/fd/pipe lifecycle"),
        ("process", "fork/exec/wait process state"),
        ("signal", "signal delivery and sigreturn cleanup"),
        ("thread_sync", "thread/sync resource state"),
        ("scheduler", "scheduler and timer semantics"),
        ("build_metadata", "build and loader metadata"),
    ]:
        if markers.get(marker, 0) > 0:
            focus.append(label)
    return {
        "schema": "os-fmstyle-project-profile/v1",
        "root": str(root),
        "file_count": sum(language_counts.values()),
        "languages": dict(language_counts),
        "source_languages": dict(source_counts),
        "markers": markers,
        "likely_os_project": any(markers.get(k, 0) > 0 for k in ["qemu", "riscv", "syscall", "trap", "vm"]),
        "build_or_test_commands": detect_commands(root, texts),
        "public_entry_hints": find_public_entry_hints(texts),
        "recommended_focus": focus,
    }


def render_md(data: dict) -> str:
    lines = [
        "# OS FM-Style Project Profile",
        "",
        f"- root: `{data['root']}`",
        f"- likely OS project: `{str(data['likely_os_project']).lower()}`",
        f"- file count: `{data['file_count']}`",
        "",
        "## Languages",
        "",
    ]
    for key, val in sorted(data["languages"].items()):
        lines.append(f"- `{key}`: {val}")
    lines.extend(["", "## OS Markers", ""])
    for key, val in sorted(data["markers"].items()):
        if val:
            lines.append(f"- `{key}`: {val}")
    lines.extend(["", "## Build/Test Hints", ""])
    for cmd in data["build_or_test_commands"] or ["none detected"]:
        lines.append(f"- `{cmd}`")
    lines.extend(["", "## Recommended Review Focus", ""])
    for item in data["recommended_focus"] or ["general function-level semantic mismatch discovery"]:
        lines.append(f"- {item}")
    lines.extend(["", "## Public Entry Hints", ""])
    for item in data["public_entry_hints"][:80]:
        lines.append(f"- `{item}`")
    if len(data["public_entry_hints"]) > 80:
        lines.append(f"- ... {len(data['public_entry_hints']) - 80} more")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    out = args.out_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    data = profile(root)
    (out / "project-profile.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "project-profile.md").write_text(render_md(data), encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
