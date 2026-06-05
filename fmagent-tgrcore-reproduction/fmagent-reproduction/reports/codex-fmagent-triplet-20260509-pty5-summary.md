# Codex-FMAgent 三仓运行摘要: 20260509-pty5

## 结论状态

本次是 **quota-stopped partial summary**，不是最终全仓完成结果。注意: 本文件最初记录 2026-05-09 21:20 CST 的第一次 quota checkpoint；之后 run 已恢复并在 2026-05-10 01:38 CST 再次停止。最新 checkpoint 见 `results/codex-fmagent-triplet-20260509-pty5-checkpoint-20260510-0138.md`。

- 运行目录: `repro/codex-fmagent-triplet-20260509-pty5`
- 目标: `tgrcore`, `rustos`, `cos`
- 隔离方式: 三个目标均位于 `workspaces/<target>/`，只允许写入各自 `fm_agent/`
- 模型后端: Codex CLI, `gpt-5.5`, `reasoning_effort=high`
- 关键参数: `FM_AGENT_SPEC_BATCH_SIZE=8`, `FM_AGENT_MAX_PENDING_BATCHES=1`, `FM_AGENT_MAX_WORKERS=2`
- 停止原因: 三个目标均在 Stage 5 后续批次命中 Codex usage limit，重试 5 次后退出
- 额度提示: `You've hit your usage limit ... try again at 9:36 PM`
- 设计约束: bug discovery 结果仅作为本地证据，不把 `tgrcore` 当作绝对 oracle

## 监控快照

| target | pid | alive | stage | specs | verdicts | bug validation |
| --- | ---: | --- | --- | ---: | --- | --- |
| `tgrcore` | 93338 | no | stopped_with_summary | 102/1277 | M=80, MM=22, E=0, S=0 | confirmed=11, not=6, error=0, reported=17 |
| `rustos` | 93342 | no | stopped_with_summary | 100/385 | M=70, MM=25, E=0, S=0 | confirmed=17, not=8, error=0, reported=25 |
| `cos` | 93346 | no | stopped_with_summary | 83/310 | M=55, MM=28, E=0, S=0 | confirmed=24, not=4, error=0, reported=28 |

最后 stdout:

- `tgrcore`: Stage 5 Phase 3 Layer 1 failed after 5 attempts. No specs were generated.
- `rustos`: Stage 5 Phase 3 Layer 4 failed after 5 attempts. No specs were generated.
- `cos`: Stage 5 Phase 4 Layer 1 failed after 5 attempts. No specs were generated.

额度证据:

- `tgrcore/fm_agent/fm_agent.log`: 从约 line 151888 开始反复出现 usage limit，line 154104 记录 rate-limited retry。
- `rustos/fm_agent/fm_agent.log`: 从约 line 187981 开始反复出现 usage limit，line 187987 记录 rate-limited retry。
- `cos/fm_agent/fm_agent.log`: 从约 line 269485 开始反复出现 usage limit。

## 已确认 Bug 清单

### tgrcore: 11 confirmed

- `tg-rcore-tutorial-kernel-context--src--lib-rs--a`: `LocalContext::a(8)` 返回保存的 `x18`，而参数寄存器索引只应允许 `0..=7`。
- `tg-rcore-tutorial-kernel-context--src--lib-rs--a_mut`: `LocalContext::a_mut(8)` 返回 `x18` 的可变引用，而不是拒绝非参数寄存器索引。
- `tg-rcore-tutorial-kernel-vm--src--lib-rs--new_root`: `AddressSpace::new()` 可接受 `PageManager::new_root()` 的 dangling root，并产生不可信 root PPN。
- `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--cloneself`: 克隆多页区域时假设物理页连续，非连续第二页会从错误物理页复制。
- `tg-rcore-tutorial-kernel-vm--src--space--mod-rs--unmap`: 对空的反向 range `VPN(7)..VPN(3)` 执行 unmap 会错误切分已有区域。
- `tg-rcore-tutorial-sbi--src--lib-rs--sbi_call`: 非 nobios RISC-V SBI 路径只读取 `a0/x10`，没有按现代 SBI 语义处理 status/value split。
- `tg-rcore-tutorial-sbi--src--lib-rs--set_timer`: 32-bit target 下 `set_timer(0x1_0000_0000)` 被截断为 SBI arg0 `0`。
- `tg-rcore-tutorial-sbi--src--msbi-rs--handle_base`: unsupported extension probe 返回 success value `1`，应为 `0`。
- `tg-rcore-tutorial-sbi--src--msbi-rs--handle_timer`: hart 1 timer 写入硬编码 hart 0 `mtimecmp` 地址。
- `tg-rcore-tutorial-syscall--src--kernel--mod-rs--exec`: 通过 public syscall dispatcher 调用默认 `Process::exec` 会 panic，而不是返回正常结果。
- `tg-rcore-tutorial-syscall--src--kernel--mod-rs--unlinkat`: 通过 public kernel handle API 调用默认 `unlinkat` 会 panic，而不是返回正常结果。

