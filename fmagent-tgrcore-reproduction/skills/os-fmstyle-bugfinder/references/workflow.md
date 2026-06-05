# Workflow

The skill implements this pipeline:

```text
CodeGraph index/context
  -> script risk scoring, dedupe, context trimming
  -> risk-ranked local spec fragments
  -> Finder Agent: Spec -> assertion reasoning -> probe construction
  -> merge by root cause
  -> Reviewer Agent post-audit
  -> final report
```

## Preprocessor

Inputs:

- CodeGraph index/context
- extracted Rust/C/ASM units
- project profile
- public behavior surface

Outputs:

- `risk-index.jsonl`
- `spec-fragments.jsonl`
- `spec-batches/*.md`

The preprocessor is deterministic by default. It handles high-risk scoring,
role tagging, exact-body dedupe consumption, and context trimming. The model is
used later only to supplement uncertain spec details and reason about behavior.

## Finder Agent

Input: one `spec-batches/batch-*.md` file plus bounded project context.

For each spec fragment:

1. Refine the local Spec from repository-local callers, tests, wrappers, ABI,
   and teaching boundaries.
2. State assertions or invariants that should hold.
3. Compare those assertions with actual implementation behavior.
4. Propose the smallest user/QEMU/build probe that could confirm the mismatch.
5. Classify the row as `confirmed_bug`, `plausible_bug`, `static_finding`,
   `spec_gap`, `test_gap`, `not_bug`, or `inconclusive`.

## Reviewer Agent

Input: merged bug-like candidates plus matched source context and graph context.

Output statuses:

- `validated_bug`
- `likely_bug`
- `static_only`
- `weak_oracle`
- `duplicate`
- `not_bug`

The Reviewer should not inherit Finder chat history. It sees structured rows
and source evidence only.
