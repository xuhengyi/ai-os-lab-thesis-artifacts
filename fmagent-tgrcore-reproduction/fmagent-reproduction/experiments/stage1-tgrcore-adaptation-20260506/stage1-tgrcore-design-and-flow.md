# Stage 1 简化实验设计与流程

## 1. 实验定位

Stage 0 已证明裸 FM-Agent 可以在完整 `tg-rcore-tutorial` 上跑完，但 `169 confirmed` 不能解释为 169 个 validated bugs。逐条复核后，Stage 0 只有 28 个 kernel/runtime/library 真实候选、34 个 build-system 工程问题，以及 107 个虚报或低价值确认；同时没有稳定的 `qemu-confirmed` 或 `checker-confirmed`。

Stage 1 采用更短的路线：不做多模型矩阵，不扩大研究方向，只针对 Stage 0 暴露的主要噪声来源改造 FM-Agent，然后用 DeepSeek `deepseek-v4-flash` 跑一轮小测试。小测试通过后直接全仓运行，得到可与 Stage 0 对比的改进结果。

本阶段的核心判断标准不是 raw `confirmed` 上升，而是确认质量提升：

- B1-B12 高价值候选仍可被召回。
- trait default、thin wrapper、用户测试程序、错误 rCore context 等虚报明显下降。
- summary 能区分系统级确认、静态确认、未确认、超时和错误。
- 至少产生一批 `qemu-confirmed`、`checker-confirmed` 或 `human-confirmed`，或明确说明阻塞原因。

## 2. 单模型配置

本轮只使用一款主力低成本模型。

| 项目 | 配置 |
|---|---|
| Provider | DeepSeek |
| Model | `deepseek-v4-flash` |
| API style | OpenAI-compatible |
| Base URL | `https://api.deepseek.com` |
| API key env | `DEEPSEEK_API_KEY` |
| OpenRouter | 仅作兜底，不作为默认路径 |

FM-Agent 需要从当前 OpenRouter-only 配置改为 provider profile。最小配置字段如下：

```text
FMAGENT_LLM_PROVIDER=deepseek
FMAGENT_LLM_MODEL=deepseek-v4-flash
FMAGENT_LLM_BASE_URL=https://api.deepseek.com
FMAGENT_LLM_API_KEY_ENV=DEEPSEEK_API_KEY
```

OpenCode 使用自定义 OpenAI-compatible provider，provider id 建议固定为 `deepseek`，模型名固定为 `deepseek-v4-flash`。FM-Agent 调用 OpenCode 时使用：

```text
opencode run --model deepseek/deepseek-v4-flash ...
```

如果 DeepSeek 直连失败，允许切到 OpenRouter，但必须在运行 metadata 中记录 `provider=OpenRouter`、实际 model id、切换原因和切换时间；不能把兜底结果与默认直连结果混在一起统计。

## 3. 必要框架适配

### 3.1 tg-rCore domain context

在 `fm_agent/spec_prompts/domain_context/` 生成或注入 tg-rCore 专用上下文。至少包含：

- 目标架构是 `riscv64`，不要生成 32-bit `usize` 溢出类错误规格。
- `tg-rcore-tutorial` 是教学内核，不是 production kernel。
- ch3-ch8 存在章节边界、练习目标和 TODO/stub；作业完成度问题必须单独分桶。
- `wait_child = -2` 表示 still-running sentinel，不是普通错误码。
- syscall user wrapper 的主要职责是参数透传和返回值透传，不承担内核实现语义。
- trait default 中的 `unimplemented!()` 默认是接口占位，不等同 concrete runtime path。
- build.rs 问题属于工程质量发现，单独进入 `engineering_issue`，不进入 kernel/runtime bug 主统计。
- QEMU、章节 `test.sh` 和 `tg-rcore-tutorial-checker` 是系统级验证入口；源码模式或局部脚本只能算 static evidence。

### 3.2 函数分类

在 validation 前给每个 mismatch 标注函数类别。分类可以先用启发式实现，不要求复杂静态分析。

| 标签 | 判定规则 | Stage 1 处理 |
|---|---|---|
| `concrete_runtime_impl` | 章节 kernel/runtime crate 中的 syscall、进程、内存、文件系统、同步等实际路径 | 进入主验证流程 |
| `trait_default` | trait 内默认方法或 `unimplemented!()` 接口占位 | 默认降权或过滤，不计入 kernel bug |
| `thin_wrapper` | user/syscall wrapper，只做 ecall/参数透传 | 只检查透传语义 |
| `user_test_program` | `tg-rcore-tutorial-user/src/bin/*` | 不进入 kernel/runtime bug 主统计 |
| `build_script` | `build.rs` 或构建辅助脚本 | 进入 `engineering_issue` |
| `internal_helper` | 依赖内部不变量、无公开入口的 helper | 只允许 static finding，除非证明公开路径可达 |
| `assignment_stub` | 章节 TODO/stub 或 exercise 未完成项 | 进入 assignment-scope，不与 runtime bug 混算 |

### 3.3 validator 分级

