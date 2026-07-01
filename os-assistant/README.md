# OS-Assistant

一个面向操作系统课程的学生产品版教学助手。

当前版本不再只是后端 RAG API，而是已经包含：

- 学生入口页：`GET /`
- 教师 dashboard：`GET /instructors`
- 会话式课程问答、证据卡片、上下文修正、教学模式切换
- 课程化教学编排：concept explanation、course mapping、validation、debug workflow、learning path、practice/self-check、hint-only
- 教师配置：默认课程版本、默认回答模式、assignment-safe minimal hint 策略

项目仍保留两条运行口径：

- `optimized`：当前主链路
- `baseline`：plain RAG 对照组

## 当前能力

- 面向教学资料、实验规范、代码与测试的统一检索
- 支持 `retrieve / clarify / summarize` 三类路由
- 检索链路包含多路召回、adaptive rerank、父文档补全和 follow-up 锚点恢复
- 结构化教学答案合同，输出：
  - `summary`
  - `concept_explanation`
  - `course_mapping`
  - `validation_steps`
  - `debug_checks`
  - `misconceptions`
  - `confidence_explanation`
  - `learning_path`
  - `practice_questions`
- 支持回答模式：
  - `default`
  - `explain_simple`
  - `locate_code`
  - `hint_only`
  - `learning_path`
  - `debug_workflow`
  - `practice`
- 内置 retrieval / answer 缓存与详细性能 trace
- `GET /healthz` 会返回索引、预热、缓存和模型配置状态
- 内置 current vs baseline 的同口径评测

## 目录结构

- `src/`：主程序
- `eval/`：评测配置与脚本
- `tests/`：单元测试
- `.env.example`：环境变量模板

## 快速开始

### 真实 Demo 口径

如果是论文答辩或现场演示，优先使用 DeepSeek V4 Pro + 本地可重建 hashing 索引这一套命令：

```bash
make setup
make demo-env
make demo-status
make demo-build
bash scripts/demo_env.sh python3 scripts/demo_cases.py
make demo-ask Q="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值"
make demo-product-replay
make demo-product-chat
make demo-run
```

完整命令集、四个推荐问题和预期命中路径见 [`docs/demo-runbook.md`](docs/demo-runbook.md)。
如果要对照六月技术报告逐项核验当前仓库，先看 [`../docs/june-report-verification.md`](../docs/june-report-verification.md)。
`scripts/demo_env.sh` 会读取当前 shell 或 `.env` 中的 `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`，不要把密钥写入仓库文件。
`demo-ask` 默认输出连续自然语言课堂讲解，并在等待模型时只显示简短中文进度；需要调试完整结构化字段时再用 `make demo-ask-json`。
答辩产品形态优先使用 `make demo-product-replay` 复现已录 demo，用 `make demo-product-ask Q="..."` 做现场单问，用 `make demo-product-chat` 做连续交互。Codex / Claude Code 等 agent 工具可按 [`docs/agent-demo-prompt.md`](docs/agent-demo-prompt.md) 约束调用这些命令。
如果 `8000` 已有健康服务，`make demo-run` 会复用现有服务并打印 URL；停止 demo 服务可用 `make demo-stop`。

### 1. 安装依赖

```bash
make setup
```

评测依赖 `Node.js`，`make eval` 会通过 `npx` 拉起 `promptfoo`。

最小公开核验入口：

```bash
make test-http-smoke
make test
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

默认 demo 配置从环境变量读取密钥。可以手动设置：

- `OPENAI_API_KEY`
- `DEEPSEEK_API_KEY`

### 3. 构建索引

```bash
make build
```

如果已经准备好本地 `data/`，可以跳过这一步。
公开源码仓库默认不附带 `data/`、预构建索引和私有课程资料。
如果你只想核验产品入口、API 契约和六月报告里的主链路，可以直接运行 `make test-http-smoke` 和 `make test`。
如果你要重建现场 demo 所用索引，则需要准备本地课程资料与上游参考仓库，再执行 `make build` 或 `make demo-build`。

### 4. 启动服务

```bash
make run
```

默认监听 `http://127.0.0.1:8000`。启动阶段会先预热检索栈，之后再对外提供服务。

### 5. 运行示例问答

```bash
make ask
```

### 6. 运行评测

```bash
make eval
```

这会顺序执行模型预检、retrieval 评测、generation 评测和结果汇总。
评测原始 JSON 输出会写入本地 `eval/results/`；该目录默认不提交到 Git。

### 7. 运行产品体验验收

