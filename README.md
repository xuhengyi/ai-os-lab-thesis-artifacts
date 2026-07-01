# AI OS Lab Thesis Artifacts

This repository is the curated artifact package for the undergraduate thesis
"AI-assisted programming for operating systems labs". It collects the core
implementation and reproduction materials used by the thesis, while excluding
private credentials, local databases, raw model logs, build outputs, and large
binary artifacts.

## Artifact Index

| Directory | Thesis role | Contents |
| --- | --- | --- |
| `phase-b/` | Rust-based OS generation experiment | Spec-to-Rust workflow, agent harness, crate specs, oracle tests, and generated Rust workspace source. |
| `phase-c/` | C-based OS generation experiment | Spec-to-C workflow, C chapter kernels, validation CLI, user test sources, and lightweight runtime manifests. |
| `fmagent-tgrcore-reproduction/` | FM-Agent-Light validation experiment | FM-Agent reproduction notes, lightweight audit harness, prompts, skill package, and curated tg-rCore audit results. |
| `os-assistant/` | Course RAG assistant | FastAPI service, retrieval/generation pipeline, student and instructor UI, evaluation configs, and tests. |

The original local workspace also contained thesis drafts, signed documents,
temporary build products, raw logs, vector databases, API-key files, and copied
third-party worktrees. Those files are intentionally not included here.

## How To Read This Package

Start from the directory that matches the thesis chapter you want to inspect:

- Chapters 4-5: read `phase-b/README.md` and `phase-c/README.md`.
- Chapter 6: read `fmagent-tgrcore-reproduction/README.md`.
- Chapter 7: read `os-assistant/README.md`.

For a compact reproduction checklist, see `REPRODUCING.md`.

## June Report Verification

For the June technical report, use `docs/june-report-verification.md` as the
entry point. It maps each public claim to the corresponding directory, command,
test, or API surface in this repository.

Recommended verification order:

1. Read `os-assistant/README.md` for the final student-product scope.
2. Run the minimal public checks in `docs/june-report-verification.md`.
3. Use `REPRODUCING.md` for full reruns that require external assets or API
   keys.

## Publication Boundary

Included:

- Source code, prompts, specs, scripts, tests, and curated result summaries.
- Lightweight JSON/JSONL result artifacts needed to inspect thesis claims.
- Documentation explaining omitted data and how to regenerate it.

Excluded:

- `.env` files, API keys, private reference notes, and local machine paths.
- `data/`, Chroma indexes, SQLite session stores, logs, recordings, and cache files.
- Raw FM-Agent logs and copied target worktrees.
- `phase-c` ELF/BIN deliverables and runtime disk images; regenerate them locally or publish them through a release asset if needed.

## Licenses

This is a multi-project artifact bundle. Subprojects keep their own license and
third-party notices. See `LICENSES.md` before reusing code across directories.
