# Stage0 真 Bug 修复 PR 说明

## PR 标题

修复 Stage0 确认的构建脚本、系统调用、文件系统和同步相关 bug

## PR 概述

本 PR 基于 `test` 分支提交 `d6330a6` 修复 Stage0 判定为真 bug 的问题。修改前已完整备份原始仓库：

```text
<repo>/tg-rcore-tutorial.stage0-backup-d6330a6-20260508/
```

修复范围只覆盖 Stage0 真 bug 及其在章节复制实现中的等价问题。实现原则是清晰、直接、可审核：不通过默认值、静默 fallback 或吞错来掩盖问题。显式无效输入要么在构建阶段 fail-fast，要么在已有 syscall/API 语义下返回明确错误值。

## Commit 审阅指南

### `bfe192b fix(build): harden user app build scripts`

建议重点审阅：

- `tg-rcore-tutorial-ch2/build.rs`
- `tg-rcore-tutorial-ch3/build.rs`
- `tg-rcore-tutorial-ch4/build.rs`
- `tg-rcore-tutorial-ch5/build.rs`
- `tg-rcore-tutorial-ch6/build.rs`
- `tg-rcore-tutorial-ch7/build.rs`
- `tg-rcore-tutorial-ch8/build.rs`

主要改动：

- 当章节以 base address `0` 构建用户程序时，子进程 `cargo` 会显式移除继承来的 `BASE_ADDRESS`，避免父 shell 环境污染后续用户程序链接地址。
- 显式设置的 `TG_USER_DIR` 被视为权威输入。如果该路径下没有 `Cargo.toml`，构建脚本直接报错，不再隐式回退到缓存目录或 clone 流程。
- `TG_USER_DIR`、缓存用户仓库、clone 后用户仓库都会 canonicalize，避免相对路径在不同构建上下文下产生不稳定语义。
- `[workspace]` 检测改为解析 `Cargo.toml` 的 TOML 结构，检查真实的 workspace 表，而不是用字符串包含判断。
- ch6-ch8 的 easy-fs 镜像打包路径显式处理 `set_len`、open、read、create、write 等 I/O 错误，不再依赖 unwrap。

设计理由：

- 构建脚本中的显式无效配置属于开发者输入错误，直接给出具体 panic 信息比隐式 fallback 更容易定位问题。
- workspace 补丁必须基于 TOML 结构判断；注释、README 字段或普通字符串中出现 `workspace` 不应影响行为。

### `1cc5384 fix(core): validate buffers and fs edge cases`

建议重点审阅：

- `tg-rcore-tutorial-kernel-vm/src/space/mod.rs`
- `tg-rcore-tutorial-easy-fs/src/block_cache.rs`
- `tg-rcore-tutorial-easy-fs/src/efs.rs`
- `tg-rcore-tutorial-easy-fs/src/file.rs`
- `tg-rcore-tutorial-easy-fs/src/layout.rs`
- `tg-rcore-tutorial-easy-fs/src/pipe.rs`
- `tg-rcore-tutorial-easy-fs/src/vfs.rs`
- `tg-rcore-tutorial-signal-defs/src/lib.rs`
- `tg-rcore-tutorial-syscall/src/time.rs`
- `tg-rcore-tutorial-syscall/src/user.rs`
- `tg-rcore-tutorial-sync/src/condvar.rs`
- `tg-rcore-tutorial-sync/src/mutex.rs`
- `tg-rcore-tutorial-task-manage/src/proc_manage.rs`
- `tg-rcore-tutorial-task-manage/src/thread_manager.rs`

主要改动：

- `AddressSpace` 新增跨页字节翻译辅助：
  - `translate_bytes(addr, len, flags)`
  - `translate_bytes_mut(addr, len, flags)`
