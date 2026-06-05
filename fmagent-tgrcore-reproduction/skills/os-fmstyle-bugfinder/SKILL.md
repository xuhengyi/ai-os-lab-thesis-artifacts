---
name: os-fmstyle-bugfinder
description: Use this skill whenever the user asks to find bugs, audit correctness, review semantic defects, or run FM-Agent-style analysis on an operating-system, kernel, runtime, syscall, filesystem, scheduler, VM, signal, thread, or teaching-OS repository. If the user says only "帮我找 bug", "find bugs", or "审计这个 OS 项目" while the current directory is a code repository, use this skill and run the bundled scripts.
---

# OS FM-Style Bug Finder

Run a CodeGraph-guided, FM-Agent-style bug-finding pipeline for OS projects.
The workflow is:

```text
CodeGraph index/context
  -> script risk scoring, dedupe, context trimming
  -> risk-ranked local spec fragments
  -> Finder Agent: Spec -> assertion reasoning -> probe construction
  -> Reviewer Agent post-audit
  -> final report
```

It does not call the original `FM-Agent/main.py` framework and does not use
historical bug lists as prompt input.

## Default Action

When triggered and the user did not ask only for a plan, resolve `SKILL_DIR` to
the directory containing this file and run:

```bash
bash "$SKILL_DIR/scripts/os_fmstyle_run.sh" "$PWD"
```

For a cheap no-model smoke test:

```bash
FMSTYLE_MAX_UNITS=20 bash "$SKILL_DIR/scripts/os_fmstyle_run.sh" --index-only "$PWD"
```

## CodeGraph

Prefer installing `colbymchenry/codegraph` before full runs:

```bash
curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh
# or
npm i -g @colbymchenry/codegraph
```

The script runs `codegraph init -i` automatically when `codegraph` is available.
Use:

```bash
FMSTYLE_CODEGRAPH_MODE=auto      # default: use codegraph if present, else fallback
FMSTYLE_CODEGRAPH_MODE=required  # fail if codegraph is missing
FMSTYLE_CODEGRAPH_MODE=off       # force bundled fallback graph
```

Read `references/codegraph-setup.md` only when installation, CLI behavior, or
fallback semantics matter.

## Output Contract

Each run writes a self-contained directory with:

```text
run.json
workspace/<target>/codex_fmstyle/
  codegraph-context.md
  risk-index.jsonl
  spec-fragments.jsonl
  spec-batches/
  merged-findings.jsonl
  postaudit/merged-audit.jsonl
  final_report.md
```

Summarize the run directory, final report path, Finder candidate counts,
Reviewer status counts, top validated/likely findings, and whether dynamic
probes were actually run.

## Evidence Rules

- Treat risk scores and CodeGraph reachability as prioritization evidence, not
  bug proof.
- Finder must follow `Spec -> assertion reasoning -> probe construction`.
- Reviewer must classify reachability, duplicates, teaching stubs, weak oracles,
  and evidence strength.
- Do not count exercise/TODO stubs as implementation bugs.
- Do not claim formal verification; this is semantic audit plus evidence
  grading.

For full pipeline details, read `references/workflow.md`. For OS-specific
classification rules, read `references/os-review-rubric.md`. For context
handoff principles, read `references/context-management.md`.
