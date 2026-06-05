#!/usr/bin/env python3
"""Create a postrun audit table for Stage 1 v3 claimed bugs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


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


def main() -> int:
    args = parse_args()
    worktree = Path(args.worktree)
    artifacts = Path(args.artifacts)
    artifacts.mkdir(parents=True, exist_ok=True)

    summary = load_json(worktree / "fm_agent" / "bug_validation" / "summary.json", {})
    bugs = summary.get("bugs", [])
    claimed = [
        bug for bug in bugs
        if bug.get("confirmation_status") == "confirmed"
        and bug.get("bug_kind") in {"runtime", "engineering"}
    ]

    lines = [
        "# Stage 1 v3 Postrun Audit",
        "",
        "Stage0 baseline audit: 210 mismatches, 51 true bugs, 159 false positives, false-positive rate 75.7%.",
        "",
        "Fill `audit_label` with `true_bug`, `false_positive`, `low_value_static`, or `unclear` after review.",
        "",
        "## Counts Before Audit",
        "",
        f"- claimed_bug_count: `{len(claimed)}`",
        f"- runtime_bug_count: `{summary.get('runtime_bug_count', 0)}`",
        f"- engineering_issue_count: `{summary.get('engineering_issue_count', 0)}`",
        f"- static_finding_count: `{summary.get('static_finding_count', 0)}`",
        f"- inconclusive_count: `{summary.get('inconclusive_count', 0)}`",
        f"- error_count: `{summary.get('error_count', 0)}`",
        "",
        "## Audit Table",
        "",
        "| # | audit_label | bug_kind | evidence_type | report id | reason | trigger_path | false_positive_reason |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for idx, bug in enumerate(claimed, start=1):
        reason = str(bug.get("reason") or bug.get("trigger_summary") or "").replace("|", "\\|").replace("\n", " ")
        trigger_path = str(bug.get("trigger_path") or "").replace("|", "\\|").replace("\n", " ")
        fp_reason = str(bug.get("false_positive_reason") or "").replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| {idx} |  | `{bug.get('bug_kind', '')}` | `{bug.get('evidence_type', '')}` | "
            f"`{bug.get('id', '')}` | {reason[:240]} | {trigger_path[:160]} | {fp_reason[:160]} |"
        )
    lines.append("")
    lines.extend([
        "## Post-Audit Formulas",
        "",
        "- true_bug_count = rows labeled `true_bug`",
        "- false_positive_count = rows labeled `false_positive`",
        "- false_positive_rate = false_positive_count / claimed_bug_count",
        "- compare against Stage0 false-positive rate 75.7%",
        "",
    ])

    out = artifacts / "postrun-audit.md"
    out.write_text("\n".join(lines))
    print(f"audit_written={out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
