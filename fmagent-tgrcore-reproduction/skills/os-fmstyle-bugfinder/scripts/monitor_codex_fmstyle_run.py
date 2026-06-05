#!/usr/bin/env python3
"""Print status for a standalone Codex FM-style run."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <run_dir>", file=sys.stderr)
        return 2
    run_dir = Path(sys.argv[1]).resolve()
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    fm_dir = Path(run["workspace"]) / "codex_fmstyle"
    manifest = json.loads((fm_dir / "manifest.json").read_text(encoding="utf-8"))
    done = sorted((fm_dir / "findings").glob("batch-*.final.md"))
    started = sorted((fm_dir / "findings").glob("batch-*.raw.md"))
    summary_path = fm_dir / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else None
    out = {
        "run_dir": str(run_dir),
        "workspace": str(run["workspace"]),
        "unit_count": manifest.get("unit_count"),
        "batch_count": manifest.get("batch_count"),
        "started_batches": len(started),
        "completed_batches": len(done),
        "remaining_batches": max(0, int(manifest.get("batch_count", 0)) - len(done)),
        "summary": summary,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
