# OS FM-Style Bug Finder Skill

This is an installable Codex skill for CodeGraph-guided FM-Agent-style bug
discovery on operating-system projects.

It packages the same lightweight pipeline used by FMAgentLight:

- bounded CodeGraph project context
- OS repository profiling
- Rust/C/ASM function and macro extraction
- exact-body deduplication with alias preservation
- deterministic script risk scoring and context trimming
- risk-ranked local spec fragment generation
- Finder Agent `Spec -> assertion reasoning -> probe construction`
- Reviewer Agent post-audit
- root-cause-oriented final report

The skill does not run the original `FM-Agent/main.py` framework and does not
use historical bug lists as prompt input.

The main context-management improvement is CodeGraph integration. If the
`codegraph` CLI from `colbymchenry/codegraph` is installed, the skill runs
`codegraph init -i` and uses bounded `context/query/files` output before any
model reasoning. Scripts then score high-risk units, dedupe, trim context, and
emit spec fragments. If CodeGraph is not installed, the skill falls back to its
bundled extractor graph, but that should be treated as weaker evidence.

## Install

Copy this directory into your Codex skills directory, for example:

```bash
mkdir -p "$CODEX_HOME/skills"
cp -R os-fmstyle-bugfinder "$CODEX_HOME/skills/"
```

Then open an OS-style repository and ask:

```text
帮我找 bug
```

## Direct Run

From this skill directory:

```bash
bash scripts/os_fmstyle_run.sh /path/to/os-repo
```

Cheap indexing smoke test:

```bash
FMSTYLE_MAX_UNITS=20 bash scripts/os_fmstyle_run.sh --index-only /path/to/os-repo
```

## Requirements

- `python3`
- `bash`
- `rsync`
- `codex` CLI for full Finder/Reviewer agent runs
- optional: `codegraph` CLI for stronger pre-indexed code graph context

The `--index-only` path does not require the `codex` CLI.

Install CodeGraph first for the intended backend:

```bash
# macOS / Linux, from the official docs
curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh

# or with Node.js
npx @colbymchenry/codegraph
npm i -g @colbymchenry/codegraph
```

Control graph behavior with:

```bash
FMSTYLE_CODEGRAPH_MODE=auto      # default: use codegraph if present, else fallback
FMSTYLE_CODEGRAPH_MODE=required  # fail if codegraph is missing
FMSTYLE_CODEGRAPH_MODE=off       # force bundled fallback graph
```

## Output

Runs are written under `repro/` by default:

```text
repro/codex-fmstyle-<target>-<run-id>/
  run.json
  logs/
  workspace/<target>/codex_fmstyle/final_report.md
  workspace/<target>/codex_fmstyle/codegraph-context.md
  workspace/<target>/codex_fmstyle/risk-index.jsonl
  workspace/<target>/codex_fmstyle/spec-fragments.jsonl
```

Set `FMSTYLE_RUN_ROOT=/some/path` to place runs elsewhere.

## Scope

This is a semantic audit tool, not a formal proof system. It is designed to
produce high-value bug candidates and evidence grades. For strongest claims,
add QEMU/user-level probes or repository tests for selected findings.