- `easy-fs` 区分可写用户缓冲和只读用户缓冲。文件/管道写入只需要从用户内存读数据，因此改用 `UserBufferRO`，不再要求用户内存可写。
- `UserBuffer` 迭代器跳过空 slice，避免对空分片取第 0 个元素导致 panic。
- `OpenFlags::read_write()` 改为返回 `Option<(bool, bool)>`，非法访问位组合由调用方拒绝。
- `FileHandle::offset` 改为 `Arc<spin::Mutex<usize>>`，保证 clone/fork 后共享打开文件偏移。
- block cache 的 offset 计算使用 checked addition，避免 release 下整数溢出绕过边界检查。
- inode/data 分配失败显式传播；部分分配后若失败，会回收已经分配的 data block。
- `Inode::write_at` 在把 `offset + len` 转为磁盘 `u32` size 前做溢出和范围检查。
- `DirEntry` 字节转换去掉 pointer-int-pointer 转换，并断言结构大小符合磁盘布局。
- `SignalNo::from(usize)` 不再先截断成 `u8`，大于 `u8::MAX` 的值会返回 `ERR`。
- `TimeSpec::add` 使用除法和取模归一化纳秒，覆盖刚好 `1_000_000_000` 的情况。
- 用户态 `read` API 改为接收 `&mut [u8]`，和 syscall “写入用户缓冲区”的语义一致。
- init/orphan 关系维护避免在 init 关系不存在或删除 init 时 unwrap panic。
- ch8 mutex 内部记录 owner，供练习中的 self-lock deadlock 检测使用。

设计理由：

- 跨页用户内存检查放在 `kernel-vm` 的统一 helper 中，调用方不再重复拼接单页 slice。
- 文件写入只读取用户缓冲，因此新加只读用户缓冲类型比把只读数据伪装成可写数据更准确。
- 分配失败、尺寸溢出、非法 flags 都走明确错误路径，不构造假 inode、假 data block 或 wraparound size。

### `2dfe64b fix(chapters): handle syscall errors and regressions`

建议重点审阅：

- `tg-rcore-tutorial-ch4/src/main.rs`
- `tg-rcore-tutorial-ch5/src/main.rs`
- `tg-rcore-tutorial-ch6/src/main.rs`
- `tg-rcore-tutorial-ch7/src/main.rs`
- `tg-rcore-tutorial-ch8/src/main.rs`
- `tg-rcore-tutorial-ch6/src/fs.rs`
- `tg-rcore-tutorial-ch7/src/fs.rs`
- `tg-rcore-tutorial-ch8/src/fs.rs`
- `tg-rcore-tutorial-ch8/src/process.rs`
- `tg-rcore-tutorial-user/src/bin/15matrix.rs`
- `tg-rcore-tutorial-user/src/bin/ch8_deadlock_sem1.rs`
- `tg-rcore-tutorial-user/src/bin/sig_tests.rs`

主要改动：

- ch4-ch8 syscall 调用方使用新的跨页翻译 helper，在产生副作用前尽量完成完整用户输入校验。
- `write`、`read`、`open`、`exec`、`wait`、`pipe`、`sigaction` 等路径对非法用户指针、非法 fd、非法 open flags、非法对象 id 返回 `-1`，不再直接索引或 unwrap。
- ch7/ch8 `pipe` 会先验证两个输出 fd slot 都可写，再创建 pipe 和安装 fd，避免部分副作用。
- ch7/ch8 `sigaction` 先校验新 action 和旧 action 输出缓冲，再修改信号状态。
- ch8 同步 syscall 内部用 `-2` 表示“需要阻塞当前线程”。trap 主循环在阻塞前把用户态返回值写成 `0`；真正无效参数仍返回 `-1`。
- ch8 `enable_deadlock_detect` 现在设置进程级 flag，用于练习中的 self-lock 检测路径。
- 用户程序修复 Stage0 点名的 `15matrix`、`ch8_deadlock_sem1`、`sig_tests` 回归。

设计理由：

- 用户可见错误语义保持简单：坏参数返回 `-1`。
- 内部阻塞 sentinel 和错误返回分离，避免把“资源暂不可用，需要阻塞”和“参数非法”混成同一个值。
- 用户字符串 helper 会先跨页收集完整字节，再整体做 UTF-8 校验，避免合法多字节字符刚好跨页时被误拒绝。

## Public API / Interface 变化

