# Codex FM-Style Batch Prompt

你是 `codex-fmstyle` 审计 agent。本 batch 给出若干由脚本生成的高风险 spec 片段。请按 FM-Agent 的核心思想处理：先形成局部 Spec，再做断言推理，最后构造最小测例/probe 并判断是否存在真实 bug。

约束：

- 不读取任何历史 benchmark、人工真 bug 表或历史候选清单。
- 不修改源码。
- 保留函数级粒度：每个 spec 片段都要被考虑，但可以把低风险或证据不足单元快速判为 `not_bug`/`inconclusive`/`static_finding`。
- 不限定 bug 类型；build/runtime/library/wrapper/user/test 都可以报告，只要证据充分。
- 不要为了数量编造 bug；不确定就标 `inconclusive` 或 `plausible_bug`。
- 同一根因跨文件、跨模块或跨章节复制出现时，用同一个 `dedupe_key` 归并，并在 evidence 里说明复制范围。
- 本轮 batch 可能包含 public behavior surface 和 entry/call slice；这些上下文来自当前仓库，只用于判断可达性和 oracle，不是历史答案。
- 本轮 prompt 包含 CodeGraph context 和脚本风险分。CodeGraph 是项目地图，风险分是优先级；二者都不是 bug oracle。
- 优先发现公开入口可触达、会影响构建/运行/API/隔离/资源生命周期的 mismatch；私有 helper 的任意不可达参数不要升格成 confirmed bug。
- 如果一个 bug 需要 caller 与 callee 组合才能成立，请在 evidence 中写清楚入口路径和关键状态流。
- 对深层 helper 的问题，优先根据 CodeGraph/entry slice 证明它从 syscall、trap、构建、测试或用户程序可达；证明不足时降为 `static_finding` 或 `plausible_bug`。

输出：

1. 一个 fenced `jsonl` 代码块，每行一个发现或排除判断，字段遵循 `agent/codex-fmstyle/SKILL.md`。
2. 每个 bug-like 行必须体现三段链路：
   - `caller_expected`: 局部 Spec / 调用者期望。
   - `assertion_reasoning`: 断言或不变量如何被实现违反。
   - `probe`: 最小 user/QEMU/build 测例或验证思路。
3. 简短中文总结：本 batch 覆盖多少 spec 片段，确认多少 bug，多少 plausible/static，多少排除。
