#!/usr/bin/env python3
"""Render a compact human-readable report for an OS FM-style run."""

from __future__ import annotations

import json
import sys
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


def bullet_count_map(counts: dict) -> list[str]:
    if not counts:
        return ["- none"]
    return [f"- `{key}`: {value}" for key, value in sorted(counts.items())]


def summarize_finding(row: dict) -> str:
    key = row.get("key") or row.get("_normalized_key") or row.get("dedupe_key") or "unknown"
    status = row.get("audit_status") or row.get("status") or "unknown"
    reason = row.get("reason") or row.get("mismatch") or row.get("root_cause") or row.get("evidence") or ""
    reason = str(reason).replace("\n", " ").strip()
    if len(reason) > 240:
        reason = reason[:237].rstrip() + "..."
    return f"- `{status}` `{key}`: {reason}"


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <run_dir>", file=sys.stderr)
        return 2
    run_dir = Path(sys.argv[1]).resolve()
    run = load_json(run_dir / "run.json")
    workspace = Path(run.get("workspace", ""))
    fm_dir = workspace / "codex_fmstyle"
    profile = load_json(fm_dir / "project-profile.json")
    codegraph = load_json(fm_dir / "codegraph-context.json")
    risk_spec = load_json(fm_dir / "risk-spec-summary.json")
    index_manifest = load_json(fm_dir / "manifest.json")
    finder_summary = load_json(fm_dir / "summary.json")
    reviewer_summary = load_json(fm_dir / "postaudit" / "summary.json")
    reviewed = load_jsonl(fm_dir / "postaudit" / "merged-audit.jsonl")
    merged = load_jsonl(fm_dir / "merged-findings.jsonl")

    validated = [r for r in reviewed if r.get("audit_status") == "validated_bug"]
    likely = [r for r in reviewed if r.get("audit_status") == "likely_bug"]
    fallback_bug_like = [r for r in merged if r.get("status") in {"confirmed_bug", "plausible_bug", "static_finding"}]

    lines = [
        "# OS FM-Style Bug Finding Report",
        "",
        "## Run",
        "",
        f"- run dir: `{run_dir}`",
        f"- target: `{run.get('target', '')}`",
        f"- source: `{run.get('source', '')}`",
        f"- workspace: `{workspace}`",
        f"- uses original FM-Agent framework: `{str(run.get('uses_fmagent_framework', False)).lower()}`",
            f"- historical benchmark input: `{str(not run.get('no_benchmark_input', True)).lower()}`",
            f"- code graph backend: `{codegraph.get('backend', 'not generated')}`",
            f"- risk/spec preprocessing: `{risk_spec.get('schema', 'not generated')}`",
            "",
        "## Project Profile",
        "",
        f"- likely OS project: `{str(profile.get('likely_os_project', 'unknown')).lower()}`",
        f"- files profiled: `{profile.get('file_count', 'unknown')}`",
        "",
        "### Recommended Focus",
        "",
    ]
    for item in profile.get("recommended_focus") or ["general function-level semantic mismatch discovery"]:
        lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## Index",
            "",
            f"- raw units: `{index_manifest.get('raw_unit_count', 'unknown')}`",
            f"- deduplicated units: `{index_manifest.get('unit_count', 'unknown')}`",
            f"- batch size: `{index_manifest.get('batch_size', 'unknown')}`",
            f"- batches: `{index_manifest.get('batch_count', 'unknown')}`",
            f"- code graph context: `{str((fm_dir / 'codegraph-context.md').exists()).lower()}`",
            f"- risk-index rows: `{risk_spec.get('risk_index_rows', 0)}`",
            f"- selected spec fragments: `{risk_spec.get('selected_spec_fragments', 0)}`",
            f"- min risk: `{risk_spec.get('min_risk', 'unknown')}`",
            "",
            "## Finder Summary",
            "",
            f"- completed batches: `{finder_summary.get('completed_batches', 0)}` / `{finder_summary.get('batch_count', index_manifest.get('batch_count', 0))}`",
            f"- merged rows: `{finder_summary.get('merged_rows', 0)}`",
            f"- bug-like candidates: `{finder_summary.get('bug_like', 0)}`",
            "",
            "### Finder Status Counts",
            "",
            *bullet_count_map(finder_summary.get("by_status", {})),
            "",
            "## Reviewer Summary",
            "",
        ]
    )
    if reviewer_summary:
        lines.extend(
            [
                f"- completed post-audit batches: `{reviewer_summary.get('completed_batches', 0)}`",
                f"- reviewed rows: `{reviewer_summary.get('rows', 0)}`",
                "",
                "### Reviewer Status Counts",
                "",
                *bullet_count_map(reviewer_summary.get("by_audit_status", {})),
            ]
        )
    else:
        lines.append("- post-audit has not been run")

    lines.extend(["", "## Top Findings", ""])
    top_rows = [*validated[:20], *likely[:10]]
    if not top_rows:
        top_rows = fallback_bug_like[:20]
    if top_rows:
        for row in top_rows:
            lines.append(summarize_finding(row))
    else:
        lines.append("- no bug-like findings are available yet")

    lines.extend(
        [
            "",
            "## Evidence Boundary",
            "",
            "- This report is an FM-style semantic audit result, not a formal correctness proof.",
            "- Treat `validated_bug` as high-confidence source/API/build evidence.",
            "- Promote selected findings to strongest claims by adding QEMU/user-level probes or repository tests.",
            "- Keep `static_only`, `weak_oracle`, and exercise/TODO gaps out of final true-bug counts unless later evidence justifies promotion.",
            "",
        ]
    )
    out = fm_dir / "final_report.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
