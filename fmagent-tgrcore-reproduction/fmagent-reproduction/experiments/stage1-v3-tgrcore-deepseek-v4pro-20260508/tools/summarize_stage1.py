#!/usr/bin/env python3
"""Create Stage 1 v3 experiment summaries from fm_agent output."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


B_RECALL = {
    "B1": ["timespec", "tv_nsec", "1_000_000_000"],
    "B2": ["user buffer", "path", "range"],
    "B3": ["fd_table", "invalid fd"],
    "B4": ["OpenFlags::from_bits", "flags"],
    "B5": ["exit_code_ptr", "wait"],
    "B6": ["semaphore", "mutex", "condvar", "id"],
    "B7": ["blocking", "mutex_lock", "semaphore_down"],
    "B8": ["condvar", "wait"],
    "B9": ["exec", "thread"],
    "B10": ["UserBufferIterator", "empty slice"],
    "B11": ["SignalNo", "usize"],
    "B12": ["fork", "offset"],
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--artifacts", required=True)
    return parser.parse_args()


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def count_logic(logic_dir: Path) -> Counter:
    counts = Counter()
    if not logic_dir.exists():
        return counts
    for path in logic_dir.rglob("*.json"):
        data = load_json(path, {})
        counts[str(data.get("verdict", "missing"))] += 1
    return counts


def recall_rows(bugs: list[dict]) -> list[tuple[str, str, str, str]]:
    corpus = []
    for bug in bugs:
        text = " ".join(str(bug.get(k, "")) for k in ("id", "source_file", "trigger_summary"))
        corpus.append((bug, text.lower()))
    rows = []
    for bid, terms in B_RECALL.items():
        found = None
        for bug, text in corpus:
            if all(term.lower() in text for term in terms[:2]):
                found = bug
                break
        if found:
            rows.append((bid, "yes", found.get("confirmation_status", ""), found.get("id", "")))
        else:
            rows.append((bid, "no", "not-recalled", ""))
    return rows


def main() -> int:
    args = parse_args()
    worktree = Path(args.worktree)
    artifacts = Path(args.artifacts)
    artifacts.mkdir(parents=True, exist_ok=True)
    fm = worktree / "fm_agent"
    fm_status = "present" if fm.exists() else "missing"
    validation_summary = load_json(fm / "bug_validation" / "summary.json", {})
    bugs = validation_summary.get("bugs", [])
    logic_counts = count_logic(fm / "logic_verification_results")
    extracted = len(list((fm / "extracted_functions").rglob("*"))) if (fm / "extracted_functions").exists() else 0
    extracted_files = len([p for p in (fm / "extracted_functions").rglob("*") if p.is_file()]) if (fm / "extracted_functions").exists() else 0

    preflight = load_json(artifacts / "provider-preflight.json", {})
    provider = validation_summary.get("provider") or preflight.get("provider") or "unknown"
    model = validation_summary.get("model") or preflight.get("model") or "unknown"

    lines = [
        "# Stage 1 v3 Result Summary",
        "",
        "Stage 1 v3 keeps the v2 simple status model and adds high-risk syscall/API salvage to recover true bugs that v2 over-filtered.",
        "",
        "## Run Metadata",
        "",
        f"- fm_agent_status: `{fm_status}`",
        f"- provider: `{provider}`",
        f"- model: `{model}`",
        f"- wall_clock_seconds: `{validation_summary.get('wall_clock_seconds')}`",
        f"- estimated_cost: `{validation_summary.get('estimated_cost')}`",
        "",
        "## Stage 0 / Stage 1 Comparison",
        "",
        "| Metric | Stage 0 | Stage 1 v3 |",
        "|---|---:|---:|",
        f"| extracted functions | 815 | {extracted_files} |",
        f"| logic `MISMATCH` | 210 | {logic_counts.get('MISMATCH', 0)} |",
        f"| validation reports | 192 | {validation_summary.get('total_reported', 0)} |",
        f"| claimed bugs | 51 true / 159 false after audit | {validation_summary.get('claimed_bug_count', 0)} |",
        f"| confirmed by harness | 169 raw confirmed | {validation_summary.get('validated_bug_count', 0)} |",
        f"| static findings | TBD | {validation_summary.get('static_finding_count', 0)} |",
        f"| engineering issues | 34 | {validation_summary.get('engineering_issue_count', 0)} |",
        f"| inconclusive/manual kill | 2 manual kills | {validation_summary.get('inconclusive_count', 0)} |",
        f"| error | 0 | {validation_summary.get('error_count', 0)} |",
        "",
        "## Function Classes",
        "",
        "```json",
        json.dumps(validation_summary.get("by_function_class", {}), indent=2, ensure_ascii=False),
        "```",
        "",
        "## Bug Kinds",
        "",
        "```json",
        json.dumps(validation_summary.get("by_bug_kind", {}), indent=2, ensure_ascii=False),
        "```",
        "",
        "## Evidence Types",
        "",
        "```json",
        json.dumps(validation_summary.get("by_evidence_type", {}), indent=2, ensure_ascii=False),
        "```",
        "",
        "## Confirmation Statuses",
        "",
        "```json",
        json.dumps(validation_summary.get("by_confirmation_status", {}), indent=2, ensure_ascii=False),
        "```",
        "",
        "## B1-B12 Recall",
        "",
        "| ID | Recalled | Evidence status | Report id |",
        "|---|---|---|---|",
    ]
    for bid, recalled, status, report_id in recall_rows(bugs):
        lines.append(f"| {bid} | {recalled} | `{status}` | `{report_id}` |")
    lines.append("")

    summary_md = "\n".join(lines)
    (artifacts / "stage1-result-summary.md").write_text(summary_md)
    (artifacts / "full-run-summary.txt").write_text(
        "\n".join([
            f"fm_agent_status={fm_status}",
            f"extracted_functions={extracted_files}",
            f"logic_verdicts={dict(logic_counts)}",
            f"validated_bug_count={validation_summary.get('validated_bug_count', 0)}",
            f"claimed_bug_count={validation_summary.get('claimed_bug_count', 0)}",
            f"runtime_bug_count={validation_summary.get('runtime_bug_count', 0)}",
            f"static_finding_count={validation_summary.get('static_finding_count', 0)}",
            f"engineering_issue_count={validation_summary.get('engineering_issue_count', 0)}",
            f"inconclusive_count={validation_summary.get('inconclusive_count', 0)}",
            f"error_count={validation_summary.get('error_count', 0)}",
        ])
        + "\n"
    )
    print(f"summary_written={artifacts / 'stage1-result-summary.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
