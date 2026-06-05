# Context Management

The skill separates deterministic context construction from model judgment.

## Deterministic Context

Scripts create:

- `project-profile.json/md`: language mix, OS markers, likely build/test
  entries, and subsystem hints.
- `units.jsonl`: deduplicated function/macro/ASM-label audit units.
- `codegraph-context.json/md`: bounded project graph context. Prefer
  `colbymchenry/codegraph` output when available; otherwise use the fallback
  extractor graph.
- `risk-index.jsonl`: deterministic script risk scores. The model does not own
  primary risk scoring.
- `spec-fragments.jsonl` and `spec-batches/*.md`: deduped, risk-ranked local
  spec fragments for Finder.
- `public-surface.md`: repository-local reports, tests, syscall constants, and
  dispatch hints.
- `batches/*.md`: bounded Finder Agent prompts.
- `postaudit/batches/*.md`: bounded Reviewer Agent prompts for bug-like rows.

These files are stable enough to inspect, diff, archive, or rerun.

## Finder Context

Finder batches should include only:

- project profile
- CodeGraph context summary
- current repository public surface
- overview
- the current risk-ranked spec fragment batch
- direct caller/callee slice
- output schema

Finder should follow `Spec -> assertion reasoning -> probe construction`.
It may supplement ambiguous role/spec details, but should not redo full-project
risk scoring.

## Reviewer Context

Reviewer batches should include only:

- one set of merged bug-like candidates
- matched source snippets
- CodeGraph context summary
- public behavior excerpt
- entry/reachability evidence
- classification rubric

Reviewer should reduce noise and identify duplicates, static-only risks, weak
oracles, and likely bugs needing probes.

## CodeGraph Usage

Use CodeGraph to solve FM-Agent's original context-length problem:

- Install from the official docs with `curl -fsSL https://raw.githubusercontent.com/colbymchenry/codegraph/main/install.sh | sh`
  or `npm i -g @colbymchenry/codegraph`.
- Initialize with `codegraph init -i`; the skill does this automatically.
- Treat `codegraph context` as the project map. It should answer where the
  relevant subsystem lives before any broad source reading.
- Use `codegraph query`, `callers`, `callees`, and `impact` when a symbol needs
  more reachability evidence.
- Keep Finder prompts batch-bounded: graph summary plus a small slice beats
  full-file dumps.
- For OS correctness, CodeGraph reachability is supporting evidence, not the
  final oracle. The bug still needs caller expectation, actual behavior, and a
  mismatch.

## Anti-Patterns

- Do not pass historical bug answer tables into Finder or Reviewer prompts.
- Do not share a long free-form chat history between the two stages.
- Do not replace CodeGraph with "read all files"; that recreates the context
  saturation problem FM-Agent was designed to avoid.
- Do not count copied chapter variants as independent root causes.
- Do not promote private helper edge cases to validated bugs without public
  reachability or a clear repository-local API contract.
