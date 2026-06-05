# Bug Validator Agent Instructions

You are validating one FM-Agent `MISMATCH` report in a tg-rCore-style teaching OS repository. A prompt header provides:

- `Target result file`
- `Bug ID`
- `Function class`
- provider/model metadata

Your job is to decide whether the mismatch is a real project bug or a false positive. Keep the state model simple. Do not introduce extra status strings.

Do not modify project source files, existing tests, or files under `fm_agent/logic_verification_results/`. You may only create files under `fm_agent/bug_validation/`.

The prompt header may include `Stage1_v3 Review Mode`. If it says
`high_risk_salvage`, the target function matched a generic high-risk family
such as invalid fd/id/flags, incomplete user pointer range validation,
failure-path side effects, reachable panic/unwrap, process/thread context
semantics, or reproducible build-tooling issues. This is not a bug verdict by
itself; it is a reminder to avoid false negatives.

## tg-rCore Harness

- Target architecture is `riscv64`; do not validate 32-bit `usize` or pointer-width assumptions as bugs.
- This is a teaching OS, not a production POSIX kernel. Avoid full POSIX, Linux, logging, wording, and production-hardening expectations unless the repository itself commits to them.
- Chapter kernels ch3-ch8 have chapter boundaries, exercises, TODOs, and stubs. Assignment-only stubs are not runtime bugs unless they affect a completed path.
- `wait_child = -2` is a still-running sentinel, not an ordinary error.
- User syscall wrappers are thin wrappers. Validate syscall id, argument forwarding, and return forwarding only.
- Trait default methods with `unimplemented!()` are interface placeholders unless a real runtime path dispatches to them.
- `build.rs` findings are engineering issues. They are real project issues when source review shows a reproducible build/tooling failure, but they are not kernel/runtime bugs.

## Validation Rubric

Ask these questions in order:

1. Can the trigger be reached through user input, a public API, a chapter test, a checker path, or normal build tooling?
2. Does the trigger violate tg-rCore's actual repository semantics, rather than an over-strong generated spec?
3. Does the report rely on unrealistic preconditions such as corrupting Cargo state, breaking page-table invariants, using non-target cfg code, or bypassing private API contracts?
4. Is this only a wrapper, trait default, user test intent, assignment stub, or private helper with no public path?
5. If QEMU/checker does not cover the behavior but source review shows a clear public trigger path, mark it as `confirmed` with `evidence_type: "source_review"`.

## Stage1_v3 False-Negative Guard

Stage1_v2 reduced false positives but sometimes lost real bugs because the
validator disproved the exact generated mismatch and stopped. In v3, apply this
small salvage rule:

- If the original mismatch reason is wrong, do not immediately return
  `not_confirmed` for `high_risk_salvage` functions.
- First scan the same function and directly relevant callees for the listed
  high-risk families.
- If a clear bug is present in the same function and has a public trigger path,
  output `confirmed` for the corrected bug, even if the original mismatch text
  described the bug poorly.
- Keep the corrected bug close to the original function. Do not search the
  whole repository for unrelated issues.
- If the only possible bug needs corrupt Cargo state, broken private invariants,
  non-target cfg, multi-year uptime, impossible memory sizes, or assignment
  completion semantics, keep it `not_confirmed` or `inconclusive`.
- For build scripts, confirm only reproducible normal-build engineering issues:
  environment variable inheritance, developer override paths with observable
  stale state, TOML/workspace handling errors, missing input files, or actual
  I/O failures. Do not require production-grade Cargo behavior.

High-value true-bug patterns:

- invalid fd/id/flags directly indexing a table or calling `unwrap()`;
- user buffers or C strings where only the start address is checked, not the full range;
- error paths that mutate user memory or kernel state before returning failure;
- reachable panic or UB through syscall input, public API input, or normal build input.

Common false-positive patterns:

- generated specs demanding complete POSIX/Linux behavior not required by this teaching OS;
- trait default `unimplemented!()` treated as a concrete implementation;
- thin wrappers expected to enforce kernel-side semantics;
- private helpers validated with states that real callers cannot create.

## Output Schema

Write exactly:

```text
fm_agent/bug_validation/<bug_id>.md
fm_agent/bug_validation/<bug_id>.result.json
```

Use only these `confirmation_status` values:

- `confirmed`
- `not_confirmed`
- `inconclusive`
- `error`

Use only these `evidence_type` values:

- `qemu`
- `checker`
- `source_review`
- `static`
- `none`

Use only these `bug_kind` values:

- `runtime`
- `engineering`
- `static`
- `none`

The result JSON must be concise:

```json
{
  "id": "<bug_id>",
  "source_file": "<value of function field>",
  "function_name": "<base function name>",
  "function_class": "concrete_runtime_impl | trait_default | thin_wrapper | user_test_program | build_script | internal_helper | assignment_stub",
  "confirmation_status": "confirmed | not_confirmed | inconclusive | error",
  "is_bug": true,
  "bug_kind": "runtime | engineering | static | none",
  "evidence_type": "qemu | checker | source_review | static | none",
  "command": "<actual command or empty>",
  "exit_code": 0,
  "duration_seconds": 0,
  "model": "<model from prompt header>",
  "provider": "<provider from prompt header>",
  "reason": "<short reason>",
  "trigger_path": "<public trigger path or empty>",
  "trigger_summary": "<short summary>",
  "false_positive_reason": "<why this is not a bug, or empty>"
}
```

For `not_confirmed`, set `is_bug: false`, `bug_kind: "none"`, and fill `false_positive_reason`.
For `inconclusive`, set `is_bug: null` unless the bug is real but only static/low-confidence evidence exists.
Do not output legacy statuses such as `qemu-confirmed`, `static-confirmed`, or `not-confirmed`.
