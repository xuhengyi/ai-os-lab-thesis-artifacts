# Stage1_v3 Harness-First 设计与流程

## 目标

Stage1_v3 用来验证一个问题：在 Stage1_v2 已经显著降低误报的基础上，是否可以通过
定向加强 harness，恢复更多真实 bug，而不是退回 Stage0 的高误报模式。

本轮实验需要回答：

- 框架声称找出了多少 bug；
- 跑后人工/半自动复核后有多少是真 bug；
- 误报数和误报率是多少；
- 与 Stage0、Stage1_v2 的召回和误报相比如何；
- high-risk salvage 是否恢复了 v2 漏掉的真 bug；
- 是否仍然不需要人工 kill 或人工补 JSON。

## 基本策略

- 沿用 Stage1_v1/v2 的函数分类。
- 状态保持简单：`confirmed`、`not_confirmed`、`inconclusive`、`error`。
- 证据来源单独记录为 `evidence_type`。
- bug 类型单独记录为 `bug_kind`。
- 不把 Stage0 真 bug ID、路径或具体结论注入 prompt。
- Stage0 的 51 个真 bug 只在跑后评估中使用。

## v3 Salvage 规则

对 `concrete_runtime_impl`、部分 `thin_wrapper` 和部分 `build_script` 报告，prompt
header 可能标记：

```text
review_mode: high_risk_salvage
high_risk_families: [...]
```

出现这个标记时，validator 不能只因为原始 mismatch 理由不成立就立即返回
`not_confirmed`。它还必须检查同一函数和直接相关 callee 中是否存在列出的高风险家族：

- 非法 fd/id/flags 直接索引表或调用 `unwrap()`；
- 用户 buffer/path 只校验首地址，没有覆盖完整区间；
- 错误路径在返回失败前已经修改用户内存或内核状态；
- syscall、public API、checker 或普通构建输入可触发的 panic/unwrap/assert；
- fork/exec/wait/waittid/thread context 等 process/thread 语义错误；
- 普通构建路径可复现的 build-tooling 问题，包括环境变量继承、developer override path、
  workspace metadata 或缺失输入。

这是 salvage pass，不是全仓库搜索。只有当 bug 位于同一函数或直接相关 callee，
且有清晰触发路径时，才允许把原始报告修正为 confirmed。

## 反误报约束

以下情况仍应保持 `not_confirmed` 或 `inconclusive`：

- 完整 POSIX/Linux/生产内核语义过强；
- 只是在要求 assignment stub 完成未实现练习；
- trait default 或 thin wrapper 被要求承担具体内核语义；
- user test program 的算法问题被当作 kernel/runtime bug；
- 内部 helper 需要破坏私有不变量才能触发；
- 依赖非目标 cfg、32-bit 架构或不现实内存规模；
- 依赖破坏 Cargo/workspace 状态；
- 依赖多年 uptime 或无法现实触发的前置条件。

## 输出格式

每个 validator 写出 JSON：

```json
{
  "confirmation_status": "confirmed | not_confirmed | inconclusive | error",
  "is_bug": true,
  "bug_kind": "runtime | engineering | static | none",
  "evidence_type": "qemu | checker | source_review | static | none",
  "reason": "...",
  "trigger_path": "...",
  "false_positive_reason": "..."
}
```

summary 统计：

- `claimed_bug_count = runtime + engineering`；
- `validated_bug_count`；
- `static_finding_count`；
- `inconclusive_count`；
- `error_count`；
- 与 Stage0、Stage1_v2 的对照指标。

## 为什么 v3 不能只追求 Stage0 的 51

Stage0 的 51 是从 210 个 mismatch 中人工挑出的真 bug。这个结果有价值，但不是自动框架
直接可用的 bug 输出。Stage0 同时有 159 个误报，误报率 75.7%。

v3 的实验问题不同：它关心“框架声称找到的 bug 中，有多少是真的，误报率是多少”。
因此 v3 必须牺牲一部分召回，换取更稳定的自动化结果。

v3 提高真 bug 数的方向是：

- 从 v2 的 `not_confirmed/inconclusive` 中恢复高风险真 bug；
- 通过 spec generation 让高风险 syscall/API 输入更容易形成 mismatch；
- 允许 validator 修正原始 mismatch 理由；
- 恢复普通构建路径可触发的 `engineering` 问题；
- 继续把 wrapper/stub/test/internal helper 噪声挡在 runtime bug 计数外。

## 推荐运行流程

```bash
cd <repo>
export DEEPSEEK_API_KEY='<your-deepseek-api-key>'

bash experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/run-small.sh
bash experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/preflight.sh

screen -S stage1v3
bash experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/run-full.sh 2>&1 | tee experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/artifacts/run-full.screen.log
```

默认 opencode slots 为 4。若日志出现 429、rate limit、timeout 明显增加，可把 slots
临时降到 3 或 2。

## 跑后分析

v3 跑完后需要输出：

- v3 summary；
- v3 详细分析；
- v3 vs Stage0；
- v3 vs Stage1_v2；
- v2 漏召恢复清单；
- exact Stage0 overlap；
- family-level Stage0 overlap；
- false positive inventory。
