# FM-Agent 应用于 rCore 的后续路线设计

## 1. 背景与目标

当前已经完成一次以 `tg-rCore ch5` 为主体的 FM-Agent 复现实验。实验表明，FM-Agent 可以在 OS 教学内核中发现函数级语义不一致，但现有结果还不能直接按论文口径称为 validated bugs：69 个 mismatch 中，较高价值结果集中在 ch5 作业缺口、`write` buffer 范围检查、`TimeSpec::add` 等少数问题；大量误报来自 trait 默认实现、用户态 wrapper、章节外接口、不可达边界和 rCore 领域语义缺失。

后续工作需要从“能跑出报告”推进到“能形成可比较、可复现、误报可控的实验系统”。总体路线按由浅入深推进：

1. 先对完整 `tg-rcore-tutorial` 裸跑 FM-Agent，得到全仓 baseline。
2. 第一主攻方向为方向2：针对 rCore 改造 FM-Agent，降低误报、收紧验证口径，并评估更低成本模型。
3. 方向1 的 C 版 rCore 与 Rust rCore spec 对齐作为后续扩展，等待 C 版源码和任务映射稳定后推进。
4. 方向3 的 Coq/形式化分析作为研究预研，先从纯函数最小样例验证可行性，不阻塞主线。

## 2. 阶段 0：完整 tg-rCore 裸跑 FM-Agent baseline

阶段 0 的目标不是优化结果，而是建立后续所有改造的对照组。建议先对完整 `tg-rcore-tutorial` 做一次不加 rCore 专用改造的 FM-Agent 运行，记录原始工具在全仓规模上的成本、耗时、覆盖率和误报结构。

实验目录建议采用复制目录，避免 FM-Agent 生成的 `fm_agent/`、日志、prompt 和验证脚本污染原始工作树：

```text
experiments/
  baseline-full-rcore-YYYYMMDD/
    tg-rcore-tutorial-worktree/
    artifacts/
      run-notes.md
```

推荐执行策略：

- 从当前完整 `tg-rcore-tutorial` 复制一份工作目录，确认其可通过基础构建或至少能运行章节测试入口。
- 使用 FM-Agent 原始配置运行一次，模型先沿用 `anthropic/claude-sonnet-4.6`，并记录 `GRANULARITY`、`MAX_WORKERS`、`OPENCODE_MAX_RETRIES` 等参数。
- 不在 baseline 阶段修改 prompt、validator 或函数过滤逻辑。
- 运行结束后归档 `fm_agent/` 目录、日志、`phases.json`、spec prompts、logic verification results、bug validation results。

baseline 必须记录以下指标：

| 指标 | 记录方式 |
|---|---|
| 代码规模 | Rust 文件数、LoC、fn-like 函数数 |
| pipeline 覆盖 | 提取函数数、生成 spec 函数数、reasoner 完成函数数 |
| 报告规模 | MISMATCH 数、validator 输出数、confirmed/not_confirmed/error 数 |
| 成本与耗时 | 总耗时、OpenRouter 成本、失败重试次数 |
| 误报结构 | trait default、wrapper、章节外接口、不可达边界、domain misunderstanding 等分类 |
| 高价值发现 | 作业缺口、真实实现 bug、条件性潜在问题 |

阶段 0 验收标准：

- 能完成一次全仓 FM-Agent 运行，或者在失败时留下可诊断的阶段性产物和失败日志。
- 形成一张 baseline 汇总表，用作后续方向2改造的对照。
- 明确全仓运行的主要瓶颈：成本、耗时、网络失败、spec 覆盖不足、validator 误确认或结果聚合缺失。

## 3. 阶段 1：主攻方向2，做 rCore 专用 FM-Agent 适配

阶段 1 是近期主线。目标是把 FM-Agent 从“通用代码库推理器”适配成“能理解 tg-rCore 教学内核边界的 bug finding 工具”。该阶段优先解决 ch5 复现实验中已经暴露的系统性误报，而不是追求立刻扩大到 C/Rust 对齐或完整形式化验证。