### rustos: 17 confirmed

- `ch2--build-rs--objcopy_to_bin`: 非 UTF-8 ELF 路径被 `to_string_lossy` 传给 `rust-objcopy`，返回路径与实际命令路径不一致。
- `ch2--build-rs--user_root`: 非 UTF-8 `TG_USER_DIR` 即使包含 `Cargo.toml` 也被忽略并回退默认路径。
- `ch2--build-rs--write_app_asm`: 空 `bins` 下 `bins.len() - 1` 下溢 panic，无法生成零 app 表。
- `ch2--src--main-rs--finish_current_program`: `CURRENT_PROGRAM=usize::MAX` 时 `saturating_add(1)` 不会进入不同的下一个 slot。
- `ch3--build-rs--objcopy_to_bin`: 与 ch2 相同的非 UTF-8 objcopy 路径不一致问题。
- `ch3--build-rs--user_root`: 与 ch2 相同的非 UTF-8 `TG_USER_DIR` 回退问题。
- `ch3--build-rs--write_app_asm`: 与 ch2 相同的空 `bins` 下溢问题。
- `ch3--src--main-rs--sys_clock_gettime`: 成功路径写入第二个 `usize` 的是微秒余数，不是纳秒。
- `ch3--src--main-rs--sys_write`: `fd=2` 且指针有效时会输出内容，而不是拒绝非 stdout fd。
- `ch4--build-rs--build_user_app`: 用户 Cargo 项目可忽略 `BASE_ADDRESS` 并仍让 build step 成功。
- `ch4--build-rs--objcopy_to_bin`: ch4 build path 同样存在非 UTF-8 ELF 路径处理问题。
- `ch4--build-rs--user_root`: ch4 同样忽略非 UTF-8 `TG_USER_DIR`。
- `ch4--src--main-rs--init_tasks`: task 记录非空 heap interval，但 `setup_address_space` 初始化时只映射程序和用户栈。
- `ch4--src--main-rs--map_user_heap`: `start=end=1` 的空区间被对齐成 `[0x0, 0x1000)` 并写入 page-zero heap PTE。
- `ch4--src--main-rs--setup_address_space`: `base=0` 时用户 L0 pointer 写入会覆盖 supervisor kernel L1 leaf。
- `ch4--src--main-rs--sys_clock_gettime`: `clock_id=usize::MAX` 仍返回成功并写 timespec，而不是拒绝未知 clock id。
- `ch4--src--main-rs--unmap_user_heap`: 对齐 start 的 shrink 会清掉 start page，边界语义与 spec 不符。

### cos: 24 confirmed

