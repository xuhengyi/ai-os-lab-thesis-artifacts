# concurrency 讲义桥接

## 老师讲法

并发实验的重点是把同步原语和调度器连起来。`waittid`、阻塞互斥锁、信号量、条件变量都不是“失败就返回错误”的 API；当资源或目标线程还没准备好时，当前线程要登记到等待关系中，进入 blocked 路径，之后由退出线程或释放资源的一方唤醒。

## 实验不变量

- `waittid(tid)` 等待目标线程退出；目标没退出时应登记等待者并让当前线程阻塞，不应直接返回失败。
- 目标线程退出时，要拿到等待者列表并用退出码唤醒它们。
- `MutexBlocking::lock` 竞争失败时登记等待队列，`unlock` 唤醒一个等待线程。
- `Semaphore::down` 资源不足时阻塞，`up` 增加资源并唤醒等待者。
- `Condvar::wait` 具有释放互斥锁并等待条件的组合语义。

## 代码召回锚点

- 学生版主线：`generated/concurrency-base-novice/workspace/ch8/src/main.rs`。
- 等待关系字段：`Process` 里的 `waittid_waiters`。
- TODO：`fn waittid(&self, _caller: Caller, tid: usize) -> isize` 中 `todo!("wire waittid to the scheduler's blocked path")`。
- 唤醒路径：`wake_waittid_waiters(pid, exited_tid, exit_code)` 和 `wake_thread_with_ret(tid, ret)`。
- 调度循环：`next_block` 为真时调用 `processor.make_current_blocked()`。
- 上游参考：`rCore-single-with-tests/ch8/src/main.rs` 的 `waittid`，以及 `rCore-single-with-tests/sync/src/mutex.rs`、`semaphore.rs`、`condvar.rs`。

## 常见追问

问“waittid 为什么不能直接返回失败”时，要强调失败和等待不是一回事。目标线程存在但尚未退出，是合法的等待状态；返回失败会让用户程序误以为语义完成，实际应该记录等待者、返回阻塞哨兵，让调度器切走当前线程，等目标退出后再带退出码唤醒。

