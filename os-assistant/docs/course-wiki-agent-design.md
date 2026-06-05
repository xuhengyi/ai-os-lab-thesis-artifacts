# Course Wiki + Agent 设计方案

## 目标

把 OS-Assistant 从“问题 -> 检索 chunk -> 生成答案”的 RAG 产品，升级为“课程资料/代码/实验文档 -> 持久 wiki -> agent 按 wiki 路由和教学策略答疑”的课程自学助手。

核心约束：

- 对知识点答疑给概念、课程位置、证据锚点和自测问题。
- 对实验实现/调试默认给 hint ladder，不直接给完整答案或补丁。
- wiki 页面必须能被重新索引，也能被人直接审阅和教师修订。
- 只给课程名称时，先搜索公开课程/项目资料；给了本地材料时优先本地材料。

## 外部资料结论

- DeepWiki-Open 把 repo 转成结构化 wiki，再提供 chat/RAG；其流程包含仓库结构分析、wiki 结构确定、逐页生成、缓存和问答层。
- llm-wiki-agent 和 llm-wiki-compiler 强调 raw sources -> persistent markdown wiki -> graph/citations/lint，而不是每次查询临时拼 chunk。
- GraphRAG/LlamaIndex property graph 的共同启发是：结构化中间层能补足 naive vector RAG 对关系、层次和跨文档路径的弱点。
- 论坛/社区里的 LLM wiki 讨论集中在两点：纯 Markdown/可审阅很重要；agent 使用 wiki 时要有来源锚点和防止幻觉/过度发挥的规则。

参考链接：

- https://deepwiki.com/d-bui/deepwiki-open/1-overview
- https://deepwiki.com/asyncfuncai/deepwiki-open/1-overview
- https://github.com/SamurAIGPT/llm-wiki-agent
- https://github.com/atomicstrata/llm-wiki-compiler
- https://microsoft.github.io/graphrag/index/overview/
- https://docs.llamaindex.ai/en/stable/module_guides/indexing/lpg_index_guide/

## 方案

### 数据层

输入分三类：

- course materials：讲义、教学 spec、课程说明、教师补充资料。
- lab docs：lab-spec、guide、rubric、report template、debug notes。
- lab code：starter code、tests、scripts、reference implementation。

输出到 `docs/course_wiki/generated/<course-slug>/`：

- `index.md`：课程总入口、lab/concept 索引、source mix。
- `agent-guide.md`：答疑边界、hint-only 策略、路由规则。
- `labs/*.md`：实验导学页，包含概念、不变量、代码/测试锚点、hint ladder、验证顺序。
- `concepts/*.md`：概念页，连接相关 lab 和源文件。
- `graph.json`：概念和 lab 的轻量关系图。
- `manifest.json`：生成时间、source digest、source/page/lab 计数。

### 检索层

保留现有 OS-Assistant 的 Chroma/BM25/RRF/rerank 链路，但新增：

- `src.course_wiki_builder` 生成 wiki。
- `src.assets.discover_asset_documents()` 递归纳入 `docs/course_wiki/**/*.md`。
- 生成 wiki 作为 `guide` 资产进入同一索引，和 spec/code/test 一起被 rerank。

这样不需要推翻原有 RAG，只把“老师整理过的中间知识层”变成一等证据。

### Agent 层

`skills/course-wiki-agent/SKILL.md` 固化通用工作流：

1. 搜集课程资料、实验文档、实验代码；材料缺失时搜索公开来源。
2. 生成 wiki 并重建索引。
3. 回答时先检索 wiki lab/concept 页，再回原始 spec/code/test。
4. 对 assignment-like 问题切换为 hint-only：问现象、指不变量、给 staged checklist，不给完整代码。
5. 每轮输出至少带一个 path/symbol/test/source URL。

## OS 课程验证

生成命令：

```bash
python3 -m src.course_wiki_builder \
  --course-name "Operating Systems" \
  --materials ../new-os-lab/lab_specs/teaching ../new-os-lab/docs \
  --lab-docs ../new-os-lab/generated \
  --lab-code ../new-os-lab/generated ../rCore-single-with-tests \
  --max-files 260 --max-chars-per-file 30000
```

索引重建结果：

- 重建前：`285 docs / 2942 chunks`。
- 重建后：`336 docs / 3129 chunks`。
- 新增 generated wiki：`51` 个 markdown 页面。

示例页：

- `docs/course_wiki/generated/operating-systems/labs/task-switch.md`
- `docs/course_wiki/generated/operating-systems/labs/concurrency.md`
- `docs/course_wiki/generated/operating-systems/agent-guide.md`

## Demo 对比

### 问题 1：`SCHED_YIELD 为什么不能只写回返回值？`

baseline top retrieval：

- `generated/task-switch-base-novice/lab-spec.md`
- `OS-Assistant/docs/course_wiki/generated/operating-systems/labs/task-switch.md`
- `OS-Assistant/docs/course_wiki/generated/operating-systems/labs/处理器虚拟化.md`

optimized/wiki-agent top retrieval：

- `generated/task-switch-base-novice/workspace/ch3/src/main.rs`
- `OS-Assistant/docs/course_wiki/task-switch.md`
- `generated/task-switch-repair-fast_but_shallow/workspace/ch3/src/main.rs`

结论：baseline 能找到 spec/wiki，但代码落点弱；optimized 能把学生代码、讲义桥接和参考实现放在同一上下文里。

### 问题 2：`waittid 目标线程未退出为什么不能直接返回失败？只给提示`

optimized 输出进入 `hint_only`：

- direct answer：先确认等待条件和唤醒点是否一一对应。
- concept：让学生思考“直接返回失败是否跳过了阻塞-唤醒协议”。
- implementation mapping：空，避免直接给代码落点作为答案。
- evidence：`generated/concurrency-base-novice/workspace/ch8/src/main.rs` 与 `docs/course_wiki/concurrency.md`。

结论：wiki+agent 模式能把代码证据保留在 evidence 中，但面向学生的输出保持提示式。

### 问题 3：`from_elf 和 portal 分别做什么？`

baseline top retrieval 误落到 `procflow/ch5` 和 `protected-control/ch2` 片段。

optimized/wiki-agent top retrieval：

- `generated/vmspace-base-novice/workspace/ch6/src/main.rs`
- `OS-Assistant/docs/course_wiki/vmspace.md`
- `generated/vmspace-repair-fast_but_shallow/workspace/ch6/src/main.rs`

结论：wiki/agent 的 scope 推断和 metadata boost 对跨概念问题更稳，能把问题锁回 vmspace。

## 当前局限

- 生成器是 deterministic extractor，不是完整 LLM 页面重写器；优势是可离线、稳定、便于测试，缺点是概念命名仍需教师少量清理。
- 现有回答生成器在默认模式下仍可能输出较具体的实现步骤；学生作业场景应通过 `hint_only` 或教师配置 `assignment_policy=minimal_hint` 强制收敛。
- 未来可加入 wiki lint：孤立页、重复概念、缺失测试锚点、低质量概念名、人工修订保护。
