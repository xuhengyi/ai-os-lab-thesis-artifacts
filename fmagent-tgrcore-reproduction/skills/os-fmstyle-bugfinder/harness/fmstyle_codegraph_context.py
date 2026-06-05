#!/usr/bin/env python3
"""Build a bounded code-graph context for OS FM-style audits.

This script prefers colbymchenry/codegraph when the `codegraph` CLI is
available. If it is not installed, it falls back to the extractor's local
caller/callee slices so the skill remains self-contained.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from collections import Counter, defaultdict, deque
from pathlib import Path


DEFAULT_TASK = (
    "Find operating-system semantic correctness bugs. Focus on public entries, "
    "syscalls, traps, scheduler, VM, file descriptors, signals, threads, sync, "
    "build scripts, user programs, and tests."
)


def run_cmd(args: list[str], cwd: Path, timeout: int = 180) -> dict:
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "cmd": args,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
        }
    except Exception as exc:  # noqa: BLE001 - report tool failure without crashing auto mode.
        return {"ok": False, "returncode": -1, "cmd": args, "stdout": "", "stderr": repr(exc)}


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


def component_of(path: str) -> str:
    parts = Path(path).parts
    if not parts:
        return "root"
    if parts[0].startswith("ch") and len(parts) > 1:
        return f"{parts[0]}/{parts[1]}"
    return parts[0]


def fallback_graph(units_path: Path) -> tuple[dict, str]:
    units = load_jsonl(units_path)
    by_id = {str(u.get("unit_id")): u for u in units}
    edges: set[tuple[str, str]] = set()
    reverse: dict[str, set[str]] = defaultdict(set)
    forward: dict[str, set[str]] = defaultdict(set)
    for unit in units:
        src = str(unit.get("unit_id"))
        for callee in unit.get("callees") or []:
            dst = str(callee.get("unit_id") or "")
            if dst and dst in by_id and dst != src:
                edges.add((src, dst))
                forward[src].add(dst)
                reverse[dst].add(src)
        for caller in unit.get("callers") or []:
            caller_id = str(caller.get("unit_id") or "")
            if caller_id and caller_id in by_id and caller_id != src:
                edges.add((caller_id, src))
                forward[caller_id].add(src)
                reverse[src].add(caller_id)

    entry_nodes = [u for u in units if u.get("entry_reasons")]
    reachable_depth: dict[str, int] = {}
    queue: deque[tuple[str, int]] = deque()
    for unit in entry_nodes:
        uid = str(unit.get("unit_id"))
        reachable_depth[uid] = 0
        queue.append((uid, 0))
    while queue:
        cur, depth = queue.popleft()
        if depth >= 3:
            continue
        for nxt in sorted(forward.get(cur, [])):
            if nxt not in reachable_depth or reachable_depth[nxt] > depth + 1:
                reachable_depth[nxt] = depth + 1
                queue.append((nxt, depth + 1))

    components = Counter(component_of(str(u.get("path") or "")) for u in units)
    classes = Counter(str(u.get("function_class") or "unknown") for u in units)
    central = sorted(
        units,
        key=lambda u: (
            -len(reverse.get(str(u.get("unit_id")), set())),
            -len(forward.get(str(u.get("unit_id")), set())),
            str(u.get("path")),
            int(u.get("start_line") or 0),
        ),
    )[:40]

    graph = {
        "backend": "fallback-extractor-graph",
        "node_count": len(units),
        "edge_count": len(edges),
        "entry_node_count": len(entry_nodes),
        "reachable_depth_le_3": len(reachable_depth),
        "components": dict(components),
        "classes": dict(classes),
        "entry_nodes": [
            {
                "unit_id": u.get("unit_id"),
                "name": u.get("name"),
                "path": u.get("path"),
                "line": u.get("start_line"),
                "reasons": u.get("entry_reasons"),
            }
            for u in entry_nodes[:80]
        ],
        "central_nodes": [
            {
                "unit_id": u.get("unit_id"),
                "name": u.get("name"),
                "path": u.get("path"),
                "line": u.get("start_line"),
                "in_degree": len(reverse.get(str(u.get("unit_id")), set())),
                "out_degree": len(forward.get(str(u.get("unit_id")), set())),
                "reachable_depth": reachable_depth.get(str(u.get("unit_id"))),
            }
            for u in central
        ],
    }

    lines = [
        "# CodeGraph Context",
        "",
        "Backend: fallback extractor graph. Install `@colbymchenry/codegraph` to use its pre-indexed semantic graph.",
        "",
        "## Summary",
        "",
        f"- nodes: `{graph['node_count']}`",
        f"- edges: `{graph['edge_count']}`",
        f"- public/entry nodes: `{graph['entry_node_count']}`",
        f"- reachable within depth 3 from public entries: `{graph['reachable_depth_le_3']}`",
        "",
        "## Component Distribution",
        "",
    ]
    for name, count in components.most_common(40):
        lines.append(f"- `{name}`: {count}")
    lines.extend(["", "## Function Classes", ""])
    for name, count in classes.most_common():
        lines.append(f"- `{name}`: {count}")
    lines.extend(["", "## Entry Nodes", ""])
    for item in graph["entry_nodes"][:60]:
        reasons = ", ".join(item.get("reasons") or [])
        lines.append(f"- `{item['unit_id']}` `{item['name']}` {item['path']}:{item['line']} - {reasons}")
    lines.extend(["", "## High-Degree Nodes", ""])
    for item in graph["central_nodes"][:30]:
        lines.append(
            f"- `{item['unit_id']}` `{item['name']}` {item['path']}:{item['line']} "
            f"in={item['in_degree']} out={item['out_degree']} depth={item['reachable_depth']}"
        )
    lines.extend(
        [
            "",
            "## How To Use This Context",
            "",
            "- Use this as a project map, not as a bug oracle.",
            "- Prefer public/entry nodes and shallow reachable nodes for confirmed claims.",
            "- For deep helper findings, require caller evidence from the batch slice or a proposed probe.",
            "",
        ]
    )
    return graph, "\n".join(lines)


def codegraph_context(root: Path, out_dir: Path, task: str) -> tuple[dict, str]:
    results: list[dict] = []
    results.append(run_cmd(["codegraph", "init", "-i", str(root)], cwd=root, timeout=300))
    status = run_cmd(["codegraph", "status", str(root)], cwd=root)
    files = run_cmd(["codegraph", "files", str(root), "--format", "tree", "--max-depth", "4"], cwd=root)
    context = run_cmd(["codegraph", "context", task, "--format", "markdown", "--max-nodes", "120"], cwd=root)
    query_sys = run_cmd(["codegraph", "query", "syscall", "--limit", "40"], cwd=root)
    results.extend([status, files, context, query_sys])

    if not any(result["ok"] for result in results[1:]):
        raise RuntimeError("codegraph CLI was found but all context commands failed")

    metadata = {
        "backend": "colbymchenry/codegraph-cli",
        "init_ok": results[0]["ok"],
        "commands": [
            {
                "cmd": " ".join(result["cmd"]),
                "ok": result["ok"],
                "returncode": result["returncode"],
                "stderr_excerpt": result["stderr"][:1000],
            }
            for result in results
        ],
    }
    (out_dir / "codegraph-raw.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# CodeGraph Context",
        "",
        "Backend: `colbymchenry/codegraph` CLI.",
        "",
        "This is a bounded repository map built from the local CodeGraph index. Use it to avoid re-reading the whole repository.",
        "",
        "## Status",
        "",
        "```text",
        status["stdout"][:8000] if status["stdout"] else status["stderr"][:4000],
        "```",
        "",
        "## File Structure",
        "",
        "```text",
        files["stdout"][:12000] if files["stdout"] else files["stderr"][:4000],
        "```",
        "",
        "## Task Context",
        "",
        context["stdout"][:24000] if context["stdout"] else f"```text\n{context['stderr'][:4000]}\n```",
        "",
        "## Syscall Symbol Search",
        "",
        "```text",
        query_sys["stdout"][:10000] if query_sys["stdout"] else query_sys["stderr"][:4000],
        "```",
        "",
        "## How To Use This Context",
        "",
        "- Use CodeGraph to map architecture, entry points, symbol relationships, and impact radius.",
        "- Do not paste whole files into the model unless the graph points to a narrow target.",
        "- For a candidate bug, prefer `codegraph callers`, `codegraph callees`, or `codegraph impact` before reading broad source areas.",
        "",
    ]
    return metadata, "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--task", default=DEFAULT_TASK)
    parser.add_argument(
        "--mode",
        choices=["auto", "off", "required"],
        default="auto",
        help="auto uses codegraph when installed and falls back otherwise; required fails without codegraph",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    codegraph_bin = shutil.which("codegraph")
    if args.mode != "off" and codegraph_bin:
        try:
            meta, markdown = codegraph_context(root, out_dir, args.task)
        except Exception as exc:  # noqa: BLE001
            if args.mode == "required":
                raise
            graph, fallback_md = fallback_graph(out_dir / "units.jsonl")
            graph["codegraph_error"] = repr(exc)
            meta, markdown = graph, fallback_md
    elif args.mode == "required":
        raise SystemExit("codegraph CLI is required but was not found")
    else:
        meta, markdown = fallback_graph(out_dir / "units.jsonl")

    (out_dir / "codegraph-context.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "codegraph-context.md").write_text(markdown.rstrip() + "\n", encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
