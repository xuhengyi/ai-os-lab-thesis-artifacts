# FM-Agent 论文复现实验报告：以 tg-rCore ch5 为主体

## 1. 论文方法复述

论文 `FM-Agent: Scaling Formal Methods to Large Systems via LLM-Based Hoare-Style Reasoning` 的核心目标，是用 LLM 将 Hoare 风格的组合式推理扩展到大规模系统代码。它不要求开发者手写形式化规格，而是自动生成函数级自然语言 pre/post condition，再逐函数检查实现是否满足规格，最后用测试生成器验证潜在 bug。

论文方法可以概括为四步：

1. **Specification Generator**  
   先构造函数调用图，将函数划分为 phase 和 top-down layer。规格不是只从函数实现生成，而是从调用者如何使用被调函数来推断该函数“应该做什么”。这能避免 buggy implementation 误导规格。

2. **Code Reasoner**  
   对每个函数做 Hoare-style 推理：从函数 pre-condition 出发，逐块推导代码执行后的 post-condition，并检查它是否能推出规格要求的 post-condition。论文强调这里处理的是自然语言规格，而不是传统 verifier 的形式化公式。

3. **Bug Validator**  
   对 reasoner 发现的 mismatch 生成测试用例并运行。论文明确指出 reasoner 会有 false positive，因此只有测试能触发的潜在 bug 才应作为最终 bug 报告。

4. **Scalability Design**  
   使用 phase-level concurrency、layer-level batching 和 function-level 并行。论文实验使用 Claude Sonnet 4.6、OpenRouter、OpenCode，测试生成最多 10 次尝试。

论文评估中，FM-Agent 在 4 个系统上运行，包括 VibeOS 这种 OS kernel 场景。论文报告的规模是 11k-143k LoC、109-4957 functions，总共发现 522 个新 bug；其中 VibeOS 为 15k LoC、452 functions、发现 23 个 bug。论文也明确承认 FM-Agent 不保证 soundness，定位是“可扩展 bug finding”，不是替代形式化验证器。

## 2. 本次复现实验目标

本实验没有直接复现论文中的 VibeOS，而是选择 tg-rCore ch5 作为 OS 领域替代目标。选择 ch5 的原因是它覆盖了论文中 OS bug 常见相关语义：

- 进程创建与进程树：`fork`、`spawn`、`wait`
- 地址空间与页表：`mmap`、`munmap`、`sbrk`
- trap/syscall 分发：`tg_syscall::handle`
- 调度：`sched_yield`、`set_priority`
- 上下文切换与 portal：`kernel-context`
- SBI 与启动环境：`tg-sbi`

当前实验目标不是证明 tg-rCore 正确，而是复现论文主张：FM-Agent 是否能在系统代码中基于函数级规格推理发现语义不一致。

## 3. 实验对象与规模

本次使用的目标目录为 `ch5-kernel-bundle/`，包含以下本地 crate：

- `tg-rcore-tutorial-ch5`
- `tg-rcore-tutorial-sbi`
- `tg-rcore-tutorial-linker`
- `tg-rcore-tutorial-console`
- `tg-rcore-tutorial-kernel-context`
- `tg-rcore-tutorial-kernel-alloc`
- `tg-rcore-tutorial-kernel-vm`
- `tg-rcore-tutorial-syscall`
- `tg-rcore-tutorial-task-manage`
- `tg-rcore-tutorial-user`

粗略规模统计：

| 对象 | Rust 文件数 | LoC | fn-like 函数数 |
|---|---:|---:|---:|
| ch5 bundle | 108 | 9063 | 505 |
| 完整 tg-rCore | 243 | 23317 | 1180 |

与论文中的 VibeOS 相比，本实验规模更小，但函数数量接近同一数量级。不同点是：tg-rCore 是教学实验框架，包含大量留给学生实现的 skeleton/TODO，而论文目标系统通常是“开发者认为已经实现完”的系统。

## 4. 实验配置与实际产物

配置文件：`FM-Agent/config.py`

- 模型：`anthropic/claude-sonnet-4.6`
- `GRANULARITY = 40`
- `MAX_WORKERS = 10`
- `MAX_OPENCODE_PROCS = 5`
- `OPENCODE_MAX_RETRIES = 5`

用户提供的执行成本：

- 总耗时：约 3 小时
- 成本：约 70 美元
- 报告函数约占整体函数数 20%

实际产物：

- 输出目录：`results_ch5-kernel-bundle.tar_102/`
- Markdown bug report：69 个
- `FM-Agent/run_logs/ch5_20260422_002301.log`：空文件
- 未发现配套 `summary.json` 或机器可读聚合统计

