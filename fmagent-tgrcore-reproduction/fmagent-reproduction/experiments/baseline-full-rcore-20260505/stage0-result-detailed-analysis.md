# Stage0 结果详细分析

- 复核对象：`experiments/baseline-full-rcore-20260505/artifacts/fm_agent-output.tar.gz` 解出的原始 `fm_agent` 产物。
- 复核输入：原始 `logic_verification_results`、`bug_validation`、probe/trigger 文本和当前源码。
- 复核口径：不再沿用旧的 169 confirmed 单独分析；以 210 条 `MISMATCH` 为完整 Stage0 结果集合逐条复核。

## 总览

- 原始逻辑结果：共 815 条，`MATCH` 605 条，`MISMATCH` 210 条。
- Stage0 逐条复核对象：210 条 `MISMATCH`。
- 原始 validation 覆盖：`confirmed` 169 条，`not_confirmed` 23 条，缺少 validation 文件 18 条。
- 最终判定：真 bug 51 条，误报 bug 159 条。

| 分类 | 数量 | 条目 |
|---|---:|---|
| 真 bug | 51 | #3, #4, #7, #8, #9, #16, #17, #18, #28, #29, #30, #37, #38, #40, #41, #42, #47, #50, #53, #55, #56, #61, #68, #70, #72, #76, #78, #79, #82, #84, #85, #86, #89, #92, #93, #95, #107, #110, #112, #113, #120, #123, #136, #169, #172, #193, #197, #203, #206, #207, #208 |
| 误报-原始验证未确认或无有效反例 | 23 | #25, #91, #100, #104, #105, #106, #108, #111, #114, #115, #116, #117, #119, #122, #128, #135, #139, #148, #176, #183, #184, #202, #204 |
| 误报-生成规格过强或语义错配 | 45 | #5, #6, #11, #15, #22, #31, #44, #48, #59, #60, #62, #63, #64, #66, #77, #80, #81, #83, #88, #98, #101, #102, #103, #118, #133, #134, #137, #138, #140, #170, #171, #173, #174, #175, #177, #178, #187, #188, #196, #198, #199, #200, #201, #205, #210 |
| 误报-候选输入违反实际不变量/前置条件 | 57 | #1, #2, #10, #12, #13, #14, #19, #20, #21, #27, #34, #35, #36, #39, #43, #49, #51, #52, #54, #57, #58, #67, #69, #71, #73, #74, #75, #87, #90, #94, #96, #97, #99, #109, #121, #124, #125, #126, #127, #129, #130, #131, #132, #141, #179, #180, #181, #182, #185, #186, #189, #190, #191, #192, #194, #195, #209 |
| 误报-误读抽象/教学桩/非目标代码面 | 34 | #23, #24, #26, #32, #33, #45, #46, #65, #142, #143, #144, #145, #146, #147, #149, #150, #151, #152, #153, #154, #155, #156, #157, #158, #159, #160, #161, #162, #163, #164, #165, #166, #167, #168 |

## 真 bug 汇总