```bash
make persona-review
```

这会用真实 API 重放一组贴近 PRD 的用户旅程：

- beginner onboarding
- implementation mapping
- generic debug
- hint-only
- practice mode
- learning profile aggregation

## 主要使用方式

### CLI

```bash
make ask
```

### Web / API

产品入口：

- `GET /`：学生界面
- `GET /instructors`：教师 dashboard

主要接口：

- `GET /healthz`
- `POST /v1/sessions`
- `GET /v1/sessions`
- `GET /v1/sessions/{session_id}`
- `POST /v1/sessions/{session_id}/messages`
- `GET /v1/sessions/{session_id}/turns`
- `PATCH /v1/sessions/{session_id}/context`
- `GET /v1/catalog/labs`
- `GET /v1/instructors/analytics`
- `GET /v1/instructors/config`
- `PATCH /v1/instructors/config`
- `GET /v1/users/{user_id}/memory`
- `GET /v1/users/{user_id}/profile`
- `POST /v1/tools/retrieve`

`/healthz` 不再只是静态 `ok`，还会返回：

- 当前索引是否 ready / stale
- 启动预热是否成功
- retrieval / answer cache 命中统计
- 当前回答模型、fallback 模型和关键 feature flags

## 运行约束

- 默认不允许“首问时自动建索引”，缺索引时会直接报错提醒先执行 `make build`
- demo 口径默认回答模型为 `deepseek-v4-pro`，fallback 为空
- 默认关闭远程 intent 分类和远程 query rewrite，把 LLM 调用尽量压缩到回答阶段

## 当前交付状态

- demo 语料索引规模：`285 docs / 2942 chunks`
- demo embedding：`hashing:512`，避免现场依赖 HuggingFace 下载
- 最小 HTTP 烟测：可通过 `make test-http-smoke` 自动核验
- 单测：可通过 `make test` 运行当前完整测试集
- 已交付学生页、教师 dashboard、教师配置 API、学生学习档案 API
- 学生页已支持：
  - `Student ID`
  - profile 卡片
  - context / answer mode / course version 手动修正
- 预热后的本地 HTTP 实测：
  - `GET /` 可直接打开学生 UI
  - `GET /v1/catalog/labs` 返回 `6` 个 lab 与示例 prompts
  - `GET /healthz` 可确认索引 ready/stale、模型与缓存状态

## 评测

项目使用 `promptfoo` 的同口径 current vs baseline A/B 评测。

- retrieval：主要观察常见排序指标 `Hit@1`、`Hit@5`，以及 `promptfoo` 的 `Context Recall`、`Context Relevance`
- generation：主要观察 case 通过率，以及 `promptfoo` 的 `Factuality` 和基于 `llm-rubric` 的回答质量评分
- baseline：单路 dense 检索的 plain RAG
- current：当前主链路

运行方式：

```bash
make eval
```

产品体验验收方式：

```bash
make persona-review
```

## 当前结果

当前一版 `promptfoo hybrid` A/B 结果：

- generation case 通过率：`70%` vs `45%`
- `llm-rubric` 回答质量评分：`0.895` vs `0.765`
- retrieval `Hit@1`：`77.8%` vs `61.1%`

这些结果对应的原始评测输出由 `make eval` 在本地生成到 `eval/results/`，仓库默认不提交模型调用结果文件。

## 数据来源

系统面向操作系统课程实验资料构建。

重建索引时，数据主要来自两部分：

- 课程实验资料仓库
- 上游参考实现与测试仓库

索引与运行数据默认写入 `data/`，不随仓库一同提交。

## 教师配置

教师可通过 `GET/PATCH /v1/instructors/config` 配置：

- `default_course_version`
- `default_answer_mode`
- `assignment_policy`
  - `normal`
  - `minimal_hint`
- `allow_external_docs`

当 `assignment_policy=minimal_hint` 时，实现/调试问题会优先进入 `hint_only` 模式，用于 assignment-safe 最小提示。
当 `allow_external_docs=false` 时，planner 不再进入 MCP external docs 模式。

## 学生学习档案

当会话创建时带上 `user_id`，系统会持续基于会话和偏好记忆聚合学习档案：

- 偏好设置
- 已涉及实验
- 最近使用的回答模式
- 反复出现的误区
- 推荐的下一种学习模式

可通过 `GET /v1/users/{user_id}/profile` 查看。

## 教师分析面

教师 dashboard 当前聚合：

- `question_types`
- `question_clusters`
- `labs_with_confusion`
- `misconceptions`
- `degradation_events`
