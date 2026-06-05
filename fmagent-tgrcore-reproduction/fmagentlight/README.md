# FMAgentLight

FMAgentLight is the lightweight Codex FM-style pipeline used in this archive.
It does not run the original `FM-Agent/main.py` framework, but keeps the core
idea: audit the target repository at function/macro granularity, compare
caller expectations with actual behavior, merge root causes, and run a
post-audit pass on bug-like candidates.

## Contents

```text
agent/codex-fmstyle/SKILL.md
prompts/fmstyle/general_batch_prompt.md
harness/fmstyle_extract.py
harness/fmstyle_merge.py
harness/fmstyle_postaudit_prepare.py
harness/fmstyle_postaudit_merge.py
scripts/init_codex_fmstyle_run.sh
scripts/run_codex_fmstyle_batch.sh
scripts/run_codex_fmstyle_parallel.sh
scripts/run_codex_fmstyle_postaudit.sh
scripts/run_codex_fmstyle_full.sh
scripts/monitor_codex_fmstyle_run.py
```

## Run

```bash
scripts/init_codex_fmstyle_run.sh /path/to/tg-rcore-tutorial run-001 tgrcore

FMSTYLE_PARALLEL_WORKERS=4 \
FMSTYLE_CODEX_MODEL=gpt-5.5 \
FMSTYLE_CODEX_REASONING_EFFORT=high \
scripts/run_codex_fmstyle_parallel.sh repro/codex-fmstyle-tgrcore-run-001

python3 harness/fmstyle_merge.py repro/codex-fmstyle-tgrcore-run-001
python3 harness/fmstyle_postaudit_prepare.py repro/codex-fmstyle-tgrcore-run-001

FMSTYLE_POSTAUDIT_WORKERS=4 \
scripts/run_codex_fmstyle_postaudit.sh repro/codex-fmstyle-tgrcore-run-001

python3 harness/fmstyle_postaudit_merge.py repro/codex-fmstyle-tgrcore-run-001
```

The archived tgrcore R8 result is stored outside this tool directory at
`../run-artifacts/tgrcore-r8/`.

## tgrcore R8 result

- Raw function/macro units: `2042`
- Exact-body deduplicated audit units: `811`
- First-pass batches: `102`
- First-pass bug-like candidates: `135`
- Post-audit result: `91 validated_bug + 5 likely_bug`
- Manual-reviewed true bug main items: `68`
- End-to-end time: about `1h39m39s`
- Speedup over original Stage0: about `7.39x`

See `../docs/r8-tgrcore-run-report.md` and
`../docs/r8-manual-review-vs-stage0.md` for details.

