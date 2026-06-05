# Stage 1 tg-rCore 全量实验总结报告

日期: 2026-05-07

## 1. 结论摘要

Stage 1 全量实验已经跑完。核心结论是: Stage 1 在降低 Stage 0 的非目标代码误报、重定义 `confirmed` 语义、用低成本 provider 完成全仓运行上是有效的；但在系统级验证、canonical B1-B12 recall、运行耗时和成本计量上还没有达到理想实验标准。

本次 full run 使用 `deepseek/deepseek-v4-flash` 直连路径，所有 validation result 的 `provider/model` 都是 `deepseek/deepseek-v4-flash`，没有混入 OpenRouter fallback。全量耗时 `62462.412s`，约 `17h 21m`。相比 Stage 0 的 `12h 16m 33s` 更慢，但 Stage 0 使用的是 OpenRouter 上的 `anthropic/claude-sonnet-4.6`，账单约 `USD 190`；Stage 1 没有记录 token usage，因此只能确认低成本模型路径可跑通，不能给出精确成本结论。

最重要的质量变化是: Stage 0 的 `169 raw confirmed` 经人工复核后包含大量非目标代码、错误上下文和不可达状态；Stage 1 把最终 bug 数改为 `qemu/checker/human confirmed`，得到 `24 validated bugs`、`21 static findings`、`105 not-confirmed`、`13 error`、`1 timeout`。非目标类别没有漏进 validated bug。

## 2. 运行配置和产物

| 项目 | Stage 1 结果 |
|---|---:|
| worktree | `experiments/stage1-tgrcore-adaptation-20260506/tg-rcore-tutorial-worktree/` |
| provider | `deepseek` |
| model | `deepseek-v4-flash` |
| OpenCode model id | `deepseek/deepseek-v4-flash` |
| preflight slots | `2` |
| provider preflight | 通过 |
| full run wall-clock | `62462.412s`, 约 `17h 21m` |
| fallback | 未进入 OpenRouter fallback |
| estimated cost | 未记录, `None` |

关键产物:

| 文件 | 用途 |
|---|---|
| `artifacts/provider-preflight.json` | DeepSeek SDK 与 OpenCode 并发预检 |
| `artifacts/small-test-summary.md` | 小样本分类和 schema gate |
| `artifacts/full-run-summary.txt` | full run 核心计数 |
| `artifacts/stage1-result-summary.md` | Stage0/Stage1 对照和 B1-B12 自动 recall |
| `artifacts/fm-agent-console.log` | full run 控制台日志 |
| `artifacts/fm_agent-output.tar.gz` | FM-Agent 输出归档 |

## 3. Stage 0 / Stage 1 对照

| 指标 | Stage 0 | Stage 1 | 解释 |
|---|---:|---:|---|
| extracted functions | 815 | 736 | 差异正好是 79 个 `build.rs` 函数 |
| logic `MATCH` | 605 | 569 | Stage 1 非 build 范围内匹配为主 |
| logic `MISMATCH` | 210 | 164 | mismatch 率从 `25.8%` 降到 `22.3%` |
| logic `ERROR` | 未单列 | 3 | 2 个 runtime, 1 个 user test |
| validation reports | 192 | 164 | Stage 1 覆盖全部 mismatch |
| raw confirmed | 169 | 24 | Stage 1 不再使用旧 raw confirmed 口径 |
| validated bugs | 0 | 24 | `checker-confirmed + human-confirmed` |
| static findings | 未单列 | 21 | 单独统计, 不并入 validated bug |
| engineering issues | 34 | 0 | Stage 1 full run 未纳入 `build.rs`, 不能直接对比 |
| timeout/manual kill | 2 manual kills | 1 timeout | Stage 1 结构化写入 timeout |
| error | 0 | 13 | Stage 1 暴露 validator error, Stage 0 没有同等结构化记录 |

覆盖差异的关键事实: Stage 0 的 815 个 extracted functions 减去 79 个 `build.rs` 函数后正好等于 Stage 1 的 736 个函数。Stage 1 没有丢失非 build 函数，也没有新增函数。因此 kernel/runtime/library 的实验覆盖与 Stage 0 可比；build-system 工程问题在 Stage 1 full run 中被排除，后续若要比较 engineering issue，需要单独跑 build-script profile。

Stage 0 被排除的 79 个函数分布集中在章节 `build.rs`: ch2 少 10 个，ch3-ch8 各少 11 个，ch1/syscall/user 各少 1 个。

## 4. Function Class 效果

Stage 1 对 736 个 logic result 标注了函数类别:

| function_class | logic total | MATCH | MISMATCH | ERROR |
|---|---:|---:|---:|---:|
| `concrete_runtime_impl` | 500 | 382 | 116 | 2 |
| `internal_helper` | 80 | 67 | 13 | 0 |
| `thin_wrapper` | 53 | 48 | 5 | 0 |
| `user_test_program` | 48 | 36 | 11 | 1 |
| `trait_default` | 39 | 25 | 14 | 0 |
| `assignment_stub` | 16 | 11 | 5 | 0 |
| total | 736 | 569 | 164 | 3 |

validation 阶段结果:

| function_class | checker | human | static | not-confirmed | error | timeout |
|---|---:|---:|---:|---:|---:|---:|
| `concrete_runtime_impl` | 1 | 23 | 8 | 70 | 13 | 1 |
| `internal_helper` | 0 | 0 | 13 | 0 | 0 | 0 |
| `trait_default` | 0 | 0 | 0 | 14 | 0 | 0 |
| `user_test_program` | 0 | 0 | 0 | 11 | 0 | 0 |
| `assignment_stub` | 0 | 0 | 0 | 5 | 0 | 0 |
| `thin_wrapper` | 0 | 0 | 0 | 5 | 0 | 0 |

这个结果说明 Stage 1 的启发式分类是有效的:

- `trait_default`、`thin_wrapper`、`user_test_program`、`assignment_stub` 没有进入 validated bug。
- `internal_helper` 全部分到 static finding，没有并入 kernel/runtime validated bug。
- `thin_wrapper` 的误报被按透传语义降噪，例如 syscall wrapper 只检查 syscall id、参数和返回值透传。
- Stage 0 中大量 “测试程序本身不满足生成规格”“trait default unimplemented 被当成 kernel bug”“wrapper 被要求承担 kernel 语义” 的误报，在 Stage 1 中没有污染最终 bug 数。

## 5. Validated Bugs

Stage 1 的 `validated_bug_count=24`，定义为:

```text
validated_bug_count = checker-confirmed + qemu-confirmed + human-confirmed
```

本次 full run 中没有 `qemu-confirmed`，有 `1 checker-confirmed` 和 `23 human-confirmed`。这 24 条全部属于 `concrete_runtime_impl`。

| # | status | report id | 问题摘要 |
|---:|---|---|---|
| 1 | checker-confirmed | `tg-rcore-tutorial-ch4--src--main-rs--mmap` | `mmap` 无条件返回 `-1`，ch4 exercise checker 失败 |
| 2 | human-confirmed | `tg-rcore-tutorial-ch5--src--main-rs--exec` | 对用户字节使用 `from_utf8_unchecked`，非 UTF-8 输入导致 UB |
| 3 | human-confirmed | `tg-rcore-tutorial-ch5--src--main-rs--write_1` | 只检查 buffer 起始地址，没有检查完整 `[buf, buf+count)` |
| 4 | human-confirmed | `tg-rcore-tutorial-ch5--src--process-rs--from_elf` | 零 PT_LOAD ELF 仍返回 `Some(Process)` |
| 5 | human-confirmed | `tg-rcore-tutorial-ch6--src--main-rs--fstat` | `fstat` stub 恒返回 `-1`，未写 `Stat` |
| 6 | human-confirmed | `tg-rcore-tutorial-ch6--src--main-rs--getpid` | 初始 PID 为 0，`getpid` 返回非正 PID |
| 7 | human-confirmed | `tg-rcore-tutorial-ch6--src--main-rs--open` | `ch as char` 破坏多字节 UTF-8 路径 |
| 8 | human-confirmed | `tg-rcore-tutorial-ch6--src--main-rs--write_1` | 非法 fd 直接索引 panic，且 buffer 只检查首字节 |
| 9 | human-confirmed | `tg-rcore-tutorial-ch6--src--process-rs--fork` | `fork` 永远 `Some`，资源失败会 panic 而非返回 `None` |
| 10 | human-confirmed | `tg-rcore-tutorial-ch6--src--process-rs--from_elf` | 重叠 PT_LOAD 段未预检，映射时 assert panic |
| 11 | human-confirmed | `tg-rcore-tutorial-ch8--src--main-rs--read` | 非法 fd 直接索引 `fd_table[fd]`，panic 而非 `-1` |
| 12 | human-confirmed | `tg-rcore-tutorial-ch8--src--main-rs--sched_yield` | `sched_yield` 是 no-op，未让出调度 |
| 13 | human-confirmed | `tg-rcore-tutorial-ch8--src--main-rs--wait` | 无效 `exit_code_ptr` 不写退出码但仍返回正 PID |
| 14 | human-confirmed | `tg-rcore-tutorial-ch8--src--main-rs--write_1` | 只检查 buffer 起始地址，跨未映射页可触发问题 |
| 15 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--get_ref` | safe API 从未对齐 raw pointer 构造 `&T`，API unsound |
| 16 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--efs-rs--alloc_data` | bitmap 容量大于 data area，耗尽后可能分配越界块 |
| 17 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--file-rs--next` | `UserBufferIterator` 遇空 slice 会索引 panic |
| 18 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--layout-rs--new` | 长文件名创建 `DirEntry` panic |
| 19 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--layout-rs--write_at` | `start == end` 时仍进循环，可能 out-of-range |
| 20 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--vfs-rs--create` | inode 耗尽时 `alloc_inode().unwrap()` panic |
| 21 | human-confirmed | `tg-rcore-tutorial-easy-fs--src--vfs-rs--increase_size` | `new_size == old_size` 时未 early return，存在冗余状态写 |
| 22 | human-confirmed | `tg-rcore-tutorial-linker--src--lib-rs--fmt` | `Rodata` 显示格式与规格不一致 |
| 23 | human-confirmed | `tg-rcore-tutorial-sbi--src--msbi-rs--handle_base` | `BASE_PROBE_EXTENSION` 对任意 extension 都返回支持 |
| 24 | human-confirmed | `tg-rcore-tutorial-sync--src--up-rs--exclusive_access_1` | `enter()` 后 `borrow_mut()` panic 会破坏中断状态恢复 |