| # | 原始 ID | 原始 validation | 复核理由 |
|---:|---|---|---|
| 3 | `tg-rcore-tutorial-ch2--build-rs--build_user_app` | `confirmed` | base_address 为 0 时没有移除继承的 BASE_ADDRESS，子 cargo 可能使用旧地址。 |
| 4 | `tg-rcore-tutorial-ch2--build-rs--ensure_tg_user` | `confirmed` | TG_USER_DIR 快路径直接返回，跳过用户仓库/工作区补丁检查。 |
| 7 | `tg-rcore-tutorial-ch3--build-rs--build_user_app` | `confirmed` | 同 #3，ch3 构建脚本会继承父进程 BASE_ADDRESS。 |
| 8 | `tg-rcore-tutorial-ch3--build-rs--ensure_tg_user` | `confirmed` | 同 #4，ch3 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 9 | `tg-rcore-tutorial-ch3--build-rs--ensure_workspace_table` | `confirmed` | 用子串判断是否已有 workspace，注释或普通文本可骗过检查。 |
| 16 | `tg-rcore-tutorial-ch4--build-rs--build_user_app` | `confirmed` | 同 #3，ch4 构建脚本会继承父进程 BASE_ADDRESS。 |
| 17 | `tg-rcore-tutorial-ch4--build-rs--ensure_tg_user` | `confirmed` | 同 #4，ch4 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 18 | `tg-rcore-tutorial-ch4--build-rs--ensure_workspace_table` | `confirmed` | 同 #9，workspace 检测是子串级别，不是 TOML 结构判断。 |
| 28 | `tg-rcore-tutorial-ch4--src--main-rs--write` | `missing_validation` | write 只按起始指针翻译用户缓冲区，跨页区间未完整校验。 |
| 29 | `tg-rcore-tutorial-ch5--build-rs--build_user_app` | `confirmed` | 同 #3，ch5 构建脚本会继承父进程 BASE_ADDRESS。 |
| 30 | `tg-rcore-tutorial-ch5--build-rs--ensure_tg_user` | `confirmed` | 同 #4，ch5 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 37 | `tg-rcore-tutorial-ch5--src--main-rs--wait` | `confirmed` | wait 在 exit_code_ptr 无效时仍可回收子进程，错误路径有可见副作用。 |
| 38 | `tg-rcore-tutorial-ch5--src--main-rs--write_1` | `confirmed` | write_1 只按起始指针翻译用户缓冲区，跨页区间未完整校验。 |
| 40 | `tg-rcore-tutorial-ch6--build-rs--build_user_app` | `confirmed` | 同 #3，ch6 构建脚本会继承父进程 BASE_ADDRESS。 |
| 41 | `tg-rcore-tutorial-ch6--build-rs--ensure_tg_user` | `confirmed` | TG_USER_DIR 可为相对路径，后续构建上下文变化时会产生不稳定路径语义。 |
| 42 | `tg-rcore-tutorial-ch6--build-rs--ensure_workspace_table` | `confirmed` | 同 #9，workspace 检测是子串级别，不是 TOML 结构判断。 |
| 47 | `tg-rcore-tutorial-ch6--src--main-rs--exec` | `confirmed` | exec 只按起始指针读取用户字符串，跨页路径名未完整校验。 |
| 50 | `tg-rcore-tutorial-ch6--src--main-rs--open` | `confirmed` | open 对 OpenFlags::from_bits 直接 unwrap，非法 flag 可导致 panic。 |
| 53 | `tg-rcore-tutorial-ch6--src--main-rs--read` | `confirmed` | read 直接索引 fd_table，非法 fd 可导致 panic。 |
| 55 | `tg-rcore-tutorial-ch6--src--main-rs--write_1` | `confirmed` | write_1 直接索引 fd_table，非法 fd 可导致 panic。 |
| 56 | `tg-rcore-tutorial-ch6--src--process-rs--fork` | `confirmed` | fork 深拷贝 FileHandle，父子进程不会共享打开文件偏移。 |
| 61 | `tg-rcore-tutorial-ch7--build-rs--easy_fs_pack` | `confirmed` | easy_fs_pack 对缺失 app 文件 unwrap，不能按 Result 错误返回。 |
| 68 | `tg-rcore-tutorial-ch7--src--main-rs--open` | `missing_validation` | ch7 open 对非法 flags 缺少防御，存在 unwrap/panic 路径。 |
| 70 | `tg-rcore-tutorial-ch7--src--main-rs--read` | `confirmed` | ch7 read 直接索引 fd_table，非法 fd 可导致 panic。 |
| 72 | `tg-rcore-tutorial-ch7--src--main-rs--sigaction` | `confirmed` | sigaction 先写 old_action 再校验新 action，失败路径会修改用户内存。 |
| 76 | `tg-rcore-tutorial-ch8--build-rs--build_user_app` | `confirmed` | 同 #3，ch8 构建脚本会继承父进程 BASE_ADDRESS。 |
| 78 | `tg-rcore-tutorial-ch8--build-rs--ensure_tg_user` | `confirmed` | 同 #4，ch8 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 79 | `tg-rcore-tutorial-ch8--build-rs--ensure_workspace_table` | `confirmed` | 同 #9，workspace 检测是子串级别，不是 TOML 结构判断。 |
| 82 | `tg-rcore-tutorial-ch8--src--main-rs--condvar_signal` | `confirmed` | condvar_signal 对非法 condvar id 使用 unwrap/直接索引，用户输入可触发 panic。 |
| 84 | `tg-rcore-tutorial-ch8--src--main-rs--exec` | `confirmed` | ch8 exec 只按起始指针读取用户字符串，跨页路径名未完整校验。 |
| 85 | `tg-rcore-tutorial-ch8--src--main-rs--mutex_lock` | `confirmed` | mutex_lock 阻塞路径把 -1 写入返回寄存器后阻塞，唤醒后用户态仍可看到失败码。 |
| 86 | `tg-rcore-tutorial-ch8--src--main-rs--open` | `confirmed` | ch8 open 对 OpenFlags::from_bits 直接 unwrap，非法 flag 可导致 panic。 |
| 89 | `tg-rcore-tutorial-ch8--src--main-rs--read` | `confirmed` | ch8 read 直接索引 fd_table，非法 fd 可导致 panic。 |
| 92 | `tg-rcore-tutorial-ch8--src--main-rs--semaphore_down` | `confirmed` | semaphore_down 对非法 sem id 缺少检查，直接索引/unwrap 可 panic。 |
| 93 | `tg-rcore-tutorial-ch8--src--main-rs--semaphore_up` | `confirmed` | semaphore_up 对非法 sem id 缺少检查，直接索引/unwrap 可 panic。 |
| 95 | `tg-rcore-tutorial-ch8--src--main-rs--write_1` | `confirmed` | ch8 write_1 直接索引 fd_table，非法 fd 可导致 panic。 |
| 107 | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--get_mut` | `missing_validation` | BlockCache::get_mut 的 offset + size 可溢出，release 下会绕过边界判断。 |
| 110 | `tg-rcore-tutorial-easy-fs--src--file-rs--next` | `confirmed` | UserBufferIterator 对空 slice 段取 index 0，公开输入可触发 panic。 |
| 112 | `tg-rcore-tutorial-easy-fs--src--file-rs--read_write` | `confirmed` | OpenFlags::read_write 把仅带 CREATE 的 flags 判为可读可写，访问位语义错误。 |
| 113 | `tg-rcore-tutorial-easy-fs--src--layout-rs--as_bytes_mut` | `confirmed` | DirEntry::as_bytes_mut 经 usize 往返构造裸指针，存在严格 provenance/unsafe 风险。 |
| 120 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--create` | `confirmed` | Inode::create 在 inode/block 分配失败路径 unwrap，API 的 Option 语义无法兑现。 |
| 123 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--write_at` | `confirmed` | Inode::write_at 将 usize offset/len 组合截断为 u32，超大写入位置语义错误。 |
| 136 | `tg-rcore-tutorial-signal-defs--src--lib-rs--from` | `confirmed` | SignalNo::from(usize) 先截断为 u8，>255 的调用会映射到错误信号号。 |
| 169 | `tg-rcore-tutorial-syscall--src--time-rs--add` | `confirmed` | TimeSpec::add 只在 tv_nsec > 1e9 时归一化，正好 1e9 时结果非法。 |
| 172 | `tg-rcore-tutorial-syscall--src--user-rs--read` | `confirmed` | 用户态 read 接口接受 &[u8] 却把它作为内核写入缓冲区，API 可变性错误。 |
| 193 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--del_proc` | `confirmed` | del_proc 删除 initproc 且存在子进程时会移除 pid0，后续 initproc unwrap 可 panic。 |
| 197 | `tg-rcore-tutorial-user--src--bin--15matrix-rs--work` | `confirmed` | 15matrix 的 work 循环实际反复平方矩阵，计算 M^(2^times) 而不是预期迭代乘法。 |
| 203 | `tg-rcore-tutorial-user--src--bin--ch8_deadlock_sem1-rs--sem_alloc` | `confirmed` | sem_alloc 忽略 semaphore_down(SEM_BARRIER) 失败，后续同步状态可能继续被修改。 |
| 206 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--kernel_sig_test_stop_cont` | `confirmed` | kernel_sig_test_stop_cont 没有处理 fork 失败，错误路径会按父/子分支继续执行。 |
| 207 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--run` | `confirmed` | sig_tests::run 没有处理 fork 失败，失败 pid 会进入 wait/kill 流程。 |
| 208 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--user_sig_test_multiprocsignals` | `confirmed` | user_sig_test_multiprocsignals 的子进程分支 return 而非 exit，可能继续执行调用方流程。 |

## 误报原因分组

### 误报-原始验证未确认或无有效反例

原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。

数量：23 条。

| # | 原始 ID | 原始 validation |
|---:|---|---|
| 25 | `tg-rcore-tutorial-ch4--src--main-rs--get_mut` | `not_confirmed` |
| 91 | `tg-rcore-tutorial-ch8--src--main-rs--root_ptr` | `not_confirmed` |
| 100 | `tg-rcore-tutorial-ch8--src--virtio_block-rs--virt_to_phys` | `not_confirmed` |
| 104 | `tg-rcore-tutorial-easy-fs--src--bitmap-rs--decomposition` | `not_confirmed` |
| 105 | `tg-rcore-tutorial-easy-fs--src--bitmap-rs--maximum` | `not_confirmed` |
| 106 | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--addr_of_offset` | `not_confirmed` |
| 108 | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--modify` | `not_confirmed` |
| 111 | `tg-rcore-tutorial-easy-fs--src--file-rs--open` | `not_confirmed` |
| 114 | `tg-rcore-tutorial-easy-fs--src--layout-rs--blocks_num_needed` | `not_confirmed` |
| 115 | `tg-rcore-tutorial-easy-fs--src--layout-rs--clear_size` | `not_confirmed` |
| 116 | `tg-rcore-tutorial-easy-fs--src--layout-rs--get_block_id` | `not_confirmed` |
| 117 | `tg-rcore-tutorial-easy-fs--src--layout-rs--write_at` | `not_confirmed` |
| 119 | `tg-rcore-tutorial-easy-fs--src--pipe-rs--write_byte` | `not_confirmed` |
| 122 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--readdir` | `not_confirmed` |
| 128 | `tg-rcore-tutorial-kernel-context--src--lib-rs--sp` | `not_confirmed` |
| 135 | `tg-rcore-tutorial-sbi--src--msbi-rs--getchar` | `not_confirmed` |
| 139 | `tg-rcore-tutorial-signal-impl--src--signal_set-rs--remove_bit` | `not_confirmed` |
| 148 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--init_process` | `not_confirmed` |
| 176 | `tg-rcore-tutorial-syscall--src--user-rs--syscall3` | `not_confirmed` |
| 183 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--make_current_suspend` | `not_confirmed` |
| 184 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--set_manager` | `not_confirmed` |
| 202 | `tg-rcore-tutorial-user--src--bin--ch8_deadlock_sem1-rs--deadlock_test` | `not_confirmed` |
| 204 | `tg-rcore-tutorial-user--src--bin--ch8_deadlock_sem1-rs--sem_dealloc` | `not_confirmed` |

### 误报-生成规格过强或语义错配

生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。

数量：45 条。

| # | 原始 ID | 原始 validation |
|---:|---|---|
| 5 | `tg-rcore-tutorial-ch2--src--main-rs--write` | `confirmed` |
| 6 | `tg-rcore-tutorial-ch3--build-rs--build_apps` | `confirmed` |
| 11 | `tg-rcore-tutorial-ch3--build-rs--objcopy_to_bin` | `confirmed` |
| 15 | `tg-rcore-tutorial-ch3--src--main-rs--write` | `confirmed` |
| 22 | `tg-rcore-tutorial-ch4--src--main-rs--clock_gettime` | `missing_validation` |
| 31 | `tg-rcore-tutorial-ch5--build-rs--is_packaged_build` | `confirmed` |
| 44 | `tg-rcore-tutorial-ch6--src--fs-rs--open` | `confirmed` |
| 48 | `tg-rcore-tutorial-ch6--src--main-rs--kernel_space` | `confirmed` |
| 59 | `tg-rcore-tutorial-ch6--src--virtio_block-rs--write_block` | `confirmed` |
| 60 | `tg-rcore-tutorial-ch7--build-rs--build_user_app` | `confirmed` |
| 62 | `tg-rcore-tutorial-ch7--build-rs--ensure_workspace_table` | `confirmed` |
| 63 | `tg-rcore-tutorial-ch7--src--fs-rs--read` | `confirmed` |
| 64 | `tg-rcore-tutorial-ch7--src--fs-rs--write` | `confirmed` |
| 66 | `tg-rcore-tutorial-ch7--src--main-rs--exec` | `confirmed` |
| 77 | `tg-rcore-tutorial-ch8--build-rs--easy_fs_pack` | `confirmed` |
| 80 | `tg-rcore-tutorial-ch8--build-rs--write_block` | `confirmed` |
| 81 | `tg-rcore-tutorial-ch8--src--fs-rs--write` | `confirmed` |
| 83 | `tg-rcore-tutorial-ch8--src--main-rs--condvar_wait` | `confirmed` |
| 88 | `tg-rcore-tutorial-ch8--src--main-rs--pipe` | `confirmed` |
| 98 | `tg-rcore-tutorial-ch8--src--process-rs--from_elf` | `confirmed` |
| 101 | `tg-rcore-tutorial-console--src--lib-rs--flush_1` | `confirmed` |
| 102 | `tg-rcore-tutorial-console--src--lib-rs--write` | `confirmed` |
| 103 | `tg-rcore-tutorial-console--src--lib-rs--write_str` | `confirmed` |
| 118 | `tg-rcore-tutorial-easy-fs--src--pipe-rs--make_pipe` | `confirmed` |
| 133 | `tg-rcore-tutorial-linker--src--lib-rs--next` | `confirmed` |
| 134 | `tg-rcore-tutorial-sbi--src--lib-rs--set_timer` | `confirmed` |
| 137 | `tg-rcore-tutorial-signal-impl--src--default_action-rs--from` | `confirmed` |
| 138 | `tg-rcore-tutorial-signal-impl--src--lib-rs--handle_signals` | `confirmed` |
| 140 | `tg-rcore-tutorial-sync--src--up-rs--new` | `confirmed` |
| 170 | `tg-rcore-tutorial-syscall--src--user-rs--condvar_signal` | `confirmed` |
| 171 | `tg-rcore-tutorial-syscall--src--user-rs--condvar_wait` | `confirmed` |
| 173 | `tg-rcore-tutorial-syscall--src--user-rs--semaphore_up` | `confirmed` |
| 174 | `tg-rcore-tutorial-syscall--src--user-rs--sigprocmask` | `confirmed` |
| 175 | `tg-rcore-tutorial-syscall--src--user-rs--spawn` | `confirmed` |
| 177 | `tg-rcore-tutorial-syscall--src--user-rs--wait` | `confirmed` |
| 178 | `tg-rcore-tutorial-syscall--src--user-rs--waitpid` | `confirmed` |
| 187 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--wait_any_child` | `confirmed` |
| 188 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--wait_child` | `confirmed` |
| 196 | `tg-rcore-tutorial-user--src--bin--13forktree-rs--fork_tree` | `confirmed` |
| 198 | `tg-rcore-tutorial-user--src--bin--ch5_stride0-rs--count_during` | `confirmed` |
| 199 | `tg-rcore-tutorial-user--src--bin--ch5_stride3-rs--count_during` | `confirmed` |
| 200 | `tg-rcore-tutorial-user--src--bin--ch5_stride4-rs--count_during` | `confirmed` |
| 201 | `tg-rcore-tutorial-user--src--bin--ch5_stride5-rs--count_during` | `confirmed` |
| 205 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--final_sig_test` | `confirmed` |
| 210 | `tg-rcore-tutorial-user--src--lib-rs--pipe_read` | `confirmed` |

