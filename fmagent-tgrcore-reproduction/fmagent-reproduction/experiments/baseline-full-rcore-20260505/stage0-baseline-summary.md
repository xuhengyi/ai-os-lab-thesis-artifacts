# Stage0：完整 tg-rCore 裸 FM-Agent Baseline 总结

## 1. 结论摘要

Stage0 已完成对完整 `tg-rcore-tutorial` 的裸 FM-Agent baseline 运行：未修改 FM-Agent prompt、validator、filter 和模型配置，得到了一组可供 Stage1 对照的覆盖率、成本、耗时和原始候选结果。

本次统一后的 Stage0 结果分析不再使用旧的 `169 confirmed` 单独口径。完整复核对象是全部 `210` 条 logic `MISMATCH`：最终判定为真 bug `51` 条，误报 bug `159` 条。误报再按 4 个粗粒度原因归并，分别是原始验证未确认、生成规格过强或语义错配、候选输入违反实际不变量/前置条件、误读抽象/教学桩/非目标代码面。

因此，Stage0 的核心结论是：裸 FM-Agent 的覆盖率足够完成全仓扫描，但 raw `confirmed` 不能直接作为 validated bug 数。真正可用于 Stage1 对照的，是 51 条源码复核后的真 bug，以及 159 条误报暴露出的降噪需求。

## 2. 实验结果总览

| 指标 | 结果 |
|---|---:|
| Rust 文件数 | 243 |
| Rust LoC | 23,311 |
| strict fn/macro definitions | 897 |
| extracted functions | 815 |
| specced functions | 815 |
| logic result JSON | 815 |
| logic `MATCH` | 605 |
| logic `MISMATCH` | 210 |
| bug validation reports | 192 |
| raw `confirmed` | 169 |
| raw `not_confirmed` | 23 |
| 缺少 validation 的 `MISMATCH` | 18 |
| final `error` | 0 |
| wall-clock | 44,193.14s, about 12h 16m 33s |
| bill cost | about USD 190 |

| 配置 | 值 |
|---|---|
| Worktree | `experiments/baseline-full-rcore-20260505/tg-rcore-tutorial-worktree/` |
| FM-Agent mode | 裸跑 baseline，不做 rCore 专用适配 |
| Model | `anthropic/claude-sonnet-4.6` through OpenRouter |
| `GRANULARITY` | 40 |
| `MAX_WORKERS` | 10 |
| `OPENCODE_MAX_RETRIES` | 5 |

从 pipeline 看，FM-Agent 能在全仓规模跑完：提取覆盖率约 `815 / 897 = 90.9%`，logic mismatch 率约 `210 / 815 = 25.8%`，validator 覆盖了 `192 / 210 = 91.4%` 的 mismatch。主要问题不是覆盖率，而是裸跑缺少 tg-rCore 语境、目标路径识别和系统级验证，导致候选结果需要大量人工复核。

## 3. 统一复核结果

逐条分析详见 `stage0-result-detailed-analysis.md`。总结文档只保留统一结论。

| 最终分类 | 数量 | 说明 |
|---|---:|---|
| 真 bug | 51 | 源码复核后认为是可达或有明确 API/工程语义违背的真实问题。 |
| 误报-原始验证未确认或无有效反例 | 23 | 原始 validation 已是 `not_confirmed`，或复核时没有找到有效触发路径。 |
| 误报-生成规格过强或语义错配 | 45 | 生成 spec 把日志、错误文案、完整 POSIX 语义、测试程序意图等写成过强约束。 |
| 误报-候选输入违反实际不变量/前置条件 | 57 | 反例需要破坏 Cargo、目标架构、页表、文件系统、进程管理等实际不变量。 |
| 误报-误读抽象/教学桩/非目标代码面 | 34 | trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口被当成具体实现。 |
| 合计 | 210 | 全部 logic `MISMATCH` 均已覆盖。 |

## 4. 真 bug 结构