### 3.1 rCore domain context

将 FM-Agent 原本偏 data pipeline 的 domain context 改成 OS/kernel 语义模板，并为 tg-rCore 补充专用上下文。至少应写入：

- `tg-rcore-tutorial` 是教学框架，不是 fully implemented production kernel。
- ch3/ch4/ch5/ch6/ch8 的 exercise 存在故意留给学生实现的 TODO/stub。
- trait 默认方法中的 `unimplemented!()` 多数是接口占位，不等价于具体章节内核运行路径。
- 用户态 wrapper 的主要职责是 syscall 参数透传和返回值透传，不承担完整内核语义。
- ch5 的核心任务集中在 `spawn`、`mmap`、`munmap`、`set_priority`，同时需要前向兼容 fork/exec/wait/read/write/sbrk/clock_gettime 等前置能力。
- `wait_child = -2` 表示仍在运行，是 rCore 约定，不应被当成普通错误码 bug。
- portal 映射、最高虚页、页表 flag 等需要按 rCore 设计语义解释。
- QEMU/checker 是系统级验证入口，静态脚本只能作为辅助证据。

### 3.2 validator 口径收紧

当前最大问题之一是 `confirmed` 被过度使用。后续 validator 应改为分级结果：

| 状态 | 含义 | 是否计入最终 confirmed |
|---|---|---|
| `qemu-confirmed` | 通过章节 `test.sh`、QEMU 或 checker 真实触发 | 是 |
| `human-confirmed` | 人工复核源码和运行路径后确认 | 是 |
| `static-confirmed` | 仅通过源码模式、等价脚本或局部 probe 支持 | 否 |
| `not-confirmed` | 在预算内无法复现 | 否 |
| `error` | 验证脚本或环境失败 | 否 |

validator prompt 和源码都应体现这一区分：

- 禁止把手写等价函数、模拟内核返回值、只查源码字符串直接标为 `confirmed`。
- 优先生成能通过 `cargo run`、章节 `test.sh`、QEMU/checker 触发的验证步骤。
- 对内部 helper 或纯函数，可以保留 static evidence，但最终统计时单独列出。
- 每个报告记录证据类型、运行入口、命令、退出码、关键输出和是否经过真实二进制。

### 3.3 函数分类降噪

在 spec generation 前加入轻量函数分类，避免对所有函数施加同一强度的理想契约：

| 标签 | 处理策略 |
|---|---|
| `trait_default` | 若存在 concrete impl，默认降权或过滤；若无 impl，标为接口缺口候选 |
| `thin_wrapper` | 规格聚焦参数透传、返回值透传和错误码约定 |
| `internal_helper` | 规格必须带调用上下文和全局状态不变量 |
| `chapter_out_of_scope` | 后续章节接口默认不计入当前章节 bug |
| `concrete_runtime_impl` | 正常进入高优先级 reasoning 和 validator |

这一步的直接目标是降低三类误报：

- syscall trait 默认体被当成真实运行路径。
- 用户态 wrapper 被要求实现完整 syscall 语义。
- helper 在不满足初始化或管理器状态不变量时被裸测。

### 3.4 小规模 canonical/seeded bug 集合

为了让改造效果可比较，需要建立一个小规模基准集合。建议分两类：

1. canonical bugs：来自人工复核的真实或高价值问题，例如 `TimeSpec::add` 边界、`write` 未检查整段 buffer、ch5 exercise stub。
2. seeded bugs：在复制实验目录中手工注入少量已知 bug，例如改错 syscall 返回码、漏掉页权限检查、破坏 stride 优先级更新。

每轮改造后至少统计：

- canonical bug 召回率。
- seeded bug 召回率。
- 每 100 个报告中的真实问题比例。
- trait default/wrapper/chapter_out_of_scope 误报下降幅度。
- validator 中 `qemu-confirmed` 与 `static-confirmed` 的占比。

阶段 1 验收标准：

- ch5 已知高价值发现仍能被保留。
- trait default、用户态 wrapper、章节外接口误报明显下降。
- 最终统计不再把静态脚本或源码模式检查直接算作 validated bug。
- 形成改造前后对比表，能说明方向2确实改善了 FM-Agent 在 rCore 上的有效性。

