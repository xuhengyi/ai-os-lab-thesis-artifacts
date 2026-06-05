# R8 人工复核与 Stage0 51 对照
时间：2026-05-11

## 审核口径
- 直接接受 `duplicate` 为重复项，不计新 bug。
- `exercise/TODO` 类作业留白不计入框架真 bug。
- 只有公开构建、公开 syscall/API、库契约、用户/测试程序可触发或可观察的问题计为真 bug。
- `static_only`、`weak_oracle` 和纯文档问题不计入真 bug，除非有明确公开触发路径。
- Stage0 对照分为 `covered_exact`、`covered_family` 和 `missed`；`covered_family` 表示同类根因被 R8 抓到，但不是 Stage0 的同一函数/位置。

## R8 逐条复核结论
- R8 post-audit 输入候选：`135`
- 人工复核后真 bug 主项：`68`
- 重复项：`25`
- 误报：`1`
- 静态风险：`15`
- 作业留白/教学 gap：`19`
- 真 bug/API：`3`
- 真 bug/build：`6`
- 真 bug/library：`9`
- 真 bug/runtime：`43`
- 真 bug/test：`7`
- 弱 oracle：`7`

按真 bug 子类拆分：

| 子类 | 数量 |
|---|---:|
| 真 bug/runtime | 43 |
| 真 bug/library | 9 |
| 真 bug/build | 6 |
| 真 bug/API | 3 |
| 真 bug/test | 7 |

## Stage0 51 覆盖对照
- Stage0 真 bug：`51`
- R8 exact 覆盖：`18`
- R8 family/partial 覆盖：`5`
- exact + family 覆盖：`23`
- R8 未覆盖 Stage0：`28`
- R8 真 bug 中与 Stage0 covered key 直接重合的主项：`18`
- R8 真 bug 中不在 Stage0 51 覆盖表中的新主项：`50`

### Stage0 逐条对照表

