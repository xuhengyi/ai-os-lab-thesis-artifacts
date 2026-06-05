# Stage0 -> Stage1_v1 -> Stage1_v2 -> Stage1_v3 演进分析

## 目的

本文记录四轮实验分别改了什么、为什么改，以及当前最新版本 Stage1_v3
相对 Stage0 baseline 的核心变化。重点关注两个问题：

- 如何在保持低误报的同时提高真 bug 判别数量；
- 为什么最新版本的真 bug 数不会也不应该简单等于 Stage0 的 51。

## Stage0 Baseline

Stage0 是在 `tg-rcore-tutorial` 上运行的原始 FM-Agent baseline，没有 tg-rCore
专用 prompt、函数类别过滤或严格 validation 口径。

| 指标 | Stage0 |
|---|---:|
| extracted functions | 815 |
| logic `MISMATCH` | 210 |
| raw validation reports | 192 |
| raw `confirmed` | 169 |
| 人工复核真 bug | 51 |
| 人工复核误报 | 159 |
| 误报率 | 75.7% |
| wall-clock | 44,193.14s |

Stage0 的优点是召回高。它把大量潜在问题都留下来，人工复核后能从 210 个
mismatch 里找出 51 个真 bug。

Stage0 的缺点是精度很低：

- raw `confirmed` 不能作为真实 bug 数；
- 大量误报来自 POSIX/生产内核过强规格；
- trait default、thin wrapper、assignment stub、user test、build script、
  internal helper 混在一起；
- validation 没有严格要求用户 syscall、public API、checker 或普通构建触发路径。

因此 Stage0 适合作为“高召回候选池”，但不适合作为最终自动化结果。

## Stage1_v1

Stage1_v1 引入 tg-rCore 适配和函数类别感知 validation，模型使用 DeepSeek V4
Flash 直连。

| 指标 | Stage1_v1 |
|---|---:|
| extracted functions | 736 |
| logic `MISMATCH` | 164 |
| validation reports | 164 |
| validated bugs | 24 |
| static findings | 21 |
| error | 13 |
| timeout | 1 |
| wall-clock | 62,462.41s |

主要改动：

- 增加函数类别：
  `concrete_runtime_impl`、`trait_default`、`thin_wrapper`、
  `user_test_program`、`build_script`、`internal_helper`、`assignment_stub`。
- 把 runtime validated bug 和 static finding 分开。
- 不再把 raw `confirmed` 当作最终 bug 数。
- 增加 tg-rCore 领域上下文。

为什么这样改：

- Stage0 的 raw confirmed 混入了太多非目标表面；
- 框架需要避免把 wrapper、trait default、测试程序、stub、内部 helper 直接算作
  内核 bug。

v1 的问题：

- build script 被实际排除，丢掉 79 个函数和大量 build/tooling 工程问题；
- 运行时间比 Stage0 更长；
- error/timeout 较多；
- QEMU/checker 层面的确认仍然较弱。

v1 的定位是第一次把“框架统计口径”从 Stage0 的宽松候选池收紧。

## Stage1_v2

Stage1_v2 沿用 v1 框架，但把重点从“增加分类”转向“加强模型 harness”。模型改为
DeepSeek V4 Pro，并复用 Stage0 风格服务器环境运行。

| 指标 | Stage1_v2 |
|---|---:|
| extracted functions | 857 |
| logic `MISMATCH` | 432 |
| validation reports | 432 |
| claimed runtime bugs | 14 |
| 跑后高置信真 bug | 13 |
| 低价值 / 边界候选 | 1 |
| 主口径误报率 | 7.1% |
| static findings | 28 |
| inconclusive | 96 |
| error | 5 |
| wall-clock | 47,769.90s |

主要改动：

- 恢复 build-script 覆盖；
- 状态保持简单：`confirmed`、`not_confirmed`、`inconclusive`、`error`；
- `evidence_type` 和 `bug_kind` 作为字段记录，不扩展状态；
- 加强 tg-rCore harness：
  riscv64、教学 OS 章节边界、TODO/stub 语义、trait default、thin wrapper、
  build.rs 语义、syscall 输入类 bug。

为什么这样改：

- 用户明确要求不要增加太复杂的 bug 状态；
- Stage0 误报率过高，需要先把 precision 打下来；
- v1 排除了 build script 且错误率偏高。

v2 的改进：

- 误报率从 Stage0 的 75.7% 降到约 7.1%；
- 不再需要人工 kill 或人工补 JSON；
- 函数覆盖增加到 857；
- trait default、wrapper、stub、test、internal helper 不再污染 runtime bug 计数。

v2 的失败：

- 高置信真 bug 从 v1 的 24 降到 13；
- 与 Stage0 51 个真 bug 的精确重叠只有 9/51 = 17.6%；
- 许多 Stage0 真 bug 被判成 `not_confirmed` 或 `inconclusive`；
- confirmed 主要来自 source review，缺少 QEMU/checker 确认。

根因：

