# Stage1_v2：tg-rCore DeepSeek V4 Pro 实验总结

## 1. 结论摘要

Stage1_v2 已完成全量运行。该版本沿用 Stage1_v1 框架，但把重点放在 harness-first：增强 tg-rCore 上下文、可达性判断、反例约束、输出 schema 和 validation rubric，并使用 DeepSeek V4 Pro 直连在 Stage0 同类服务器环境跑完。

核心结论是：Stage1_v2 的误报控制明显成功，但召回不足。它把 Stage0 的 210 条 raw mismatch / 51 条真 bug / 159 条误报，收敛成 14 条 harness 声称的 runtime bug。人工复核后，14 条中有 13 条高置信真 bug，另有 1 条属于长 uptime 才触发的低价值/边界候选。因此主口径误报率为 `1 / 14 = 7.1%`；若把该低价值时间溢出也计为源码层真 bug，则误报率为 `0%`。

与 Stage0 相比，Stage1_v2 的误报率从 `75.7%` 降到 `7.1%` 或更低，precision 明显提高。但与 Stage0 的 51 条真 bug 相比，Stage1_v2 只精确重叠 9 条；即使加上同族问题，召回仍偏低。与 Stage1_v1 的 24 条 validated bug 相比，v2 的 claimed bug 数也下降到 14，未满足“真 bug 数不明显低于 v1”的理想目标。

## 2. 实验结果总览

| 指标 | Stage1_v2 结果 |
|---|---:|
| provider | `deepseek` |
| model | `deepseek-v4-pro` |
| extracted functions | 857 |
| specced functions | 857 |
| logic result JSON | 855 |
| logic `MATCH` | 422 |
| logic `MISMATCH` | 432 |
| logic `ERROR` | 1 |
| validation reports | 432 |
| harness claimed runtime bugs | 14 |
| harness confirmed | 14 |
| static findings | 28 |
| engineering issues | 0 |
| not confirmed | 317 |
| inconclusive | 96 |
| error | 5 |
| wall-clock | 47,769.90s, about 13h 16m 10s |
| estimated cost | `None` |

| 配置 | 值 |
|---|---|
| Worktree | `experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507/tg-rcore-tutorial-worktree/` |
| FM-Agent mode | Stage1_v1 框架 + v2 harness-first 适配 |
| Model route | DeepSeek direct, `deepseek/deepseek-v4-pro` |
| Runtime slot | full run 中提升到 4 |
| Validator timeout | 900s |
| Full result archive | `artifacts/fm_agent-output.tar.gz` |
| Server result archive | `server-results/stage1-v2-results.tar.gz` |

Stage1_v2 的提取覆盖率为 `857 / 897 = 95.5%`，高于 Stage0 的 `815 / 897 = 90.9%` 和 Stage1_v1 的 `736 / 897 = 82.1%`。这说明 v2 没有因为 harness 适配牺牲函数覆盖；相反，v1 中缺失的 build-script 范围被重新纳入。

## 3. Harness 声称结果和人工复核

Stage1_v2 的最终 bug 口径不是 logic `MISMATCH`，而是 validation 后的 `claimed_bug_count=14`。432 条 mismatch 中，真正被 harness 声称为 runtime/kernel bug 的只有 14 条。

| 人工复核口径 | 数量 | 说明 |
|---|---:|---|
| 高置信真 bug | 13 | 用户态输入、公开 syscall/API、panic/错误语义或明确源码不变量违背。 |
| 低价值/边界候选 | 1 | `ch5 clock_gettime` 需要约 4.7 年 uptime 才触发乘法溢出；源码上成立，但实验价值低。 |
| 明确误报 | 0-1 | 主口径把低价值候选按误报处理；宽口径把它计为源码层真 bug。 |
| 合计 claimed bug | 14 | 全部来自 `concrete_runtime_impl`，证据均为 `source_review`。 |

主口径：

```text
true_bug_count = 13
false_positive_count = 1
false_positive_rate = 1 / 14 = 7.1%
```

宽口径：

```text
true_bug_count = 14
false_positive_count = 0
false_positive_rate = 0%
```

本文后续对实验效果采用主口径，因为它更接近 Stage0 复核时对“不现实前置条件/低价值边界”的处理方式。

## 4. Function Class 和状态分布

Stage1_v2 保留了简单 function class，不再扩展复杂 bug 状态。validation 结果如下：

| function_class | confirmed | not_confirmed | inconclusive | error |
|---|---:|---:|---:|---:|
| `assignment_stub` | 0 | 15 | 0 | 0 |
| `build_script` | 0 | 40 | 16 | 1 |
| `concrete_runtime_impl` | 14 | 168 | 51 | 4 |
| `internal_helper` | 0 | 0 | 28 | 0 |
| `thin_wrapper` | 0 | 12 | 1 | 0 |
| `trait_default` | 0 | 38 | 0 | 0 |
| `user_test_program` | 0 | 44 | 0 | 0 |
| total | 14 | 317 | 96 | 5 |

这说明 v2 harness 的主要目标基本达成：

