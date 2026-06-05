# vmspace 讲义桥接

## 老师讲法

这组实验讲的是“每个进程像拥有自己的内存世界”这句话如何落到页表。`from_elf` 负责把 ELF 里的 `PT_LOAD` 段映射进新的用户地址空间，并建立用户栈；但只映射代码段、数据段和栈还不够。用户态进入和 trap 返回依赖一页共享的 portal transit 映射，用户页表和内核页表必须在这个虚拟地址上看到同一段 portal 代码/数据。

## 实验不变量

- `Process::from_elf` 必须校验 ELF 类型和 RISC-V machine，再按 program header 建立用户页映射。
- 用户栈和 portal 映射必须在第一次进入用户态前同时成立。
- fork / exec 之后的新地址空间也要保持 portal 映射，否则 trap return 链路会断。

## 代码召回锚点

- 学生版主线：`generated/vmspace-base-novice/workspace/ch6/src/main.rs` 的 `Process::from_elf`。
- 学生版 TODO：同函数中 `todo!("map the shared portal page into the process address space")`，注释要求 copy shared portal leaf PTE。
- portal 建立：同文件 `rust_main` 里创建 `MultislotPortal`，设置 `KERNEL_SPACE`，并用 `PORTAL_VPN` 构造 `portal_va`。
- fork 参考：同文件 `Process::fork` 已经调用 `child_space.copy_leaf_pte_from(kernel_space, VPN::new(PORTAL_VPN))`，这是补 `from_elf` 的直接提示。
- 上游参考：`rCore-single-with-tests/ch5/src/process.rs` 的 `Process::from_elf` 和 `map_portal(&address_space)`。

## 常见追问

问“from_elf 和 portal 分别做什么”时，回答要分层：`from_elf` 是构造用户地址空间和初始上下文；portal 是跨地址空间执行/返回时共享的一页跳板。缺 portal 时，ELF 段可能都映射对了，但用户态进入或 trap 返回仍会失败。