v2 对 false positive 的矫正过强。validator 经常只判断“原始 mismatch 理由是否成立”。
一旦发现原始理由错了，就直接 `not_confirmed`，没有继续检查同一函数里是否存在
真正高风险、可触发的 bug。

典型例子：

- `ch6 open`：v2 否定了错误的 pointer-offset claim，但漏掉非法 flags
  `OpenFlags::from_bits(...).unwrap()`。
- `ch6 read`：v2 否定了错误的 `file.read()` 返回值 claim，但漏掉非法 fd
  `fd_table[fd]`。
- `ch7 sigaction`：v2 否定了过强的 atomic memory access claim，但漏掉失败路径副作用。
- build-script 报告经常被当作 Cargo/环境假设处理，即使 Stage0 认为其中一部分是
  可复现工程问题。

## Stage1_v3

Stage1_v3 是在 v2 上做的小幅、定向加强。它不新增复杂状态体系，而是增加一个
high-risk salvage guard，用来恢复 v2 过度过滤掉的真 bug。

主要改动：

- validator prompt 增加 `Stage1_v3 Review Mode`；
- 增加通用高风险家族检测：
  invalid fd/id/flags、user buffer/path range、error-path side effect、
  reachable panic/unwrap、process/thread context、build-tooling；
- 对被标记的函数，validator 在返回 `not_confirmed` 前必须做一次同函数 salvage；
- 如果原始 mismatch 理由错误，但同一函数里存在清晰可触发的相关真 bug，
  validator 可以确认修正后的 bug；
- 继续禁止把 Stage0 51 个真 bug 的 ID、路径或具体结论写入 prompt。

为什么这样改：

- v2 已经证明误报可以显著压低；
- 当前瓶颈变成高价值 syscall/API/build-tooling 家族的 false negative；
- 窄范围 salvage 可以提高召回，同时避免回到 Stage0 的 raw confirmed 噪声。

v3 的定位：

- 不是追求 Stage0 的 51 个真 bug 全量召回；
- 而是在误报率仍远低于 Stage0 的前提下，把真 bug 数恢复到 Stage1_v1 或更高水平；
- 尤其关注 v2 已经进入 validation 但被过度拒绝的 31 个候选。

## Stage0 与 Stage1_v3 的重点对比

| 维度 | Stage0 | Stage1_v3 预期 |
|---|---|---|
| 目标 | 高召回候选池 | 低误报、可复核自动结果 |
| 精度 | 低，raw confirmed 污染严重 | 高，但比 v2 略放宽 |
| 召回 | 高 | 中等，明显高于 v2 |
| 误报 | 159/210 | 预计 3-7 个 |
| 误报率 | 75.7% | 预计 10%-20% |
| 真 bug 数 | 人工复核 51 | 预计高置信 24-30 |
| Stage0 精确重叠 | 51 by definition | 预计 18-24 |
| build/tooling | 宽松进入候选池 | 仅普通构建路径可触发时计 engineering |
| wrapper/stub/test/helper 噪声 | 高 | 继续过滤 |
| 人工干预 | 需要人工复核和修补 | 预期无需人工 kill/补 JSON |

## 为什么 v3 真 bug 数仍会小于 Stage0

这不是单纯能力下降，而是统计口径不同：

- Stage0 的 51 是人工从 210 个 mismatch 中挑出的结果，不是自动框架直接给出的
  高置信输出；
- Stage0 接受大量宽松候选，所以召回高但误报也高；
- v3 会在框架内提前过滤 wrapper、stub、test、internal helper 和过强 POSIX 规格；
- v3 不使用 Stage0 真 bug 答案做提示，因此只能通过通用模式恢复；
- v3 只统计有清晰触发路径的 runtime/API/build-tooling bug，不把所有教学代码问题都
  计入 runtime bug。

如果实验目标是“尽可能接近 Stage0 的 51”，必须接受更高误报率，或者增加第二阶段
recall-oriented audit。但如果目标是“自动框架声称发现了多少 bug，其中多少是真的”，
v3 当前口径更合理。

## 后续提升方向

在不写死 Stage0 51 个真 bug 的前提下，可以继续提升召回：

1. **加强 spec generation 的高风险输入模板。**
   让规格阶段主动覆盖非法 fd/id/flags、完整用户指针区间、错误路径副作用和 panic
   可达性，减少 `MATCH / 未进入 validation`。

2. **增加二阶段 validation。**
   第一阶段保持 v3 低误报；第二阶段只对 high-risk `not_confirmed/inconclusive`
   做 recall audit，并单独统计，不混入主结果。

3. **恢复 build/tooling 工程问题。**
   给 build.rs 单独 rubric：普通构建输入可触发、环境变量继承、workspace metadata、
   缺失输入、开发者 override path 等可计为 `engineering`。

4. **区分 exact overlap 与 family-level overlap。**
   模型可能找到同一家族的不同变体，不能只用精确 ID 重叠评估能力。

5. **可选增加 recall-mode 指标。**
   如果论文/报告需要展示上限，可以保留主口径和 recall-mode 两套统计：
   主口径强调低误报，recall-mode 展示候选池能覆盖多少真 bug 家族。
