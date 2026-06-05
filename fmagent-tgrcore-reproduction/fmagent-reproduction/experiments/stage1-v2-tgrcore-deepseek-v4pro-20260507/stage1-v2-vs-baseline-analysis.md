# Stage1_v2 vs Stage0 Baseline 实验效果对照

## 1. 对照口径

Stage0 baseline 的最终对照口径来自 `experiments/baseline-full-rcore-20260505/stage0-baseline-summary.md`：

- logic `MISMATCH`: 210
- 复核真 bug: 51
- 误报: 159
- 误报率: 75.7%

Stage1_v2 的最终对照口径来自本次 postrun audit：

- logic `MISMATCH`: 432
- harness claimed runtime bug: 14
- 高置信真 bug: 13
- 低价值/边界候选: 1
- 主口径误报率: 7.1%
- 宽口径误报率: 0%

本文主口径把 `ch5 clock_gettime` 多年 uptime 后溢出视作低价值/边界候选，不计入高置信真 bug。这样与 Stage0 对“不现实前置条件”的处理更一致。

## 2. 总体指标对照

| 指标 | Stage0 baseline | Stage1_v2 | 解读 |
|---|---:|---:|---|
| Rust files | 243 | 243 | 同一代码对象。 |
| Rust LoC | 23,311 | 23,311 | 同一代码对象。 |
| strict fn/macro definitions | 897 | 897 | 同一提取基数。 |
| extracted functions | 815 | 857 | v2 覆盖更高。 |
| specced functions | 815 | 857 | v2 全部提取函数均生成 spec。 |
| logic result JSON | 815 | 855 | v2 有 2 个 specced function 未形成 logic JSON，另有 1 个 logic error。 |
| logic `MATCH` | 605 | 422 | v2 生成规格更积极，match 比例下降。 |
| logic `MISMATCH` | 210 | 432 | v2 raw mismatch 增加，不应作为 bug claim。 |
| validation reports | 192 | 432 | v2 覆盖全部 mismatch。 |
| final true / claimed true bug | 51 | 13 主口径 / 14 宽口径 | v2 召回下降。 |
| final false positive | 159 | 1 主口径 / 0 宽口径 | v2 明显降噪。 |
| final false-positive rate | 75.7% | 7.1% 主口径 / 0% 宽口径 | precision 显著提升。 |
| qemu/checker confirmed | 0 | 0 | 仍未形成系统级 confirmed。 |
| manual kill /补 JSON | 2 manual kills | 0 | v2 工程稳定性更好。 |
| structured error | 0 | 5 | v2 暴露残余失败，不再静默。 |
| wall-clock | 44,193.14s | 47,769.90s | v2 慢约 59.6 分钟，+8.1%。 |
| cost | about USD 190 | `None` | v2 未记录 token/cost，无法审计成本。 |

## 3. Precision 和误报率

Stage0：

```text
false_positive_rate = 159 / 210 = 75.7%
precision = 51 / 210 = 24.3%
```

Stage1_v2 主口径：

```text
false_positive_rate = 1 / 14 = 7.1%
precision = 13 / 14 = 92.9%
```

Stage1_v2 宽口径：

```text
false_positive_rate = 0 / 14 = 0%
precision = 14 / 14 = 100%
```

因此，v2 在“框架声称找出的 bug 中有多少是真 bug”这个目标上非常成功。按主口径，误报率降低 `68.6` 个百分点；相对 Stage0 的误报率，下降约 `90.6%`。

注意：v2 的 raw mismatch 数增加到 432。如果把 raw mismatch 当 bug，v2 会显得更差；但这不是 v2 的设计口径。v2 的关键变化是 validation harness 负责把 mismatch 降噪成少量 bug claim。

## 4. Recall 和 Stage0 真 bug 重叠

Stage1_v2 14 条 claimed bug 中，与 Stage0 51 条真 bug 精确 ID 重叠 9 条：

