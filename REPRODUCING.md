# Reproducing The Thesis Artifacts

This repository is designed for inspection first and full reruns second. Some
experiments require a RISC-V/QEMU toolchain, an LLM API key, or external course
assets.

## Phase B: Spec To Rust OS

```bash
cd phase-b
python3 -m agent.cli init-trial trial-01
python3 -m agent.cli run-all trial-01 --mode coding --through ch8
python3 -m agent.cli run-pretest trial-01
```

For a quick source check:

```bash
cd phase-b/trial-workspaces/generated-rust-os
cargo test -p linker
cargo test -p kernel-alloc
```

## Phase C: Spec To C OS

The source tree and validation harness are included. Large binary runtime
assets and final deliverables are excluded from this source repository.

```bash
cd phase-c
python3 -m agent.cli verify-chapter ch8
```

If verification needs `runtime-assets/common/rustsbi-qemu.bin`,
`runtime-assets/fs/fs.img`, or final ELF/BIN files, rebuild them from the local
toolchain or attach them as GitHub release assets for the thesis tag.

## FM-Agent-Light

```bash
cd fmagent-tgrcore-reproduction/fmagentlight
scripts/init_codex_fmstyle_run.sh /path/to/tg-rcore-tutorial run-001 tgrcore
FMSTYLE_PARALLEL_WORKERS=4 scripts/run_codex_fmstyle_parallel.sh repro/codex-fmstyle-tgrcore-run-001
python3 harness/fmstyle_merge.py repro/codex-fmstyle-tgrcore-run-001
python3 harness/fmstyle_postaudit_prepare.py repro/codex-fmstyle-tgrcore-run-001
FMSTYLE_POSTAUDIT_WORKERS=4 scripts/run_codex_fmstyle_postaudit.sh repro/codex-fmstyle-tgrcore-run-001
python3 harness/fmstyle_postaudit_merge.py repro/codex-fmstyle-tgrcore-run-001
```

Curated thesis-facing outputs are under
`fmagent-tgrcore-reproduction/run-artifacts/` and
`fmagent-tgrcore-reproduction/docs/`.

## OS-Assistant

```bash
cd os-assistant
make setup
cp .env.example .env
make build
make run
```

Set `OPENAI_API_KEY` or `DEEPSEEK_API_KEY` in the shell or `.env`. Do not commit
private key files. The local `data/` directory is intentionally ignored and can
be rebuilt from course assets.

