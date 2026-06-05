# Codex FM-Style tgrcore 全量函数粒度审计结果

时间：2026-05-11  
对象：`tgrcore` 裸仓库源码审计  
口径：不沿用原 `FM-Agent/main.py` 框架；不把原 51 个真 bug 作为输入；但保留 FM-Agent 的全仓范围、函数/宏粒度、候选发现、根因去重和二次复核流程。

## 结论

本轮 R8 已完成全量运行。它不是 R7 LightBug 那种主动压缩范围的轻量化路线，而是更接近原 FM-Agent 的“全仓函数级扫描”路线，只是把重框架替换成 Codex + skill/prompt + harness。

最终结果：

| 指标 | 数量 |
|---|---:|
| 原始函数/宏单元 | 2042 |
| 按相同函数体去重后的审计单元 | 811 |
| Codex 审计批次 | 102 |
| 完成批次 | 102 |
| 一审 bug-like 候选 | 135 |
| 二审复核条目 | 135 |
| validated_bug | 91 |
| likely_bug | 5 |
| static_only | 17 |
| weak_oracle | 3 |
| duplicate | 18 |
| not_bug | 1 |

按“高置信可报告”口径，当前可报告 `91` 个 validated bug，另有 `5` 个 likely bug。`static_only` 和 `weak_oracle` 不直接并入强结论，适合后续用 QEMU/user probe 或教学语义确认。

## 运行方式

本轮保留了 FM-Agent 的核心思想：

1. 以函数/宏为基本审计单元；
2. 每个单元要求说明 caller expectation、actual behavior、mismatch 和验证口径；
3. 发现候选后按 root cause 去重；
4. 对 bug-like 候选再做 post-audit 复核；
5. 历史 51-bug 结果只在本轮冻结后用于性能数量级对照，不作为提示词或候选输入。

本轮没有沿用的部分：

- 不运行 `FM-Agent/main.py`；
- 不使用 FM-Agent 的阶段状态机、phases/spec/validation 目录结构；
- 不把原 FM-Agent 的 51 个真 bug 或 mismatch 列表写入 prompt；
- 不把 R7 的 known findings 作为 R8 输入。

使用的资产：

- `agent/codex-fmstyle/SKILL.md`
- `prompts/fmstyle/tgrcore_batch_prompt.md`
- `harness/fmstyle_extract.py`
- `harness/fmstyle_merge.py`
- `harness/fmstyle_postaudit_prepare.py`
- `harness/fmstyle_postaudit_merge.py`
- `scripts/init_codex_fmstyle_tgrcore_run.sh`
- `scripts/run_codex_fmstyle_batch.sh`
- `scripts/run_codex_fmstyle_parallel.sh`
- `scripts/run_codex_fmstyle_postaudit.sh`
- `scripts/monitor_codex_fmstyle_run.py`

正式运行目录：

- `repro/codex-fmstyle-tgrcore-fmstyle-full-dedup-20260511`

关键产物：

- `workspace/tgrcore/codex_fmstyle/manifest.json`
- `workspace/tgrcore/codex_fmstyle/units.jsonl`
- `workspace/tgrcore/codex_fmstyle/merged-findings.jsonl`
- `workspace/tgrcore/codex_fmstyle/summary.json`
- `workspace/tgrcore/codex_fmstyle/postaudit/merged-audit.jsonl`
- `workspace/tgrcore/codex_fmstyle/postaudit/summary.json`

## 覆盖范围

提取器扫描整个复制出来的 `tgrcore` 工作区，只排除 `.git`、构建产物、已有 agent 产物和本轮输出目录。覆盖范围包括：

- ch1-ch8 内核/runtime 代码；
- build scripts；
- support libraries；
- syscall wrappers；
- user programs；
- tests 和教学用例。

去重只按完全相同的函数/宏正文做 exact dedupe，同一个根因在不同章节的拷贝实现仍会通过 alias 信息保留上下文。因此，本轮不是只找某几类 bug，也不是只挑高风险模块，而是保留了 FM-Agent 风格的全量函数级覆盖。

## 一审统计

一审运行参数：

- model：`gpt-5.5`
- reasoning effort：`high`
- 并发：`4`
- batch size：`8`
- batch count：`102`

一审合并结果：

| status | 数量 |
|---|---:|
| confirmed_bug | 102 |
| plausible_bug | 12 |
| static_finding | 21 |
| spec_gap | 12 |
| test_gap | 7 |
| not_bug | 545 |

一审 bug-like 候选共 `135` 条，按主审计单元分类为：

| class | 数量 |
|---|---:|
| build_script | 7 |
| support_library | 94 |
| syscall_wrapper | 13 |
| user_program | 21 |

这里的 class 是主审计单元分类；由于章节之间存在大量相同正文拷贝，部分根因的 alias 会跨 kernel/runtime、support library、wrapper 或 user program。

## 二审复核

post-audit 对一审 `confirmed_bug`、`plausible_bug`、`static_finding` 共 `135` 个 bug-like 候选做二次复核。

复核结果：

| audit_status | 数量 | 含义 |
|---|---:|---|
| validated_bug | 91 | 源码/API/构建或可执行路径证据足够，当前可作为强结论报告 |
| likely_bug | 5 | 高概率真实，但还需要更明确 probe 或语义 oracle |
| static_only | 17 | 静态风险真实，但公开路径或触发条件不足 |
| weak_oracle | 3 | 依赖 POSIX/Linux 或外部语义，教学 OS 是否要求一致需确认 |
| duplicate | 18 | 与其他 root cause 重复 |
| not_bug | 1 | 复核后撤销 |

