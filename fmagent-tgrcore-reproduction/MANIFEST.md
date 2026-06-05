# Manifest

This manifest describes the curated public package.

## Original FM-Agent reproduction

- `fmagent-reproduction/FM-Agent/`
  - Source snapshot of the FM-Agent framework.
  - Excludes `.git`, `__pycache__`, and generated outputs.
- `fmagent-reproduction/experiments/baseline-full-rcore-20260505/`
  - Stage0 baseline scripts and reports.
  - Excludes raw logs, archived artifacts, target worktree, and build outputs.
- `fmagent-reproduction/experiments/stage1-*`
  - Stage1 adaptation scripts, prompts, and reports.
  - Excludes copied tg-rCore worktrees and model output artifacts.
- `fmagent-reproduction/reports/`
  - Thesis-facing and checkpoint reports.

## FMAgentLight

- `fmagentlight/agent/`
  - Codex skill defining the lightweight audit policy.
- `fmagentlight/harness/`
  - Extraction, merge, post-audit preparation, and post-audit merge tools.
- `fmagentlight/prompts/`
  - Batch audit prompt.
- `fmagentlight/scripts/`
  - Reproduction scripts for initializing and running the pipeline.
- `run-artifacts/tgrcore-r8/`
  - Curated tgrcore R8 JSON/JSONL outputs.
- `docs/`
  - Human-readable result reports.

## Excluded

- Full tg-rCore source trees.
- Raw `fm_agent.log` files.
- Generated `target/`, `artifacts/`, and copied worktree directories.
- API keys or private machine paths.

