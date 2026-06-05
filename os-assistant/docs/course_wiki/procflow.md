# procflow 讲义桥接

## 老师讲法

`procflow` 把进程生命周期串起来：文件系统提供可执行文件，`exec` 用 ELF 替换当前地址空间，`fork` 复制父进程状态，`waitpid` 回收子进程并取退出码，标准输入输出通过 fd 表面向用户程序。这里最容易混淆的是“能打印 Hello, world”不等于进程流正确；正确的进程流还要求退出、回收和 fd 语义都能闭环。

## 实验不变量

- `fork` 返回两次：父进程拿到子 pid，子进程看到返回值 0。
- `exec` 成功后当前进程的用户地址空间和上下文被新程序替换。
- `waitpid` 不能只看是否有子进程，还要区分未退出、已退出、无目标子进程，并在成功时写回退出码。
- `read(STDIN)` 的 EOF / 暂无输入处理会影响 shell 和交互程序的退出路径。

## 代码召回锚点

- 学生版主线：`generated/procflow-base-novice/workspace/ch5/src/main.rs`。
- `get_app_by_name` / `load_elf`：负责按名字找到内嵌应用并装载。
- `impl syscall::Process for SyscallContext`：重点看 `fork`、`exec`、`wait` / `waitpid`、`getpid`。
- 调度配合：`impl syscall::Scheduling for SyscallContext` 中 `sched_yield` 会调用 `processor.make_current_suspend()`。
- 上游参考：`rCore-single-with-tests/ch5/src/process.rs`、`rCore-single-with-tests/ch5/src/processor.rs`、`rCore-single-with-tests/syscall/src/user.rs`。

## 常见追问

问“Hello, world 打出来但程序没正常退出”时，先不要只查输出；按顺序看 `exit` 是否设置退出状态，调度器是否移除或挂起当前进程，父进程 `waitpid` 是否能回收，标准 fd 是否被正确初始化。

