# Stage 1 v2 tg-rCore Harness-First Experiment

This experiment keeps the Stage 1 v1 framework and strengthens the model harness instead of adding many new categories.

Core changes:

- Provider/model defaults to DeepSeek direct `deepseek-v4-pro`.
- Status stays simple: `confirmed`, `not_confirmed`, `inconclusive`, `error`.
- Evidence is a separate field: `qemu`, `checker`, `source_review`, `static`, `none`.
- Bug kind is a separate field: `runtime`, `engineering`, `static`, `none`.
- Stage0's 51 true bugs are not used as runtime filters or prompt examples. They are only used after the run to audit true bugs and false positives.

## Run

```bash
cd <repo>
export DEEPSEEK_API_KEY='<your-deepseek-api-key>'

bash experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507/run-small.sh
bash experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507/preflight.sh
bash experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507/run-full.sh
```

The scripts also work from the local checkout. The intended full run environment is the Stage0 AutoDL-style server path above so the result is comparable with the baseline.

## Evaluation

Baseline audit numbers:

- Stage0 mismatch: `210`
- Stage0 true bugs: `51`
- Stage0 false positives: `159`
- Stage0 false-positive rate: `75.7%`

Postrun evaluation should report:

- harness claimed bug count;
- manually or semi-automatically audited true bug count;
- false-positive count and rate;
- overlap with Stage0 true bug families, only as analysis.