### 误报-候选输入违反实际不变量/前置条件

反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。

数量：57 条。

| # | 原始 ID | 原始 validation |
|---:|---|---|
| 1 | `tg-rcore-tutorial-ch1--build-rs--main` | `confirmed` |
| 2 | `tg-rcore-tutorial-ch2--build-rs--build_apps` | `confirmed` |
| 10 | `tg-rcore-tutorial-ch3--build-rs--is_packaged_build` | `confirmed` |
| 12 | `tg-rcore-tutorial-ch3--build-rs--write_app_asm` | `confirmed` |
| 13 | `tg-rcore-tutorial-ch3--build-rs--write_dummy_app_asm` | `confirmed` |
| 14 | `tg-rcore-tutorial-ch3--src--main-rs--clock_gettime` | `confirmed` |
| 19 | `tg-rcore-tutorial-ch4--build-rs--is_packaged_build` | `confirmed` |
| 20 | `tg-rcore-tutorial-ch4--build-rs--write_app_asm` | `confirmed` |
| 21 | `tg-rcore-tutorial-ch4--build-rs--write_dummy_app_asm` | `confirmed` |
| 27 | `tg-rcore-tutorial-ch4--src--main-rs--sbrk` | `confirmed` |
| 34 | `tg-rcore-tutorial-ch5--src--main-rs--map_portal` | `missing_validation` |
| 35 | `tg-rcore-tutorial-ch5--src--main-rs--p_to_v` | `missing_validation` |
| 36 | `tg-rcore-tutorial-ch5--src--main-rs--page_alloc` | `missing_validation` |
| 39 | `tg-rcore-tutorial-ch5--src--process-rs--change_program_brk` | `confirmed` |
| 43 | `tg-rcore-tutorial-ch6--build-rs--read_block` | `confirmed` |
| 49 | `tg-rcore-tutorial-ch6--src--main-rs--map_portal` | `confirmed` |
| 51 | `tg-rcore-tutorial-ch6--src--main-rs--p_to_v` | `missing_validation` |
| 52 | `tg-rcore-tutorial-ch6--src--main-rs--page_alloc` | `confirmed` |
| 54 | `tg-rcore-tutorial-ch6--src--main-rs--v_to_p` | `missing_validation` |
| 57 | `tg-rcore-tutorial-ch6--src--virtio_block-rs--dma_alloc` | `confirmed` |
| 58 | `tg-rcore-tutorial-ch6--src--virtio_block-rs--dma_dealloc` | `confirmed` |
| 67 | `tg-rcore-tutorial-ch7--src--main-rs--getpid` | `confirmed` |
| 69 | `tg-rcore-tutorial-ch7--src--main-rs--page_alloc` | `confirmed` |
| 71 | `tg-rcore-tutorial-ch7--src--main-rs--root_ppn` | `confirmed` |
| 73 | `tg-rcore-tutorial-ch7--src--main-rs--write_1` | `confirmed` |
| 74 | `tg-rcore-tutorial-ch7--src--process-rs--fork` | `confirmed` |
| 75 | `tg-rcore-tutorial-ch7--src--virtio_block-rs--dma_alloc` | `confirmed` |
| 87 | `tg-rcore-tutorial-ch8--src--main-rs--p_to_v` | `missing_validation` |
| 90 | `tg-rcore-tutorial-ch8--src--main-rs--root_ppn` | `missing_validation` |
| 94 | `tg-rcore-tutorial-ch8--src--main-rs--wait` | `confirmed` |
| 96 | `tg-rcore-tutorial-ch8--src--process-rs--exec` | `confirmed` |
| 97 | `tg-rcore-tutorial-ch8--src--process-rs--fork` | `confirmed` |
| 99 | `tg-rcore-tutorial-ch8--src--virtio_block-rs--dma_alloc` | `confirmed` |
| 109 | `tg-rcore-tutorial-easy-fs--src--efs-rs--alloc_inode` | `confirmed` |
| 121 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--find_inode_id` | `confirmed` |
| 124 | `tg-rcore-tutorial-kernel-alloc--src--lib-rs--dealloc` | `missing_validation` |
| 125 | `tg-rcore-tutorial-kernel-alloc--src--lib-rs--init` | `missing_validation` |
| 126 | `tg-rcore-tutorial-kernel-context--src--foreign--mod-rs--new` | `confirmed` |
| 127 | `tg-rcore-tutorial-kernel-context--src--foreign--multislot_portal-rs--calculate_size` | `confirmed` |
| 129 | `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--cloneself` | `missing_validation` |
| 130 | `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--map` | `missing_validation` |
| 131 | `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--map_extern` | `confirmed` |
| 132 | `tg-rcore-tutorial-linker--src--app-rs--next` | `confirmed` |
| 141 | `tg-rcore-tutorial-syscall--build-rs--main` | `confirmed` |
| 179 | `tg-rcore-tutorial-task-manage--src--id-rs--new_1` | `confirmed` |
| 180 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--add` | `confirmed` |
| 181 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--current` | `confirmed` |
| 182 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--make_current_exited` | `confirmed` |
| 185 | `tg-rcore-tutorial-task-manage--src--proc_rel-rs--del_child` | `confirmed` |
| 186 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--del_child` | `confirmed` |
| 189 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--wait_thread` | `confirmed` |
| 190 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--add` | `confirmed` |
| 191 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--add_proc` | `confirmed` |
| 192 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--current` | `confirmed` |
| 194 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--make_current_exited` | `confirmed` |
| 195 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--waittid` | `confirmed` |
| 209 | `tg-rcore-tutorial-user--src--lib-rs--get_time` | `confirmed` |

### 误报-误读抽象/教学桩/非目标代码面

Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。

数量：34 条。

| # | 原始 ID | 原始 validation |
|---:|---|---|
| 23 | `tg-rcore-tutorial-ch4--src--main-rs--deallocate` | `confirmed` |
| 24 | `tg-rcore-tutorial-ch4--src--main-rs--drop_root` | `confirmed` |
| 26 | `tg-rcore-tutorial-ch4--src--main-rs--parse_flags_1` | `missing_validation` |
| 32 | `tg-rcore-tutorial-ch5--src--main-rs--deallocate` | `confirmed` |
| 33 | `tg-rcore-tutorial-ch5--src--main-rs--drop_root` | `confirmed` |
| 45 | `tg-rcore-tutorial-ch6--src--fs-rs--unlink` | `confirmed` |
| 46 | `tg-rcore-tutorial-ch6--src--main-rs--deallocate` | `confirmed` |
| 65 | `tg-rcore-tutorial-ch7--src--main-rs--deallocate` | `confirmed` |
| 142 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--condvar_create` | `confirmed` |
| 143 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--condvar_signal` | `confirmed` |
| 144 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--condvar_wait` | `confirmed` |
| 145 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--exec` | `confirmed` |
| 146 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--exit` | `confirmed` |
| 147 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--getpid` | `confirmed` |
| 149 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--kill` | `confirmed` |
| 150 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--linkat` | `confirmed` |
| 151 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mmap` | `confirmed` |
| 152 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mutex_create` | `missing_validation` |
| 153 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mutex_lock` | `confirmed` |
| 154 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mutex_unlock` | `confirmed` |
| 155 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--open` | `missing_validation` |
| 156 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sbrk` | `confirmed` |
| 157 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sched_yield` | `confirmed` |
| 158 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--semaphore_create` | `confirmed` |
| 159 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--semaphore_down` | `confirmed` |
| 160 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--set_priority` | `confirmed` |
| 161 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sigaction` | `confirmed` |
| 162 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sigprocmask` | `confirmed` |
| 163 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sigreturn` | `confirmed` |
| 164 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--thread_create` | `confirmed` |
| 165 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--trace` | `confirmed` |
| 166 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--unlinkat` | `confirmed` |
| 167 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--wait` | `confirmed` |
| 168 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--write` | `confirmed` |

## 逐条 bug 分析

本表覆盖全部 210 条 Stage0 `MISMATCH`，用于确认每条原始产出都有最终判定和复核理由。

| # | 原始 ID | 原始 validation | 最终分类 | 逐条复核理由 |
|---:|---|---|---|---|
| 1 | `tg-rcore-tutorial-ch1--build-rs--main` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 2 | `tg-rcore-tutorial-ch2--build-rs--build_apps` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 3 | `tg-rcore-tutorial-ch2--build-rs--build_user_app` | `confirmed` | 真 bug | base_address 为 0 时没有移除继承的 BASE_ADDRESS，子 cargo 可能使用旧地址。 |
| 4 | `tg-rcore-tutorial-ch2--build-rs--ensure_tg_user` | `confirmed` | 真 bug | TG_USER_DIR 快路径直接返回，跳过用户仓库/工作区补丁检查。 |
| 5 | `tg-rcore-tutorial-ch2--src--main-rs--write` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 6 | `tg-rcore-tutorial-ch3--build-rs--build_apps` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 7 | `tg-rcore-tutorial-ch3--build-rs--build_user_app` | `confirmed` | 真 bug | 同 #3，ch3 构建脚本会继承父进程 BASE_ADDRESS。 |
| 8 | `tg-rcore-tutorial-ch3--build-rs--ensure_tg_user` | `confirmed` | 真 bug | 同 #4，ch3 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 9 | `tg-rcore-tutorial-ch3--build-rs--ensure_workspace_table` | `confirmed` | 真 bug | 用子串判断是否已有 workspace，注释或普通文本可骗过检查。 |
| 10 | `tg-rcore-tutorial-ch3--build-rs--is_packaged_build` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 11 | `tg-rcore-tutorial-ch3--build-rs--objcopy_to_bin` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 12 | `tg-rcore-tutorial-ch3--build-rs--write_app_asm` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 13 | `tg-rcore-tutorial-ch3--build-rs--write_dummy_app_asm` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 14 | `tg-rcore-tutorial-ch3--src--main-rs--clock_gettime` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 15 | `tg-rcore-tutorial-ch3--src--main-rs--write` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 16 | `tg-rcore-tutorial-ch4--build-rs--build_user_app` | `confirmed` | 真 bug | 同 #3，ch4 构建脚本会继承父进程 BASE_ADDRESS。 |
| 17 | `tg-rcore-tutorial-ch4--build-rs--ensure_tg_user` | `confirmed` | 真 bug | 同 #4，ch4 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 18 | `tg-rcore-tutorial-ch4--build-rs--ensure_workspace_table` | `confirmed` | 真 bug | 同 #9，workspace 检测是子串级别，不是 TOML 结构判断。 |
| 19 | `tg-rcore-tutorial-ch4--build-rs--is_packaged_build` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 20 | `tg-rcore-tutorial-ch4--build-rs--write_app_asm` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 21 | `tg-rcore-tutorial-ch4--build-rs--write_dummy_app_asm` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 22 | `tg-rcore-tutorial-ch4--src--main-rs--clock_gettime` | `missing_validation` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 23 | `tg-rcore-tutorial-ch4--src--main-rs--deallocate` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 24 | `tg-rcore-tutorial-ch4--src--main-rs--drop_root` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 25 | `tg-rcore-tutorial-ch4--src--main-rs--get_mut` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 26 | `tg-rcore-tutorial-ch4--src--main-rs--parse_flags_1` | `missing_validation` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 27 | `tg-rcore-tutorial-ch4--src--main-rs--sbrk` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 28 | `tg-rcore-tutorial-ch4--src--main-rs--write` | `missing_validation` | 真 bug | write 只按起始指针翻译用户缓冲区，跨页区间未完整校验。 |
| 29 | `tg-rcore-tutorial-ch5--build-rs--build_user_app` | `confirmed` | 真 bug | 同 #3，ch5 构建脚本会继承父进程 BASE_ADDRESS。 |
| 30 | `tg-rcore-tutorial-ch5--build-rs--ensure_tg_user` | `confirmed` | 真 bug | 同 #4，ch5 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 31 | `tg-rcore-tutorial-ch5--build-rs--is_packaged_build` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 32 | `tg-rcore-tutorial-ch5--src--main-rs--deallocate` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 33 | `tg-rcore-tutorial-ch5--src--main-rs--drop_root` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 34 | `tg-rcore-tutorial-ch5--src--main-rs--map_portal` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 35 | `tg-rcore-tutorial-ch5--src--main-rs--p_to_v` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 36 | `tg-rcore-tutorial-ch5--src--main-rs--page_alloc` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 37 | `tg-rcore-tutorial-ch5--src--main-rs--wait` | `confirmed` | 真 bug | wait 在 exit_code_ptr 无效时仍可回收子进程，错误路径有可见副作用。 |
| 38 | `tg-rcore-tutorial-ch5--src--main-rs--write_1` | `confirmed` | 真 bug | write_1 只按起始指针翻译用户缓冲区，跨页区间未完整校验。 |
| 39 | `tg-rcore-tutorial-ch5--src--process-rs--change_program_brk` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 40 | `tg-rcore-tutorial-ch6--build-rs--build_user_app` | `confirmed` | 真 bug | 同 #3，ch6 构建脚本会继承父进程 BASE_ADDRESS。 |
| 41 | `tg-rcore-tutorial-ch6--build-rs--ensure_tg_user` | `confirmed` | 真 bug | TG_USER_DIR 可为相对路径，后续构建上下文变化时会产生不稳定路径语义。 |
| 42 | `tg-rcore-tutorial-ch6--build-rs--ensure_workspace_table` | `confirmed` | 真 bug | 同 #9，workspace 检测是子串级别，不是 TOML 结构判断。 |
| 43 | `tg-rcore-tutorial-ch6--build-rs--read_block` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 44 | `tg-rcore-tutorial-ch6--src--fs-rs--open` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 45 | `tg-rcore-tutorial-ch6--src--fs-rs--unlink` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 46 | `tg-rcore-tutorial-ch6--src--main-rs--deallocate` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 47 | `tg-rcore-tutorial-ch6--src--main-rs--exec` | `confirmed` | 真 bug | exec 只按起始指针读取用户字符串，跨页路径名未完整校验。 |
| 48 | `tg-rcore-tutorial-ch6--src--main-rs--kernel_space` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 49 | `tg-rcore-tutorial-ch6--src--main-rs--map_portal` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 50 | `tg-rcore-tutorial-ch6--src--main-rs--open` | `confirmed` | 真 bug | open 对 OpenFlags::from_bits 直接 unwrap，非法 flag 可导致 panic。 |
| 51 | `tg-rcore-tutorial-ch6--src--main-rs--p_to_v` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 52 | `tg-rcore-tutorial-ch6--src--main-rs--page_alloc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 53 | `tg-rcore-tutorial-ch6--src--main-rs--read` | `confirmed` | 真 bug | read 直接索引 fd_table，非法 fd 可导致 panic。 |
| 54 | `tg-rcore-tutorial-ch6--src--main-rs--v_to_p` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 55 | `tg-rcore-tutorial-ch6--src--main-rs--write_1` | `confirmed` | 真 bug | write_1 直接索引 fd_table，非法 fd 可导致 panic。 |
| 56 | `tg-rcore-tutorial-ch6--src--process-rs--fork` | `confirmed` | 真 bug | fork 深拷贝 FileHandle，父子进程不会共享打开文件偏移。 |
| 57 | `tg-rcore-tutorial-ch6--src--virtio_block-rs--dma_alloc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 58 | `tg-rcore-tutorial-ch6--src--virtio_block-rs--dma_dealloc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 59 | `tg-rcore-tutorial-ch6--src--virtio_block-rs--write_block` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 60 | `tg-rcore-tutorial-ch7--build-rs--build_user_app` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 61 | `tg-rcore-tutorial-ch7--build-rs--easy_fs_pack` | `confirmed` | 真 bug | easy_fs_pack 对缺失 app 文件 unwrap，不能按 Result 错误返回。 |
| 62 | `tg-rcore-tutorial-ch7--build-rs--ensure_workspace_table` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 63 | `tg-rcore-tutorial-ch7--src--fs-rs--read` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 64 | `tg-rcore-tutorial-ch7--src--fs-rs--write` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 65 | `tg-rcore-tutorial-ch7--src--main-rs--deallocate` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 66 | `tg-rcore-tutorial-ch7--src--main-rs--exec` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 67 | `tg-rcore-tutorial-ch7--src--main-rs--getpid` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 68 | `tg-rcore-tutorial-ch7--src--main-rs--open` | `missing_validation` | 真 bug | ch7 open 对非法 flags 缺少防御，存在 unwrap/panic 路径。 |
| 69 | `tg-rcore-tutorial-ch7--src--main-rs--page_alloc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 70 | `tg-rcore-tutorial-ch7--src--main-rs--read` | `confirmed` | 真 bug | ch7 read 直接索引 fd_table，非法 fd 可导致 panic。 |
| 71 | `tg-rcore-tutorial-ch7--src--main-rs--root_ppn` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 72 | `tg-rcore-tutorial-ch7--src--main-rs--sigaction` | `confirmed` | 真 bug | sigaction 先写 old_action 再校验新 action，失败路径会修改用户内存。 |
| 73 | `tg-rcore-tutorial-ch7--src--main-rs--write_1` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 74 | `tg-rcore-tutorial-ch7--src--process-rs--fork` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 75 | `tg-rcore-tutorial-ch7--src--virtio_block-rs--dma_alloc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 76 | `tg-rcore-tutorial-ch8--build-rs--build_user_app` | `confirmed` | 真 bug | 同 #3，ch8 构建脚本会继承父进程 BASE_ADDRESS。 |
| 77 | `tg-rcore-tutorial-ch8--build-rs--easy_fs_pack` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 78 | `tg-rcore-tutorial-ch8--build-rs--ensure_tg_user` | `confirmed` | 真 bug | 同 #4，ch8 的 TG_USER_DIR 快路径跳过工作区修补。 |
| 79 | `tg-rcore-tutorial-ch8--build-rs--ensure_workspace_table` | `confirmed` | 真 bug | 同 #9，workspace 检测是子串级别，不是 TOML 结构判断。 |
| 80 | `tg-rcore-tutorial-ch8--build-rs--write_block` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 81 | `tg-rcore-tutorial-ch8--src--fs-rs--write` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 82 | `tg-rcore-tutorial-ch8--src--main-rs--condvar_signal` | `confirmed` | 真 bug | condvar_signal 对非法 condvar id 使用 unwrap/直接索引，用户输入可触发 panic。 |
| 83 | `tg-rcore-tutorial-ch8--src--main-rs--condvar_wait` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 84 | `tg-rcore-tutorial-ch8--src--main-rs--exec` | `confirmed` | 真 bug | ch8 exec 只按起始指针读取用户字符串，跨页路径名未完整校验。 |
| 85 | `tg-rcore-tutorial-ch8--src--main-rs--mutex_lock` | `confirmed` | 真 bug | mutex_lock 阻塞路径把 -1 写入返回寄存器后阻塞，唤醒后用户态仍可看到失败码。 |
| 86 | `tg-rcore-tutorial-ch8--src--main-rs--open` | `confirmed` | 真 bug | ch8 open 对 OpenFlags::from_bits 直接 unwrap，非法 flag 可导致 panic。 |
| 87 | `tg-rcore-tutorial-ch8--src--main-rs--p_to_v` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 88 | `tg-rcore-tutorial-ch8--src--main-rs--pipe` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 89 | `tg-rcore-tutorial-ch8--src--main-rs--read` | `confirmed` | 真 bug | ch8 read 直接索引 fd_table，非法 fd 可导致 panic。 |
| 90 | `tg-rcore-tutorial-ch8--src--main-rs--root_ppn` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 91 | `tg-rcore-tutorial-ch8--src--main-rs--root_ptr` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 92 | `tg-rcore-tutorial-ch8--src--main-rs--semaphore_down` | `confirmed` | 真 bug | semaphore_down 对非法 sem id 缺少检查，直接索引/unwrap 可 panic。 |
| 93 | `tg-rcore-tutorial-ch8--src--main-rs--semaphore_up` | `confirmed` | 真 bug | semaphore_up 对非法 sem id 缺少检查，直接索引/unwrap 可 panic。 |
| 94 | `tg-rcore-tutorial-ch8--src--main-rs--wait` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 95 | `tg-rcore-tutorial-ch8--src--main-rs--write_1` | `confirmed` | 真 bug | ch8 write_1 直接索引 fd_table，非法 fd 可导致 panic。 |
| 96 | `tg-rcore-tutorial-ch8--src--process-rs--exec` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 97 | `tg-rcore-tutorial-ch8--src--process-rs--fork` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 98 | `tg-rcore-tutorial-ch8--src--process-rs--from_elf` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 99 | `tg-rcore-tutorial-ch8--src--virtio_block-rs--dma_alloc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 100 | `tg-rcore-tutorial-ch8--src--virtio_block-rs--virt_to_phys` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 101 | `tg-rcore-tutorial-console--src--lib-rs--flush_1` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 102 | `tg-rcore-tutorial-console--src--lib-rs--write` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 103 | `tg-rcore-tutorial-console--src--lib-rs--write_str` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 104 | `tg-rcore-tutorial-easy-fs--src--bitmap-rs--decomposition` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 105 | `tg-rcore-tutorial-easy-fs--src--bitmap-rs--maximum` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 106 | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--addr_of_offset` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 107 | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--get_mut` | `missing_validation` | 真 bug | BlockCache::get_mut 的 offset + size 可溢出，release 下会绕过边界判断。 |
| 108 | `tg-rcore-tutorial-easy-fs--src--block_cache-rs--modify` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 109 | `tg-rcore-tutorial-easy-fs--src--efs-rs--alloc_inode` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 110 | `tg-rcore-tutorial-easy-fs--src--file-rs--next` | `confirmed` | 真 bug | UserBufferIterator 对空 slice 段取 index 0，公开输入可触发 panic。 |
| 111 | `tg-rcore-tutorial-easy-fs--src--file-rs--open` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 112 | `tg-rcore-tutorial-easy-fs--src--file-rs--read_write` | `confirmed` | 真 bug | OpenFlags::read_write 把仅带 CREATE 的 flags 判为可读可写，访问位语义错误。 |
| 113 | `tg-rcore-tutorial-easy-fs--src--layout-rs--as_bytes_mut` | `confirmed` | 真 bug | DirEntry::as_bytes_mut 经 usize 往返构造裸指针，存在严格 provenance/unsafe 风险。 |
| 114 | `tg-rcore-tutorial-easy-fs--src--layout-rs--blocks_num_needed` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 115 | `tg-rcore-tutorial-easy-fs--src--layout-rs--clear_size` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 116 | `tg-rcore-tutorial-easy-fs--src--layout-rs--get_block_id` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 117 | `tg-rcore-tutorial-easy-fs--src--layout-rs--write_at` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 118 | `tg-rcore-tutorial-easy-fs--src--pipe-rs--make_pipe` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 119 | `tg-rcore-tutorial-easy-fs--src--pipe-rs--write_byte` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 120 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--create` | `confirmed` | 真 bug | Inode::create 在 inode/block 分配失败路径 unwrap，API 的 Option 语义无法兑现。 |
| 121 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--find_inode_id` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 122 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--readdir` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 123 | `tg-rcore-tutorial-easy-fs--src--vfs-rs--write_at` | `confirmed` | 真 bug | Inode::write_at 将 usize offset/len 组合截断为 u32，超大写入位置语义错误。 |
| 124 | `tg-rcore-tutorial-kernel-alloc--src--lib-rs--dealloc` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 125 | `tg-rcore-tutorial-kernel-alloc--src--lib-rs--init` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 126 | `tg-rcore-tutorial-kernel-context--src--foreign--mod-rs--new` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 127 | `tg-rcore-tutorial-kernel-context--src--foreign--multislot_portal-rs--calculate_size` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 128 | `tg-rcore-tutorial-kernel-context--src--lib-rs--sp` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 129 | `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--cloneself` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 130 | `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--map` | `missing_validation` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 131 | `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--map_extern` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 132 | `tg-rcore-tutorial-linker--src--app-rs--next` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 133 | `tg-rcore-tutorial-linker--src--lib-rs--next` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 134 | `tg-rcore-tutorial-sbi--src--lib-rs--set_timer` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 135 | `tg-rcore-tutorial-sbi--src--msbi-rs--getchar` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 136 | `tg-rcore-tutorial-signal-defs--src--lib-rs--from` | `confirmed` | 真 bug | SignalNo::from(usize) 先截断为 u8，>255 的调用会映射到错误信号号。 |
| 137 | `tg-rcore-tutorial-signal-impl--src--default_action-rs--from` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 138 | `tg-rcore-tutorial-signal-impl--src--lib-rs--handle_signals` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 139 | `tg-rcore-tutorial-signal-impl--src--signal_set-rs--remove_bit` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 140 | `tg-rcore-tutorial-sync--src--up-rs--new` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 141 | `tg-rcore-tutorial-syscall--build-rs--main` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 142 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--condvar_create` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 143 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--condvar_signal` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 144 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--condvar_wait` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 145 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--exec` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 146 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--exit` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 147 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--getpid` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 148 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--init_process` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 149 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--kill` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 150 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--linkat` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 151 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mmap` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 152 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mutex_create` | `missing_validation` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 153 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mutex_lock` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 154 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--mutex_unlock` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 155 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--open` | `missing_validation` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 156 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sbrk` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 157 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sched_yield` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 158 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--semaphore_create` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 159 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--semaphore_down` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 160 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--set_priority` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 161 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sigaction` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 162 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sigprocmask` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 163 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--sigreturn` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 164 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--thread_create` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 165 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--trace` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 166 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--unlinkat` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 167 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--wait` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 168 | `tg-rcore-tutorial-syscall--src--kernel--mod-rs--write` | `confirmed` | 误报-误读抽象/教学桩/非目标代码面 | Stage0 命中 trait 默认方法、教程占位实现、cfg 非目标分支或非实际调度入口，不能代表具体运行实现 bug。 |
| 169 | `tg-rcore-tutorial-syscall--src--time-rs--add` | `confirmed` | 真 bug | TimeSpec::add 只在 tv_nsec > 1e9 时归一化，正好 1e9 时结果非法。 |
| 170 | `tg-rcore-tutorial-syscall--src--user-rs--condvar_signal` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 171 | `tg-rcore-tutorial-syscall--src--user-rs--condvar_wait` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 172 | `tg-rcore-tutorial-syscall--src--user-rs--read` | `confirmed` | 真 bug | 用户态 read 接口接受 &[u8] 却把它作为内核写入缓冲区，API 可变性错误。 |
| 173 | `tg-rcore-tutorial-syscall--src--user-rs--semaphore_up` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 174 | `tg-rcore-tutorial-syscall--src--user-rs--sigprocmask` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 175 | `tg-rcore-tutorial-syscall--src--user-rs--spawn` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 176 | `tg-rcore-tutorial-syscall--src--user-rs--syscall3` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 177 | `tg-rcore-tutorial-syscall--src--user-rs--wait` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 178 | `tg-rcore-tutorial-syscall--src--user-rs--waitpid` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 179 | `tg-rcore-tutorial-task-manage--src--id-rs--new_1` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 180 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--add` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 181 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--current` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 182 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--make_current_exited` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 183 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--make_current_suspend` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 184 | `tg-rcore-tutorial-task-manage--src--proc_manage-rs--set_manager` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 185 | `tg-rcore-tutorial-task-manage--src--proc_rel-rs--del_child` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 186 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--del_child` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 187 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--wait_any_child` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 188 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--wait_child` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 189 | `tg-rcore-tutorial-task-manage--src--proc_thread_rel-rs--wait_thread` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 190 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--add` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 191 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--add_proc` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 192 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--current` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 193 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--del_proc` | `confirmed` | 真 bug | del_proc 删除 initproc 且存在子进程时会移除 pid0，后续 initproc unwrap 可 panic。 |
| 194 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--make_current_exited` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 195 | `tg-rcore-tutorial-task-manage--src--thread_manager-rs--waittid` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 196 | `tg-rcore-tutorial-user--src--bin--13forktree-rs--fork_tree` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 197 | `tg-rcore-tutorial-user--src--bin--15matrix-rs--work` | `confirmed` | 真 bug | 15matrix 的 work 循环实际反复平方矩阵，计算 M^(2^times) 而不是预期迭代乘法。 |
| 198 | `tg-rcore-tutorial-user--src--bin--ch5_stride0-rs--count_during` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 199 | `tg-rcore-tutorial-user--src--bin--ch5_stride3-rs--count_during` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 200 | `tg-rcore-tutorial-user--src--bin--ch5_stride4-rs--count_during` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 201 | `tg-rcore-tutorial-user--src--bin--ch5_stride5-rs--count_during` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 202 | `tg-rcore-tutorial-user--src--bin--ch8_deadlock_sem1-rs--deadlock_test` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 203 | `tg-rcore-tutorial-user--src--bin--ch8_deadlock_sem1-rs--sem_alloc` | `confirmed` | 真 bug | sem_alloc 忽略 semaphore_down(SEM_BARRIER) 失败，后续同步状态可能继续被修改。 |
| 204 | `tg-rcore-tutorial-user--src--bin--ch8_deadlock_sem1-rs--sem_dealloc` | `not_confirmed` | 误报-原始验证未确认或无有效反例 | 原始 validation 为 not_confirmed，或复核时没有找到能触发规格违背的有效执行路径。 |
| 205 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--final_sig_test` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |
| 206 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--kernel_sig_test_stop_cont` | `confirmed` | 真 bug | kernel_sig_test_stop_cont 没有处理 fork 失败，错误路径会按父/子分支继续执行。 |
| 207 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--run` | `confirmed` | 真 bug | sig_tests::run 没有处理 fork 失败，失败 pid 会进入 wait/kill 流程。 |
| 208 | `tg-rcore-tutorial-user--src--bin--sig_tests-rs--user_sig_test_multiprocsignals` | `confirmed` | 真 bug | user_sig_test_multiprocsignals 的子进程分支 return 而非 exit，可能继续执行调用方流程。 |
| 209 | `tg-rcore-tutorial-user--src--lib-rs--get_time` | `confirmed` | 误报-候选输入违反实际不变量/前置条件 | 反例需要破坏 Cargo/目标架构/页表/文件系统/进程管理等已有不变量，或依赖实际调用方不会传入的内部状态。 |
| 210 | `tg-rcore-tutorial-user--src--lib-rs--pipe_read` | `confirmed` | 误报-生成规格过强或语义错配 | 生成 spec 把日志、错误文案、一次性副作用、完整 POSIX/Unix 语义、测试程序意图等外部假设写成硬约束；源码行为与项目语义不冲突。 |

## 复核备注

- `missing_validation` 不自动等于误报；#28、#68、#107 仍按源码复核为真 bug。
- 对 tutorial/教学仓库，本次把明确的占位实现、trait 默认方法、cfg 非目标分支和测试 benchmark 口径，与内核/库的可运行行为分开判定。
- 对文件系统、进程管理、页表等内部模块，只有能由公开 API 或实际调用链触达的违背才归为真 bug；单纯破坏内部不变量构造出的状态归为误报。
