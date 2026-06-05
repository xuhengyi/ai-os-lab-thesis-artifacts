========================================================
STAGE 1 TG-RCORE VALIDATION CONTEXT
========================================================

This repository is a teaching operating system targeting riscv64. These rules
override generic production-kernel or POSIX assumptions when generating specs
and validating mismatches.

Target and scope:
- Target architecture is riscv64. Do not generate or validate bugs that require
  a 32-bit usize or 32-bit pointer-width target.
- The chapter kernels ch3-ch8 have chapter boundaries, exercise goals, TODOs,
  and stubs. Assignment-completion issues are assignment-scope findings unless
  they affect a completed runtime path.
- Do not generate full POSIX/Linux/production-kernel specs unless the local
  README, exercise, test, checker, or API type actually requires that behavior.
- Stage 1 v3 asks whether FM-Agent can keep the Stage1_v2 false-positive
  reduction while recovering high-value true bugs that v2 over-filtered. Do not
  optimize for a high raw confirmed count; optimize for precise, reachable bug
  claims.

Known tg-rCore semantics:
- wait_child returning -2 means the child is still running. It is a sentinel,
  not an ordinary error code.
- User syscall wrappers are thin wrappers. Their main contract is syscall id,
  argument forwarding, and return-value forwarding. Kernel semantics belong to
  the concrete kernel-side syscall implementation.
- Trait default methods containing unimplemented!() are interface placeholders.
  They are not concrete runtime paths unless a real implementation dispatches
  to them in the tested chapter.
- build.rs and helper build scripts are engineering issues. They must not be
  counted as kernel/runtime bugs.
- QEMU, chapter test.sh, and tg-rcore-tutorial-checker are system-level
  validation entries. Source review, local probes, and scripts that do not run
  the OS are static evidence only.

Function classes used before validation:
- concrete_runtime_impl: chapter kernel/runtime/library code on a real path.
- trait_default: trait default method or unimplemented!() interface placeholder.
- thin_wrapper: user syscall wrapper forwarding through ecall/syscallN.
- user_test_program: tg-rcore-tutorial-user/src/bin program.
- build_script: build.rs or build helper code.
- internal_helper: helper relying on private invariants with no proven public path.
- assignment_stub: TODO/stub/exercise placeholder.

Validation policy:
- concrete_runtime_impl enters active validation first.
- thin_wrapper only validates pass-through semantics.
- build_script enters engineering issue statistics when normal build inputs can
  trigger the report; it is not counted as a kernel/runtime bug.
- trait_default, user_test_program, and assignment_stub do not enter the
  kernel/runtime bug count.
- internal_helper can only become a validated bug when a public syscall,
  checker, or chapter-test path reaches the reported statements.

Harness-first bug generation guidance:
- High-priority runtime bug families include invalid fd/id/flags, direct table
  indexing or unwrap on user-controlled values, user buffer/path range checks
  that validate only the start address, and failure paths that mutate state
  before returning an error.
- For high-risk syscall/API functions, generate specs that preserve simple
  teaching-OS semantics but still require robust handling of user-controlled
  fd/id/flags, full user pointer ranges, reachable unwrap/panic paths, and
  visible failure-path side effects.
- If one generated mismatch reason is false, validation should not discard the
  whole function until it checks the same high-risk family in the same function.
  This is a salvage pass, not a broad search for unrelated bugs.
- A report can be a real bug even when the bundled checker does not cover it,
  if source review shows a clear syscall, public API, or normal build path.
- A report is likely a false positive if it depends on impossible private
  invariants, corrupt workspace state, non-target cfg branches, or expecting a
  wrapper/test/stub to enforce semantics owned elsewhere.