## 4. 阶段 2：弱模型/低成本模型评测与 prompt 压缩

阶段 2 仍属于方向2，但在 validator 和 domain context 稳定后再做。目标是回答：能否用能力弱一点、更便宜的模型，在 rCore 任务上达到接近或更好的有效结果。

评测模型分层建议：

| 档位 | 用途 |
|---|---|
| 强模型 baseline | 使用 Sonnet 级模型建立质量上限 |
| 中档模型 | 用于 spec generation 或 reasoner 的主要候选 |
| 低成本模型 | 优先尝试分类、过滤、summary、静态后处理等非核心推理任务 |

不要一开始让弱模型承担全部工作。更稳妥的策略是分任务替换：

1. 先让低成本模型做函数分类、章节范围判断和报告聚类。
2. 再让中档模型做 wrapper/trait default 场景的低风险 spec。
3. 保留强模型处理 concrete runtime impl、复杂页表/进程语义和最终反例推理。
4. 最后尝试混合调度：低成本模型初筛，强模型复核高风险 mismatch。

prompt 压缩方向：

- 将 domain context 拆成全局 OS 约定、章节约定、crate 约定、函数标签约定。
- 对每个函数只注入相关章节和 crate 的上下文，避免全量背景重复进入 prompt。
- 对 wrapper、trait default、chapter_out_of_scope 使用短 prompt。
- 对 concrete runtime impl 使用完整 Hoare-style reasoning prompt。

阶段 2 验收标准：

- 在 ch5 子集和全仓子集上分别与 Sonnet baseline 比较。
- 记录每种模型组合的成本、耗时、失败率、召回率、误报率和人工复核时间。
- 至少得到一套可推荐配置，例如“低成本模型做分类和过滤，强模型只处理高风险 runtime impl”。

## 5. 阶段 3：方向1，基于 spec 抽取做 C/Rust rCore 任务对齐

方向1 的目标是利用 FM-Agent 的 spec 抽取思想，在 spec 层面对齐已有 C 版 rCore 和当前 Rust tg-rCore 的任务。这个方向比方向2更难，因为它涉及跨语言、跨实现、跨教学版本的任务映射，因此应放在 FM-Agent/rCore 适配稳定之后。

进入条件：

- 已有可访问的 C 版 rCore 源码路径或仓库地址。
- 明确对齐范围，建议先选 ch5 相关任务，不直接全仓对齐。
- Rust 侧已经有稳定的 rCore domain context 和函数分类结果。

建议先对齐任务级 spec，而不是函数级一一映射：

| 任务 | C/Rust 对齐对象 |
|---|---|
| 进程创建 | `fork`、`spawn`、返回值、父子关系、地址空间复制策略 |
| 程序替换 | `exec` 的 ELF 加载、trap context 更新、失败返回 |
| 等待回收 | `wait`/`waitpid`、退出码写回、zombie 回收、无子进程语义 |
| 地址空间 | `mmap`、`munmap`、`sbrk`、权限与边界 |
| 调度 | stride priority、pass/stride 更新、非法优先级处理 |
| syscall I/O | `read`、`write`、用户 buffer 检查、返回字节数 |

产物形式：

- C 版和 Rust 版各自的任务 spec。
- 对齐表：等价、弱化、强化、缺失、语义冲突。
- 典型差异案例分析。
- 可迁移到 FM-Agent domain context 的跨实现规格。

阶段 3 验收标准：

- 至少完成 ch5 核心任务的 C/Rust spec 对齐表。
- 找出若干真实语义差异或文档缺口。
- 能反向帮助 Rust 侧 FM-Agent 减少规格幻觉。

## 6. 阶段 4：方向3，Coq/形式化分析预研

方向3 的目标是改进 FM-Agent，将 LLM 对自然语言的推理逐步替换为形式化代码或证明对象生成，再用形式化分析工具验证。这里将用户原文中的 “cock” 默认理解为 Coq。