| 真 bug 分组 | 数量 | 代表问题 |
|---|---:|---|
| Build/tooling 工程问题 | 17 | `BASE_ADDRESS` 环境继承、`TG_USER_DIR` 快路径跳过工作区修补、workspace 子串判断、缺失 app 文件 unwrap。 |
| Kernel/runtime/syscall 问题 | 22 | 非法 fd/open flags/sync id panic、用户 buffer/path 只校验起始地址、`wait` 错误路径副作用、阻塞同步返回值、`TimeSpec::add` 边界。 |
| FS/library/API 问题 | 7 | `UserBufferIterator` 空 slice panic、`OpenFlags::read_write` 访问位语义、`Inode::create/write_at` 边界、`SignalNo::from` 截断。 |
| User program/test bug | 5 | `15matrix` 算法错误、信号测试 fork 失败处理、子进程 return 而非 exit、同步测试忽略失败。 |
| 合计 | 51 | 与详细分析中的真 bug 表一致。 |

## 5. Stage1 改进方向

| Stage0 暴露的问题 | Stage1 改进方向 | 验收指标 |
|---|---|---|
| raw `confirmed` 语义过宽 | validation summary 分级记录 `qemu/checker/human/static/not_confirmed/timeout/manual_killed` | 最终 validated bug 不再直接使用 raw confirmed 计数 |
| rCore 语境不足 | 注入 tg-rCore domain context：目标 `riscv64`、教学 TODO/stub、`wait_child = -2` sentinel、user wrapper 透传语义 | 规格/上下文类误报下降 |
| 非目标代码混入 | 在 validation 前标注 `trait_default`、`thin_wrapper`、`user_test_program`、`build_script`、`concrete_runtime_impl` | 抽象/教学桩类误报下降 |
| 缺少可达性判断 | 对内部 helper 和不可达状态增加调用链/公开 API 可达性检查 | 不变量/前置条件类误报下降 |
| 缺少系统级确认 | 优先为 invalid fd/open flags/sync id、跨页 user buffer、wait invalid pointer、blocking sync return 写 QEMU/checker 用例 | 出现非零 qemu/checker confirmed |

Stage1 成功不应表现为 raw `confirmed` 上升，而应表现为：高价值真 bug 召回稳定，159 类误报显著下降，summary 中出现清晰的 QEMU/checker/human confirmed 分桶，运行超时和人工干预可追踪。

## 6. Stage1 对照基线

| 指标 | Stage0 基线 | Stage1 期望变化 |
|---|---:|---|
| extracted functions | 815 | 保持同级覆盖，不因过滤丢失主要 runtime 实现 |
| logic `MISMATCH` | 210 | 可下降，但需保留真 bug 召回 |
| validation reports | 192 | 应随非目标代码过滤减少 |
| raw `confirmed` | 169 | 不作为成功指标 |
| 真 bug | 51 | 保持高价值召回，并尽量转化为系统级确认 |
| 误报 bug | 159 | 明显下降 |
| qemu/checker confirmed | 0 | 出现非零结果 |
| manual kill / timeout | 2 次人工 kill | 结构化记录，避免人工介入 |

## 7. Stage0 文档和产物

| 产物 | 用途 |
|---|---|
| `experiments/baseline-full-rcore-20260505/stage0-baseline-summary.md` | Stage0 统一总结文档 |
| `experiments/baseline-full-rcore-20260505/stage0-result-detailed-analysis.md` | Stage0 结果详细分析，包含 210 条逐条 bug 分析 |
| `experiments/baseline-full-rcore-20260505/artifacts/postrun-summary.txt` | 运行后的核心统计 |
| `experiments/baseline-full-rcore-20260505/artifacts/fm_agent-output.tar.gz` | FM-Agent 原始输出归档 |
| `experiments/baseline-full-rcore-20260505/artifacts/baseline-logs-and-summary.tar.gz` | 日志和 summary 归档 |
| `experiments/baseline-full-rcore-20260505/artifacts/preflight.log` | 环境和工具版本记录 |

