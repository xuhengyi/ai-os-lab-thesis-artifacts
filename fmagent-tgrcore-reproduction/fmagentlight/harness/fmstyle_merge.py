#!/usr/bin/env python3
"""Merge standalone Codex FM-style batch outputs."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


BUG_STATUSES = {"confirmed_bug", "plausible_bug", "static_finding"}


def parse_jsonl_blocks(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    blocks = re.findall(r"```(?:jsonl|json)?\s*(.*?)```", text, flags=re.S | re.I)
    if not blocks:
        blocks = [text]
    for block in blocks:
        for line in block.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def sanitized_key(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9_.-]+", "-", text)
    return text.strip("-") or "unknown"


def normalized_key(row: dict[str, Any]) -> str:
    key = str(row.get("dedupe_key") or "").strip()
    if key and key.lower() not in {"none", "n/a", "na", "no-bug", "not-bug"}:
        return sanitized_key(key)
    status = str(row.get("status", "unknown"))
    if status not in BUG_STATUSES:
        return sanitized_key(f"{status}:{row.get('unit_id') or row.get('file') or ''}:{row.get('function') or ''}")
    parts = [
        str(row.get("component", "")),
        str(row.get("file", "")),
        str(row.get("function", "")),
        str(row.get("root_cause", "")),
        str(row.get("mismatch", "")),
    ]
    return sanitized_key(" ".join(parts)[:240])


def rank(row: dict[str, Any]) -> tuple[int, int]:
    status_rank = {
        "confirmed_bug": 0,
        "plausible_bug": 1,
        "static_finding": 2,
        "spec_gap": 3,
        "test_gap": 4,
        "inconclusive": 5,
        "not_bug": 6,
    }.get(str(row.get("status")), 7)
    confidence_rank = {"high": 0, "medium": 1, "low": 2}.get(str(row.get("confidence")), 3)
    return status_rank, confidence_rank


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <run_dir>", file=sys.stderr)
        return 2
    run_dir = Path(sys.argv[1]).resolve()
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    fm_dir = Path(run["workspace"]) / "codex_fmstyle"
    manifest = json.loads((fm_dir / "manifest.json").read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    final_paths = sorted((fm_dir / "findings").glob("batch-*.final.md"))
    raw_paths = sorted((fm_dir / "findings").glob("batch-*.raw.md")) if not final_paths else []
    for path in [*final_paths, *raw_paths]:
        for row in parse_jsonl_blocks(path.read_text(encoding="utf-8", errors="replace")):
            row["_source"] = path.name
            row["_normalized_key"] = normalized_key(row)
            rows.append(row)

    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(row["_normalized_key"], []).append(row)

    merged: list[dict[str, Any]] = []
    for key, items in groups.items():
        best = sorted(items, key=rank)[0].copy()
        best["_normalized_key"] = key
        best["_duplicate_count"] = len(items)
        best["_all_statuses"] = sorted({str(x.get("status", "unknown")) for x in items})
        merged.append(best)
    merged.sort(key=rank)

    by_status: dict[str, int] = {}
    by_class: dict[str, int] = {}
    for row in merged:
        status = str(row.get("status", "unknown"))
        by_status[status] = by_status.get(status, 0) + 1
        cls = str(row.get("function_class", "unknown"))
        if status in BUG_STATUSES:
            by_class[cls] = by_class.get(cls, 0) + 1

    completed_batches = len(final_paths) if final_paths else len(raw_paths)
    summary = {
        "schema": "codex-fmstyle-merge/v1",
        "run_dir": str(run_dir),
        "unit_count": manifest.get("unit_count"),
        "batch_count": manifest.get("batch_count"),
        "completed_batches": completed_batches,
        "raw_rows": len(rows),
        "merged_rows": len(merged),
        "by_status": by_status,
        "bug_like": sum(1 for row in merged if row.get("status") in BUG_STATUSES),
        "bug_like_by_class": by_class,
    }
    with (fm_dir / "merged-findings.jsonl").open("w", encoding="utf-8") as f:
        for row in merged:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    (fm_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
