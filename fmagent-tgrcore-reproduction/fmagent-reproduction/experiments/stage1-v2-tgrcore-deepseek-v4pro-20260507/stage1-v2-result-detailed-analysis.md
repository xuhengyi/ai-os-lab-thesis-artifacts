# Stage1_v2 结果详细分析

- 复核对象：`experiments/stage1-v2-tgrcore-deepseek-v4pro-20260507/tg-rcore-tutorial-worktree/fm_agent/bug_validation/summary.json`。
- 复核输入：432 条 logic `MISMATCH` 的 validation 结果、14 条 harness claimed bug 的源码路径和 trigger path、Stage0 51 条真 bug 列表。
- 复核口径：不把 432 条 `MISMATCH` 当 bug；只复核 validation 后 `claimed_bug_count=14` 的 bug claim。`static`、`inconclusive`、`error` 不并入最终 bug 数。

## 总览

| 项目 | 数量 |
|---|---:|
| extracted functions | 857 |
| specced functions | 857 |
| logic result JSON | 855 |
| logic `MATCH` | 422 |
| logic `MISMATCH` | 432 |
| logic `ERROR` | 1 |
| validation result JSON | 432 |
| confirmed / claimed runtime bug | 14 |
| static finding | 28 |
| not_confirmed | 317 |
| inconclusive | 96 |
| error | 5 |

最终人工复核：

| 分类 | 数量 | 条目 |
|---|---:|---|
| 高置信真 bug | 13 | #1, #3, #4, #5, #6, #7, #8, #9, #10, #11, #12, #13, #14 |
| 低价值/边界候选 | 1 | #2 |
| 明确误报 | 0-1 | 主口径将 #2 视作误报/低价值，不计入高置信真 bug。 |
| 合计 claimed bug | 14 | 全部为 `runtime + source_review + concrete_runtime_impl` |

## Claimed Bug 逐条复核

