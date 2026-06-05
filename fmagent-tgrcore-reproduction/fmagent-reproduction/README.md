# FM-Agent tg-rCore reproduction

This directory contains the original FM-Agent reproduction materials for
`tg-rcore-tutorial`.

## Contents

- `FM-Agent/`: source snapshot of the FM-Agent framework used for the
  reproduction, excluding `.git` and Python cache files.
- `experiments/baseline-full-rcore-20260505/`: Stage0 baseline scripts and
  reports.
- `experiments/stage1-tgrcore-adaptation-20260506/`: first tg-rCore-aware
  adaptation.
- `experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507/`: harness-first
  Stage1 v2 run.
- `experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/`: Stage1 v3
  high-risk salvage design.
- `reports/`: related thesis and checkpoint reports.

## Result summary

Stage0 completed a full tg-rCore baseline run with the unmodified FM-Agent
style pipeline. Its main value is a high-recall candidate pool:

- 815 extracted functions.
- 210 logic mismatches.
- 169 raw confirmed reports.
- 51 human-audited true bugs.
- 159 human-audited false positives.
- About 12h16m33s wall-clock.

Stage1 reduces the raw-confirmed noise by adding tg-rCore context, function
classification, validation evidence fields, and targeted high-risk review. It
is meant to make the FM-Agent result easier to trust and audit, not to inflate
the raw confirmed count.

## Notes

The public package keeps only scripts and reports. It does not include the
large generated `artifacts/` directories or copied tg-rCore worktrees.