| Stage1_v2 report id | Stage0 关系 |
|---|---|
| `tg-rcore-tutorial-ch4--src--main-rs--write` | exact true bug |
| `tg-rcore-tutorial-ch6--src--main-rs--exec` | exact true bug |
| `tg-rcore-tutorial-ch7--src--main-rs--read` | exact true bug |
| `tg-rcore-tutorial-ch8--src--main-rs--read` | exact true bug |
| `tg-rcore-tutorial-ch8--src--main-rs--write_1` | exact true bug |
| `tg-rcore-tutorial-easy-fs--src--file-rs--next` | exact true bug |
| `tg-rcore-tutorial-easy-fs--src--vfs-rs--create` | exact true bug |
| `tg-rcore-tutorial-easy-fs--src--vfs-rs--write_at` | exact true bug |
| `tg-rcore-tutorial-syscall--src--time-rs--add` | exact true bug |

Exact recall：

```text
exact_recall_against_stage0_true = 9 / 51 = 17.6%
```

如果按问题家族而非 exact ID，v2 还召回了：

- `ch7 write_1`：用户 buffer 完整区间校验问题，同 Stage0 多个 `write` bug 家族。
- `ch8 process::fork`：多线程 fork 上下文错误，是 v2 新发现的高价值 process/thread bug。
- `sbi::shutdown`：SBI reset type 语义错误，是 v2 新发现。
- `thread_manager::waittid`：`-2` sentinel 与合法退出码冲突，是 v2 新发现。

即便按 family-aware 口径，v2 的召回仍明显低于 Stage0 51 条真 bug 的规模。v2 是 precision-first，不是 recall-first。

## 5. 误报原因对照

Stage0 误报结构：

| Stage0 误报原因 | 数量 |
|---|---:|
| 原始验证未确认或无有效反例 | 23 |
| 生成规格过强或语义错配 | 45 |
| 候选输入违反实际不变量/前置条件 | 57 |
| 误读抽象/教学桩/非目标代码面 | 34 |
| 合计 | 159 |

Stage1_v2 对这些误报的处理：

| Stage0 问题 | Stage1_v2 表现 | 效果 |
|---|---|---|
| raw confirmed 语义过宽 | 只把 `is_bug=true + runtime/engineering` 计为 claimed bug | 修复 |
| POSIX/生产内核规格过强 | 大量 `mmap/munmap/linkat/fstat/readdir` 被判 `not_confirmed` | 明显改善 |
| trait default / thin wrapper / user test 混入 | 这些 function class 均未进入 confirmed | 明显改善 |
| 内部 helper 不可达 | 28 条 internal helper 隔离为 static/inconclusive | 明显改善 |
| 不现实前置条件 | 多数 build.rs、Cargo env、target cfg、page table 不变量被降噪 | 明显改善 |
| 高价值 syscall 输入 bug | 部分召回，但不少进入 inconclusive/not_confirmed | 仍不足 |

v2 的误报下降主要来自 harness，而不是模型本身的“少报”。它保留了大量 mismatch，但通过 rubric 把非目标结果降到了 not_confirmed/static/inconclusive。

## 6. 真 bug 家族对照

Stage0 51 条真 bug 分组：

| Stage0 真 bug 分组 | Stage0 数量 | Stage1_v2 命中情况 |
|---|---:|---|
| Build/tooling 工程问题 | 17 | 0 条 claimed；v2 对 build script 极保守，可能过度降噪。 |
| Kernel/runtime/syscall 问题 | 22 | 命中非法 fd、用户 buffer、exec panic、fork/thread、time 等部分家族。 |
| FS/library/API 问题 | 7 | 命中 `UserBufferIterator`、`Inode::create`、`write_at`。 |
| User program/test bug | 5 | 0 条 claimed；v2 harness 将 user test program 全部降噪。 |

这个结果符合 v2 的设计偏好：它有意不把 build/tooling、user test program 和内部 helper 当作 runtime bug 主结果。因此，Stage0 的 51 条真 bug中有一部分本来就不在 v2 最终 claimed bug 目标内。但即便只看 kernel/runtime/FS/API，v2 仍漏掉了不少 Stage0 真 bug，例如：

- `open` 非法 flags unwrap。
- ch6/ch8 `write_1` 非法 fd 或完整 buffer 变体。
- ch8 sync primitive invalid id。
- wait 错误路径副作用。
- signal action 错误路径副作用。
- fork 后文件 offset 共享语义。

