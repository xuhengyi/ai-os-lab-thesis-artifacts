# protected-control 讲义桥接

## 老师讲法

这组实验的核心不是“写一个 match 分支”，而是理解一次 `ecall` 如何穿过用户态和内核态之间的边界。用户程序看起来是在调用 Rust wrapper，但真正跨边界时只剩下一套寄存器 ABI：`a7` 放 syscall id，`a0..a5` 放最多六个参数，返回值再写回 `a0`。内核侧必须从 trap context 里恢复这套约定，调用 `syscall::handle`，再决定是继续回到用户态还是结束当前应用。

## 实验不变量

- `UserEnvCall` 必须从 `ctx.a(7)` 读取 syscall id，从 `ctx.a(0)..ctx.a(5)` 收集参数。
- 非 `EXIT` 的普通 syscall 完成后，必须把 `ret` 写回 `a0`，然后推进用户 PC / `sepc`，否则用户态会重复执行同一条 `ecall`。
- `EXIT` 不是普通返回路径；它结束当前应用，退出码来自用户传入的 `a0`。

## 代码召回锚点

- 学生版入口：`generated/protected-control-base-novice/workspace/ch2/src/main.rs`，`UserEnvCall` 分支附近有 `todo!("decode syscall ABI...")`。
- 上游参考：`rCore-single-with-tests/ch2/src/main.rs` 的 `handle_syscall(ctx: &mut LocalContext)` 展示完整闭环。
- 用户侧 ABI：`rCore-single-with-tests/syscall/src/user.rs` 的 `native::syscall0..syscall6`，可以看到 `in("a7") id.0` 和 `inlateout("a0") ... => ret`。
- 分发器：`generated/protected-control-base-novice/workspace/syscall/src/kernel.rs` 或 `rCore-single-with-tests/syscall/src/lib.rs`，负责把 `SyscallId` 映射到 trait 方法。

## 常见追问

问“为什么必须从 a7 取 syscall 号”时，回答要先讲 ABI：因为用户态汇编 wrapper 就把 syscall id 放在 `a7`，内核如果从别处取，就不是同一份协议。再讲实现：`ctx.a(7)` 读 id，`ctx.a(0)..ctx.a(5)` 读参数，`ctx.a_mut(0)` 写回返回值，`ctx.move_next()` 推过 `ecall`。

问“看到输出但卡住”时，优先排查：是否写回 `a0`，是否推进 `sepc`，是否把 `EXIT` 当普通 syscall 返回。