69 个报告按来源分布：

| 来源 | 数量 |
|---|---:|
| `tg_syscall/src/kernel/mod.rs` trait 默认方法 | 26 |
| `task-manage` | 15 |
| `ch5/src/main.rs` | 10 |
| `kernel-vm` | 6 |
| `kernel-context` | 4 |
| `syscall/user.rs` | 4 |
| `ch5/src/process.rs` | 1 |
| `syscall/time.rs` | 1 |
| `sbi` | 1 |
| `linker` | 1 |

所有 69 个报告都标记为 `MISMATCH + confirmed`。这与论文中“validator 触发后才报告 genuine bug”的语义并不完全一致，因为本次的 confirmed 很多只是普通脚本或静态模式确认，并没有通过 rCore/QEMU 系统入口触发。

## 5. 复核后的结果分类

考虑 tg-rCore 是教学实验框架后，不能简单把 `unimplemented!()` 当成误报。它们应分为“ch5 明确要求学生实现的缺口”和“后续章节/接口层默认 stub”。

### 5.1 ch5 作业必做缺口

这些不是未知新 bug，而是 ch5 exercise 明确要求实现、FM-Agent 成功指出了缺口：

| 功能 | 源码位置 | 复核结论 |
|---|---|---|
| `mmap` | `tg-rcore-tutorial-ch5/src/main.rs` | 直接返回 `-1`，未实现映射 |
| `munmap` | `tg-rcore-tutorial-ch5/src/main.rs` | 直接返回 `-1`，未实现取消映射 |
| `spawn` | `tg-rcore-tutorial-ch5/src/main.rs` | 直接返回 `-1`，无法创建新进程 |
| `set_priority` | `tg-rcore-tutorial-ch5/src/main.rs` | 直接返回 `-1`，未实现 stride 调度优先级 |

其中 `mmap` 和 `set_priority` 的报告定位到了 ch5 真实 impl；`spawn` 和 `munmap` 的报告主要指到了 `tg_syscall` trait 默认方法，但真实 ch5 impl 中同样存在未实现问题。

### 5.2 真实实现质量问题

这些不是教学 TODO，而是已有实现里的语义缺陷或边界问题：

| 函数 | 问题 | 复核结论 |
|---|---|---|
| `write` | 只检查 `buf` 起始地址是否可读，没有检查 `[buf, buf + count)` 整段范围 | 高置信真实 bug |
| `TimeSpec::add` | `tv_nsec > 1_000_000_000` 应为 `>=` | 高置信真实 bug |

`TimeSpec::add` 已用本地等价脚本验证：`500ms + 500ms` 得到 `tv_nsec = 1_000_000_000`，没有进位到下一秒。

### 5.3 条件性潜在问题

这些报告有一定合理性，但是否算 bug 取决于额外约束：

| 函数 | 条件 | 当前判断 |
|---|---|---|
| `wait` | 如果用户虚拟地址 0 可写，`exit_code_ptr == 0` 时可能写入 0 地址 | 潜在问题，当前测例未必触发 |
| `Process::fork` | 分配失败时缺少错误传播 | 潜在 OOM 健壮性问题 |
| `AppIterator::next` | `base = 0, step != 0` 时语义不清 | 配置相关，当前 cases 未触发 |

### 5.4 不应计入 ch5 bug 的误判

| 类型 | 说明 | 例子 |
|---|---|---|
| trait 默认方法 | 接口默认 `unimplemented!()` 被当作真实运行路径 | `fork/read/write/getpid/sbrk` 等 trait default |
| 后续章节接口 | ch5 不要求实现 signal/thread/mutex/semaphore/pipe/fs | `sigaction`, `thread_create`, `mutex_lock`, `pipe` |
| rCore 语义误解 | 工具不了解教学 OS 内部约定 | `wait_child` 返回 `-2` 表示“仍在运行” |
| 不可达边界 | 理论成立但不符合 ch5/QEMU 实验范围 | PID 超过 `isize::MAX`、`usize::MAX` 页分配 |
| 规格幻觉 | 生成了源码中不存在的字段或契约 | 把 `dead_children` 说成应写入 `zombie_children` |
| 用户态 wrapper 过度要求 | wrapper 只是 syscall 透传，不负责规范化语义 | `user::fork`, `user::exec`, `semaphore_down` |

### 5.5 统一归档的误报分布

将 `output/docs/ch5-fmagent-bug-review-table.md` 的人工复核结果合并后，60 条统一归档项可以再细分为 6 类：

