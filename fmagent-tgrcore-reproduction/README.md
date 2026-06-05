# FMAgent on tg-rCore: reproduction and lightweight optimization

这个目录整理了两组实验材料：

1. **FM-Agent 复现实验**：在 `tg-rcore-tutorial` 上复现原 FM-Agent 风格的全仓函数级 bug finding，并记录 Stage0/Stage1 的降噪过程。
2. **FMAgentLight 轻量化优化**：保留 FM-Agent 的核心审计思想，但用 Codex skill/prompt/harness 替代原重框架，降低运行时间和工程复杂度。

本目录面向公开阅读和复现实验说明，不包含 tg-rCore 完整源码、原始大日志、`.git` 目录、`target` 构建产物或本机私有路径。

## 目录结构

```text
fmagent-reproduction/
  FM-Agent/                         # 原 FM-Agent 代码快照，保留上游 Apache-2.0 license
  experiments/                      # tg-rCore 复现实验脚本和阶段报告
  reports/                          # 论文/章节相关汇总报告

fmagentlight/
  agent/codex-fmstyle/SKILL.md      # 轻量版审计口径
  harness/                          # 提取、合并、二审复核脚本
  prompts/                          # 批量审计 prompt
  scripts/                          # 初始化、并行运行、二审运行脚本

skills/os-fmstyle-bugfinder/
  SKILL.md                           # 可安装的 OS 项目 FM-style 找 bug skill
  scripts/os_fmstyle_run.sh          # “帮我找 bug”对应的一键入口
  harness/ prompts/ references/      # 随 skill 打包的上下文管理、审计和报告资源

run-artifacts/tgrcore-r8/
  summary.json
  merged-findings.jsonl
  postaudit/summary.json
  postaudit/merged-audit.jsonl

docs/
  r8-tgrcore-run-report.md
  r8-manual-review-vs-stage0.md
  tri-os-fmstyle-comparison-and-bug-taxonomy-20260511.md
```

## 核心结果

### 原 FM-Agent 复现实验

Stage0 是未加入 tg-rCore 专用语境的裸 FM-Agent baseline。

| Metric | Result |
| --- | ---: |
| Extracted functions | 815 |
| Logic mismatches | 210 |
| Raw confirmed | 169 |
| Human-audited true bugs | 51 |
| Human-audited false positives | 159 |
| False-positive rate after audit | 75.7% |
| Wall-clock | about 12h 16m 33s |
| Estimated bill cost | about USD 190 |

Stage1 系列在保持 FM-Agent 工作流的前提下加入 tg-rCore 领域语境、函数类别、验证口径和 high-risk salvage guard，目标是降低误报并保留高价值召回。相关报告在 `fmagent-reproduction/experiments/`。

### FMAgentLight 轻量化优化

FMAgentLight 不运行 `FM-Agent/main.py`，也不把 Stage0 的 51 个真 bug 作为输入。它保留全仓函数/宏粒度审计、caller expectation vs actual behavior 对比、根因去重和 post-audit 二次复核。

| Metric | Result |
| --- | ---: |
| Raw function/macro units | 2042 |
| Deduplicated audit units | 811 |
| First-pass batches | 102 |
| First-pass bug-like candidates | 135 |
| Post-audit validated bugs | 91 |
| Post-audit likely bugs | 5 |
| Manual-reviewed true bug main items | 68 |
| End-to-end wall-clock | about 1h 39m 39s |
| Speedup over Stage0 | about 7.39x |

FMAgentLight 的详细报告见 `docs/r8-tgrcore-run-report.md`。

### 可安装 skill

`skills/os-fmstyle-bugfinder/` 将当前 FMAgentLight 流程整理成可开源安装的
Codex skill。安装后，在 OS 项目根目录说“帮我找 bug”即可触发同一套
`CodeGraph + scripts + skill + prompt + harness` 流程：CodeGraph 建项目结构索引，
脚本做高风险打分、重复代码去重和上下文裁剪，生成局部 spec 片段；Finder Agent
按原 FM-Agent 的 `Spec -> 断言推理 -> 测例/Probe 构造` 链路找 mismatch，
Reviewer Agent 再做二审降噪。其中 CodeGraph 优先使用 `colbymchenry/codegraph`
的本地预索引图；未安装时回退到内置 caller/callee graph。

## 复现方式

原 FM-Agent 复现实验脚本需要本地有 `tg-rcore-tutorial` checkout：

```bash
cd fmagent-reproduction/experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507
export DEEPSEEK_API_KEY='<your-deepseek-api-key>'
bash preflight.sh
bash run-full.sh
```

FMAgentLight 可以对任意目标仓库初始化运行：

```bash
cd fmagentlight
scripts/init_codex_fmstyle_run.sh /path/to/tg-rcore-tutorial run-001 tgrcore

FMSTYLE_PARALLEL_WORKERS=4 \
FMSTYLE_CODEX_MODEL=gpt-5.5 \
FMSTYLE_CODEX_REASONING_EFFORT=high \
scripts/run_codex_fmstyle_parallel.sh repro/codex-fmstyle-tgrcore-run-001

python3 harness/fmstyle_merge.py repro/codex-fmstyle-tgrcore-run-001
python3 harness/fmstyle_postaudit_prepare.py repro/codex-fmstyle-tgrcore-run-001
FMSTYLE_POSTAUDIT_WORKERS=4 scripts/run_codex_fmstyle_postaudit.sh repro/codex-fmstyle-tgrcore-run-001
python3 harness/fmstyle_postaudit_merge.py repro/codex-fmstyle-tgrcore-run-001
```

## 开源边界

- 已包含：脚本、prompt、harness 代码、阶段报告、整理后的 JSON/JSONL 结果。
- 未包含：tg-rCore 源码树、原始全量日志、模型 API key、本机私有路径、构建产物。
- 许可证说明：见 `LICENSES.md`。其中 `FM-Agent/` 快照保留上游 Apache-2.0 license。
