# task-switch 讲义桥接

## 老师讲法

`SCHED_YIELD` 不是普通 syscall 的“返回一个 0”那么简单。它的语义是当前任务主动让出 CPU，让调度器选择下一个可运行任务。因此这条路径要分成两层讲：先把这次 syscall 作为一次合法调用收尾，也就是写回 `a0` 并推进 `sepc`；再产生 yield 调度事件，让外层 trap / 调度循环消费这个事件并完成轮转。如果只写返回值，用户态会继续在同一个任务里跑，实验看起来“能打印”，但任务没有真正交出 CPU。

## 实验不变量

- yield 仍然是 syscall，所以返回值写回和 PC 前移不能漏。
- yield 还要产生调度事件，真正选择下一个 runnable task 应由外层调度循环完成。
- timer interrupt 和 yield 都能造成任务切换，但前者是被动抢占，后者是主动让出。
- 普通 syscall 通常也要写回返回值并推进 `sepc`，否则会重复执行同一条 `ecall`；yield 是在这个收尾动作之外再多产生一个调度事件。

## 代码召回锚点

- 学生版 TODO：`generated/task-switch-base-novice/workspace/ch3/src/main.rs:171-174` 的 `SyscallId::SCHED_YIELD` 分支。
- 学生版普通 syscall 收尾参考：同文件 `:175-178` 写回 `a0` 并 `move_next()`。
- 学生版 syscall host：同文件 `impl syscall::Scheduling for SyscallContext`，`fn sched_yield` 返回 `0`，真正切换在外层 trap loop 完成。
- 上游参考：`rCore-single-with-tests/ch3/src/task.rs:59-62` 的 `TaskControlBlock::handle_syscall`，`Id::SCHED_YIELD` 分支写回 `a0`、调用 `move_next()`，然后返回 `SchedulingEvent::Yield`。
- 上游调度循环：`rCore-single-with-tests/ch3/src/main.rs:68-76` 中外层 match 消费 `Event::Yield`，表示当前 app 未结束，后续轮转由调度循环完成。

## 常见追问

问“为什么不能只写回返回值”时，回答要把 syscall 收尾和调度事件分开：写回返回值只说明内核完成了这次调用，不能改变当前 CPU 归属；切换任务要让外层调度循环知道 `Yield` 事件，并更新 `current`。

推荐实现形态：如果采用参考实现的事件分层，`SCHED_YIELD` 分支应写回 `a0`、推进一次 `sepc` / `move_next()`，然后返回 `SchedulingEvent::Yield`；如果课程 scaffold 统一在外层做 syscall 收尾，则分支只设置返回值和 yield 事件，避免重复推进 PC。无论哪种结构，都不要在普通 syscall wrapper 里直接做上下文切换。

调试顺序：先看是否进入 `SCHED_YIELD` 分支；再看是否 `a0=0` 且 `sepc` 只前进一次；再看是否错误地把当前任务标记为 `Exited` / `Finished`；最后看外层循环是否消费了 yield 事件并推进 `current` 或 runnable 队列。