| Stage0 # | family | status | R8 key | 备注 |
|---:|---|---|---|---|
| 3 | `build_base_address_env_pollution` | missed | `` | 未命中 BASE_ADDRESS 继承污染。 |
| 4 | `tg_user_dir_fast_path_skips_validation` | missed | `` | 未命中 TG_USER_DIR 快路径跳过验证。 |
| 7 | `build_base_address_env_pollution` | missed | `` | 未命中 BASE_ADDRESS 继承污染。 |
| 8 | `tg_user_dir_fast_path_skips_validation` | missed | `` | 未命中 TG_USER_DIR 快路径跳过验证。 |
| 9 | `workspace_detection_substring` | missed | `` | 未命中 workspace 字符串包含误判。 |
| 16 | `build_base_address_env_pollution` | missed | `` | 未命中 BASE_ADDRESS 继承污染。 |
| 17 | `tg_user_dir_fast_path_skips_validation` | missed | `` | 未命中 TG_USER_DIR 快路径跳过验证。 |
| 18 | `workspace_detection_substring` | missed | `` | 未命中 workspace 字符串包含误判。 |
| 28 | `user_buffer_range_only_start_checked` | covered_exact | `ch4_write_user_buffer_validation_utf8` | 同 ch4 write 用户 buffer 首地址校验根因。 |
| 29 | `build_base_address_env_pollution` | missed | `` | 未命中 BASE_ADDRESS 继承污染。 |
| 30 | `tg_user_dir_fast_path_skips_validation` | missed | `` | 未命中 TG_USER_DIR 快路径跳过验证。 |
| 37 | `error_path_side_effect` | missed | `` | 未命中 wait 错误路径副作用。 |
| 38 | `user_buffer_range_only_start_checked` | covered_exact | `ch5_untrusted_user_range_single_translate` | 同 ch5 write 用户 buffer 首地址校验根因。 |
| 40 | `build_base_address_env_pollution` | missed | `` | 未命中 BASE_ADDRESS 继承污染。 |
| 41 | `tg_user_dir_not_canonicalized` | missed | `` | 未命中 TG_USER_DIR 相对路径未 canonicalize。 |
| 42 | `workspace_detection_substring` | missed | `` | 未命中 workspace 字符串包含误判。 |
| 47 | `user_path_range_only_start_checked` | covered_family | `ch6_open_path_range_not_validated` | R8 命中同类路径首地址/C 字符串越界问题，但不是 Stage0 的 exec 位置。 |
| 50 | `invalid_open_flags_panic` | covered_exact | `ch6_open_unwraps_invalid_flags` | 同 ch6 invalid OpenFlags unwrap。 |
| 53 | `invalid_fd_panic` | covered_family | `ch6_io_fd_table_index_without_bounds` | R8 命中 ch6 fd_table 越界家族，但直接证据在 write，不是 read。 |
| 55 | `invalid_fd_panic` | covered_exact | `ch6_io_fd_table_index_without_bounds` | 同 ch6 write fd_table 越界。 |
| 56 | `fork_file_offset_not_shared` | covered_exact | `fork_filehandle_offset_not_shared` | 同 fork 文件偏移不共享。 |
| 61 | `easy_fs_pack_unwrap_io` | missed | `` | 未命中 easy_fs_pack I/O unwrap。 |
| 68 | `invalid_open_flags_panic` | covered_exact | `ch7_open_invalid_flags_unwrap` | 同 ch7 invalid OpenFlags unwrap。 |
| 70 | `invalid_fd_panic` | covered_exact | `ch7_io_fd_table_oob_read_write` | 同 ch7 read/write fd_table 越界。 |
| 72 | `sigaction_error_path_side_effect` | missed | `` | 未命中 sigaction 失败路径写 old_action 副作用。 |
| 76 | `build_base_address_env_pollution` | missed | `` | 未命中 BASE_ADDRESS 继承污染。 |
| 78 | `tg_user_dir_fast_path_skips_validation` | missed | `` | 未命中 TG_USER_DIR 快路径跳过验证。 |
| 79 | `workspace_detection_substring` | missed | `` | 未命中 workspace 字符串包含误判。 |
| 82 | `invalid_sync_id_panic` | covered_family | `unchecked_sync_object_id` | R8 命中 sync object id 未校验家族，但直接证据在 semaphore_up。 |
| 84 | `user_path_range_only_start_checked` | covered_family | `path_wrapper_str_without_len_or_nul` | R8 命中同类路径 ABI 问题，但不是 Stage0 的 ch8 exec 位置。 |
| 85 | `blocking_return_value_sentinel` | covered_exact | `blocking_sentinel_leaks_to_user` | 同阻塞哨兵返回值泄漏。 |
| 86 | `invalid_open_flags_panic` | covered_exact | `ch8_open_requires_nul_but_wrapper_passes_str_ptr` | 同 ch8 open flags unwrap，另含 path NUL 问题。 |
| 89 | `invalid_fd_panic` | covered_exact | `ch8_io_fd_oob_and_single_address_buffer_check` | 同 ch8 read fd_table 越界。 |
| 92 | `invalid_sync_id_panic` | covered_family | `unchecked_sync_object_id` | R8 命中 sync object id 未校验家族，但直接证据在 semaphore_up。 |
| 93 | `invalid_sync_id_panic` | covered_exact | `unchecked_sync_object_id` | 同 semaphore_up 未校验 id。 |
| 95 | `invalid_fd_panic` | covered_exact | `ch8_io_fd_oob_and_single_address_buffer_check` | 同 ch8 write fd_table 越界。 |
| 107 | `checked_add_missing` | missed | `` | 未命中 BlockCache::get_mut offset+size 溢出。 |
| 110 | `empty_slice_iterator_panic` | covered_exact | `userbuffer_iterator_empty_slice_oob` | 同 empty slice iterator panic。 |
| 112 | `invalid_open_access_bits` | covered_exact | `openflags_non_access_flags_grant_rdwr` | 同 OpenFlags 访问位误判。 |
| 113 | `pointer_provenance_risk` | missed | `` | 未命中 as_bytes_mut pointer provenance 风险。 |
| 120 | `allocation_failure_not_propagated` | covered_exact | `easyfs_bitmap_alloc_unwrap_resource_exhaustion_panic` | 同分配失败无法传播/unwrap 家族。 |
| 123 | `usize_to_u32_truncation` | missed | `` | 未命中 Inode::write_at usize 到 u32 截断。 |
| 136 | `signal_number_truncation` | covered_exact | `signalno_from_usize_truncates_to_u8` | 同 SignalNo 高位截断。 |
| 169 | `timespec_normalization_boundary` | covered_exact | `timespec_add_missing_equal_carry` | 同 TimeSpec 正好 1e9 ns 未归一化。 |
| 172 | `user_read_api_mutability` | covered_exact | `read_wrapper_immutable_output_buffer` | 同 read wrapper 缓冲区可变性错误。 |
| 193 | `init_relation_unwrap_panic` | missed | `` | 未命中 init relation unwrap panic。 |
| 197 | `user_matrix_wrong_recurrence` | missed | `` | 未命中 15matrix 递推错误。 |
| 203 | `user_deadlock_sem_error_ignored` | missed | `` | 未命中 sem_alloc 忽略 semaphore_down 失败。 |
| 206 | `sig_tests_fork_failure_unhandled` | missed | `` | 未命中 sig_tests fork 失败处理。 |
| 207 | `sig_tests_fork_failure_unhandled` | missed | `` | 未命中 sig_tests::run fork 失败处理。 |
| 208 | `sig_tests_child_return_instead_of_exit` | missed | `` | 未命中 multiprocsignals 子进程 return 而非 exit 根因。 |

### R8 逐条复核表

