# OS-Assistant 真实 Demo 命令集

本 runbook 从当前 shell 或 `.env` 读取 `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`，不要把密钥写入仓库文件。所有命令都在 `os-assistant/` 下执行。

## 1. 环境与索引

```bash
make setup
make demo-env
make demo-status
make demo-build
make demo-status
```

预期效果：

- `demo-env` 显示 `model=deepseek-v4-pro`、`base_url=https://api.deepseek.com`、`api_key=set`。
- `demo-build` 成功构建本地可重建索引。
- `demo-status` 显示 `ready=true`、`stale=false`、`embedding_backend=hashing:512`。
- 当前实测索引规模：`285 docs / 2942 chunks`。

## 2. 快速看召回质量

```bash
bash scripts/demo_env.sh python3 scripts/demo_cases.py
```

预期命中：

- `SCHED_YIELD`：命中 `generated/task-switch-base-novice/workspace/ch3/src/main.rs`、`docs/course_wiki/task-switch.md`、`generated/task-switch-base-novice/lab-spec.md`。
- `from_elf / portal`：命中 `generated/vmspace-base-novice/workspace/ch6/src/main.rs`、`docs/course_wiki/vmspace.md`、`generated/vmspace-base-novice/lab-spec.md`。
- `a7 syscall ABI`：命中 `generated/protected-control-base-novice/workspace/ch2/src/main.rs`、`workspace/openspec/specs/syscall/spec.md`。
- `waittid`：命中 `generated/concurrency-base-novice/workspace/ch8/src/main.rs`、`docs/course_wiki/concurrency.md`、`tests/sync/tests/api_tests.rs`。

## 3. CLI 真实问答

```bash
make demo-ask Q="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值"
make demo-ask Q="vmspace 里 from_elf 和 portal 分别在做什么？"
make demo-ask Q="这门课里 syscall 分发为什么必须从 a7 取系统调用号？"
make demo-ask Q="concurrency-base-novice 里 waittid 为什么不能直接返回失败？"
```

`demo-ask` 默认输出面向课堂讲解的连续自然语言，不展示 `context_inference`、`degraded_reason` 等内部调试字段，也不会把固定回答框架暴露给听众。
等待 DeepSeek 返回时，终端只打印简短中文进度，例如“正在检索课程讲义、实验代码和测试文件”，不打印复杂中间结果。
如果需要检查完整结构化结果，再运行：

```bash
make demo-ask-json Q="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值"
```

预期回答效果：

- `SCHED_YIELD`：说明它既要写回 `a0` / 推进 `sepc`，又要返回调度事件；会引用 `rCore-single-with-tests/ch3/src/task.rs` 的 `SchedulingEvent::Yield` 作为参考。
- `from_elf / portal`：说明 `from_elf` 映射 ELF `PT_LOAD` 段和用户栈；portal 是共享跳板页，必须复制 `PORTAL_VPN` 的 leaf PTE；会提到 `copy_leaf_pte_from`。
- `a7 syscall ABI`：说明用户态 wrapper 把 id 放 `a7`、参数放 `a0..a5`，内核必须从同一套寄存器 ABI 解码；会给出 `UserEnvCall` 分支检查项。
- `waittid`：说明目标线程未退出是合法等待状态，不是失败；会落到 `waittid_waiters`、`wake_waittid_waiters`、`make_current_blocked()`。

DeepSeek 首次生成可能需要几十秒；API 服务模式下同进程缓存会让重复问题明显变快。

## 3.1 答辩产品演示录制

如果答辩目标是展示“像成熟智能助手一样”的学生侧体验，不要使用 `--teaching-json`，也不要展示 trace、retrieval plan 或 confidence 等内部字段。使用产品化录制脚本：

```bash
bash scripts/demo_env.sh python3 scripts/product_demo_record.py \
  --events-output demo_recordings/product_demo_20260530_events.json
```

这会在终端中只展示：

- 用户问题
- 简短过程进度
- 一段自然语言讲解
- 少量自然语言来源说明

再把录制事件渲染成视频：

```bash
python3 scripts/render_product_demo_video.py \
  demo_recordings/product_demo_20260530_events.json \
  --output demo_recordings/product_demo_20260530.mp4
```

推荐生成的本地答辩材料：

- `demo_recordings/product_demo_20260530.mp4`
- `demo_recordings/product_demo_20260530_terminal.clean.txt`
- `demo_recordings/product_demo_20260530_events.json`

这些文件属于本地生成产物，默认不随源码仓库提交；如需公开发布，请通过 release asset 或本地重新生成。

答辩现场建议：实时展示 `demo-ask` 或检索对比来证明系统活着；完整模型回答优先播放这段 MP4，因为 DeepSeek 首次生成可能接近 1 分钟。

## 3.2 产品化命令行复现与交互

如果只想复现已经录好的 demo，不调用模型：

```bash
make demo-product-replay
```

重新渲染当前产品视频：

```bash
make demo-product-video
```

现场问一个真实问题，并保持与视频一致的产品输出形态：

```bash
make demo-product-ask Q="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？"
```

连续交互：

```bash
make demo-product-chat
```

底层脚本是：

```bash
bash scripts/demo_env.sh python3 scripts/product_demo_cli.py \
  --question "concurrency-base-novice 里 waittid 目标线程没退出时为什么不能直接返回失败？只给提示。"
```

可选参数：

- `--replay demo_recordings/product_demo_20260530_events.json`：离线回放，不调用模型，适合做稳定备用演示。
- `--interactive`：连续问答，同一会话中保留上下文。
- `--events-output demo_recordings/live_events.json`：保存本次交互事件。
- `--render-video demo_recordings/live_demo.mp4`：把本次事件渲染成同款一屏视频。
- `--keep-progress`：录制纯文本 transcript 时保留进度行；默认在 TTY 中用灰色临时状态行显示，回答完成后隐藏。

依托 Codex、Claude Code 等 agent 工具演示时，不需要让 agent 直接调用内部 Python API。让 agent 在 `OS-Assistant/` 下执行：

```bash
make demo-product-ask Q="学生现场问题"
```

或进入连续交互：

```bash
make demo-product-chat
```

可以把 [`docs/agent-demo-prompt.md`](agent-demo-prompt.md) 作为 agent 的演示约束：只转述命令行的自然语言输出，不展示 JSON、trace、route、confidence、retrieval plan 等内部字段。

## 4. Web / API Demo

```bash
make demo-run
```

如果 `8000` 端口上已经有健康的 OS-Assistant 服务，`demo-run` 会直接复用并打印访问地址；如果 `8000` 被其他进程占用，会自动尝试 `8001-8010`。停止由 demo 命令启动的服务：

```bash
make demo-stop
```

然后打开：

- 学生界面：`http://127.0.0.1:8000/`
- 教师面板：`http://127.0.0.1:8000/instructors`
- 健康检查：`http://127.0.0.1:8000/healthz`

API 示例：

```bash
curl -s -X POST http://127.0.0.1:8000/v1/sessions \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"demo-student"}'
```

拿到 `session_id` 后：

```bash
curl -s -X POST http://127.0.0.1:8000/v1/sessions/$SESSION_ID/messages \
  -H 'Content-Type: application/json' \
  -d '{"message":"task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值"}'
```