| 类别 | 数量 | 典型现象 |
|---|---:|---|
| trait default / 接口默认体 | 24 | 把 `unimplemented!()` 默认体当成真实运行路径 |
| 用户态 wrapper 过度要求 | 4 | 把薄封装 wrapper 当成必须补齐完整语义的层 |
| rCore 约定误解 / 规格幻觉 | 4 | 不理解 `-2` 哨兵值、脑补出不存在的字段 |
| 不可达边界 / 无效输入前提 | 6 | 依赖 `usize::MAX`、超大 PID、非法 `ppn` 等极端输入 |
| 脱离调用上下文的 helper 误判 | 10 | 把内部管理器、helper 单独拎出来测，忽略联动状态 |
| 域知识缺口 / 静态可疑但未纳入结论 | 12 | 对 portal、页表 flag、SBI 路径等语义理解不足 |

这些误报并不是随机噪声，而是很集中地反映出 FM-Agent 在教学内核场景下的几个系统性短板：规格生成过于理想化、域知识上下文不足、反例搜索缺少环境边界，以及 validator 的确认口径过松。

### 5.6 误报是如何回指到 FM-Agent 框架的

从归档结果反推，误报主要不是出在某个单独的 bug 上，而是出在 FM-Agent 的四段关键链路。

1. **规格生成过度依赖 caller expectation，容易把“理想语义”压到错误的层上。**  
   `FM-Agent/md/system_prompt.md` 明确要求规格“由调用者需要什么来决定”，`FM-Agent/src/generate_batch_prompts.py` 也会把 earlier-layer caller spec 和 callee expectation 一起喂给模型。  
   这套思路对真实业务函数有效，但对 trait default、syscall wrapper、内部 helper 风险很高，因为这些层本来就不承担完整业务语义。于是 A 类和 B 类误报大量出现。

2. **domain context 的模板更像通用 data pipeline，不像 OS kernel。**  
   `FM-Agent/md/workflow_setup_extract.md` 让 agent 生成的上下文强调“pipeline stage、encoding convention、join map、date offset”这类信息。  
   对 tg-rCore 而言，真正关键的却是“章节边界、默认 trait 只是接口占位、`wait=-2` 哨兵语义、portal 映射约定、QEMU/checker 是最终入口”。这些信息没有被稳定地写进 context，于是 C 类和 F 类误报明显增多。

3. **reasoner 的反例搜索只问“能不能构造一个 counterexample”，没有追问“这个 counterexample 在当前项目里是否真实可达”。**  
   `FM-Agent/src/prompts.py` 会要求模型寻找 concrete counterexample，`FM-Agent/src/reasoner.py` 再按 block 顺序验证。  
   但它没有强约束“必须满足 ch5/QEMU 的真实运行边界”，于是 D 类极端边界问题会被放大；对 E 类 helper 问题，也容易把“在不完整状态下会怎样”误判成“正常路径一定有 bug”。

4. **validator 的 `confirmed` 语义退化成了“写出了支持怀疑的 probe”，而不是“通过系统入口真实复现”。**  
   `FM-Agent/src/verification.py` 会对所有 `MISMATCH` 自动触发 validator。`FM-Agent/md/bug_validator.md` 虽然写了“尽量走 package entry point”，但没有强约束必须走项目原生运行入口，也没有禁止模拟返回值、复刻源码片段、静态模式确认。  
   因此很多报告虽然被标为 `confirmed`，本质上只是“agent 成功写出了一个自洽的支持样例”，并不等于在 tg-rCore/QEMU 中真实复现了 bug。

## 6. 本地验证结果

我进行了两类验证：

1. **源码静态验证**  
   检查 ch5 `main.rs`、`process.rs`、`syscall/time.rs`，确认 `spawn/mmap/munmap/set_priority` 均为 stub，`write` 只检查起始地址，`TimeSpec::add` 使用严格大于号。

2. **QEMU/checker 尝试**  
   在 `ch5-kernel-bundle` 中运行 `./test.sh exercise` 时，bundle 缺少 `tg-rcore-tutorial-signal-defs` 本地依赖，说明当前 bundle 不是完整可运行闭环。  
   在完整 `tg-rcore-tutorial` 仓库中运行 ch5 exercise，QEMU 成功启动，但 checker 失败；输出中反复出现：

   ```text
   spawn: parent pid = 1, not implemented
   ```

   这直接验证了 `spawn` stub 会阻断 exercise 用例执行。由于 `spawn` 是用户测试启动子程序的关键路径，它会遮蔽后续 `mmap/munmap/set_priority` 的运行时表现。