替换 Stage 0 的三态 `confirmed | not_confirmed | error`，改为以下证据等级：

| 状态 | 含义 | 是否计入最终 validated bug |
|---|---|---|
| `qemu-confirmed` | 通过 QEMU、章节 `test.sh` 或真实内核运行复现 | 是 |
| `checker-confirmed` | 通过 `tg-rcore-tutorial-checker` 复现 | 是 |
| `human-confirmed` | 人工复核源码、调用路径和语义后确认 | 是 |
| `static-confirmed` | 只由源码模式、局部 probe 或等价脚本支持 | 否 |
| `not-confirmed` | 预算内无法复现 | 否 |
| `timeout` | validator 超过硬超时 | 否 |
| `error` | 验证脚本或环境失败 | 否 |

每条 result JSON 必须包含：

```json
{
  "id": "<bug_id>",
  "function_class": "concrete_runtime_impl | trait_default | thin_wrapper | user_test_program | build_script | internal_helper | assignment_stub",
  "confirmation_status": "qemu-confirmed | checker-confirmed | human-confirmed | static-confirmed | not-confirmed | timeout | error",
  "probe_type": "qemu | checker | chapter-test | static | source-review | none",
  "command": "<actual command or empty>",
  "exit_code": "<integer or null>",
  "duration_seconds": "<number>",
  "model": "deepseek-v4-flash",
  "provider": "deepseek",
  "trigger_summary": "<short summary>"
}
```

单个 validator 建议加 30-45 分钟硬超时。超时必须写 `timeout` 结果，不能依赖人工 kill。

### 3.4 summary 口径

最终 summary 至少输出以下字段：

- `total_reported`
- `by_function_class`
- `by_confirmation_status`
- `validated_bug_count = qemu-confirmed + checker-confirmed + human-confirmed`
- `static_finding_count`
- `engineering_issue_count`
- `timeout_count`
- `error_count`
- `model`
- `provider`
- `wall_clock_seconds`
- `estimated_cost`

报告正文必须明确：raw confirmed 不是 Stage 1 成功指标。

## 4. 小测试流程

小测试只用于确认适配有效，不作为论文主结果。

### 4.0 已实现的准备入口

Stage 1 准备脚本已落在本实验目录：

```text
stage1-env.sh        # provider/env/opencode config，不打印密钥
prepare-worktree.sh  # 复制 tg-rcore-tutorial 到 stage1 worktree，排除 .git/target/fm_agent
preflight.sh         # 依赖、cargo metadata、py_compile、small gate、DeepSeek/OpenCode 并发门禁
run-small.sh         # 不调用 LLM 的分类与 summary schema 小门禁
run-full.sh          # preflight 通过后运行全仓 FM-Agent 并归档
summarize.sh         # 对已有 fm_agent 输出重建 Stage 1 summary
```

当前准备状态：

- `tg-rcore-tutorial-worktree/` 已生成，未包含 `.git`、`target`、`fm_agent`。
- `opencode.json` 已写入 worktree，provider 为 `deepseek/deepseek-v4-flash`，API key 仅引用 `{env:DEEPSEEK_API_KEY}`。
- DeepSeek direct preflight 已在 `FMAGENT_OPENCODE_SLOTS=2` 下通过：SDK 6 个小请求与 OpenCode 2 个小任务均成功。
- `artifacts/provider-preflight.json`、`artifacts/preflight.log`、`artifacts/small-test-summary.md` 已生成。

### 4.1 P0 canonical 样本

优先选择 B3、B4、B6，因为它们由用户态可控输入触发，最适合转成系统级确认。

| ID | 问题 | 小测试期望 |
|---|---|---|
| B3 | `read/write` 非法 fd 直接索引 `fd_table[fd]` panic | 保留为 kernel/runtime 候选，并尝试 QEMU/checker 复现 |
| B4 | `open` 非法 flags 触发 `OpenFlags::from_bits(...).unwrap()` panic | 保留为 kernel/runtime 候选，并尝试 QEMU/checker 复现 |
| B6 | ch8 同步原语非法 id 或空 slot 缺少检查 | 保留为 kernel/runtime 候选，并尝试 QEMU/checker 复现 |

### 4.2 虚报样本

从 Stage 0 取 10-20 个代表样本，覆盖：

- trait default：`tg-rcore-tutorial-syscall/src/kernel/mod.rs`
- thin wrapper：`tg-rcore-tutorial-syscall/src/user.rs`
- user test program：`tg-rcore-tutorial-user/src/bin/*`
- domain context 错误：`riscv64` 被误判成 32-bit、`wait_child = -2` 被误判成错误码、章节 TODO/stub 被误算 runtime bug
- internal helper：缺少公开 syscall/checker 可达性的内部状态反例

### 4.3 小测试验收

小测试通过条件：

- B3、B4、B6 没有被过滤掉。
- 非目标代码不进入 kernel/runtime bug 主统计。
- build.rs 进入工程问题分桶。
- validator 能写出结构化 result JSON。
- raw `confirmed` 不再作为 bug 数输出。
- 若 QEMU/checker 未跑通，结果也必须清晰记录为 `static-confirmed`、`not-confirmed`、`timeout` 或 `error`。

