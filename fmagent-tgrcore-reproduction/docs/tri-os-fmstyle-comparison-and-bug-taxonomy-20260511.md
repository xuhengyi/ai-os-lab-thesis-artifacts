# tgrcore / RustOS / COS FM-Agent 与轻量版 FM-style 对比和 bug 归并

日期：2026-05-11

## 结论先行

截至本报告，三套 OS 都已经至少完成过一轮原版 FM-Agent 或 FM-Agent 框架 + Codex 跑法，也都已经完成过一轮轻量版 Codex FM-style 跑法。

| OS | 原版/FM-Agent 侧覆盖 | 轻量版覆盖 |
|---|---|---|
| tgrcore | 裸 FM-Agent Stage0 全量完成：`815` specced functions，`210` mismatch，人工复核 `51` 真 bug，`44,193.14s` | R8 全量完成：`811` 去重审计单元，post-audit `91 validated + 5 likely`，人工复核 `68` 真 bug 主项，`1h39m39s` |
| RustOS | Codex-FMAgent pty5 全量完成：`385/385` specs，`108` reported，`81` confirmed；人工价值复核为 `23` 独立有价值根因 | v2 完成：`151` 去重审计单元，post-audit `25 validated + 2 likely`，人工聚类 `18` 强根因 / 含 likely `20`，`30m52s` |
| COS | Codex-FMAgent pty5 全量完成：`310/310` specs，`94` reported，`75` confirmed | 本轮 v2 完成：`119` 去重 C/ASM 审计单元，post-audit `17 validated + 4 likely + 4 duplicate + 1 static_only`，人工聚类 `15` 强根因 / 含 likely `19`，`23m37s` |

主判断：轻量版显著降低耗时和工程复杂度。质量没有“数量级下降”，但不是完全替代原 FM-Agent：它更像高效率前端审计器，强在公开入口可达的 syscall/resource/signal/sync 问题，弱在深层 VM/page-table、构建工具边界和需要动态 probe 的细节确认。

## COS 本轮轻量版运行

目标：`<workspace>/generated/cos`

运行目录：`repro/codex-fmstyle-cos-cos-fmstyle-v2-20260511`

本轮先把轻量版 extractor 从 Rust-only 扩展为同时支持：

- C 函数定义；
- RISC-V `.text` 汇编入口 label；
- v2 已有的 public behavior surface、entry/reachability、direct caller/callee slice。

运行参数和结果：

| 指标 | 数值 |
|---|---:|
| raw C/ASM 单元 | `332` |
| exact-body 去重后单元 | `119` |
| batch size | `6` |
| 一审批次 | `20/20` |
| 一审 rows | `121` |
| 一审 merged rows | `115` |
| 一审 bug-like | `26` |
| 二审批次 | `3/3` |
| 二审 rows | `26` |
| 二审 validated_bug | `17` |
| 二审 likely_bug | `4` |
| 二审 duplicate | `4` |
| 二审 static_only | `1` |
| wall-clock | `1417.45s`，约 `23m37s` |

人工根因聚类后：

- 强确认独立根因：`15`
- 含 likely 的独立根因：`19`
- static-only：`1`，不并入主 bug 数

COS 轻量版强确认根因包括：

| 类型 | 根因 |
|---|---|
| syscall ABI / buffer | `SYS_WRITE` 遇 NUL 提前停止却返回完整 len；合法跨 program/heap segment buffer 被拒绝 |
| 进程/等待 | invalid status pointer 仍 reaps child |
| 文件/FD | `O_TRUNC` 后旧 descriptor offset 可让旧数据重新出现；open 失败前创建/truncate 全局文件；关闭 stdout/stderr 后仍可写 |
| pipe/lifecycle | pipe consumed prefix 容量不可复用；进程 exit/fault 后 fd refs 未及时关闭 |
| signal | self `SIGKILL` 后返回用户态；handler mask 在 `sigreturn` 后不恢复；pending signal 没有在 common return-to-user 路径交付 |
| sync/thread/exec | semaphore wait 先返回成功再 yield；condvar signal/wait 没有队列或 wakeup 状态；线程共享地址空间下 `sbrk` 只更新当前 task；exec 后旧 signal state 保留 |

likely 根因包括：`clock_gettime` 由调用次数推进、trap entry 对 S-mode nested trap 不安全、fork fd offset 未共享、多线程 exec 未清理 sibling threads。

## 轻量版 vs 原 FM-Agent

### 耗时

| OS | 原版/FM-Agent 耗时 | 轻量版耗时 | 速度结论 |
|---|---:|---:|---|
| tgrcore | `44,193.14s`，约 `12h16m33s` | `1h39m39s` | 约 `7.39x` 加速 |
| RustOS | pty5 完整耗时未在最终摘要中单独稳定记录，但完整 FM-Agent 框架需要全量 spec/validation pipeline | `30m52s` | 从长 pipeline 降到半小时级 |
| COS | pty5 完整耗时未在最终摘要中单独稳定记录，但完整 FM-Agent 框架需要全量 spec/validation pipeline | `23m37s` | 从长 pipeline 降到二十分钟级 |

### 质量

