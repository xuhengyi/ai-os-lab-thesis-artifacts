# OS Review Rubric

Use this rubric for operating-system and teaching-OS repositories.

## High-Value Bug Families

- build and loader: stale generated assets, workspace detection, linker layout,
  boot stack alignment, QEMU/runtime asset mismatch
- syscall/API/ABI: wrong argument register, invalid pointer handling, unsafe
  wrapper contract, return value sentinel leakage, unchecked syscall numbers
- user memory: only first address checked, cross-page object writes, missing
  user/writable permission checks, C string scans without bounds
- file/fd/pipe: invalid fd panic, wrong open flag semantics, missing rollback,
  fd lifetime leaks, pipe close/zero-length/capacity edge cases
- process/thread: fork state copy, wait error side effects, exec cleanup,
  thread-shared address-space metadata
- scheduler/sync: yield that does not reschedule, timer reset semantics,
  unchecked mutex/semaphore ids, lost wakeups, condvar without queue state
- signal/trap: sigreturn return-value overwrite, pending signal delivery,
  signal number truncation, handler/mask cleanup on exec
- VM/page table: missing bounds, stale TLB assumptions, PTE flag masking,
  mapper off-by-one, OOM paths that panic
- tests/oracles: test accepts failed child, missing exit status check, test path
  contradicts intended syscall semantics

## Evidence Grades

- `validated_bug`: public entry, test, build path, API contract, or source
  invariant proves the mismatch in the current repository.
- `likely_bug`: high-confidence root cause but needs a probe or stronger oracle.
- `static_only`: real source risk without a demonstrated public trigger.
- `weak_oracle`: depends on Linux/POSIX or external semantics not clearly
  required by this teaching OS.
- `duplicate`: same root cause as another finding.
- `not_bug`: contradicted by source, test, chapter boundary, or teaching stub.

## Teaching-OS Rules

- Keep exercise/TODO gaps separate from framework or implementation bugs.
- Respect chapter boundaries, but do not ignore bugs in public code for a chapter
  when tests or wrappers can reach them.
- Treat base-test passing as limited evidence. It does not prove negative paths,
  resource exhaustion, signal/exec cleanup, or cross-page memory safety.