- `assignment_stub`、`trait_default`、`thin_wrapper`、`user_test_program` 没有进入 confirmed bug。
- 28 条 `internal_helper` 全部被隔离成 static finding/inconclusive，没有膨胀为 runtime bug。
- build script 重新纳入扫描，但没有像 Stage0 那样大量进入 raw confirmed。
- confirmed bug 全部落在 `concrete_runtime_impl`，符合“只把真实 runtime/API 路径升级为 bug”的目标。

## 5. Evidence Type 和 Bug Kind

| evidence_type | 数量 | 说明 |
|---|---:|---|
| `source_review` | 232 | validator 通过源码可达路径判断。 |
| `static` | 28 | 内部 helper 或静态风险，未升级为 runtime bug。 |
| `checker` | 1 | 用于排除误报，不是 confirmed bug。 |
| `none` | 171 | not_confirmed、inconclusive 或 error 的保守输出。 |

| bug_kind | 数量 |
|---|---:|
| `runtime` | 14 |
| `static` | 28 |
| `none` | 390 |

一个明显短板是：14 条 confirmed 全部是 `source_review`，没有 `qemu` 或 `checker` confirmed。v2 降低了误报，但没有把高价值 bug 转化为可复现实验确认。

## 6. 与 Stage0 的核心对照

| 指标 | Stage0 baseline | Stage1_v2 | 变化 |
|---|---:|---:|---|
| extracted functions | 815 | 857 | +42 |
| logic `MISMATCH` | 210 | 432 | +222 |
| validation reports | 192 | 432 | +240 |
| 复核真 bug / claimed true bug | 51 | 13 主口径 / 14 宽口径 | 召回下降 |
| 误报 | 159 | 1 主口径 / 0 宽口径 | 大幅下降 |
| 误报率 | 75.7% | 7.1% 主口径 / 0% 宽口径 | 大幅下降 |
| exact Stage0 true overlap | 51 | 9 | 17.6% exact recall |
| qemu/checker confirmed | 0 | 0 | 未改善 |
| manual kill / 人工补 JSON | 2 次人工 kill | 0 | 已改善 |
| error | 0 | 5 | v2 结构化暴露残余失败 |
| wall-clock | 44,193.14s | 47,769.90s | +8.1% |

Stage1_v2 的价值不在 raw mismatch 数下降。事实上，v2 的 logic mismatch 增加到 432，说明增强 harness 后模型更愿意提出潜在规格差异；真正的改进发生在 validation 层：317 条被明确降为 not_confirmed，28 条被隔离为 static finding，只有 14 条成为 bug claim。

## 7. 与 Stage1_v1 的核心对照

| 指标 | Stage1_v1 | Stage1_v2 |
|---|---:|---:|
| model | `deepseek-v4-flash` | `deepseek-v4-pro` |
| extracted functions | 736 | 857 |
| logic `MISMATCH` | 164 | 432 |
| validation reports | 164 | 432 |
| validated / claimed bugs | 24 | 14 |
| static findings | 21 | 28 |
| timeout | 1 | 0 |
| error | 13 | 5 |
| wall-clock | 62,462.41s | 47,769.90s |

v2 相比 v1 的工程稳定性更好：覆盖更全、耗时更短、error 更少、没有 timeout/manual kill。但 bug 数从 24 降到 14，precision 提升的代价是 recall 明显下降。

## 8. 成功标准评估

| 目标 | 结果 | 判断 |
|---|---|---|
| 阻塞问题不再需要人工干预 | full run 自动完成，无 manual kill，无补 JSON | 达成 |
| 不把 Stage0 51 真 bug 写死 | v2 只在 postrun audit 中使用 Stage0 对照 | 达成 |
| 误报率明显低于 Stage0 | 75.7% 降到 7.1% 或 0% | 达成 |
| 真 bug 数不明显低于 Stage1_v1 | 24 降到 14 | 未达成 |
| qemu/checker evidence 增强 | confirmed 全为 source_review | 未达成 |
| 使用性价比模型跑完 | DeepSeek V4 Pro direct 跑完，成本未记录 | 部分达成 |

Stage1_v2 是一个高 precision、低 recall 的版本。它适合作为“降噪后的候选生成器”，但还不能作为最终实验主结果，因为它漏掉了较多 Stage0 真 bug 家族，尤其是 invalid flags/sync id、wait 副作用、user pointer 完整区间等种子问题没有稳定召回。

## 9. 产物索引

| 产物 | 用途 |
|---|---|
| `stage1-v2-summary-report.md` | 本总结文档 |
| `stage1-v2-result-detailed-analysis.md` | 14 条 claimed bug、static/inconclusive/error 的详细分析 |
| `stage1-v2-vs-baseline-analysis.md` | 与 Stage0 baseline 的对照评估 |
| `artifacts/stage1-result-summary.md` | 自动 summary |
| `artifacts/postrun-audit.md` | v2 运行后待审计表 |
| `artifacts/full-run-summary.txt` | 核心计数 |
| `tg-rcore-tutorial-worktree/fm_agent/bug_validation/summary.json` | validation 结构化结果 |
| `tg-rcore-tutorial-worktree/fm_agent/fm_agent.log` | full run 主日志 |
| `server-results/stage1-v2-results.tar.gz` | 从服务器拉回的结果包 |