- tgrcore：轻量版 R8 人工复核出 `68` 真 bug 主项，高于 Stage0 人工真 bug `51`，但两者覆盖面不同；R8 对 Stage0 51 的 exact+family 覆盖为 `23/51`，另外发现 `50` 个不在 Stage0 覆盖表中的新主项。
- RustOS：原版人工价值复核为 `23` 独立根因；轻量版 v2 强根因 `18`，含 likely `20`。差距已经较小，但 VM/page-table 和 build helper 负路径仍弱。
- COS：原版 reported/confirmed 行数更高；轻量版用 `23m37s` 找到 `15` 强独立根因，含 likely `19`，命中了一批原版摘要没有突出的问题，如 open 失败副作用、fd 生命周期、signal mask、sync wait、thread shared heap。

### 误报/噪声

- 原 FM-Agent Stage0 tgrcore 的 raw confirmed 噪声很高：`210` mismatch 中人工真 bug `51`、误报 `159`。
- 轻量版依赖 post-audit 后，输出更短，更适合人工审阅。COS 本轮 `26` 个二审对象中只有 `1` 个 static-only，`4` 个 duplicate，主噪声主要是重复根因，不是明显错误结论。
- 代价是召回不完整：如果不加 probe/slice 阶段，轻量版更容易漏掉需要深层调用链或构建环境造景的问题。

## 三 OS 去重 bug 数

口径：按人工审核后的独立根因计数；明显重复章节/函数拷贝只算一次；`likely` 单独列出；纯 static-only 或弱 oracle 不并入强确认主数。

| OS | 强确认独立根因 | 含 likely | 主要来源说明 |
|---|---:|---:|---|
| tgrcore | `96` | `96` | R8 真 bug 主项 `68` + Stage0 仍未被 R8 覆盖的 `28` 个真 bug root/family |
| RustOS | `36` | `37` | 原版价值根因 `23` + 轻量版 v2 新增约 `13` 个强根因；likely 主要是 fork fd offset |
| COS | `41` | `45` | 原版 confirmed 人工归并后的高/中价值根因约 `26` + 轻量版新增强根因约 `15`；likely 增 `4` |

这些数字不是 raw rows。比如 tgrcore 原始 `169 raw confirmed` 和 COS 原始 `75 confirmed` 都包含大量跨章节重复、弱 oracle 或低价值内部边界；主表按根因/价值去重后统计。

## 简化类型分布

| OS | 构建/加载 | 内存/地址空间 | syscall/API/ABI | 文件/FD/pipe | 进程/调度/线程/同步 | signal/exec | 测试/用户程序 |
|---|---:|---:|---:|---:|---:|---:|---:|
| tgrcore | `14` | `15` | `14` | `11` | `16` | `15` | `11` |
| RustOS | `5` | `8` | `5` | `7` | `8` | `6` | `0` |
| COS | `4` | `8` | `7` | `8` | `7` | `6` | `1` |

类型是人工简化分类，同一根因只放入最主要类别。

## 反映出的背后问题

### tgrcore：人工工程代码容易犯的错

- 工程和构建脚本容易把环境变量、workspace 检测、增量构建触发条件写成字符串级 heuristics，导致高价值但不一定被 base tests 覆盖的问题。
- Rust 内核代码的常见缺口是边界校验和错误路径副作用：非法 fd/id/flags、用户 buffer 只校验起始地址、wait/sigaction 失败路径仍修改状态。
- 抽象层次高导致误报也多：trait default、教学 stub、wrapper 和真实 runtime 容易混在一起。原 FM-Agent 裸跑召回高，但没有人工/二审口径时噪声很大。

### RustOS：spec 生成物的薄弱点

- 生成代码偏向“base tests 可过”的紧凑实现，负路径和资源生命周期不完整：closed fd、open 失败回滚、wait invalid ptr、pipe 零长度/容量、sync wait 都是典型。
- VM/page-table helper 的跨函数不变量容易缺失：映射边界、页表子树安装、TLB/heap metadata、线程共享地址空间。
- RustOS 比 COS 少 C 级 UB，但会出现 Rust 语义下的状态复制/共享问题，如 fork fd offset、thread/exec/signal state。

### COS：C 生成物的额外风险

- C 版本密集暴露整数和字节语义问题：signed char、`INT64_MIN`、返回值截断、`uintptr_t`/`size_t` 转换、未 mask 的 PTE flags。
- 手写内存函数和单文件内核使边界缺陷集中：`k_memcpy` overlap、range helper、heap shrink、loader stride/clear 逻辑。
- 资源生命周期和同步抽象简化明显：fd refs 延迟关闭、pipe 容量不可复用、condvar 没有等待队列、semaphore wait 先成功返回再 yield。
- thread/exec/signal 交互是后期章节最薄弱区域：线程共享地址空间、exec 清理、signal mask/pending delivery 都需要更强的入口切片和 probe。

## 方法学判断

轻量版 FM-style 的有效方向已经比较清楚：

1. 保留全仓函数/宏粒度，但用 exact-body dedupe、public surface、entry/caller/callee slice 控制成本。
2. 一审只负责广覆盖候选发现，二审负责入口可达性和弱 oracle 降噪。
3. 后续最该补的不是继续写更长 prompt，而是增加候选驱动 probe 和 depth-3 入口切片。这样可以把 RustOS/COS 的 likely 根因升级，并补 VM/page-table/build-helper 召回。

当前结论：轻量版已经可以作为主力前端审计器，尤其适合比较不同生成 OS 的共性缺陷；若要声称完全替代原 FM-Agent，还需要补 probe validation 和更强跨函数切片。
