#!/usr/bin/env python3
"""Merge post-audit results."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def parse_blocks(text: str) -> list[dict]:
    rows: list[dict] = []
    blocks = re.findall(r"```(?:jsonl|json)?\s*(.*?)```", text, flags=re.S | re.I) or [text]
    for block in blocks:
        for line in block.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <run_dir>", file=sys.stderr)
        return 2
    run_dir = Path(sys.argv[1]).resolve()
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    pa_dir = Path(run["workspace"]) / "codex_fmstyle" / "postaudit"
    rows = []
    for path in sorted((pa_dir / "findings").glob("audit-*.final.md")):
        for row in parse_blocks(path.read_text(encoding="utf-8", errors="replace")):
            row["_source"] = path.name
            rows.append(row)
    by_status: dict[str, int] = {}
    for row in rows:
        st = str(row.get("audit_status", "unknown"))
        by_status[st] = by_status.get(st, 0) + 1
    summary = {
        "schema": "codex-fmstyle-postaudit-merge/v1",
        "completed_batches": len(list((pa_dir / "findings").glob("audit-*.final.md"))),
        "rows": len(rows),
        "by_audit_status": by_status,
    }
    with (pa_dir / "merged-audit.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    (pa_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
