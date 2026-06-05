#!/usr/bin/env python3
"""Prepare post-audit batches for Codex FM-style bug-like findings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


BUG_LIKE = {"confirmed_bug", "plausible_bug", "static_finding"}


def code_fence_for_path(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix == ".rs":
        return "rust"
    if suffix in {".c", ".h"}:
        return "c"
    if suffix in {".s", ".S".lower()}:
        return "asm"
    return ""


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def row_key(row: dict) -> tuple[str, str, str]:
    return (
        str(row.get("unit_id") or ""),
        str(row.get("file") or ""),
        str(row.get("function") or ""),
    )


def match_unit(row: dict, units: list[dict]) -> dict | None:
    unit_id, file_name, func = row_key(row)
    if unit_id:
        for unit in units:
            if unit.get("unit_id") == unit_id:
                return unit
    if file_name and func:
        for unit in units:
            if unit.get("path") == file_name and unit.get("name") == func:
                return unit
    if func:
        matches = [unit for unit in units if unit.get("name") == func]
        if len(matches) == 1:
            return matches[0]
    return None


def render_unit_context(unit: dict | None) -> str:
    if not unit:
        return "No direct unit context matched; inspect repository source if needed."
    aliases = unit.get("aliases") or []
    parts = [
        f"- unit: `{unit.get('unit_id')}` `{unit.get('name')}`",
        f"- file: `{unit.get('path')}`",
        f"- lines: `{unit.get('start_line')}-{unit.get('end_line')}`",
        f"- class: `{unit.get('function_class')}`",
        f"- entry/reachability: `{', '.join(unit.get('entry_reasons') or []) or 'none'}`",
        f"- aliases: `{len(aliases)}`",
        "",
        "source context:",
        f"```{code_fence_for_path(str(unit.get('path') or ''))}",
        str(unit.get("context") or "")[:10000],
        "```",
        "",
        "entry/call slice:",
        "```text",
        str(unit.get("slice_context") or "")[:9000],
        "```",
    ]
    return "\n".join(parts)


def render_batch(batch_id: int, rows: list[dict], units: list[dict], public_surface: str, out: Path) -> None:
    lines = [
        f"# Codex FM-Style Post-Audit Batch {batch_id:03d}",
        "",
        "Do not read any historical benchmark, answer table, or historical bug list.",
        "Validate only the findings listed below using repository source, tests, build scripts, and ABI/API evidence.",
        "Use the generated public behavior surface and source slice only as current-repository context, not as a bug oracle.",
        "",
        "For each finding, decide `audit_status`:",
        "",
        "- `validated_bug`: high-confidence, publicly reachable or clear API/build/runtime bug.",
        "- `likely_bug`: real-looking but needs an extra probe or stronger oracle.",
        "- `static_only`: source-level unsoundness/risk without a demonstrated public trigger.",
        "- `weak_oracle`: depends on an over-strong or external expectation not clearly required by this teaching OS.",
        "- `duplicate`: same root cause as another finding; set `duplicate_of`.",
        "- `not_bug`: contradicted by source/test context.",
        "",
        "Output a fenced `jsonl` block. Required fields: `key`, `audit_status`, `confidence`, `reason`, `evidence`, `duplicate_of`, `recommended_probe`.",
        "",
        "## Public Behavior Surface Excerpt",
        "",
        "```text",
        public_surface[:18000],
        "```",
        "",
        "## Findings",
        "",
    ]
    for row in rows:
        keep = {
            "key": row.get("_normalized_key"),
            "status": row.get("status"),
            "function_class": row.get("function_class"),
            "component": row.get("component"),
            "file": row.get("file"),
            "line": row.get("line"),
            "function": row.get("function"),
            "caller_expected": row.get("caller_expected"),
            "actual_behavior": row.get("actual_behavior"),
            "mismatch": row.get("mismatch"),
            "root_cause": row.get("root_cause"),
            "evidence": row.get("evidence"),
            "probe": row.get("probe"),
            "confidence": row.get("confidence"),
        }
        lines.append("```json")
        lines.append(json.dumps(keep, ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")
        unit = match_unit(row, units)
        lines.append("### Matched Source Context")
        lines.append("")
        lines.append(render_unit_context(unit))
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--batch-size", type=int, default=10)
    args = parser.parse_args()

    run = json.loads((args.run_dir / "run.json").read_text(encoding="utf-8"))
    fm_dir = Path(run["workspace"]) / "codex_fmstyle"
    rows = load_jsonl(fm_dir / "merged-findings.jsonl")
    units = load_jsonl(fm_dir / "units.jsonl")
    public_surface_path = fm_dir / "public-surface.md"
    public_surface = public_surface_path.read_text(encoding="utf-8", errors="replace") if public_surface_path.exists() else ""
    targets = [row for row in rows if row.get("status") in BUG_LIKE]
    out_dir = fm_dir / "postaudit"
    batch_dir = out_dir / "batches"
    batch_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "findings").mkdir(exist_ok=True)
    for i in range(0, len(targets), args.batch_size):
        render_batch(
            i // args.batch_size,
            targets[i : i + args.batch_size],
            units,
            public_surface,
            batch_dir / f"audit-{i // args.batch_size:03d}.md",
        )
    manifest = {
        "schema": "codex-fmstyle-postaudit/v1",
        "finding_count": len(targets),
        "batch_size": args.batch_size,
        "batch_count": (len(targets) + args.batch_size - 1) // args.batch_size,
        "no_benchmark_input": True,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
