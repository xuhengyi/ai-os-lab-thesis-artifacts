# Stage 1 tg-rCore Adaptation Simplified Experiment

## 目标

本目录用于记录 Stage 1 简化实验方案：在 Stage 0 完整裸跑 baseline 的基础上，只做必要的 tg-rCore 适配，选用一款主力低成本模型 DeepSeek `deepseek-v4-flash`，先跑一轮小测试，验证有效后直接全仓运行改进实验。

Stage 1 不追求多模型横向评测，也不以 raw `confirmed` 数量作为成功指标。核心目标是：

- 保留 B1-B12 高价值候选召回。
- 降低 Stage 0 中 107 个虚报/低价值确认。
- 让最终 summary 出现非零 `qemu-confirmed`、`checker-confirmed` 或 `human-confirmed`。
- 将 timeout、manual kill、probe type、命令、耗时、exit code 结构化记录。

## 对照基线

| 指标 | Stage 0 基线 | Stage 1 目标 |
|---|---:|---|
| extracted functions | 815 | 保持同级覆盖，不因过滤丢失主要 runtime 实现 |
| logic `MISMATCH` | 210 | 可下降，但必须保留 B1-B12 召回 |
| validation reports | 192 | 随非目标代码过滤减少 |
| raw `confirmed` | 169 | 不作为成功指标 |
| 真实候选 | 28 | 保留高价值候选并转化为系统级确认 |
| 真实工程问题 | 34 | 单独分桶，不进入 kernel/runtime bug 统计 |
| 虚报/低价值确认 | 107 | 明显下降 |
| qemu/checker confirmed | 0 | 出现非零结果，或明确记录阻塞原因 |
| manual kill / timeout | 2 次人工 kill | 结构化记录，避免人工介入 |

## 简化流程

1. 框架适配：加入 tg-rCore domain context、函数分类、validator 分级和结构化 summary。
2. 小测试：只验证 B3、B4、B6 以及 10-20 个 Stage 0 虚报样本。
3. 全仓实验：小测试通过后，直接对完整 `tg-rcore-tutorial-worktree` 运行 Stage 1 改进版。

详细设计见 [stage1-tgrcore-design-and-flow.md](stage1-tgrcore-design-and-flow.md)。

## 推荐目录结构

```text
experiments/stage1-tgrcore-adaptation-20260506/
  README.md
  stage1-tgrcore-design-and-flow.md
  stage1-env.sh
  prepare-worktree.sh
  preflight.sh
  run-small.sh
  run-full.sh
  summarize.sh
  bin/opencode
  tools/
  artifacts/
    preflight.log
    provider-preflight.json
    small-test-summary.md
    full-run-summary.txt
    fm-agent-console.log
    fm_agent-output.tar.gz
    stage1-result-summary.md
  tg-rcore-tutorial-worktree/
```

`tg-rcore-tutorial-worktree/` 由 `prepare-worktree.sh` 从 `tg-rcore-tutorial/` 复制生成，排除 `.git/`、`target/`、`fm_agent/`。`opencode.json` 由 `stage1-env.sh` 写入 worktree，只引用 `{env:DEEPSEEK_API_KEY}`，不会记录实际 key。

## 运行入口

```bash
# 只跑低成本分类/summary 小门禁，不调用 LLM。
bash experiments/stage1-tgrcore-adaptation-20260506/run-small.sh

# 依赖、worktree、Python 静态检查、DeepSeek SDK/OpenCode 并发门禁。
bash experiments/stage1-tgrcore-adaptation-20260506/preflight.sh

# 通过 preflight 后启动全仓 Stage 1。
bash experiments/stage1-tgrcore-adaptation-20260506/run-full.sh

# 对已有 fm_agent 输出重建报告。
bash experiments/stage1-tgrcore-adaptation-20260506/summarize.sh
```

默认 provider 是 DeepSeek 直连：

```text
FMAGENT_LLM_PROVIDER=deepseek
FMAGENT_LLM_MODEL=deepseek-v4-flash
FMAGENT_LLM_BASE_URL=https://api.deepseek.com
FMAGENT_LLM_API_KEY_ENV=DEEPSEEK_API_KEY
FMAGENT_OPENCODE_MODEL=deepseek/deepseek-v4-flash
```

公开版脚本只从环境变量读取 `DEEPSEEK_API_KEY`；脚本日志只打印 `api_key=set|unset`，不记录实际 key。

## 参考

- Stage 0 summary: `experiments/baseline-full-rcore-20260505/stage0-baseline-summary.md`
- Stage 0 bug/change notes: `experiments/baseline-full-rcore-20260505/stage0-bug-and-change-summary.md`
- DeepSeek API docs: https://api-docs.deepseek.com/quick_start/pricing
- OpenCode custom providers: https://opencode.ai/docs/providers
