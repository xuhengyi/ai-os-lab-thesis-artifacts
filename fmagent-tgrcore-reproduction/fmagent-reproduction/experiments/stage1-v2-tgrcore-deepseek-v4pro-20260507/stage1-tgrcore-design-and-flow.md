# Stage 1 v2 Harness-First Design

## Goal

Stage 1 v2 tests whether a lightly adapted FM-Agent harness plus a lower-cost model can reduce tg-rCore false positives without hard-coding Stage0's audited true bugs.

The pipeline should answer:

- how many bugs the framework claims;
- how many claimed bugs are true after audit;
- the false-positive rate;
- how that compares with Stage0 baseline.

## Harness Policy

- Keep Stage 1 v1 function classification.
- Keep statuses simple: `confirmed`, `not_confirmed`, `inconclusive`, `error`.
- Store evidence separately as `evidence_type`.
- Store category separately as `bug_kind`.
- Do not inject Stage0 true-bug IDs, paths, or exact findings into prompts.

## tg-rCore Rules

- Target is `riscv64`.
- Do not require full POSIX/Linux behavior unless local docs/tests/API types require it.
- Treat trait defaults, thin wrappers, assignment stubs, user tests, and build scripts by their actual role.
- Give high priority to user-triggerable syscall input issues: invalid fd/id/flags, incomplete user buffer/path checks, reachable panic/unwrap, and failure-path side effects.

## Output

Each validator writes:

```json
{
  "confirmation_status": "confirmed | not_confirmed | inconclusive | error",
  "is_bug": true,
  "bug_kind": "runtime | engineering | static | none",
  "evidence_type": "qemu | checker | source_review | static | none",
  "reason": "...",
  "trigger_path": "...",
  "false_positive_reason": "..."
}
```

Summary reports `claimed_bug_count = runtime + engineering`, plus static findings, inconclusive, errors, and baseline comparison fields.