该方向难度最高，不建议在早期承诺覆盖完整 OS 内核。合理切入方式是先做最小闭环：

1. 选择纯函数或近纯函数，例如 `TimeSpec::add`。
2. 从 FM-Agent 自然语言 spec 中提取前后置条件。
3. 让 LLM 生成 Coq 定义、性质和证明草稿。
4. 用 Coq 检查证明是否通过。
5. 将失败原因反馈给 prompt，形成最小迭代流程。

第一批候选对象：

| 对象 | 原因 |
|---|---|
| `TimeSpec::add` | 纯算术边界清晰，已有人工复核 bug |
| syscall number dispatch 小片段 | 可建模为枚举和模式匹配 |
| stride priority 更新 | 可先抽象成纯状态转移 |
| 页权限 flag 判断 | 可抽象为 bitset predicate |

暂不建议一开始形式化：

- 完整页表映射。
- 进程树全局状态。
- trap/context switch。
- QEMU 可观测行为。

阶段 4 验收标准：

- 至少完成 1-2 个可被 Coq 检查通过的最小证明样例。
- 形成一份“自然语言 spec -> Coq 定义/性质/证明”的 prompt 模板。
- 明确哪些 rCore 函数适合形式化、哪些仍应保留自然语言推理或测试验证。

## 7. 推荐时间线

| 阶段 | 难度 | 优先级 | 建议投入 | 主要产物 |
|---|---:|---:|---:|---|
| 阶段 0：全仓 baseline | 低 | P0 | 1-2 周 | baseline 汇总表、原始产物归档 |
| 阶段 1：rCore 适配 | 中 | P0 | 2-4 周 | domain context、validator 分级、函数分类、对比实验 |
| 阶段 2：低成本模型 | 中 | P1 | 1-3 周 | 模型组合评测表、推荐配置 |
| 阶段 3：C/Rust spec 对齐 | 中高 | P2 | 2-4 周 | 任务级 spec 对齐表 |
| 阶段 4：Coq 预研 | 高 | P3 | 2-6 周 | 最小证明样例、形式化 prompt 模板 |

实际推进时建议坚持一个原则：只有当阶段 0/1 能稳定给出可比较指标后，才把大量时间投入方向1和方向3。否则后续工作会缺少可靠基准，难以说明改进是否真的有效。

## 8. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 全仓 FM-Agent 成本过高 | baseline 难以完整跑完 | 先做全仓抽取和分阶段子集运行，再逐步扩大 |
| OpenRouter/OpenCode 不稳定 | pipeline 中断、日志缺失 | 每轮归档中间产物，记录失败阶段，降低并发重试 |
| rCore 章节边界复杂 | 误把作业 TODO 或后续接口当 bug | domain context 明确章节范围和 exercise 语义 |
| validator 仍偏静态确认 | confirmed 指标失真 | 强制分级，只把 QEMU/human confirmed 计入最终统计 |
| 弱模型推理能力不足 | 召回下降、幻觉上升 | 弱模型只做分类和初筛，强模型处理核心推理 |
| C 版 rCore 不可得或差异过大 | 方向1 延迟 | 先以 Rust 内部跨章节 spec 对齐替代 |
| Coq 建模工作量过大 | 方向3 无法短期落地 | 只做纯函数最小闭环，不承诺全内核验证 |

## 9. 最终交付形态

近期最有价值的交付不是单个 bug 修复，而是一套可复现实验框架：

- 一份完整 `tg-rcore-tutorial` FM-Agent baseline 报告。
- 一套 rCore 专用 FM-Agent prompt/context/validator 改造。
- 一组 canonical/seeded bug benchmark。
- 一张强模型与低成本模型组合的对比表。
- 一份误报分类和降噪效果分析。

在此基础上，再根据时间选择是否推进：

- 方向1：C/Rust rCore 任务级 spec 对齐。
- 方向3：Coq 最小形式化验证闭环。

这种推进顺序能保证工作从已有 ch5 复现实验自然延伸，并且每一步都有明确产物和可评价指标。