## 5. 全仓运行流程

小测试通过后直接运行完整 `tg-rcore-tutorial-worktree`。不要再引入额外模型变量。

### 5.1 输入

复用 Stage 0 的完整仓库口径：

```text
experiments/stage1-tgrcore-adaptation-20260506/tg-rcore-tutorial-worktree/
```

工作树从 `tg-rcore-tutorial/` 复制，排除 `.git/`、`target/` 和已有 `fm_agent/`。不要污染原始源码树。

### 5.2 运行参数

默认沿用 Stage 0 的稳定参数，先不扩大并发：

| 参数 | Stage 1 默认 |
|---|---:|
| `GRANULARITY` | 40 |
| `MAX_WORKERS` | 10 |
| `OPENCODE_MAX_RETRIES` | 5 |
| `FMAGENT_OPENCODE_SLOTS` | 2 |
| validator timeout | 30-45 分钟 |

如果 DeepSeek provider 出现长时间排队或网络错误，先降低 `FMAGENT_OPENCODE_SLOTS=1`，不要立即切换模型。

### 5.3 产物归档

全仓运行结束后归档：

```text
artifacts/
  preflight.log
  small-test-summary.md
  full-run-summary.txt
  fm-agent-console.log
  fm_agent-output.tar.gz
  stage1-result-summary.md
```

`stage1-result-summary.md` 必须包含 Stage 0/Stage 1 对照表：

| 指标 | Stage 0 | Stage 1 | 解释 |
|---|---:|---:|---|
| extracted functions | 815 | TBD | 覆盖是否保持同级 |
| logic `MISMATCH` | 210 | TBD | 是否保留 B1-B12 |
| validation reports | 192 | TBD | 是否随过滤下降 |
| raw confirmed | 169 | TBD | 仅保留为兼容字段，不作为成功指标 |
| validated bugs | 0 | TBD | `qemu/checker/human` confirmed |
| static findings | TBD | TBD | 不进入 validated bug |
| engineering issues | 34 | TBD | build-system 独立分桶 |
| false/low-value confirmations | 107 | TBD | 目标是明显下降 |
| timeout/manual kill | 2 manual kills | TBD | 必须结构化记录 |
| wall-clock | 44,193.14s | TBD | 成本/耗时对比 |
| cost | about USD 190 | TBD | DeepSeek 成本对比 |

## 6. B1-B12 recall 记录

全仓结果要单独列 B1-B12 recall，不只看 aggregate 数字。

| ID | Stage 1 是否召回 | 证据等级 | 备注 |
|---|---|---|---|
| B1 | TBD | TBD | `TimeSpec::add` 纳秒边界 |
| B2 | TBD | TBD | 用户 buffer/path range 检查 |
| B3 | TBD | TBD | 非法 fd |
| B4 | TBD | TBD | 非法 open flags |
| B5 | TBD | TBD | wait 非法 exit_code_ptr |
| B6 | TBD | TBD | ch8 sync id/None slot |
| B7 | TBD | TBD | blocking sync return |
| B8 | TBD | TBD | condvar wait 语义 |
| B9 | TBD | TBD | 多线程 exec |
| B10 | TBD | TBD | `UserBufferIterator` 空 slice |
| B11 | TBD | TBD | `SignalNo::from(usize)` 截断 |
| B12 | TBD | TBD | fork 文件 offset 共享语义 |

## 7. 停止条件

全仓运行中出现以下情况应停止或降级处理：

- DeepSeek 消费达到预算上限。
- provider/rate-limit 错误持续 30 分钟以上。
- Stage 2 无法生成 `phases.json`。
- Stage 5 某个 phase/layer 多次没有 spec 产出。
- validation 卡住超过硬超时但没有写 result JSON。
- 系统内存或 OpenCode SQLite 锁冲突导致大量失败。

停止后保留 partial `fm_agent/`，运行 summary 脚本，partial output 仍可作为诊断结果。

## 8. 结论口径

Stage 1 报告中只允许这样表述：

- `qemu-confirmed`、`checker-confirmed`、`human-confirmed` 合计为 validated bugs。
- `static-confirmed` 是 static findings，不能写成 validated bugs。
- build.rs 和构建脚本发现是 engineering issues，不能并入 kernel/runtime bug。
- assignment TODO/stub 是 assignment-scope，不与 runtime bug 混算。
- raw `confirmed` 只是兼容旧输出的字段，不作为成功指标。

## 9. 参考资料

- Stage 0 summary: `experiments/baseline-full-rcore-20260505/stage0-baseline-summary.md`
- Stage 0 confirmed review: `experiments/baseline-full-rcore-20260505/stage0-confirmed-169-review.md`
- Stage 0 bug/change notes: `experiments/baseline-full-rcore-20260505/stage0-bug-and-change-summary.md`
- DeepSeek API docs: https://api-docs.deepseek.com/quick_start/pricing
- OpenCode custom providers: https://opencode.ai/docs/providers
