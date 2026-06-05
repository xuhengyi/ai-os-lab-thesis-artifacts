# Stage1_v3 结果预估与召回分析

## 说明

本文不是 Stage1_v3 的实际运行结果，而是基于 Stage1_v2 产物和 Stage0
人工复核结论做出的预估。Stage0 的 51 个真 bug 只用于跑后评估，不写入
v3 的 prompt、规则或过滤条件。

## v2 对 Stage0 真 bug 的覆盖情况

Stage1_v2 对 Stage0 复核出的 51 个真 bug 的精确映射如下：

| v2 状态 | 数量 |
|---|---:|
| confirmed | 9 |
| not_confirmed | 24 |
| inconclusive | 7 |
| MATCH / 未进入 validation | 7 |
| 已抽取但无 logic 结果 | 1 |
| 未抽取 / ID 变化 | 3 |
| 合计 | 51 |

按 bug 类型看：

| Stage0 真 bug 类型 | v2 精确确认 | v2 漏掉或过滤 | 合计 |
|---|---:|---:|---:|
| build/tooling | 0 | 17 | 17 |
| kernel/runtime | 5 | 14 | 19 |
| library/API | 4 | 6 | 10 |
| user program/test | 0 | 5 | 5 |

这个分布说明 v2 的主要问题不是“完全看不到这些函数”，而是 validation
阶段过于保守。很多报告已经进入了 mismatch/validation，但 validator 在否定
原始 mismatch 理由后直接给了 `not_confirmed` 或 `inconclusive`，没有继续检查
同一函数里的高风险真 bug 模式。

## 为什么真 bug 数远小于 Stage0

Stage0 的 51 个真 bug 是从 210 个 mismatch 中人工复核出来的结果。它的优点是
召回高，缺点是误报非常高：159 个误报，误报率 75.7%。Stage1_v2/v3 的目标不是
复刻 Stage0 的“宽口径 raw mismatch”，而是在更低误报率下得到可复核、可解释的
bug 数。

真 bug 数明显低于 Stage0，主要有六个原因：

1. **统计口径更严格。**
   Stage0 先保留大量 raw confirmed，再由人工从中挑出真 bug。Stage1_v2/v3
   在框架内就过滤 wrapper、trait default、assignment stub、user test program、
   internal helper 等噪声，因此不会自然达到 Stage0 的宽口径数量。

2. **v2 为了降误报过度收紧。**
   v2 成功把误报率从 75.7% 降到约 7.1%，但代价是把很多“原始理由错、同函数
   仍有真 bug”的报告也过滤掉。例如非法 fd、非法 flags、错误路径副作用等。

3. **build/tooling 类 bug 被保守处理。**
   Stage0 的 51 个真 bug 中有 17 个 build/tooling 或工程问题。v2 经常把这类
   报告视为 Cargo/环境假设问题而不给 confirmed，导致这一类几乎全部漏掉。

4. **没有使用 Stage0 真 bug ID 做提示。**
   这是有意设计。v3 不能把 51 个真 bug 写死进流程，因此只能通过通用 harness
   提升召回，而不是通过答案泄漏恢复数量。

5. **部分 Stage0 真 bug 没有形成 v2 mismatch。**
   有 7 个 Stage0 真 bug 在 v2 是 `MATCH / 未进入 validation`，这类问题只靠
   validation salvage 无法恢复，需要加强 spec generation，让规格先把高风险输入
   写出来。

6. **部分 Stage0 真 bug 属于实验是否计数的边界。**
   user program/test、assignment stub、内部 helper 等是否算入“框架声称找到的 bug”
   会直接影响数量。v3 仍然偏向统计 runtime/API/build-tooling 中有清晰触发路径的
   bug，而不是把所有教学代码问题都算作内核 bug。

## v3 可恢复池

v3 最现实的恢复目标是 v2 的 `not_confirmed + inconclusive`：

```text
24 + 7 = 31 个候选
```

这些候选已经在 v2 中进入 mismatch/validation，因此 v3 的 prompt 和 harness
变化可以直接影响它们。

较难恢复的部分：

- `MATCH / 未进入 validation`：需要 spec generation 变得更敏感，v3 可能恢复少量，
  但不稳定。
- `未抽取 / ID 变化`：需要改抽取或 ID 映射，不是 v3 当前重点。
- `user program/test`：除非实验明确把用户测试程序 bug 计入最终 bug 数，否则仍会被过滤。

## v3 如何提高真 bug 判别数量

v3 的提升策略是“窄范围召回”，不是回到 Stage0 的宽松确认：

1. **增加 high-risk salvage pass。**
   当函数涉及非法 fd/id/flags、用户 buffer/path 区间、错误路径副作用、reachable
   unwrap/panic、process/thread 语义或 build tooling 时，validator 在返回
   `not_confirmed` 前必须做一次同函数复查。

2. **允许修正原始 mismatch 理由。**
   如果原始 mismatch 理由是错的，但同一函数中存在清晰可触发的同类真 bug，
   v3 允许确认“修正后的 bug”，而不是把整条报告丢掉。