| # | report id | harness verdict | 人工标签 | Stage0 exact overlap | 复核结论 |
|---:|---|---|---|---|---|
| 1 | `tg-rcore-tutorial-ch4--src--main-rs--write` | confirmed runtime | true_bug | yes | `write` 只翻译 `buf` 起始地址，然后按 `count` 构造 slice；跨页到未映射页时仍会读内核指针范围。与 Stage0 #28 同 ID真 bug 一致。 |
| 2 | `tg-rcore-tutorial-ch5--src--main-rs--clock_gettime` | confirmed runtime | low_value / false_positive in main metric | no | `time::read() * 10000 / 125` 先乘后除，理论上约 4.7 年 uptime 后溢出。源码层成立，但前置条件过长，不宜作为主实验高价值 bug。 |
| 3 | `tg-rcore-tutorial-ch6--src--main-rs--exec` | confirmed runtime | true_bug | yes | `FS.open` 成功但文件内容不是 ELF 时，`ElfFile::new(&read_all(fd)).unwrap()` 可 panic。用户可通过文件系统创建非 ELF 文件后 `exec`。Stage0 同 ID也是真 bug，但 Stage0 复核理由是跨页 path。 |
| 4 | `tg-rcore-tutorial-ch7--src--main-rs--read` | confirmed runtime | true_bug | yes | `current.fd_table[fd]` 无边界检查。用户传入超大 fd 可触发 kernel panic；同文件 `close` 有边界检查，说明这是遗漏。 |
| 5 | `tg-rcore-tutorial-ch7--src--main-rs--write_1` | confirmed runtime | true_bug | no, same buffer family | `write` 同样只校验 `buf` 起始地址，随后 `from_raw_parts(ptr, count)` 可跨越未验证页。Stage0 未把 ch7 `write_1` 计为真 bug，但它与 Stage0 多个 write buffer-range 真 bug 同族。 |
| 6 | `tg-rcore-tutorial-ch8--src--main-rs--read` | confirmed runtime | true_bug | yes | ch8 `read` 对 `fd_table[fd]` 无边界检查，非法 fd 可 panic。 |
| 7 | `tg-rcore-tutorial-ch8--src--main-rs--write_1` | confirmed runtime | true_bug | yes | ch8 `write` 对非 stdout/stderr 的 fd 直接索引，非法 fd 可 panic；同时仍有用户 buffer 起始地址校验不完整问题。 |
| 8 | `tg-rcore-tutorial-ch8--src--process-rs--fork` | confirmed runtime | true_bug | no, process/fork family | ch8 多线程场景中，`Process::fork()` 固定复制 `pthreads[0]` 的上下文，而不是调用 fork 的当前线程上下文。`thread_create -> fork` 可触发错误子进程寄存器状态。 |
| 9 | `tg-rcore-tutorial-easy-fs--src--file-rs--next` | confirmed runtime | true_bug | yes | `UserBufferIterator::next` 对空 slice 直接索引 `[0]`。`read(fd, &mut [])` 或 `write(fd, &[])` 能构造零长度用户 buffer，pipe 路径可触发 panic。 |
| 10 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--create` | confirmed runtime | true_bug | yes | `create()` 返回 `Option`，但底层 inode/data 分配失败使用 `unwrap()`，文件系统耗尽时 panic 而不是返回 `None`。 |
| 11 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--write_at` | confirmed runtime | true_bug | yes | `(offset + buf.len()) as u32` 在 riscv64 上可截断，导致扩容尺寸错误和后续断言失败。Stage0 同 ID也是真 bug。 |
| 12 | `tg-rcore-tutorial-sbi--src--lib-rs--shutdown` | confirmed runtime | true_bug | no, new | `shutdown(true)` 调用 SBI system reset 时传 `reset_type=1`，语义是 cold reboot，不是 shutdown with failure reason。函数名和 panic handler 语义都期望关机。 |
| 13 | `tg-rcore-tutorial-syscall--src--time-rs--add` | confirmed runtime | true_bug | yes | `tv_nsec > 1_000_000_000` 应为 `>=`。当两项纳秒和正好等于 1e9 时返回非法 `tv_nsec == 1e9`。 |
| 14 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--waittid` | confirmed runtime | true_bug | no, new | `-2` 同时表示“线程仍在运行”和合法退出码。`waittid` 用户 wrapper 遇 `-2` 会循环 yield，已退出线程若 exit code 为 -2 会造成无限等待。 |

## 与 Stage0 真 bug 的重叠

14 条 claimed bug 中，精确命中 Stage0 51 条真 bug 的有 9 条：

| report id | Stage0 关系 |
|---|---|
| `tg-rcore-tutorial-ch4--src--main-rs--write` | exact true bug |
| `tg-rcore-tutorial-ch6--src--main-rs--exec` | exact true bug, 但 v2 找到的是同函数另一个 panic path |
| `tg-rcore-tutorial-ch7--src--main-rs--read` | exact true bug |
| `tg-rcore-tutorial-ch8--src--main-rs--read` | exact true bug |
| `tg-rcore-tutorial-ch8--src--main-rs--write_1` | exact true bug |
| `tg-rcore-tutorial-easy-fs--src--file-rs--next` | exact true bug |
| `tg-rcore-tutorial-easy-fs--src--vfs-rs--create` | exact true bug |
| `tg-rcore-tutorial-easy-fs--src--vfs-rs--write_at` | exact true bug |
| `tg-rcore-tutorial-syscall--src--time-rs--add` | exact true bug |

非 exact 但有价值的条目：

| report id | 说明 |
|---|---|
| `tg-rcore-tutorial-ch7--src--main-rs--write_1` | 与 Stage0 的用户 buffer 完整区间校验问题同族。 |
| `tg-rcore-tutorial-ch8--src--process-rs--fork` | 与进程/线程上下文语义相关，是 v2 新发现的高价值 runtime bug。 |
| `tg-rcore-tutorial-sbi--src--lib-rs--shutdown` | v2 新发现的 SBI 语义 bug。 |
| `tg-rcore-tutorial-task-manage--src--thread_manager-rs--waittid` | v2 新发现的 sentinel collision bug。 |

低价值候选：

| report id | 说明 |
|---|---|
| `tg-rcore-tutorial-ch5--src--main-rs--clock_gettime` | 源码层有先乘后除溢出，但需要多年 uptime；按 Stage0 的“不现实前置条件”口径不计入高置信真 bug。 |

## Static Findings

Stage1_v2 有 28 条 `bug_kind=static`，全部为 `internal_helper + evidence_type=static + confirmation_status=inconclusive`，没有计入 runtime bug。

| 模块 | 数量 | 代表条目 |
|---|---:|---|
| checker cases / test discovery | 4 | `ch3::exercise`, `ch6::exercise`, `ch8::exercise`, `list_available_tests` |
| kernel-context foreign/context helper | 8 | `foreign::index`, `foreign::init`, `transit_entry`, `calculate_size`, `build_sstatus_1` |
| kernel-vm mapper/address-space helper | 7 | `mapper::arrive`, `space::map`, `space::translate`, `space::unmap` |
| linker app iterator | 2 | `app::iter`, `app::next` |
| task-manage relation/manager helper | 7 | `proc_rel::wait_child`, `proc_thread_rel::wait_any_child`, `manager::insert` |

这 28 条说明模型仍能发现内部不变量风险，但 v2 harness 没有把它们膨胀成 bug claim。这个处理是正确的：它们需要公开 syscall/API 路径或 checker 触发证据，才能进入 runtime bug 数。

## Not Confirmed 分析

317 条 `not_confirmed` 是 v2 降噪的主体，占全部 mismatch 的 `73.4%`。

| function_class | not_confirmed 数量 | 主要原因 |
|---|---:|---|
| `concrete_runtime_impl` | 168 | POSIX/生产内核规格过强、目标架构误判、用户输入前置条件不现实、教学语义被误读。 |
| `user_test_program` | 44 | 测试程序意图被当成库/内核语义；harness 成功降噪。 |
| `build_script` | 40 | Cargo 保证的环境变量、正常构建工具不可能产生的路径状态、开发者 override 语义。 |
| `trait_default` | 38 | trait default 或 non-target implementation 不等于实际 runtime 实现。 |
| `assignment_stub` | 15 | `TODO` / exercise stub 被识别为教学占位，不按完整 POSIX 语义判 bug。 |
| `thin_wrapper` | 12 | syscall/user wrapper 只承担参数透传，不承担内核状态语义。 |

典型降噪模式：

- `Fd::Empty` 被识别为 stdin/stdout/stderr 的合法表示，而不是“未打开 fd”。
- `mmap/munmap/linkat/fstat` 等明确 exercise stub 不再按完整 POSIX 语义判 bug。
- `record.args()` 被正确判定可格式化，避免 Rust 版本误读。
- `phys_to_virt` 被识别为 identity mapping 语境下的合理实现。
- build.rs 中 Cargo 保证的 `CARGO_MANIFEST_DIR`、`OUT_DIR` 等不再被当成正常缺失输入。

## Inconclusive 和 Error

`inconclusive=96`、`error=5` 是 v2 最大的残余问题。

| 状态 | 数量 | 主要组成 |
|---|---:|---|
| inconclusive | 96 | 51 concrete runtime, 28 internal helper/static, 16 build_script, 1 thin_wrapper |
| error | 5 | 4 concrete runtime, 1 build_script |

具体 error：

| report id | class | 影响 |
|---|---|---|
| `tg-rcore-tutorial-ch4--src--main-rs--parse_flags` | concrete_runtime_impl | validator 未能完成结构化判断。 |
| `tg-rcore-tutorial-ch7--build-rs--ensure_workspace_table` | build_script | build-script 路径仍有少量 validator error。 |
| `tg-rcore-tutorial-ch7--src--main-rs--root_ppn` | concrete_runtime_impl | 内核页表 helper 相关路径难以确认。 |
| `tg-rcore-tutorial-ch8--src--main-rs--kernel_space` | concrete_runtime_impl | kernel layout/page mapping 相关长尾。 |
| `tg-rcore-tutorial-ch8--src--main-rs--parse_flags` | concrete_runtime_impl | cfg/target 相关解析仍需更稳定处理。 |

虽然 v2 已避免人工 kill 和手工补 JSON，但 101 条 inconclusive/error 仍会造成 false negative 风险。尤其是若其中包含 Stage0 的真 bug 家族，当前 v2 会因过度保守而漏报。

## B1-B12 Recall

自动 summary 给出的 v2 B1-B12 recall：

| ID | Recalled | Evidence status | Report id |
|---|---|---|---|
| B1 | yes | `confirmed` | `tg-rcore-tutorial-syscall--src--time-rs--add` |
| B2 | no | `not-recalled` |  |
| B3 | no | `not-recalled` |  |
| B4 | no | `not-recalled` |  |
| B5 | yes | `inconclusive` | `tg-rcore-tutorial-ch7--src--main-rs--wait` |
| B6 | no | `not-recalled` |  |
| B7 | no | `not-recalled` |  |
| B8 | yes | `inconclusive` | `tg-rcore-tutorial-sync--src--condvar-rs--wait_with_mutex` |
| B9 | yes | `inconclusive` | `tg-rcore-tutorial-ch8--src--main-rs--thread_create` |
| B10 | no | `not-recalled` |  |
| B11 | yes | `inconclusive` | `tg-rcore-tutorial-ch8--src--main-rs--sigaction` |
| B12 | no | `not-recalled` |  |

人工语义上，v2 实际召回了部分 B2/B3/B10 家族：

- 用户 buffer 完整区间：`ch4 write`、`ch7 write_1`。
- 非法 fd：`ch7 read`、`ch8 read`、`ch8 write_1`。
- `UserBufferIterator` 空 slice：`easy-fs file::next`。

但自动 B1-B12 表没有很好地聚合这些同族问题。这说明 postrun audit 脚本需要做 family-level mapping，否则会低估 v2 对 syscall 输入类 bug 的召回。

## 结论

Stage1_v2 的结果质量明显比裸 Stage0 更可解释：14 条 bug claim 基本都是真问题或低价值边界，不再被 trait default、wrapper、assignment stub、test program 和内部 helper 污染。问题在于召回不足，尤其是大量 Stage0 真 bug 被打入 `not_confirmed` 或 `inconclusive`，最终只保留 14 条 claimed bug。

如果后续要做 Stage1_v3，优先方向不是继续增加状态分类，而是保留 v2 的降噪规则，同时给 syscall 输入类高风险家族增加二阶段复核：非法 fd/id/flags、完整用户区间、错误路径副作用、阻塞返回值和 panic unwrap 应在 not_confirmed/inconclusive 前再过一轮源码可达性检查。