- `tg_kernel_vm::AddressSpace` 新增：
  - `translate_bytes(addr, len, flags) -> Option<Vec<&'static [u8]>>`
  - `translate_bytes_mut(addr, len, flags) -> Option<Vec<&'static mut [u8]>>`
- `tg_easy_fs` 新增 `UserBufferRO`，用于内核从用户内存读取数据的场景。
- `OpenFlags::read_write()` 返回值从 `(bool, bool)` 改为 `Option<(bool, bool)>`。
- `FileHandle::offset` 从独立 `Cell<usize>` 改为共享的 `Arc<spin::Mutex<usize>>`。
- `tg_syscall::user::read` 签名改为 `read(fd: usize, buffer: &mut [u8]) -> isize`。

## 测试证据

库级检查：

```bash
cargo check
```

已在以下 crate 中运行并通过：

- `tg-rcore-tutorial-easy-fs`
- `tg-rcore-tutorial-kernel-vm`
- `tg-rcore-tutorial-signal-defs`
- `tg-rcore-tutorial-syscall`
- `tg-rcore-tutorial-task-manage`
- `tg-rcore-tutorial-sync`
- `tg-rcore-tutorial-user`

章节 RISC-V 目标检查：

```bash
for ch in tg-rcore-tutorial-ch5 tg-rcore-tutorial-ch6 tg-rcore-tutorial-ch7 tg-rcore-tutorial-ch8; do
  (cd "$ch" && TG_USER_DIR=../tg-rcore-tutorial-user cargo check --target riscv64gc-unknown-none-elf)
done
```

章节 base 回归：

```bash
for ch in tg-rcore-tutorial-ch2 tg-rcore-tutorial-ch3 tg-rcore-tutorial-ch4 tg-rcore-tutorial-ch5 tg-rcore-tutorial-ch6 tg-rcore-tutorial-ch7 tg-rcore-tutorial-ch8; do
  (cd "$ch" && TG_USER_DIR=../tg-rcore-tutorial-user ./test.sh base)
done
```

ch8 exercise 回归：

```bash
cd tg-rcore-tutorial-ch8
TG_USER_DIR=../tg-rcore-tutorial-user ./test.sh exercise
```

结果：

```text
Test PASSED: 25/25
✓ ch8 练习测试通过
```

构建脚本环境变量专项检查：

```bash
cd tg-rcore-tutorial-ch4
BASE_ADDRESS=0xdeadbeef TG_USER_DIR=../tg-rcore-tutorial-user cargo check --target riscv64gc-unknown-none-elf
```

结果：

- 通过。
- 确认 base address 为 `0` 的用户程序构建不会继承父环境中的 `BASE_ADDRESS`。

diff 格式检查：

```bash
git diff --check HEAD~3..HEAD
```

结果：通过。

补充说明：

- 测试过程中出现的 Rust 2024 `unsafe_op_in_unsafe_fn` warning 来自仓库已有 support crates 和用户测试程序，不是本 PR 引入的编译失败。
- 章节 build script 在显式 `TG_USER_DIR` 下会按设计向用户 crate 追加 `[workspace]`。本地测试产生的该副作用已在最终提交前清理，没有进入 PR diff。

## 建议审阅顺序

1. 先审 `bfe192b`。它相对独立，主要确认构建脚本对显式无效输入采用 fail-fast，以及 workspace 检测改为结构化 TOML 判断。
2. 再审 `1cc5384`。这是共享 API 和基础库层改动，后续章节 syscall 修复依赖这些 helper 和 easy-fs 行为。
3. 最后审 `2dfe64b`。这一笔主要是章节内核调用方接入共享 helper，并处理 syscall 错误路径和用户程序回归。

## 非目标

- 不实现完整 POSIX 语义。
- 不对非法 `TG_USER_DIR`、非法 open flags、非法 fd、非法同步对象 id、非法用户指针做静默 fallback。
- 不做超出 Stage0 真 bug 及其章节复制实现之外的大范围重构。
- 不把备份目录、生成物或本地测试副作用提交进 PR。
