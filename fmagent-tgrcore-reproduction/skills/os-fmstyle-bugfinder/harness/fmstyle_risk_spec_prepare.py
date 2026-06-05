#!/usr/bin/env python3
"""Create risk-ranked FM-Agent-style spec fragments from extracted units."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def code_fence_for_path(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix == ".rs":
        return "rust"
    if suffix in {".c", ".h"}:
        return "c"
    if suffix in {".s", ".S", ".asm"}:
        return "asm"
    return ""


def has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, flags=re.I | re.M) is not None


def role_for(unit: dict, text: str) -> str:
    cls = str(unit.get("function_class") or "")
    name = str(unit.get("name") or "")
    path = str(unit.get("path") or "")
    if has(r"todo!|unimplemented!|TODO|exercise|YOUR CODE", text):
        return "exercise_stub"
    if cls == "build_script" or path.endswith("build.rs"):
        return "build_script"
    if cls == "syscall_wrapper":
        return "syscall_wrapper"
    if name.startswith("sys_") or has(r"\bSYSCALL_|SYS_[A-Z0-9_]+|ecall|handle_user_ecall", text):
        return "syscall_path"
    if name in {"rust_main", "kernel_main", "_start", "trap_handler", "__trap_entry", "__restore"}:
        return "kernel_entry"
    if cls == "user_program":
        return "user_program"
    if cls == "test_or_checker":
        return "test_or_checker"
    if cls == "kernel_runtime":
        return "kernel_runtime"
    return cls or "support_library"


def risk_profile(unit: dict, graph_hot_ids: set[str]) -> dict:
    text = "\n".join(
        [
            str(unit.get("path") or ""),
            str(unit.get("name") or ""),
            str(unit.get("signature") or ""),
            str(unit.get("context") or ""),
            str(unit.get("slice_context") or ""),
        ]
    )
    role = role_for(unit, text)
    tags: list[str] = []
    reasons: list[str] = []
    score = 0

    entry_reasons = unit.get("entry_reasons") or []
    if entry_reasons:
        score += 3
        tags.append("public_entry_or_reachable")
        reasons.append("has public entry/reachability evidence")
    if role in {"syscall_path", "syscall_wrapper", "kernel_entry"}:
        score += 3
        tags.append(role)
        reasons.append(f"role is {role}")
    if role == "build_script":
        score += 2
        tags.append("build_loader")
        reasons.append("build or loader path")
    if role in {"user_program", "test_or_checker"}:
        score += 1
        tags.append(role)
        reasons.append("observable user/test path")
    if str(unit.get("unit_id") or "") in graph_hot_ids:
        score += 1
        tags.append("codegraph_hot_node")
        reasons.append("high-degree or graph-highlighted node")
    aliases = unit.get("aliases") or []
    if len(aliases) > 1:
        score += 1
        tags.append("chapter_or_body_duplicate")
        reasons.append(f"same body has {len(aliases)} aliases")

    pattern_rules = [
        ("user_memory", r"user[_ -]?ptr|UserBuffer|translated|copy_from_user|copy_to_user|CStr|from_utf8_unchecked|as_ptr|raw pointer|\*const|\*mut", 3),
        ("fd_flags_ids", r"\bfd\b|fd_table|OpenFlags|from_bits|flags|inode|pipe|File|descriptor|sem_id|mutex_id|condvar", 3),
        ("panic_unwrap_unsafe", r"\bunwrap\(|expect\(|panic!|unsafe|unchecked|assert!\(", 2),
        ("process_lifecycle", r"\bfork\b|\bexec\b|\bwait\b|zombie|reparent|exit_status|spawn", 2),
        ("signal_trap", r"signal|sigaction|sigreturn|SIG[A-Z]+|trap|TrapContext|sepc|scause", 2),
        ("vm_pagetable", r"page_table|pagetable|PTE|vpn|ppn|Sv39|mmap|munmap|sbrk|brk|address space|MapArea", 2),
        ("scheduler_sync", r"sched|yield|timer|time slice|mutex|semaphore|condvar|wakeup|block_current", 2),
        ("integer_bounds", r"usize|isize|u32|u64|i32|i64|overflow|checked_add|len|offset|range|bounds", 1),
    ]
    for tag, pattern, points in pattern_rules:
        if has(pattern, text):
            score += points
            tags.append(tag)
            reasons.append(f"matches {tag} pattern")

    if role == "exercise_stub":
        score -= 5
        tags.append("teaching_exercise_stub")
        reasons.append("looks like exercise/TODO/stub; keep separate from implementation bugs")
    if not entry_reasons and role not in {"build_script", "kernel_entry", "syscall_path", "syscall_wrapper", "test_or_checker", "user_program"}:
        score -= 1
        tags.append("private_or_unclear_reachability")
        reasons.append("no public entry evidence")

    return {
        "role": role,
        "risk_score": score,
        "risk_tags": sorted(set(tags)),
        "risk_reasons": reasons,
    }


def expectation_seeds(tags: list[str], role: str) -> list[str]:
    seeds = []
    if "user_memory" in tags:
        seeds.append("User-provided pointers, strings, and buffers should be range-checked for the full object and should fail gracefully.")
    if "fd_flags_ids" in tags:
        seeds.append("User-controlled fd/id/flag values should be bounds-checked and should return an error rather than panic or corrupt state.")
    if "process_lifecycle" in tags:
        seeds.append("Process lifecycle calls should preserve fork/exec/wait state invariants and avoid error-path side effects.")
    if "signal_trap" in tags:
        seeds.append("Trap/signal paths should preserve and restore user context according to the repository-local signal contract.")
    if "vm_pagetable" in tags:
        seeds.append("VM/page-table operations should preserve mapping bounds, permissions, and recoverable failure behavior.")
    if "scheduler_sync" in tags:
        seeds.append("Scheduler and synchronization calls should not lose wakeups, leak sentinels, or ignore blocking semantics.")
    if "build_loader" in tags:
        seeds.append("Build and loader scripts should produce deterministic artifacts and track environment/input changes.")
    if role == "exercise_stub":
        seeds.append("If this is a documented exercise/TODO stub, classify it as a teaching gap rather than an implementation bug.")
    if not seeds:
        seeds.append("Infer the caller expectation from repository-local callers, tests, wrappers, and API contracts.")
    return seeds


def assertion_seeds(tags: list[str], role: str) -> list[str]:
    assertions = [
        "Check whether the unit is reachable from a public build, syscall, trap, wrapper, user program, or test path.",
        "Compare repository-local caller expectation against actual behavior before claiming mismatch.",
    ]
    if "private_or_unclear_reachability" in tags:
        assertions.append("If no public path reaches this unit, downgrade to static_finding or inconclusive.")
    if "teaching_exercise_stub" in tags:
        assertions.append("Do not count documented exercise/TODO stubs as implementation bugs.")
    if role == "syscall_wrapper":
        assertions.append("Check whether wrapper ABI matches the kernel syscall implementation contract.")
    return assertions


def probe_seeds(tags: list[str], role: str, name: str) -> list[str]:
    probes = []
    if "user_memory" in tags:
        probes.append(f"Create a user-level case that passes a cross-page or invalid pointer to `{name}`.")
    if "fd_flags_ids" in tags:
        probes.append(f"Create a user-level case that passes invalid fd/id/flag values to `{name}`.")
    if "process_lifecycle" in tags:
        probes.append(f"Create fork/exec/wait sequence tests around `{name}` and assert status/state transitions.")
    if "signal_trap" in tags:
        probes.append(f"Create a signal/trap return case around `{name}` and assert restored registers/state.")
    if "build_loader" in tags:
        probes.append(f"Run a two-step build changing the relevant env/input and check whether `{name}` output refreshes.")
    if not probes:
        probes.append("If a mismatch is claimed, propose the smallest QEMU/user/build probe that reaches this unit.")
    return probes


def compact(text: str, limit: int) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n..."


def build_spec_row(unit: dict, risk: dict) -> dict:
    tags = risk["risk_tags"]
    role = risk["role"]
    name = str(unit.get("name") or "")
    return {
        "schema": "os-fmstyle-spec-fragment/v1",
        "unit_id": unit.get("unit_id"),
        "function": name,
        "file": unit.get("path"),
        "line": unit.get("start_line"),
        "role": role,
        "risk_score": risk["risk_score"],
        "risk_tags": tags,
        "risk_reasons": risk["risk_reasons"],
        "aliases": unit.get("aliases") or [],
        "entry_reasons": unit.get("entry_reasons") or [],
        "spec_skeleton": {
            "caller_expectation_seeds": expectation_seeds(tags, role),
            "assertion_targets": assertion_seeds(tags, role),
            "probe_or_test_seeds": probe_seeds(tags, role, name),
            "oracle_boundary": "Use repository-local teaching OS specs/tests first; do not impose full POSIX/Linux behavior unless locally required.",
        },
        "source_context": compact(str(unit.get("context") or ""), 12000),
        "graph_slice": compact(str(unit.get("slice_context") or ""), 9000),
    }


def render_batch(batch_id: int, rows: list[dict], out: Path) -> None:
    lines = [
        f"# OS FM-Style Spec Batch {batch_id:03d}",
        "",
        "Use this batch as the Finder Agent input.",
        "",
        "Process each spec fragment with the FM-Agent-style chain:",
        "",
        "1. **Spec**: refine the local caller expectation from entry path, wrapper/test/API contracts, and teaching boundary.",
        "2. **Assertion reasoning**: state the assertions/invariants that should hold and compare them with actual behavior.",
        "3. **Test/probe construction**: propose the smallest user/QEMU/build probe that would confirm the mismatch.",
        "4. **Finding classification**: output JSONL using the schema in `agent/codex-fmstyle/SKILL.md`.",
        "",
        "The risk score orders review priority; it is not a bug oracle.",
        "",
        "## Spec Fragments",
        "",
    ]
    for row in rows:
        lines.extend(
            [
                f"### {row['unit_id']} `{row['function']}`",
                "",
                "```json",
                json.dumps(
                    {
                        "unit_id": row["unit_id"],
                        "file": row["file"],
                        "line": row["line"],
                        "role": row["role"],
                        "risk_score": row["risk_score"],
                        "risk_tags": row["risk_tags"],
                        "risk_reasons": row["risk_reasons"],
                        "entry_reasons": row["entry_reasons"],
                        "aliases": row["aliases"][:16],
                        "spec_skeleton": row["spec_skeleton"],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                "```",
                "",
                "#### Source Context",
                "",
                f"```{code_fence_for_path(str(row['file']))}",
                row["source_context"],
                "```",
                "",
                "#### CodeGraph / Entry Slice",
                "",
                "```text",
                row["graph_slice"],
                "```",
                "",
            ]
        )
    out.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("fm_dir", type=Path)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--min-risk", type=int, default=0)
    parser.add_argument("--max-units", type=int, default=0)
    args = parser.parse_args()

    fm_dir = args.fm_dir.resolve()
    units = load_jsonl(fm_dir / "units.jsonl")
    graph = load_json(fm_dir / "codegraph-context.json")
    graph_hot_ids = {str(item.get("unit_id")) for item in graph.get("central_nodes", [])[:120]}

    risk_rows = []
    spec_rows = []
    for unit in units:
        risk = risk_profile(unit, graph_hot_ids)
        risk_row = {
            "unit_id": unit.get("unit_id"),
            "function": unit.get("name"),
            "file": unit.get("path"),
            "line": unit.get("start_line"),
            **risk,
        }
        risk_rows.append(risk_row)
        if risk["risk_score"] >= args.min_risk:
            spec_rows.append(build_spec_row(unit, risk))

    spec_rows.sort(key=lambda r: (-int(r["risk_score"]), str(r["file"]), int(r["line"] or 0), str(r["function"])))
    if args.max_units > 0:
        spec_rows = spec_rows[: args.max_units]

    spec_dir = fm_dir / "spec-batches"
    spec_dir.mkdir(exist_ok=True)
    write_jsonl(fm_dir / "risk-index.jsonl", risk_rows)
    write_jsonl(fm_dir / "spec-fragments.jsonl", spec_rows)
    for i in range(0, len(spec_rows), args.batch_size):
        render_batch(i // args.batch_size, spec_rows[i : i + args.batch_size], spec_dir / f"batch-{i // args.batch_size:03d}.md")

    summary = {
        "schema": "os-fmstyle-risk-spec/v1",
        "unit_count": len(units),
        "risk_index_rows": len(risk_rows),
        "selected_spec_fragments": len(spec_rows),
        "min_risk": args.min_risk,
        "batch_size": args.batch_size,
        "batch_count": (len(spec_rows) + args.batch_size - 1) // args.batch_size,
        "selection_mode": "risk-ranked; deterministic script scoring; model only refines/speculates inside Finder",
    }
    (fm_dir / "risk-spec-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