代表性 validated bug 包括：

| key | 摘要 |
|---|---|
| `ch1_smode_start_stack_unaligned` | ch1 `_start` 设置的栈地址不满足 RISC-V ABI 16 字节对齐。 |
| `ch2_write_assumes_utf8_bytes` | `write` 接受字节流，但内核用 `from_utf8_unchecked` 当成 UTF-8 打印。 |
| `ch3.scheduler.timer_reset_on_event_none_syscall` | 普通 syscall 返回会重置完整时间片，削弱抢占式调度语义。 |
| `ch4_sched_yield_no_reschedule` | `sched_yield` 返回成功但没有实际切换 ready 任务。 |
| `ch4_clock_gettime_user_ptr_validation_missing_u_range` | 只校验起始地址且未要求用户页，写入 `TimeSpec` 时存在跨页/权限问题。 |
| `ch6_write_stdout_assumes_utf8` | stdout 写路径重复字节流 UTF-8 假设问题。 |
| `ch7_open_invalid_flags_unwrap` | 用户传入非法 open flags 可触发 `unwrap` panic。 |
| `console-printbuffer-utf8-boundary-ub` | console 分块打印可能切开 UTF-8 字符边界并触发未定义行为。 |

代表性 likely/static/weak 条目包括：

| key | 复核状态 | 摘要 |
|---|---|---|
| `fork_filehandle_offset_not_shared` | likely_bug | `fork` 后文件 offset 被复制而不是共享，偏离 Linux/POSIX open file description 语义。 |
| `semaphore_count_unchecked_usize_to_isize` | likely_bug | `usize` 计数直接转 `isize`，大值会变为负数。 |
| `fsmanager_link_unimplemented_ch6_ch7` | static_only | `FSManager::link` 未实现，但公开 syscall 当前未必真正调用到该函数。 |
| `processor_get_mut_safe_unsafecell_alias_ch5_ch7` | static_only | safe API 可从 `&self` 产生 `&mut`，有静态 soundness 风险。 |
| `sigstop_masked_by_sigprocmask_test_semantics` | weak_oracle | 相对 POSIX 是问题，但仓库测试可能有教学简化语义。 |

## 性能

原 FM-Agent Stage0 裸跑 tgrcore 对照：

- wall-clock：`44,193.14s`
- 约 `12h16m33s`
- `210` 个 mismatch 经人工复核后为 `51` 个真 bug 和 `159` 个误报

本轮 R8：

| 阶段 | 耗时 |
|---|---:|
| 全量 102 批函数级审计 | `1:24:59` |
| post-audit 14 批复核 | `0:14:39` |
| 合计 | `1:39:39` |

速度对照：

| 口径 | 加速比 |
|---|---:|
| 仅一审函数级审计 vs Stage0 | `8.66x` |
| 一审 + post-audit 完整链路 vs Stage0 | `7.39x` |

因此，R8 在保留全仓函数/宏粒度的前提下，把原来 12 小时级的 FM-Agent-style 审计压缩到约 1 小时 40 分钟，并且没有使用原 FM-Agent 框架。

## 与 R7 LightBug 的区别

R7 的目标是轻量化替代：用 risk index、quickscan 和 semantic packs 主动压缩范围，最终达到 `51` 个高置信 bug/gap 的数量级对齐。

R8 的目标不同：它不刻意轻量化，而是保留 FM-Agent 的范围和粒度，只替换执行框架。R8 的优势是：

- 更接近原 FM-Agent 的函数级覆盖口径；
- 更少依赖人工设计的高风险包；
- 结果更适合作为“Codex 复现 FM-Agent 能力”的实验材料。

R8 的代价是：

- 输出候选更多，需要 post-audit 控制误报；
- 每个 bug 的最终证明强度仍不等价于全量 QEMU 动态证明；
- 部分 `static_only` 和 `weak_oracle` 需要后续测试或教学语义确认。

## 当前判断

按用户最新口径，本轮是更合适的主结果：不沿用原 FM-Agent 框架，但保留全仓范围和函数级粒度，优先保证效果。

可以报告的核心结论：

- 纯 Codex + skill/prompt/harness 可以完成 tgrcore 全仓函数级 bug finding；
- 不需要原 FM-Agent 工程骨架，也不需要把原 51 个 bug 作为输入；
- 在 post-audit 后得到 `91` 个 validated bug 和 `5` 个 likely bug；
- 完整链路耗时约 `1h39m39s`，相对原 FM-Agent Stage0 约 `7.39x` 更快；
- 该结果与 R7 LightBug 一起说明：可以同时保留 FM-Agent 的效果口径，并显著降低工程复杂度和运行时间。

## 后续建议

1. 从 `91` 个 validated bug 中抽取高价值 runtime/API 类问题，写 10-15 个 QEMU/user probe，形成动态证据子集。
2. 冻结 R8 后再与原 FM-Agent 51 个真 bug 做逐条 overlap 分析，避免把 benchmark 反向污染到生成过程。
3. 用同一套 R8 harness 分别跑 RustOS 和 COS，再比较三者 bug family 的交集、差异和 spec 生成物的薄弱点。