## 7. 与论文方法的一致性

本实验部分复现了论文中的关键流程：

- 函数级抽取与规格生成
- 自然语言 Hoare-style mismatch 检测
- Markdown bug report 生成
- 尝试通过 validator 给出触发条件
- 在 OS 代码上发现 syscall、地址空间、时间计算等语义问题

本实验也支持论文的一个核心观察：即使代码已经有教学文档和测试，函数级语义推理仍能指出测试不直接覆盖的边界问题，例如 `write` 的整段 buffer 检查和 `TimeSpec::add` 的等号边界。

## 8. 与论文设置的偏差

本次复现实验与论文正式评估存在明显偏差：

1. **实验对象性质不同**  
   论文评估的是完整系统或开发者认为已实现的系统；tg-rCore ch5 是教学 skeleton，存在大量“故意未实现”的作业点。

2. **validator 没有充分接入系统入口**  
   论文强调 bug validator 应生成系统入口测试并执行。当前很多报告只是函数级 probe 或静态脚本，不是通过 QEMU/checker 触发。

3. **结果聚合不完整**  
   论文流程中 bug validator 应输出 JSON 与汇总统计；当前只有 69 个 Markdown，且 pipeline log 为空。

4. **rCore domain knowledge 不足**  
   FM-Agent 未充分理解 `wait = -2`、portal 最高虚页映射、trait 默认实现、后续章节接口等 rCore 约定。

5. **bundle 可运行性不足**  
   当前 `ch5-kernel-bundle` 缺少 `tg-rcore-tutorial-signal-defs`，导致不能独立运行 `./test.sh exercise`。

## 9. 实验结论

如果按“论文 bug discovery”口径，本次不能声称发现了 69 个真实 bug。更准确的结论是：

- FM-Agent 在 ch5 bundle 上生成了 69 个 mismatch 报告；
- 人工复核后，其中 4 个对应 ch5 明确要求学生实现的作业缺口；
- 2 个属于非 TODO 的高置信真实实现问题；
- 少量为条件性潜在问题；
- 其余主要来自 trait default、后续章节接口、不可达边界、rCore 语义误解和规格幻觉。

因此，本实验能支持论文中“FM-Agent 可扩展到 OS 代码并发现语义不一致”的方向性结论，但还不能达到论文评估中的“validated newly discovered bugs”标准。

## 10. 对 FM-Agent 源码和流程的整改建议

为了让 ch5 复现实验更接近论文中的 “validated bug” 口径，整改建议不应只停留在 prompt 层，而要直接改到 FM-Agent 的源码和产物分级方式。

### 10.1 validator：先把 `confirmed` 的含义收紧

优先级最高的整改点是 validator，因为当前最大的问题不是 mismatch 太多，而是很多 mismatch 被错误升格成了 `confirmed`。

1. **修改 `FM-Agent/md/bug_validator.md`**  
   强制加入以下约束：
   - 禁止用“手写等价函数”“模拟内核返回值”“只检查源码字符串”代替真实复现；
   - 必须优先走项目原生入口，例如 `cargo test`、`cargo run`、QEMU/checker；
   - 如果只能做静态确认，结果必须标成 `static-confirmed` 或 `not-confirmed`，不能直接写 `confirmed`。

2. **修改 `FM-Agent/src/verification.py`**  
   将当前二值结果改成分级结果：
   - `static-confirmed`
   - `probe-confirmed`
   - `qemu-confirmed`
   - `human-confirmed`
   - `not-confirmed`
   只有 `qemu-confirmed` 或 `human-confirmed` 才进入最终 bug 统计；其余只保留为候选项。

3. **在 validator 输出中记录证据类型**  
   要求 `.result.json` 额外保存：
   - 触发入口是什么
   - 是否运行了真实二进制/测试框架
   - 是否只是静态脚本
   这样后处理时就能一眼分离“真实复现”和“仅支持性 probe”。

### 10.2 spec generator：在生成前先给函数分层分类

当前规格生成把很多本不该承担完整语义的函数，一起拉进“理想契约”模式。这需要在生成前加分类。

1. **修改 `FM-Agent/src/generate_batch_prompts.py`**  
   为函数增加 lightweight 分类标签，例如：
   - `trait_default`
   - `thin_wrapper`
   - `internal_helper`
   - `chapter_out_of_scope`
   - `concrete_runtime_impl`
   然后在 prompt 中按标签调整要求，而不是对所有函数一视同仁。