- `ch2--src--main-c--app_step`: 两个程序的加载地址间隔只有 `0x1000`，小于验证场景要求的 `0x2000` writable area。
- `ch2--src--main-c--load_app`: source 与 destination 重叠时，先清 destination 会擦掉 source bytes。
- `ch2--src--main-c--sbi_putchar`: signed `char` 的 `0xFF` 被 sign-extend 成 `UINTPTR_MAX`，而不是 byte value `255`。
- `ch2--src--main-c--sys_write`: `len=INT64_MAX+1` 的成功 console write 返回负数。
- `ch2--src--main-c--trap_handler`: instruction page fault 返回 `-103`，而不是预期 user-fault status `-102`。
- `ch3--src--main-c--app_step`: 返回 app1 destination value，而不是 slot stride，导致 task 1 初始化地址错误。
- `ch3--src--main-c--load_app`: `app_step() > APP_LOAD_LIMIT` 时只清 `APP_LOAD_LIMIT`，保留 stride tail。
- `ch3--src--main-c--monotonic_nsec`: `logical_nsec=UINT64_MAX` 时 timestamp wrap 到更小值。
- `ch3--src--main-c--pick_next_task`: `live_tasks=0` 会压过 ready task，导致没有可选 task。
- `ch3--src--main-c--range_contains`: 32-bit `uintptr_t` 下大 `len` 截断为零，错误接受 null buffer。
- `ch4--src--main-c--align_down`: 非 2 的幂 align=3 时 `align_down(5)` 返回 5，而不是 3。
- `ch4--src--main-c--align_up`: 非 2 的幂 align=3 时 `align_up(5)` 返回 5，而不是 6。
- `ch4--src--main-c--app_step`: 返回 app slot value 而不是 spacing，导致 task 初始化地址错误。
- `ch4--src--main-c--flush_tlb`: public `SYS_BRK` 路径只刷新当前 hart，其他 hart 可保留 stale translation。
- `ch4--src--main-c--k_memcpy`: overlapping copy 下 forward loop 读取已覆盖字节。
- `ch4--src--main-c--load_app`: `app_step()` 多次调用结果不一致时可绕过 undersized slot 检查。
- `ch4--src--main-c--monotonic_nsec`: 与 ch3 相同的 timestamp wraparound。
- `ch4--src--main-c--range_contains`: 32-bit 大 `len` 截断导致范围检查错误。
- `ch4--src--main-c--run_tasks`: `enter_task` 返回后如果 task 仍 ready，scheduler 不重新检查而继续 shutdown。
- `ch4--src--main-c--sbi_putchar`: 与 ch2 相同的 signed `char` sign-extension。
- `ch4--src--main-c--sys_clock_gettime`: `clock_id=0` 被接受并写 timespec，而 spec 要求拒绝非 monotonic id。
- `ch4--src--main-c--sys_sbrk`: `delta=INT64_MIN` 进入 public `SYS_BRK` 路径触发有符号溢出风险。
- `ch4--src--main-c--unmap_user_heap`: shrink 到 unaligned `0x1001` 后 `0x1000` heap PTE 仍保持映射。
- `ch5--src--main-c--pte`: `flags = 1ULL << 10` 未 mask，覆盖 PPN field，使 encoded PPN 从 0 变成 1。

## 未确认结果

未确认结果保留在各目标的 `fm_agent/bug_validation/summary.json` 和对应 `.md` 详情中。本次未确认计数:

- `tgrcore`: 6
- `rustos`: 8
- `cos`: 4

这些未确认项不作为 bug 进入结论。

## 恢复入口

恢复前提: Codex usage limit 已恢复。本次停止信息显示可在 2026-05-09 21:36 local time 后重试。

不能用普通重跑覆盖 `20260509-pty5`，否则会删除 `fm_agent/` 证据。已加入 `FM_AGENT_RESUME=1`，恢复时在三个独立 PTY/终端中分别运行:

```bash
cd <workspace>

env FM_AGENT_RESUME=1 FM_AGENT_CODEX_REASONING_EFFORT=high FM_AGENT_SPEC_BATCH_SIZE=8 FM_AGENT_MAX_PENDING_BATCHES=1 FM_AGENT_MAX_WORKERS=2 \
  scripts/run_fmagent_target_session.sh repro/codex-fmagent-triplet-20260509-pty5 tgrcore

env FM_AGENT_RESUME=1 FM_AGENT_CODEX_REASONING_EFFORT=high FM_AGENT_SPEC_BATCH_SIZE=8 FM_AGENT_MAX_PENDING_BATCHES=1 FM_AGENT_MAX_WORKERS=2 \
  scripts/run_fmagent_target_session.sh repro/codex-fmagent-triplet-20260509-pty5 rustos

env FM_AGENT_RESUME=1 FM_AGENT_CODEX_REASONING_EFFORT=high FM_AGENT_SPEC_BATCH_SIZE=8 FM_AGENT_MAX_PENDING_BATCHES=1 FM_AGENT_MAX_WORKERS=2 \
  scripts/run_fmagent_target_session.sh repro/codex-fmagent-triplet-20260509-pty5 cos
```

监控:

```bash
python3 scripts/monitor_codex_fmagent_triplet.py --watch 60 repro/codex-fmagent-triplet-20260509-pty5
```

恢复后的最终成功条件仍然是: 三个目标都完成全仓 Stage 5 覆盖，不再只是 quota-stopped summary artifact。
