# Stage1_v3：高风险 Salvage Harness 计划

## 摘要

Stage1_v3 是在 Stage1_v2 上做的小幅 harness-first 加强。它保留 v2 的简单状态、
低误报纪律和 DeepSeek V4 Pro 路线，但增加一个定向的 false-negative guard：
对高风险 syscall/API/build-tooling 家族，在 validator 返回 `not_confirmed` 前做一次
同函数 salvage pass。

v3 的动机来自 Stage1_v2 跑后分析：v2 显著降低了误报率，但也漏掉了大量 Stage0
复核真 bug。根因不是模型完全没看到相关代码，而是 validator 否定原始 mismatch
理由后就停止，没有继续检查同一函数里是否存在真实、可触发的高风险 bug。

## 保持不变的部分

- 复用 Stage1_v2 框架。
- 模型仍为 DeepSeek 直连，默认 `deepseek-v4-pro`。
- 状态保持简单：`confirmed`、`not_confirmed`、`inconclusive`、`error`。
- 证据仍作为字段：`qemu`、`checker`、`source_review`、`static`、`none`。
- bug 类型仍作为字段：`runtime`、`engineering`、`static`、`none`。
- 不把 Stage0 51 个真 bug 的 ID、路径或具体结论写进 prompt。

## v3 新增内容

- validator prompt 增加 `Stage1_v3 Review Mode`。
- 通用检测器把部分函数标记为 `high_risk_salvage`。
- 对高风险函数，validator 在返回 `not_confirmed` 前必须做一次同函数和直接相关
  callee 的定向检查。
- 如果原始 mismatch 理由错误，但同一函数中存在清晰可触发的相关真 bug，
  validator 应确认修正后的 bug，而不是丢弃整条报告。

## 高风险家族

检测器基于通用 bug 家族，而不是 Stage0 ID：

- 非法 fd/id/flags 导致直接表索引或 `unwrap()`；
- 用户 buffer/path 只校验首地址，没有覆盖完整区间；
- 错误路径在返回失败前已经修改用户内存或内核状态；
- syscall、public API、checker 或普通构建输入可触发的 panic/unwrap/assert；
- fork/exec/wait/waittid/thread context 等 process/thread 语义错误；
- 普通构建路径可复现的 build-tooling 问题，包括环境变量继承、开发者 override path、
  workspace metadata、缺失输入等。

## 为什么能提高召回

Stage1_v2 对 Stage0 51 个真 bug 的精确映射：

| v2 状态 | 数量 |
|---|---:|
| confirmed | 9 |
| not_confirmed | 24 |
| inconclusive | 7 |
| MATCH / 未进入 validation | 7 |
| 已抽取但无 logic 结果 | 1 |
| 未抽取 / ID 变化 | 3 |

最大可恢复池是：

```text
not_confirmed + inconclusive = 31
```

这些候选已经进入过 mismatch/validation，因此 v3 不需要完全改变抽取或整体流程。
只要 validator 对高风险家族多做一次同函数检查，就有机会恢复相当一部分真 bug。

## 为什么不会退回 Stage0 的高误报

v3 的 salvage pass 是窄范围的：

- 只对被通用规则标记的高风险家族运行；
- 只检查同一函数和直接相关 callee；
- 必须存在用户 syscall、public API、checker、chapter test 或普通 build-tooling 触发；
- 如果触发依赖破坏 Cargo 状态、破坏私有不变量、非目标 cfg、不可现实内存规模、
  多年 uptime 或 assignment stub 完成度要求，仍保持 `not_confirmed` 或 `inconclusive`。

因此 v3 保留 v2 最重要的经验：不要让 POSIX/生产内核假设、trait default、thin wrapper、
assignment stub、user test 或 internal helper 抬高最终 bug 数。

## 真 bug 数为什么仍会小于 Stage0

Stage0 的 51 个真 bug 来自人工复核后的宽口径候选池。v3 是自动框架输出，且故意保留
低误报过滤，因此真 bug 数通常不会达到 Stage0：

- Stage0 以 75.7% 误报率换取高召回；
- v3 不使用 Stage0 答案做 prompt，不能靠记忆恢复 51 个；
- v3 不把 wrapper/stub/test/internal helper 的问题默认计入 runtime bug；
- v3 需要清晰触发路径，而 Stage0 的部分真 bug 属于更宽松的工程或教学代码问题；
- v2 中 7 个 Stage0 真 bug 没有进入 validation，仅靠 validator salvage 无法完全恢复。

v3 的合理目标不是 51/51，而是在误报率显著低于 Stage0 的条件下，把高置信真 bug
数从 v2 的 13 提升到约 24-30。

## 进一步提升路线

当前 v3 已实现第一步：validation salvage。后续如果还要提高真 bug 数，可以按以下顺序：

1. **加强 spec generation。**
   对 syscall/API 的 prompt 明确要求覆盖非法 fd/id/flags、完整用户指针区间、错误路径
   副作用和 panic 可达性，减少 `MATCH / 未进入 validation`。

2. **增加 recall audit 输出。**
   对 high-risk `not_confirmed/inconclusive` 生成单独的 recall 候选清单，不混入主 bug
   数，用来提高人工复核效率。

3. **单独恢复 build/tooling。**
   build script 不计 runtime，但普通构建路径可复现的问题应进入 `engineering`，
   这能恢复 Stage0 中大量 build/tooling 真 bug。

4. **按 bug 家族评估。**
   除 exact Stage0 ID overlap 外，增加 family-level overlap，避免低估模型发现同类变体
   的能力。

## 实现位置

- `FM-Agent/src/stage1.py`：新增通用高风险家族检测。
- `FM-Agent/src/verification.py`：在 active validation prompt 中注入
  `Stage1_v3 Review Mode`。
- `FM-Agent/md/bug_validator.md`：增加 false-negative guard。
- `FM-Agent/md/tgrcore_stage1_domain_context.md`：要求 spec generation 保留高风险
  syscall/API 输入约束，同时避免过强 POSIX 规格。
- `experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/`：复用 v2 脚本，默认
  4 个 opencode slots。

## 成功标准

- 误报率远低于 Stage0 的 75.7%，目标低于 20%。
- 高置信真 bug 数恢复到 Stage1_v1 附近或更高，目标 24-30。
- Stage0 真 bug 精确重叠明显高于 v2 的 9/51，目标至少 18/51。
- 不需要人工 kill 或人工补 JSON。
- confirmed bug 仍主要是 runtime/API/build-tooling 中有清晰触发路径的问题，而不是
  wrapper、stub、test、internal helper 噪声。