这些 bug 可以按问题族理解:

| 问题族 | 代表结果 |
|---|---|
| syscall 输入和用户内存校验 | ch5/ch6/ch8 `write_1`, ch8 `read`, ch8 `wait`, ch5 `exec` |
| ELF/process 语义 | ch5/ch6 `from_elf`, ch6 `fork`, ch8 `sched_yield` |
| easy-fs 健壮性 | `alloc_data`, `UserBufferIterator`, `DirEntry`, inode exhaustion |
| spec/ABI 行为 | ch4 `mmap`, SBI probe, linker rodata format |
| 同步和内部状态 | `exclusive_access_1` 中断状态恢复 |

## 6. Static Findings

Stage 1 产生 `21 static-confirmed`，但不计入 validated bug。其中:

- `13` 条是 `internal_helper`，主要是 checker、kernel-vm、kernel-context、task-manage 内部 helper 的规格或不变量问题。
- `8` 条是 `concrete_runtime_impl`，但多为不可达、潜在 API unsound 或需要额外公开路径证明的问题。

典型例子:

| report id | 原因 |
|---|---|
| `tg-rcore-tutorial-signal-defs--src--lib-rs--from` | `usize -> u8` 截断是潜在问题，但当前调用者约束在 `0..=63` |
| `tg-rcore-tutorial-task-manage--src--thread_manager-rs--thread_count` | 函数无仓内调用者，属于 dead code 风险 |
| `tg-rcore-tutorial-easy-fs--src--vfs-rs--write_at` | `usize -> u32` 截断理论存在，但 easy-fs 容量使其不可达 |
| `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--translate` | helper 级权限假设问题，需要公开 syscall/checker 路径证明 |

这说明 Stage 1 的分级 validator 比 Stage 0 更可控: 它没有把“静态上能构造的不变量问题”直接并入最终 bug 数。

## 7. B1-B12 Recall 分析

自动 summary 给出的 B1-B12 recall 是:

| ID | 自动表结果 | 证据 |
|---|---|---|
| B1 | no | 未召回 |
| B2 | no | 未召回 |
| B3 | yes | `tg-rcore-tutorial-ch6--src--main-rs--write_1` |
| B4 | no | 未召回 |
| B5 | yes | `tg-rcore-tutorial-ch8--src--main-rs--wait` |
| B6 | no | 未召回 |
| B7 | no | 未召回 |
| B8 | yes, not-confirmed | `tg-rcore-tutorial-sync--src--condvar-rs--signal` |
| B9 | no | 未召回 |
| B10 | no | 未召回 |
| B11 | no | 未召回 |
| B12 | no | 未召回 |

这个自动表低估了部分语义召回:

| ID | 人工语义判断 | 说明 |
|---|---|---|
| B1 | 未召回, 且相关 64-bit 溢出误报被降噪 | `sleep` 中 TimeSpec overflow 被判定为 riscv64 不现实 |
| B2 | 部分召回 | ch5/ch6/ch8 `write_1` 都发现了用户 buffer 未检查完整范围 |
| B3 | 召回 | ch6 `write_1` 和 ch8 `read` 都发现非法 fd 直接索引 |
| B4 | 未形成 validated bug | ch6 `open` 中 `from_bits(flags).unwrap()` 被认为是 spec precondition，不是 bug；ch7 `fs::open` 进入 error |
| B5 | 召回 | ch8 `wait` invalid `exit_code_ptr` 问题被 human-confirmed |
| B6 | 未召回 | invalid sync primitive id 相关路径没有形成 validated bug |
| B7 | 未召回 | blocking sync internal `-1` 返回值未形成 validated bug |
| B8 | 只召回到 not-confirmed | `condvar_signal` 被判定为规格 hallucination，`condvar::wait` 被判定无调用者 |
| B9 | 未召回 | ch8 multithread exec 只更新 `pthreads[0]` 未形成结果 |
| B10 | 实际召回, 自动表漏算 | `tg-rcore-tutorial-easy-fs--src--file-rs--next` 是 `UserBufferIterator` 空 slice panic |
| B11 | 静态召回, 不计入 validated bug | `SignalNo::from` 截断被 `static-confirmed`，但当前调用约束使其不可达 |
| B12 | 未召回 | fork 后文件 offset 共享语义未形成结果 |

因此，若按严格自动表，validated recall 只有 B3、B5 两个；若按人工语义映射，B2、B3、B5、B10 至少有 validated 证据，B11 有 static evidence。无论按哪种口径，Stage 1 的 canonical seed recall 都不足，尤其是 B4、B6、B7、B8、B9、B12。

这不是单纯模型能力问题，更像是 validator 策略偏向 precision 后带来的副作用: 非目标误报减少了，但部分高价值 seed 没有被稳定引导到 QEMU/checker 或明确 human-confirmed。

## 8. Error 和 Timeout

Stage 1 暴露出 `13 error` 和 `1 timeout`:

| 类型 | 数量 | 主要表现 |
|---|---:|---|
| `error` | 13 | validator 被 kill、child exit 143、或 OpenCode 成功退出但未产出有效结构化确认 |
| `timeout` | 1 | ch6 `kernel_space`, `2700s` hard timeout |

validation duration 统计:

| 指标 | 值 |
|---|---:|
| validation duration sum | `46230.5s`, 约 `12h 50m` |
| median | `126.3s` |
| p90 | `942.7s` |
| max | `2700.0s` |

长尾非常明显。最慢的一批集中在 `kernel_space`、`virtio_block`、`page_alloc`、`thread_create`、`clock_gettime`、`signal_set` 等 verifier 难以快速建立运行路径或容易陷入宽泛静态推理的函数。

这部分是 Stage 1 最大的工程短板:

- full run 比 Stage 0 更慢，尽管使用了更便宜的模型并排除了 build scripts。
- error/timeout 结构化是进步，但数量过高，会造成 false negative 风险。
- 多个 `error` 不是 provider fallback，而是 validator 长尾或输出结构问题。
- 后续应将 source-review validator 的 timeout 降低，把 30-45min 预算留给 QEMU/checker，并对 `exit 0` 但 schema invalid 的 case 单独标为 `schema-error`。

## 9. 成本和性能分析

Stage 1 的成本结论必须谨慎:

- 可以确认: 全量运行使用 DeepSeek direct，未混用 OpenRouter，低成本 provider 路径稳定跑完。
- 不能确认: 精确 token 数和精确美元成本。OpenCode 本地 session JSON 没有 token usage 字段，summary 中 `estimated_cost=None`。
- 可以推断: 相比 Stage 0 的 `USD 190` Claude Sonnet OpenRouter 账单，Stage 1 成本应显著下降；但这只是基于 provider/model 选择和公开单价的预期，不是本次 artifacts 可审计出的实测值。

性能上:

| 指标 | Stage 0 | Stage 1 |
|---|---:|---:|
| wall-clock | `44193.14s` | `62462.412s` |
| 小时 | `12.28h` | `17.35h` |
| extracted functions | 815 | 736 |
| validation reports | 192 | 164 |

Stage 1 慢的原因主要不是函数数量，而是:

- DeepSeek direct/OpenCode 的有效并发和响应速度低于 Stage 0 的 OpenRouter + Sonnet 配置。
- validation 长尾明显，少数任务消耗大量 wall time。
- 运行过程中为了避免 OpenCode SQLite 锁，采用独立 slot data 目录；artifacts 中存在多个 slot 数据目录，说明提高 slot 没有导致锁冲突，但 slot 调整轨迹没有结构化记录，无法量化加速收益。
- 本地资源压力限制了继续提升 slot，尤其是长时间运行后 swap 压力明显。

后续如果租用服务器，优先提升内存和 I/O，然后再提高 slot。单纯提高 slot 可能会把瓶颈转移到 provider 排队、OpenCode 进程内存和 validator 长尾。

## 10. 实验效果评价

Stage 1 成功的部分:

- 低成本模型路径可跑完全仓 runtime/library 范围。
- `function_class` 启发式显著降低 Stage 0 的非目标代码误报。
- `confirmation_status` 分级让 raw confirmed 不再被误写成 bug 数。
- `trait_default`、`thin_wrapper`、`user_test_program`、`assignment_stub` 没有污染最终 bug 数。
- `internal_helper` 被隔离为 static finding，符合“只有公开 syscall/checker 可达才升级”的目标。
- 发现了 24 个 runtime/library validated bugs，其中包含非法 fd、用户 buffer range、wait invalid pointer、UserBufferIterator 等高价值问题族。

Stage 1 不足的部分:

- 系统级验证弱: full run 只有 `1 checker-confirmed`，没有 `qemu-confirmed`。
- B1-B12 recall 不稳定: 自动表只有 B3/B5 validated；人工语义映射后也仍缺 B4/B6/B7/B8/B9/B12。
- build scripts 被排除，导致 `engineering_issue_count=0` 不能证明 build-system 误报被正确分桶，只能证明 full run scope 没有纳入这些函数。
- 成本没有可审计 token 记录，不能完成“低成本模型同样好效果”的量化证明。
- 运行耗时超过 15h，且 error/timeout 长尾明显。

综合判断: Stage 1 已经证明“针对教学型 OS 的 domain context + function class + 分级 validator”能显著改善 Stage 0 的误报结构，尤其适合把非目标代码从 bug 统计中剥离。但它还不是最终可发表的强实验结果，因为 recall、系统级确认和成本计量仍需要补强。

## 11. 后续改进建议

优先级 1: 修正 recall 和验证口径。

- 重写 B1-B12 recall matcher，支持语义别名和 report family，例如 B2 对应多个 `write_1`，B10 对应 `easy-fs/file/next`。
- 对 B3/B4/B5/B6/B10 写定向 QEMU/checker probe，把关键 seed 从 human-confirmed 推到 qemu/checker-confirmed。
- 对 B8/B9/B12 做人工 prompt/probe 回放，确认是模型漏报、spec 生成问题还是 validator 降噪过强。

优先级 2: 控制 validator 长尾。

- 将 source-review timeout 降到 10-15min，QEMU/checker 保持 30-45min。
- 新增 `schema-error`、`manual-killed`、`provider-error`，不要把所有异常压成 `error`。
- 对 `virtio_block`、`kernel_space`、`page_alloc`、`thread_create` 这类高长尾函数建立更窄的 validation prompt。

优先级 3: 补齐成本和性能数据。

- 在 OpenCode wrapper 或 LLM client 外层记录每次请求的 start/end、provider、model、prompt token、completion token、cache token、estimated cost。
- summary 中分阶段统计 spec、logic、validation 的 token/cost/wall-clock。
- 记录 slot 调整时间线和并发实际吞吐，避免只知道最终 wall-clock。

优先级 4: 单独恢复 build-script profile。

- Stage 1 full run 排除了 79 个 `build.rs` 函数，这对 runtime bug 实验是合理的，但不能支撑 engineering issue 对比。
- 建议用 `FMAGENT_SCOPE=build_script` 单独跑一次低成本 profile，只输出 engineering issue，不并入 kernel/runtime bug。

## 12. 最终判断

Stage 1 达到了“降低 Stage 0 原有误报、让结果 schema 可审计、用低成本模型跑完全仓主要 runtime 范围”的准备目标。实验效果是正向的，尤其是在 false-positive reduction 上证据很强。

但 Stage 1 还没有完全达到“低成本模型得到同样好的效果”的强表述。更准确的表述应是: 低成本 DeepSeek direct 能稳定完成 tg-rCore runtime/library 全量分析，并显著改善误报结构；当前版本牺牲了部分 canonical recall，系统级确认不足，且缺少 token 级成本记录。下一轮应围绕 B1-B12 recall、QEMU/checker confirmation、token accounting 和 validator 长尾控制做补强。