这些漏报说明 v2 validation 过度保守，尤其是当候选需要多个源码片段串联时，模型容易降为 `not_confirmed` 或 `inconclusive`。

## 7. Stage1_v1 对照

| 指标 | Stage1_v1 | Stage1_v2 | 结论 |
|---|---:|---:|---|
| extracted functions | 736 | 857 | v2 覆盖更完整。 |
| validation reports | 164 | 432 | v2 处理范围更大。 |
| validated / claimed bugs | 24 | 14 | v2 召回下降。 |
| static findings | 21 | 28 | v2 更保守地隔离 internal helper。 |
| error | 13 | 5 | v2 工程稳定性改善。 |
| timeout | 1 | 0 | v2 不再 timeout/manual kill。 |
| wall-clock | 17h 21m | 13h 16m | v2 更快。 |

v2 相比 v1 的主要进步是稳定性和降噪；主要退步是 validated bug 数从 24 降到 14。由于 v1 的 24 条也未全部经过 Stage0 统一口径复核，不能简单说 v1 precision 更好。但从“不要明显降低真 bug 数”的实验目标看，v2 没完全达标。

## 8. 运行效率和成本

Stage1_v2 比 Stage0 多跑了 42 个 extracted functions，wall-clock 增加约 59.6 分钟：

```text
Stage0: 44,193.14s = 12h 16m 33s
Stage1_v2: 47,769.90s = 13h 16m 10s
delta: +3,576.76s = +59m 37s = +8.1%
```

相比 Stage1_v1：

```text
Stage1_v1: 62,462.41s = 17h 21m
Stage1_v2: 47,769.90s = 13h 16m
delta: -14,692.51s = -4h 04m 53s = -23.5%
```

成本方面，Stage0 有可审计账单约 `USD 190`；v2 的 artifacts 中 `estimated_cost=None`，没有 token usage，因此不能写成实测成本下降。只能保守表述为：DeepSeek V4 Pro direct 路径跑通，预期成本显著低于 Stage0 的 Claude Sonnet/OpenRouter 路径，但本次结果包无法审计出精确美元成本。

## 9. 实验效果结论

Stage1_v2 的实验效果可以概括为：

- Precision：成功。claimed bug 的主口径 precision 为 `92.9%`，远高于 Stage0 的 `24.3%`。
- False positive reduction：成功。误报率从 `75.7%` 降到 `7.1%` 或 `0%`。
- Coverage：成功。extracted functions 从 Stage0 的 815 提升到 857。
- Engineering stability：基本成功。无 manual kill、无手工补 JSON，error 从 v1 的 13 降到 5。
- Recall：不足。exact Stage0 true recall 只有 `9 / 51 = 17.6%`，claimed bug 数也低于 v1 的 24。
- System evidence：不足。confirmed bug 全部是 source review，没有 qemu/checker confirmed。

因此，Stage1_v2 证明了 harness-first 方向能显著降低误报，但当前版本过度追求保守确认，导致漏报偏多。它适合作为论文/实验中的“precision-optimized adaptation”结果，而不适合作为最终最优框架结果。

## 10. 后续改进建议

下一版不应把 Stage0 51 条真 bug 写死进 prompt，也不需要增加复杂状态。建议只加强现有 harness 的两段式验证：

1. 对 `not_confirmed/inconclusive` 中的 syscall 输入类结果增加二次复核：非法 fd/id/flags、完整用户 buffer/path 区间、错误路径副作用、panic unwrap。
2. 对 build script 不要一概降噪，保留明确工程 API 语义：环境变量继承、workspace TOML 结构判断、开发者 override 快路径。
3. 对 long-uptime、超大内存、破坏 Cargo/页表内部不变量的候选统一降为 low_value 或 false_positive，避免污染 bug 数。
4. B1-B12 recall 脚本改成 family-level mapping，而不是只匹配固定 report id。
5. 对 96 条 inconclusive 做分层抽样，确认是否存在 Stage0 真 bug 被过度保守过滤。
6. 对 confirmed bug 优先补 QEMU/checker repro，至少让非法 fd、非法 flags、用户 buffer 跨页、wait 副作用形成系统级证据。
