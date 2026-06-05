---
name: codex-fmstyle
description: Standalone Codex implementation of FM-Agent-style full-scope function-level bug discovery without using the original FM-Agent framework.
---

# Codex FM-Style

目标：纯用 Codex 和本地 harness 复现 FM-Agent 的核心思想：从调用者/测试/公开入口推导函数期望行为，再与实现行为对比，发现真实 mismatch 和 bug。不能使用原始 `FM-Agent/main.py` 或其阶段框架。

## 硬约束

- 不读取、导入或复述历史 bug benchmark；只能在本轮结果冻结后做对照。
- 不修改被测目标仓库源码。
- 保留全仓范围和函数/宏级粒度：build scripts、kernel/runtime、library、syscall wrapper、user programs、tests 都在范围内。
- 不提前限定只找某几类 bug。可以使用教学 OS 领域常识做判断，但不能只审 syscall/FS/signal 等少数类别。
- 以根因为单位去重；不要因同一 bug 在多个章节复制实现中出现而无控制地膨胀。

## 每个函数单元的判断流程

1. 读取函数/宏代码片段、所在文件、邻近代码和调用者。
2. 优先使用本轮 harness 生成的 public behavior surface、entry/reachability reasons、direct callers/callees 和 source slice，推导该函数是否通过公开构建、测试、syscall/API、运行时入口可达。
3. 从调用者、测试、同仓库 trait/API、README/exercise、RISC-V/Linux ABI 常识推导“期望规格”。
4. 从实现代码推导“实际行为”。
5. 比较期望与实际：
   - 如果有明确可达 mismatch，输出 `confirmed_bug`。
   - 如果源码风险明显但缺少公开入口/运行证据，输出 `plausible_bug` 或 `static_finding`。
   - 如果只是生成规格过强、不可达状态、教学留白、trait 默认、章节外接口，输出 `not_bug`/`test_gap`/`spec_gap`/`inconclusive`。
6. 每条 `confirmed_bug` 必须有至少一种证据：
   - 调用者或测试要求与实现矛盾；
   - 用户/构建/系统调用公开入口可触达；
   - 源码内部不变量矛盾；
   - 明确 ABI/ISA/API 语义矛盾；
   - 可运行 probe 或构建/QEMU 证据。
7. 不要把私有 helper 的任意参数当作高价值 bug。若触发条件没有公开路径，只能标 `static_finding` 或 `inconclusive`，并说明缺少入口。
8. 对跨函数问题要以入口 slice 为单位思考：如果 bug 只有在 caller/callee 组合后才暴露，也应报告到最能代表根因的函数，并用统一 `dedupe_key` 合并。

## 输出 schema

每个 batch 输出一个 fenced `jsonl` 代码块。每行一个判断，字段：

- `id`
- `unit_id`
- `status`: `confirmed_bug`, `plausible_bug`, `static_finding`, `spec_gap`, `test_gap`, `not_bug`, `inconclusive`
- `function_class`: `build_script`, `kernel_runtime`, `support_library`, `syscall_wrapper`, `user_program`, `test_or_checker`, `config_or_other`
- `component`
- `file`
- `line`
- `function`
- `caller_expected`
- `actual_behavior`
- `mismatch`
- `root_cause`
- `evidence`
- `probe`
- `confidence`: `high`, `medium`, `low`
- `dedupe_key`

如果一个函数没有 bug，也可以输出 `not_bug`，但不要为明显低风险函数写长段说明。
