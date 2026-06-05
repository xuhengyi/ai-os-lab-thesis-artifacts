---
name: codex-fmstyle
description: Standalone Codex implementation of FM-Agent-style OS bug discovery: CodeGraph-guided context, script risk/spec preprocessing, then Spec -> assertion reasoning -> probe construction, without using the original FM-Agent framework.
---

# Codex FM-Style

目标：纯用 Codex、CodeGraph 和本地 harness 复现 FM-Agent 的核心思想：先由 CodeGraph 建索引，脚本做高风险打分、去重和上下文裁剪，再让模型按 `Spec -> 断言推理 -> 测例/Probe 构造` 的链路判断 caller expectation 与 actual behavior 是否 mismatch。不能使用原始 `FM-Agent/main.py` 或其阶段框架。

## 硬约束

- 不读取、导入或复述历史 bug benchmark；只能在本轮结果冻结后做对照。
- 不修改被测目标仓库源码。
- 默认保留全仓函数/宏粒度的索引和风险表；Finder 按脚本生成的高风险 spec 片段优先审计。不要把风险分当成 bug oracle。
- 不提前限定只找某几类 bug。可以使用教学 OS 领域常识做风险排序，但不能只审 syscall/FS/signal 等少数类别，除非用户显式设置风险阈值。
- 以根因为单位去重；不要因同一 bug 在多个章节复制实现中出现而无控制地膨胀。

## 每个 spec 片段的判断流程

1. 读取脚本生成的 spec fragment：角色、风险分、风险标签、entry/reachability、source context、CodeGraph/entry slice 和 spec skeleton。
2. 若脚本角色/风险标签明显不完整，可用模型做兜底补充，但不要推翻确定性事实；把补充写进 `caller_expected` 或 `evidence`。
3. **Spec**：从调用者、测试、同仓库 trait/API、README/exercise、RISC-V/Linux ABI 常识推导局部期望规格。
4. **断言推理**：把局部规格转成应满足的断言/不变量，并从实现代码推导实际行为。
5. **测例/Probe 构造**：如果发现 mismatch，构造最小 user/QEMU/build probe；如果暂不能构造，说明缺少什么上下文。
6. 比较期望与实际：
   - 如果有明确可达 mismatch，输出 `confirmed_bug`。
   - 如果源码风险明显但缺少公开入口/运行证据，输出 `plausible_bug` 或 `static_finding`。
   - 如果只是生成规格过强、不可达状态、教学留白、trait 默认、章节外接口，输出 `not_bug`/`test_gap`/`spec_gap`/`inconclusive`。
7. 每条 `confirmed_bug` 必须有至少一种证据：
   - 调用者或测试要求与实现矛盾；
   - 用户/构建/系统调用公开入口可触达；
   - 源码内部不变量矛盾；
   - 明确 ABI/ISA/API 语义矛盾；
   - 可运行 probe 或构建/QEMU 证据。
8. 不要把私有 helper 的任意参数当作高价值 bug。若触发条件没有 CodeGraph/entry slice 支撑的公开路径，只能标 `static_finding` 或 `inconclusive`，并说明缺少入口。
9. 对跨函数问题要以入口 slice 为单位思考：如果 bug 只有在 caller/callee 组合后才暴露，也应报告到最能代表根因的函数，并用统一 `dedupe_key` 合并。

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
- `assertion_reasoning`
- `root_cause`
- `evidence`
- `probe`
- `confidence`: `high`, `medium`, `low`
- `dedupe_key`

如果一个函数没有 bug，也可以输出 `not_bug`，但不要为明显低风险函数写长段说明。