2. **过滤默认 trait 体**  
   对 Rust 项目，若函数体是默认 `unimplemented!()` 且存在 concrete impl，则默认不进入高优先级 reasoning；若不存在 concrete impl，则标成“缺口/作业点候选”，而不是直接当新 bug。

3. **对 wrapper 降低规格强度**  
   对 syscall wrapper，spec 应优先描述“参数透传、返回值透传、错误码约定”，而不是直接继承上层对整个 syscall 语义的全部要求。

4. **对 helper 加上下文约束**  
   对内部 helper，不只要输入输出契约，还要把“调用前系统状态已满足哪些联动不变量”写进 pre-condition，避免脱离上下文裸测。

### 10.3 system prompt 与 domain context：换成 OS/kernel 语义模板

1. **修改 `FM-Agent/md/workflow_setup_extract.md`**  
   现在的提示词明显偏 data pipeline，应改成更中性的“项目架构 + 关键状态机 + 资源模型 + 入口路径”模板；对 OS 项目尤其要强调：
   - trap/syscall 路径
   - 进程/线程关系
   - 地址空间与页表约定
   - 运行入口与测试入口

2. **为 tg-rCore 单独补一份 domain context**  
   至少应写入以下信息：
   - tg-rCore 是教学框架，不是 fully implemented production kernel；
   - ch5 的 TODO/stub 是已知缺口；
   - `wait_child = -2` 表示“仍在运行”；
   - portal 映射到最高虚页是设计，不要求 identity map；
   - 用户态 wrapper 主要职责是透传 syscall；
   - QEMU/checker 才是最终系统级验证入口。

3. **修改 `FM-Agent/md/system_prompt.md`**  
   追加一组“不要误抬契约”的规则：
   - 对默认实现，先判断是否真在运行路径上；
   - 对 wrapper，不要把内核完整语义硬压给 wrapper；
   - 对 helper，不要忽略全局状态机和初始化前提；
   - 对章节外接口，允许标记为“当前范围外”而非直接判 bug。

### 10.4 reasoner：反例不仅要“能构造”，还要“真实可达”

1. **修改 `FM-Agent/src/prompts.py`**  
   在 `_check_post_implies_spec` 的 prompt 中加入一层 reachability 检查，要求模型同时回答：
   - 这个 counterexample 是否满足项目上下文给定的前置条件？
   - 是否需要极端值、非法状态或测试专门破坏内部不变量？
   - 如果需要，这条 mismatch 应降级为 `edge-case` 或 `context-missing`。

2. **修改 `FM-Agent/src/reasoner.py`**  
   对最后输出的 mismatch 增加来源标签，例如：
   - `realistic-path mismatch`
   - `extreme-input mismatch`
   - `context-missing mismatch`
   这样后续 validator 和人工复核可以少走很多弯路。

### 10.5 实验流程：让 bundle 和评测口径闭环

1. **修复 bundle 完整性**  
   将 `tg-rcore-tutorial-signal-defs` 等缺失依赖纳入 `ch5-kernel-bundle`，确保 bundle 自己就能跑 `./test.sh exercise`。

2. **加入章节 allowlist**  
   ch5 的主要目标函数应集中在：
   `fork/exec/wait/getpid/spawn/mmap/munmap/set_priority/sbrk/read/write/clock_gettime`。  
   signal/thread/mutex/pipe/fs 等后续章节接口默认降权或排除。

3. **与 seeded bug 实验结合**  
   后续最好在 ch5 中手工注入少量已知 bug，再统计：
   - 召回率
   - 误报率
   - validator 真实确认率
   这样才能把“FM-Agent 是否真正有效”从定性分析推进到可比较的量化结论。

## 11. 可用于论文/开题报告的表述

推荐表述：

> 我们以 tg-rCore ch5 为主体复现 FM-Agent 的函数级 Hoare-style reasoning 流程。该目标包含进程管理、地址空间、syscall、调度和上下文切换等 OS 语义，共约 9k LoC、505 个函数形态定义。FM-Agent 生成 69 个 mismatch 报告。经结合 tg-rCore 教学框架语义人工复核，其中 4 个对应 ch5 exercise 明确要求学生实现的已知 TODO 缺口，2 个为非 TODO 的高置信真实实现问题，其余主要来自 trait 默认方法、后续章节接口、不可达边界和 rCore 语义误解。实验表明 FM-Agent 能在 OS 教学内核中发现语义不一致，但要达到论文中 validated bug 的标准，需要引入 rCore 专用 domain context、trait 过滤和 QEMU/checker 级验证。