3. **加强 spec generation 的高风险输入约束。**
   对 syscall/API 函数，规格应保留非法 fd/id/flags、完整用户指针区间、错误路径
   副作用、panic 可达性等 caller-visible 约束。这样可以减少 `MATCH / 未进入
   validation` 的漏召。

4. **恢复 build/tooling 的工程问题通道。**
   build.rs 或构建辅助脚本不算 runtime bug，但如果普通构建输入、环境变量、workspace
   metadata、缺失 app 输入等能稳定触发，应计为 `engineering`。

5. **保持反误报约束。**
   v3 仍然拒绝完整 POSIX 过强规格、生产内核假设、trait default、thin wrapper
   承担内核语义、assignment stub 完成度要求、内部不变量破坏、非目标 cfg、破坏 Cargo
   状态等误报来源。

6. **跑后用 Stage0 做评估，不用 Stage0 做提示。**
   Stage0 的 51 个真 bug 只用于统计 exact overlap 和 family-level overlap。
   这样可以衡量召回提升，同时避免把 benchmark 答案写死。

## 预期主结果

| 指标 | Stage1_v2 实际 | Stage1_v3 预期 |
|---|---:|---:|
| 框架声称 bug 数 | 14 | 28-36 |
| 高置信真 bug 数 | 13 | 24-30 |
| 误报 / 低价值确认 | 1 | 3-7 |
| 误报率 | 7.1% | 10%-20% |
| Stage0 真 bug 精确重叠 | 9 | 18-24 |
| Stage0 真 bug 家族级重叠 | 约 13-15 | 24-31 |
| static findings | 28 | 25-40 |
| inconclusive | 96 | 60-85 |
| error | 5 | 3-6 |

这个结果的核心取舍是：v3 会接受比 v2 略高的误报率，以换取明显更高的真 bug
召回；但误报率仍应显著低于 Stage0 的 75.7%。

## 三种情景预估

| 情景 | 声称 bug | 真 bug | 误报 | 误报率 | Stage0 精确重叠 |
|---|---:|---:|---:|---:|---:|
| 保守 | 24 | 20 | 4 | 16.7% | 15 |
| 预期 | 32 | 27 | 5 | 15.6% | 21 |
| 乐观 | 40 | 34 | 6 | 15.0% | 26 |

最合理的预期是中间情景：

- v2 已经有 13 个高置信真 bug；
- v3 预计能从 31 个 `not_confirmed / inconclusive` 候选中恢复 10-14 个；
- salvage 会放宽 v2 的早期拒绝，因此可能新增 3-6 个误报或低价值确认。

## 最可能恢复的 bug 家族

| 家族 | v2 漏召模式 | v3 预期效果 |
|---|---|---|
| invalid fd | validator 否定 `file.read()` 或 wrapper 类错误后，漏掉 `fd_table[fd]` 直接索引。 | 恢复 ch6/ch7/ch8 read/write 类变体。 |
| invalid flags | validator 把非法 flags 视为教学 OS 不要求处理。 | 恢复用户可控 `OpenFlags::from_bits(...).unwrap()` panic。 |
| user buffer/path range | 部分 write/path 报告变成 inconclusive 或 not_confirmed。 | 恢复只校验首地址但后续构造完整 slice/path 的路径。 |
| error-path side effects | validator 只关注 POSIX/atomicity 是否过强，漏掉失败前已经修改状态或用户内存。 | 恢复 wait/sigaction 类副作用。 |
| sync id / blocking return | v2 经常把简化同步语义视为教学 OS 合理简化。 | 只在清楚存在 list indexing、unwrap 或用户可见卡死返回时恢复。 |
| build/tooling | v2 经常把 Cargo/build script 报告视为环境假设。 | 恢复普通构建路径可复现的 env、override path、workspace、缺失输入问题。 |
| process/thread context | v2 已确认少数 fork/context bug。 | 继续扩大 exec/thread/waittid 语义类召回。 |

## 不太可能恢复的部分

- assignment stub 的“未完成 POSIX 语义”。
- 用户测试程序算法 bug，除非实验明确把 user program/test 纳入最终 bug 数。
- 没有 public syscall/API/checker/build 触发路径的内部 helper 问题。
- v2 已经判定为 `MATCH` 且没有进入 validation 的问题。

## 风险

v3 的主要风险是过度 salvage：模型可能把生产内核里合理的问题也确认为 tg-rCore
bug。当前 harness 用以下条件约束这一点：

- 必须有用户 syscall 触发；
- 或 public API 触发；
- 或 checker/chapter test 触发；
- 或普通 build-tooling 触发。

如果触发依赖破坏 Cargo、破坏页表内部不变量、非目标 cfg、不可现实内存规模、
多年 uptime、或要求 assignment stub 完成全部 POSIX 语义，仍应保持
`not_confirmed` 或 `inconclusive`。

## 成功标准

v3 可视为成功，如果满足：

- 误报率低于 20%；
- 高置信真 bug 至少达到 24 个，接近或超过 Stage1_v1；
- Stage0 真 bug 精确重叠至少达到 18/51；
- 不再需要人工 kill 或人工补 JSON；
- wrapper、stub、test、internal helper 噪声没有重新进入 runtime bug 计数。
