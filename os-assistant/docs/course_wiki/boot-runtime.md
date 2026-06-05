# boot-runtime 讲义桥接

## 老师讲法

启动实验不是“能打印第一行日志就结束”。它讲的是控制权如何从固件/平台约定进入内核，再由内核建立最小运行环境。早期启动链包含入口地址、链接脚本、栈、BSS 清零、日志/console 初始化和最终关机路径。只看见 `Hello, world!`，并不能证明退出路径、栈和全局状态都正确。

## 实验不变量

- 入口地址和链接布局必须一致，早期跳转不能落到错误位置。
- 栈、BSS 和全局状态要在使用 Rust 逻辑前完成基本初始化。
- console 输出只是可观测现象之一，正常退出还需要走 SBI shutdown 或对应系统复位路径。

## 代码召回锚点

- 学生版主线：`generated/boot-runtime-base-novice/workspace/ch1/src/main.rs` 或对应 `ch1` workspace。
- 链接与入口：`linker` crate、`build.rs`、`linker.ld` 相关文件。
- 参考仓库：`rCore-single-with-tests/ch1/src/main.rs`、`rCore-single-with-tests/ch1/README.md`、`rCore-single-with-tests/console`。

## 常见追问

问“打印了 Hello, world 但没有正常退出”时，先区分三类问题：输出路径正确但 shutdown 没走到；入口/栈/BSS 只够撑到输出但后续状态坏了；或者 QEMU/SBI 退出码没有被正确触发。排查顺序是启动入口、初始化顺序、输出点之后的控制流、最终 shutdown 调用。