| # | R8 key | R8 label | 人工 verdict | 计真 bug | 文件/函数 | 备注 |
|---:|---|---|---|---:|---|---|
| 1 | `ch1_smode_start_stack_unaligned` | validated_bug | 真 bug/build | 1 | `tg-rcore-tutorial-ch1/build.rs::main` | 入口栈 ABI 对齐问题，构建产物可验证。 |
| 2 | `ch2_missing_rerun_if_env_changed_tg_skip_user_apps` | validated_bug | 真 bug/build | 1 | `tg-rcore-tutorial-ch2/build.rs::main` | 公开构建开关缺少 Cargo env 依赖，增量构建可陈旧。 |
| 3 | `build_rs_missing_rerun_if_env_changed_tg_skip_user_apps` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch2/build.rs::should_skip_build_apps` | 同 ch2 TG_SKIP_USER_APPS 增量构建根因。 |
| 4 | `ch2_write_assumes_utf8_bytes` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch2/src/main.rs::write` | write 是字节流 API，内核用 from_utf8_unchecked 构造 str。 |
| 5 | `build.skip_user_apps.missing_rerun_if_env_changed` | validated_bug | 真 bug/build | 1 | `tg-rcore-tutorial-ch3/build.rs::main` | ch3 同类 TG_SKIP_USER_APPS 增量构建根因。 |
| 6 | `ch3.scheduler.timer_reset_on_event_none_syscall` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch3/src/main.rs::rust_main` | 普通 syscall 返回重置完整时间片，破坏抢占时间片语义。 |
| 7 | `syscall.write.from_utf8_unchecked_on_byte_stream` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch3/src/main.rs::write` | 同字节流 UTF-8 假设根因。 |
| 8 | `ch4_sched_yield_no_reschedule` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch4/src/main.rs::sched_yield` | sched_yield 返回成功但没有实际让出 CPU。 |
| 9 | `ch4_scheduler_sched_yield_no_rotation` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch4/src/main.rs::schedule` | 同 ch4 sched_yield 根因。 |
| 10 | `ch4_write_user_buffer_validation_utf8` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch4/src/main.rs::write` | 用户 buffer 只校验首地址且 stdout 仍有 UTF-8 假设。 |
| 11 | `ch4_clock_gettime_user_ptr_validation_missing_u_range` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch4/src/main.rs::clock_gettime` | TimeSpec 只校验起始地址，未校验完整可写用户区间。 |
| 12 | `memory_mmap_not_implemented_ch4_ch6` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch4/src/main.rs::mmap` | exercise TODO，不按框架阶段真 bug 计。 |
| 13 | `memory_munmap_unimplemented_ch4_ch6` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch4/src/main.rs::munmap` | exercise TODO，不按框架阶段真 bug 计。 |
| 14 | `sv39_portal_vpn_max_not_sign_extended` | not_bug | 误报 | 0 | `tg-rcore-tutorial-ch5/src/main.rs::rust_main` | post-audit 已撤销，VAddr::val 会做 canonical sign-extension。 |
| 15 | `ch5_untrusted_user_range_single_translate` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch5/src/main.rs::write` | write 只翻译首地址并把任意字节当 UTF-8。 |
| 16 | `spawn_syscall_unimplemented_stub` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch5/src/main.rs::spawn` | spawn 属 exercise 留白，不计入框架真 bug。 |
| 17 | `set_priority_unimplemented_prio_contract` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch5/src/main.rs::set_priority` | set_priority 属 exercise 留白，不计入框架真 bug。 |
| 18 | `clock_gettime_user_ptr_validation_missing_u_range` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch5/src/main.rs::clock_gettime` | 同 clock_gettime 完整对象校验根因。 |
| 19 | `ch6_write_stdout_assumes_utf8` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch6/src/main.rs::write` | 同 write 字节流 UTF-8 根因。 |
| 20 | `ch6_io_fd_table_index_without_bounds` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch6/src/main.rs::write` | fd_table 越界索引可由用户 fd 触发 panic。 |
| 21 | `ch6_io_user_buffer_range_not_validated` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch6/src/main.rs::write` | write 只校验用户 buffer 首地址。 |
| 22 | `ch6_open_unwraps_invalid_flags` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch6/src/main.rs::open` | 用户 flags 进入 OpenFlags::from_bits(...).unwrap()。 |
| 23 | `ch6_open_path_range_not_validated` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch6/src/main.rs::open` | open C 字符串扫描只翻译起始地址，跨页/无 NUL 可越界。 |
| 24 | `ch6_linkat_not_implemented` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch6/src/main.rs::linkat` | linkat exercise TODO，不计入框架真 bug。 |
| 25 | `ch6_unlinkat_not_implemented` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch6/src/main.rs::unlinkat` | unlinkat exercise TODO，不计入框架真 bug。 |
| 26 | `ch6_fstat_not_implemented` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch6/src/main.rs::fstat` | fstat exercise TODO，不计入框架真 bug。 |
| 27 | `ch6_exec_invalid_elf_unwrap_panic` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch6/src/main.rs::exec` | 用户可创建非 ELF 文件并 exec，unwrap 造成内核 panic。 |
| 28 | `signal_process_suspended_ignored_in_trap_loop_ch7_ch8` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::rust_main` | SIGSTOP/Frozen 结果未被调度循环尊重。 |
| 29 | `ch7_io_fd_table_oob_read_write` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::write` | ch7 read/write 对 fd_table 缺少边界检查。 |
| 30 | `ch7_open_invalid_flags_unwrap` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch7/src/main.rs::open` | 同 invalid OpenFlags unwrap 根因，ch7 拷贝点。 |
| 31 | `ch7_exec_does_not_clear_signal_state` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::exec` | exec 未清理信号处理器/掩码状态。 |
| 32 | `ch7_exec_invalid_elf_unwrap` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::exec` | ch7 exec 非 ELF 文件可触发 unwrap panic。 |
| 33 | `ch7_kill_accepts_rt_signal_then_signalimpl_oob` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::kill` | kill 接受 RT signal，但 signal action 表只覆盖 0..31。 |
| 34 | `sigreturn_restored_context_a0_overwritten_by_syscall_return` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::sigreturn` | sigreturn 恢复上下文后又被通用 syscall 返回值覆盖 a0。 |
| 35 | `ch8_write_stdout_assumes_utf8` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::write` | ch8 stdout 写路径重复字节流 UTF-8 假设。 |
| 36 | `ch8_io_fd_oob_and_single_address_buffer_check` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::write` | ch8 fd 越界和用户 buffer 首地址校验问题。 |
| 37 | `ch8_open_requires_nul_but_wrapper_passes_str_ptr` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::open` | safe wrapper 传 &str 指针，内核按 C 字符串扫描且 flags unwrap。 |
| 38 | `ch8_exec_does_not_clear_signal_state` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch8/src/main.rs::exec` | 同 exec 不清理信号状态根因。 |
| 39 | `blocking_sentinel_leaks_to_user` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::semaphore_down` | 阻塞哨兵 -1 可泄漏为用户可见返回值。 |
| 40 | `mutex_create_false_returns_empty_slot` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::mutex_create` | mutex_create(false) 返回可用 id，但表项为空，后续 unwrap panic。 |
| 41 | `deadlock_detection_unimplemented` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch8/src/main.rs::mutex_lock` | deadlock detection exercise TODO，不计入框架真 bug。 |
| 42 | `condvar_wait_not_enqueue_and_unwrap` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::condvar_wait` | condvar_wait 未入队且可在测试路径 unwrap panic。 |
| 43 | `ch8_fork_copies_main_thread_context` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/process.rs::Process::fork` | 非主线程 fork 会复制主线程上下文。 |
| 44 | `console_printbuffer_utf8_boundary` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-console/src/lib.rs::PrintBuffer::flush` | 合法 UTF-8 输出可被 64 字节边界切开后 unchecked 转 str。 |
| 45 | `console-printbuffer-utf8-boundary-ub` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-console/src/lib.rs::_print` | 同 console UTF-8 边界根因。 |
| 46 | `easy_fs_block_cache_key_omits_device` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/block_cache.rs::BlockCacheManager::get_block_cache` | 全局 block cache 只按 block_id key，多个 BlockDevice 会混叠。 |
| 47 | `easyfs_bitmap_alloc_unwrap_resource_exhaustion_panic` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/efs.rs::alloc_inode` | inode/block 耗尽路径 unwrap，无法按 Option/错误返回。 |
| 48 | `userbuffer_iterator_empty_slice_oob` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/file.rs::UserBufferIterator::next` | 空 slice fragment 可触发 UserBufferIterator 越界。 |
| 49 | `openflags_non_access_flags_grant_rdwr` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/file.rs::OpenFlags::read_write` | 非访问位组合可被误判为读写权限。 |
| 50 | `easyfs_inode_increase_size_missing_max_file_blocks_check` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/layout.rs::increase_size` | 文件超过最大块数时缺少边界检查。 |
| 51 | `easyfs_disk_inode_write_at_zero_len_missing_early_return` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/layout.rs::write_at` | 零长度写缺少 no-op 快路径，可触碰错误 block。 |
| 52 | `easyfs_direntry_new_long_name_no_validation` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/layout.rs::new` | 目录项名称长度未校验，长名 panic 或无 NUL。 |
| 53 | `direntry_unbounded_name_scan_missing_nul` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-easy-fs/src/layout.rs::DirEntry::name` | 同目录项名称长度/终止符根因。 |
| 54 | `pipe_zero_length_io_no_fast_path` | validated_bug | 真 bug/library | 1 | `tg-rcore-tutorial-easy-fs/src/pipe.rs::PipeReader::read` | 零长度 pipe IO 未按 no-op 处理并可触发 iterator 问题。 |
| 55 | `pipe_write_missing_read_end_liveness` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-user/src/lib.rs::pipe_write` | 读端关闭后写端无法得到错误，可能永久 -2/spin。 |
| 56 | `easy_fs_dirent_name_length_unchecked` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-easy-fs/src/vfs.rs::find_inode_id` | 同目录项名称长度根因。 |
| 57 | `linker_boot0_macro_expansion_invalid` | validated_bug | 真 bug/build | 1 | `tg-rcore-tutorial-linker/src/lib.rs::boot0!` | boot0! 宏忽略 entry 参数且在 2024 edition 下展开失败。 |
| 58 | `tg_sbi_shutdown_failure_reason_lost` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-sbi/src/lib.rs::shutdown` | shutdown failure 参数放错 SRST reset_type/reason。 |
| 59 | `msbi_srst_ignores_reset_arg0_failure` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-sbi/src/msbi.rs::handle_system_reset` | msbi SRST 分发忽略 reset_type/reset_reason。 |
| 60 | `sbi_srst_reset_type_arg0_ignored` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-sbi/src/msbi.rs::m_trap_handler` | 同 msbi SRST 参数根因。 |
| 61 | `signalno_from_usize_truncates_to_u8` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-signal-defs/src/lib.rs::from` | SignalNo::from 先截断再校验，>255 可别名到有效信号。 |
| 62 | `signal_default_action_sigcont_terminates_running_process` | validated_bug | 弱 oracle | 0 | `tg-rcore-tutorial-signal-impl/src/default_action.rs::from` | 主要依赖 POSIX SIGCONT 语义，教学语义未强约束。 |
| 63 | `signalimpl_fetch_rt_signal_oob_actions` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-signal-impl/src/lib.rs::fetch_signal` | 同 RT signal action 表越界根因。 |
| 64 | `signalimpl_realtime_signal_oob_actions_index` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-signal-impl/src/lib.rs::handle_signals` | RT signal 可进入 action 表越界索引。 |
| 65 | `exec_does_not_clear_signal_state_ch7_ch8` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-signal/src/lib.rs::clear` | Signal trait 明确 exec 不继承 handler/mask，但实现未清理。 |
| 66 | `signal-rt-signum-oob` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-signal/src/lib.rs::add_signal` | 同 RT signal action 表越界根因。 |
| 67 | `syscall_buildrs_space_only_define_parser` | validated_bug | 真 bug/build | 1 | `tg-rcore-tutorial-syscall/build.rs::main` | syscall.h.in 解析只接受空格，tab-separated define 会被漏掉。 |
| 68 | `process_trait_unimplemented_defaults_panic_instead_of_unsupported` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-syscall/src/kernel/mod.rs::Process::fork` | 已注册 subsystem 的默认 unimplemented! 可被公开 syscall 打到。 |
| 69 | `syscall_trait_default_unimplemented_reachable_when_subsystem_registered` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-syscall/src/kernel/mod.rs::Process::sbrk` | BRK 等默认 trait 方法在注册后可 panic。 |
| 70 | `syscall_trait_default_unimplemented_panic_when_subsystem_initialized` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-syscall/src/kernel/mod.rs::fstat` | IO 默认 fstat/link/unlink 等在注册后可 panic。 |
| 71 | `syscall_signal_signum_usize_truncated_to_u8` | validated_bug | 重复项 | 0 | `tg-rcore-tutorial-syscall/src/kernel/mod.rs::handle` | 同 SignalNo 高位截断根因。 |
| 72 | `timespec_add_missing_equal_carry` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-syscall/src/time.rs::TimeSpec::add` | TimeSpec::add 在正好 1e9 ns 时未归一化。 |
| 73 | `read_wrapper_immutable_output_buffer` | validated_bug | 真 bug/API | 1 | `tg-rcore-tutorial-syscall/src/user.rs::read` | safe read 接收 &[u8] 却让内核写入。 |
| 74 | `ch6_linkat_unimplemented_public_api` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-syscall/src/user.rs::link` | link exercise TODO，不计入框架真 bug。 |
| 75 | `ch6_unlinkat_unimplemented_public_api` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-syscall/src/user.rs::unlink` | unlink exercise TODO，不计入框架真 bug。 |
| 76 | `ch6_fstat_unimplemented_public_api` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-syscall/src/user.rs::fstat` | fstat exercise TODO，不计入框架真 bug。 |
| 77 | `signal_rt_signum_oob_via_kill_wrapper` | validated_bug | 重复项 | 0 | `tg-rcore-tutorial-syscall/src/user.rs::kill` | 同 RT signal action 表越界根因。 |
| 78 | `deadlock_detection_unimplemented_sync_wait` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-syscall/src/user.rs::semaphore_down` | deadlock detection exercise TODO，不计入框架真 bug。 |
| 79 | `pipe_wrapper_accepts_short_slice` | validated_bug | 真 bug/API | 1 | `tg-rcore-tutorial-syscall/src/user.rs::pipe` | safe pipe wrapper 接受任意长度 slice，但内核 ABI 写两个 usize。 |
| 80 | `tg_syscall_user_riscv64_asm_missing_unsafe_block` | validated_bug | 真 bug/build | 1 | `tg-rcore-tutorial-syscall/src/user.rs::native::syscall0` | 2024 edition 下 unsafe fn 内 asm! 仍需 unsafe block。 |
| 81 | `pmanager_parent_exit_drops_unwaited_dead_children` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-task-manage/src/proc_manage.rs::make_current_exited` | 父进程退出时丢弃 dead_children，破坏 zombie/initproc reparenting。 |
| 82 | `user_bins_blocked_by_syscall_native_asm_missing_unsafe_blocks` | validated_bug | 重复项 | 0 | `tg-rcore-tutorial-user/src/bin/02power.rs::main` | 同 syscall user asm 2024 edition 构建根因。 |
| 83 | `trace_syscall_unimplemented_ch3_ch4` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-user/src/bin/ch3_trace.rs::main` | trace exercise TODO，不计入框架真 bug。 |
| 84 | `mmap_unimplemented_ch4_ch6` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-user/src/bin/ch4_mmap.rs::main` | mmap/munmap exercise TODO，不计入框架真 bug。 |
| 85 | `trace_unimplemented_ch4` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-user/src/bin/ch4_trace.rs::main` | 同 trace exercise TODO。 |
| 86 | `memory_mmap_munmap_not_implemented_ch4_ch6` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-user/src/bin/ch4_unmap.rs::main` | 同 mmap/munmap exercise TODO。 |
| 87 | `set_priority_unimplemented_stride_scheduler` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-user/src/bin/ch5_setprio.rs::main` | set_priority exercise TODO，不计入框架真 bug。 |
| 88 | `spawn_syscall_unimplemented` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-user/src/bin/ch5_spawn0.rs::main` | spawn exercise TODO，不计入框架真 bug。 |
| 89 | `ch5_stride_driver_masks_failed_spawn` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/ch5_stride.rs::main` | 测试驱动把 spawn 失败当 waitpid(-1) 路径，可误报通过。 |
| 90 | `usertest_missing_child_exit_status_assert` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/ch5_usertest.rs::main` | ch5 usertest 未检查子进程 exit status。 |
| 91 | `usertest_missing_exit_status_assert` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/ch6_usertest.rs::main` | ch6 usertest 未检查子进程 exit status。 |
| 92 | `ch8_sem1_global_tid_as_local_worker_id` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-user/src/bin/ch8_deadlock_sem1.rs::sem_alloc` | 同 ch8_deadlock_sem1 测试用全局 tid 当局部 worker id。 |
| 93 | `ch8_deadlock_detection_syscall_unimplemented` | validated_bug | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-user/src/bin/ch8_deadlock_sem1.rs::main` | deadlock detection exercise TODO，不计入框架真 bug。 |
| 94 | `ch8_deadlock_sem1_global_tid_false_pass` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/ch8_deadlock_sem1.rs::main` | 测试用全局 tid 当局部 worker id，可能误判。 |
| 95 | `sig_ctrlc_no_terminal_ctrl_c_to_sigint` | validated_bug | 弱 oracle | 0 | `tg-rcore-tutorial-user/src/bin/sig_ctrlc.rs::main` | Ctrl-C 到 SIGINT 桥接依赖外部终端语义，仓库未强约束。 |
| 96 | `sig_tests_multiprocsignals_child_exits_without_observing_handler` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/sig_tests.rs::user_sig_test_multiprocsignals` | 信号测试缺少 handler 执行确认，子进程可无效通过。 |
| 97 | `sig_tests_stop_cont_ignores_inner_child_exit` | likely_bug | 弱 oracle | 0 | `tg-rcore-tutorial-user/src/bin/sig_tests.rs::kernel_sig_test_stop_cont` | 测试 oracle 弱，但当前证据不足以计真 bug。 |
| 98 | `sig_tests_final_missing_inner_child_verification` | likely_bug | 弱 oracle | 0 | `tg-rcore-tutorial-user/src/bin/sig_tests.rs::final_sig_test` | 测试 oracle 弱，但当前证据不足以计真 bug。 |
| 99 | `sbrk_unbounded_positive_growth_kernel_panic_ch6_ch7` | likely_bug | 重复项 | 0 | `tg-rcore-tutorial-ch6/src/process.rs::change_program_brk` | 同 sbrk 正增长无上界/无失败处理根因。 |
| 100 | `signal-default-action-stored-as-handler` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-signal/src/lib.rs::set_action` | 默认 SignalAction(handler=0) 被存为用户 handler，后续跳 PC=0。 |
| 101 | `sbrk_unbounded_positive_growth_kernel_panic` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-syscall/src/user.rs::sbrk` | sbrk 正增长缺少上界和分配失败处理，可内核 panic。 |
| 102 | `signal_default_action_stored_as_handler_via_sigaction` | validated_bug | 重复项 | 0 | `tg-rcore-tutorial-syscall/src/user.rs::sigaction` | 同默认 SignalAction 存为 handler 根因。 |
| 103 | `fsmanager_link_unimplemented_ch6_ch7` | static_only | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch6/src/fs.rs::link` | FSManager link TODO 且公开路径多被 stub 截断。 |
| 104 | `fsmanager_unlink_unimplemented_ch6_ch7` | static_only | 作业留白/教学 gap | 0 | `tg-rcore-tutorial-ch6/src/fs.rs::unlink` | FSManager unlink TODO 且公开路径多被 stub 截断。 |
| 105 | `fork_filehandle_offset_not_shared` | likely_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch6/src/process.rs::Process::fork` | fork 后打开文件偏移未共享。 |
| 106 | `open_wrapper_str_vs_kernel_cstr` | validated_bug | 重复项 | 0 | `tg-rcore-tutorial-ch7/src/main.rs::open` | 同 safe path wrapper 缺少 NUL/length 根因。 |
| 107 | `ch8_fsmanager_hardlink_ops_unimplemented` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-ch8/src/fs.rs::link` | 同 hardlink TODO。 |
| 108 | `ch8_fork_copies_main_thread_not_calling_thread` | validated_bug | 重复项 | 0 | `tg-rcore-tutorial-ch8/src/main.rs::fork` | 同 ch8 非主线程 fork 上下文根因。 |
| 109 | `mapper_empty_range_done_false_maps_extra_page` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-kernel-vm/src/space/mapper.rs::new` | 边界风险存在，但未找到公开可达路径。 |
| 110 | `appmeta_next_hardcoded_2m_slot` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-linker/src/app.rs::AppIterator::next` | 配置泛化风险；当前 shipped step 值未触发。 |
| 111 | `semaphore_count_unchecked_usize_to_isize` | likely_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-sync/src/semaphore.rs::Semaphore::new` | syscall 传 usize 计数，Semaphore::new 转 isize 可溢出为负。 |
| 112 | `path_wrapper_str_without_len_or_nul` | validated_bug | 真 bug/API | 1 | `tg-rcore-tutorial-syscall/src/user.rs::open` | safe path wrapper 传 &str 指针，内核按 NUL 结尾读取。 |
| 113 | `sigstop_masked_by_sigprocmask_test_semantics` | weak_oracle | 弱 oracle | 0 | `tg-rcore-tutorial-user/src/bin/sig_tests.rs::kernel_sig_test_ignore` | 相对 POSIX 有问题，但仓库测试显式采用该教学语义。 |
| 114 | `user_heap_arena_missing_alignment` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-user/src/heap.rs::init` | 静态对齐风险，当前无可确认公开失败路径。 |
| 115 | `multislot_init_transit_debug_alignment_too_strict` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-kernel-context/src/foreign/multislot_portal.rs::MultislotPortal::init_transit[riscv64]` | 断言契约过严；当前调用者传页对齐地址。 |
| 116 | `localcontext_ra_doc_comment_says_stack_pointer` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-kernel-context/src/lib.rs::ra` | 文档错误，不作为运行真 bug 计。 |
| 117 | `race_adder_blocking_mutex_mislabeled_as_spin` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/race_adder_mutex_blocking.rs::main` | 测试可见输出/身份错误。 |
| 118 | `processor_get_mut_safe_unsafecell_alias_ch5_ch7` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-ch5/src/processor.rs::Processor::get_mut` | safe API unsound 风险；当前单核路径未形成明确运行失败。 |
| 119 | `build_rs_blockfile_read_short_io` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-ch6/build.rs::read_block` | Read 短读 API 脆弱性，常规 File 路径难触发。 |
| 120 | `build_rs_blockfile_write_short_io` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-ch6/build.rs::write_block` | Write 短写 API 脆弱性，常规 File 路径难触发。 |
| 121 | `ch7_user_buffer_only_first_page_checked` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::write` | ch7 用户 buffer 只校验首地址。 |
| 122 | `ch7_user_object_only_first_address_checked` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch7/src/main.rs::clock_gettime` | ch7 clock_gettime 只校验 TimeSpec 起始地址。 |
| 123 | `unchecked_sync_object_id` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-ch8/src/main.rs::semaphore_up` | 用户 sem_id 未做边界/空槽检查，可 panic。 |
| 124 | `ch8_processor_safe_global_get_mut_unsound` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-ch8/src/processor.rs::Processor::get_mut` | safe global get_mut unsound 风险，未计运行真 bug。 |
| 125 | `userbuffer_is_empty_fragment_count_not_byte_length` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-easy-fs/src/file.rs::UserBuffer::is_empty` | UserBuffer 空 fragment 语义风险，本轮未找到独立公开失败路径。 |
| 126 | `addressspace-root-safe-mutable-view` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-kernel-vm/src/space/mod.rs::root` | safe API 可制造 mutable alias，未计运行真 bug。 |
| 127 | `find_pte_mut_hardcoded_leaf_flag_mask` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-kernel-vm/src/space/mod.rs::find_pte_mut` | 泛型实现风险，当前 Sv39 用法未确认失败。 |
| 128 | `cloneself_source_slice_mut_aliasing` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-kernel-vm/src/space/mod.rs::cloneself` | unsafe/API smell，未确认功能错误。 |
| 129 | `sbi_external_call_ignores_sbi_ret_value` | weak_oracle | 弱 oracle | 0 | `tg-rcore-tutorial-sbi/src/lib.rs::sbi_call` | 外部 SBI 返回值语义未被当前公开 wrapper 强依赖。 |
| 130 | `msbi_base_probe_extension_always_true` | validated_bug | 真 bug/runtime | 1 | `tg-rcore-tutorial-sbi/src/msbi.rs::handle_base` | BASE_PROBE_EXTENSION 对未知 EID 也返回支持。 |
| 131 | `signalimpl_clear_leaves_mask` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-signal-impl/src/lib.rs::clear` | 库契约缺陷，但当前 exec 更大的问题是未调用 clear。 |
| 132 | `trace_write_const_shared_ref` | duplicate | 重复项 | 0 | `tg-rcore-tutorial-user/src/bin/ch3_trace.rs::write_const` | 同 trace_write const pointer API 风险。 |
| 133 | `usertest_ignores_child_exit_status` | validated_bug | 真 bug/test | 1 | `tg-rcore-tutorial-user/src/bin/ch8_usertest.rs::main` | ch8 usertest 未检查子测试 exit status。 |
| 134 | `trace_write_const_pointer_safe_api` | static_only | 静态风险 | 0 | `tg-rcore-tutorial-user/src/lib.rs::trace_write` | safe API 可写 const pointer 风险，未确认当前实现功能错误。 |
| 135 | `virtio_dma_alloc_no_recoverable_oom_ch6_ch7` | weak_oracle | 弱 oracle | 0 | `tg-rcore-tutorial-ch6/src/virtio_block.rs::dma_alloc` | OOM 恢复语义未被教学 OS 强约束。 |

## 主要结论
R8 的 `91 validated + 5 likely` 不能直接等同于人工真 bug。按本轮审核口径，可计数的真 bug 主项为 `68` 个；其余主要是重复项、作业留白、静态风险和弱 oracle。
与 Stage0 51 比较，R8 exact 覆盖 `18` 条，family/partial 覆盖 `5` 条，合计 `23/51`。R8 明显强在运行时/API/信号/同步/测试 oracle 的新问题挖掘，弱在 Stage0 的 build_user_app、TG_USER_DIR、workspace 检测和部分 easy-fs 边界类历史问题。

## R8 新真 bug 主项清单

以下为不在 Stage0 覆盖 key 表中的 R8 真 bug 主项，用于后续二次验证或写 probe：

- `build.skip_user_apps.missing_rerun_if_env_changed`：真 bug/build，ch3 同类 TG_SKIP_USER_APPS 增量构建根因。
- `ch1_smode_start_stack_unaligned`：真 bug/build，入口栈 ABI 对齐问题，构建产物可验证。
- `ch2_missing_rerun_if_env_changed_tg_skip_user_apps`：真 bug/build，公开构建开关缺少 Cargo env 依赖，增量构建可陈旧。
- `ch2_write_assumes_utf8_bytes`：真 bug/runtime，write 是字节流 API，内核用 from_utf8_unchecked 构造 str。
- `ch3.scheduler.timer_reset_on_event_none_syscall`：真 bug/runtime，普通 syscall 返回重置完整时间片，破坏抢占时间片语义。
- `ch4_clock_gettime_user_ptr_validation_missing_u_range`：真 bug/runtime，TimeSpec 只校验起始地址，未校验完整可写用户区间。
- `ch4_sched_yield_no_reschedule`：真 bug/runtime，sched_yield 返回成功但没有实际让出 CPU。
- `ch5_stride_driver_masks_failed_spawn`：真 bug/test，测试驱动把 spawn 失败当 waitpid(-1) 路径，可误报通过。
- `ch6_exec_invalid_elf_unwrap_panic`：真 bug/runtime，用户可创建非 ELF 文件并 exec，unwrap 造成内核 panic。
- `ch6_io_user_buffer_range_not_validated`：真 bug/runtime，write 只校验用户 buffer 首地址。
- `ch7_exec_does_not_clear_signal_state`：真 bug/runtime，exec 未清理信号处理器/掩码状态。
- `ch7_exec_invalid_elf_unwrap`：真 bug/runtime，ch7 exec 非 ELF 文件可触发 unwrap panic。
- `ch7_kill_accepts_rt_signal_then_signalimpl_oob`：真 bug/runtime，kill 接受 RT signal，但 signal action 表只覆盖 0..31。
- `ch7_user_buffer_only_first_page_checked`：真 bug/runtime，ch7 用户 buffer 只校验首地址。
- `ch7_user_object_only_first_address_checked`：真 bug/runtime，ch7 clock_gettime 只校验 TimeSpec 起始地址。
- `ch8_deadlock_sem1_global_tid_false_pass`：真 bug/test，测试用全局 tid 当局部 worker id，可能误判。
- `ch8_fork_copies_main_thread_context`：真 bug/runtime，非主线程 fork 会复制主线程上下文。
- `ch8_write_stdout_assumes_utf8`：真 bug/runtime，ch8 stdout 写路径重复字节流 UTF-8 假设。
- `condvar_wait_not_enqueue_and_unwrap`：真 bug/runtime，condvar_wait 未入队且可在测试路径 unwrap panic。
- `console_printbuffer_utf8_boundary`：真 bug/library，合法 UTF-8 输出可被 64 字节边界切开后 unchecked 转 str。
- `easy_fs_block_cache_key_omits_device`：真 bug/library，全局 block cache 只按 block_id key，多个 BlockDevice 会混叠。
- `easyfs_direntry_new_long_name_no_validation`：真 bug/library，目录项名称长度未校验，长名 panic 或无 NUL。
- `easyfs_disk_inode_write_at_zero_len_missing_early_return`：真 bug/library，零长度写缺少 no-op 快路径，可触碰错误 block。
- `easyfs_inode_increase_size_missing_max_file_blocks_check`：真 bug/library，文件超过最大块数时缺少边界检查。
- `exec_does_not_clear_signal_state_ch7_ch8`：真 bug/runtime，Signal trait 明确 exec 不继承 handler/mask，但实现未清理。
- `linker_boot0_macro_expansion_invalid`：真 bug/build，boot0! 宏忽略 entry 参数且在 2024 edition 下展开失败。
- `msbi_base_probe_extension_always_true`：真 bug/runtime，BASE_PROBE_EXTENSION 对未知 EID 也返回支持。
- `msbi_srst_ignores_reset_arg0_failure`：真 bug/runtime，msbi SRST 分发忽略 reset_type/reset_reason。
- `mutex_create_false_returns_empty_slot`：真 bug/runtime，mutex_create(false) 返回可用 id，但表项为空，后续 unwrap panic。
- `pipe_wrapper_accepts_short_slice`：真 bug/API，safe pipe wrapper 接受任意长度 slice，但内核 ABI 写两个 usize。
- `pipe_write_missing_read_end_liveness`：真 bug/runtime，读端关闭后写端无法得到错误，可能永久 -2/spin。
- `pipe_zero_length_io_no_fast_path`：真 bug/library，零长度 pipe IO 未按 no-op 处理并可触发 iterator 问题。
- `pmanager_parent_exit_drops_unwaited_dead_children`：真 bug/runtime，父进程退出时丢弃 dead_children，破坏 zombie/initproc reparenting。
- `process_trait_unimplemented_defaults_panic_instead_of_unsupported`：真 bug/runtime，已注册 subsystem 的默认 unimplemented! 可被公开 syscall 打到。
- `race_adder_blocking_mutex_mislabeled_as_spin`：真 bug/test，测试可见输出/身份错误。
- `sbrk_unbounded_positive_growth_kernel_panic`：真 bug/runtime，sbrk 正增长缺少上界和分配失败处理，可内核 panic。
- `semaphore_count_unchecked_usize_to_isize`：真 bug/runtime，syscall 传 usize 计数，Semaphore::new 转 isize 可溢出为负。
- `sig_tests_multiprocsignals_child_exits_without_observing_handler`：真 bug/test，信号测试缺少 handler 执行确认，子进程可无效通过。
- `signal-default-action-stored-as-handler`：真 bug/runtime，默认 SignalAction(handler=0) 被存为用户 handler，后续跳 PC=0。
- `signal_process_suspended_ignored_in_trap_loop_ch7_ch8`：真 bug/runtime，SIGSTOP/Frozen 结果未被调度循环尊重。
- `signalimpl_realtime_signal_oob_actions_index`：真 bug/runtime，RT signal 可进入 action 表越界索引。
- `sigreturn_restored_context_a0_overwritten_by_syscall_return`：真 bug/runtime，sigreturn 恢复上下文后又被通用 syscall 返回值覆盖 a0。
- `syscall_buildrs_space_only_define_parser`：真 bug/build，syscall.h.in 解析只接受空格，tab-separated define 会被漏掉。
- `syscall_trait_default_unimplemented_panic_when_subsystem_initialized`：真 bug/runtime，IO 默认 fstat/link/unlink 等在注册后可 panic。
- `syscall_trait_default_unimplemented_reachable_when_subsystem_registered`：真 bug/runtime，BRK 等默认 trait 方法在注册后可 panic。
- `tg_sbi_shutdown_failure_reason_lost`：真 bug/runtime，shutdown failure 参数放错 SRST reset_type/reason。
- `tg_syscall_user_riscv64_asm_missing_unsafe_block`：真 bug/build，2024 edition 下 unsafe fn 内 asm! 仍需 unsafe block。
- `usertest_ignores_child_exit_status`：真 bug/test，ch8 usertest 未检查子测试 exit status。
- `usertest_missing_child_exit_status_assert`：真 bug/test，ch5 usertest 未检查子进程 exit status。
- `usertest_missing_exit_status_assert`：真 bug/test，ch6 usertest 未检查子进程 exit status。
