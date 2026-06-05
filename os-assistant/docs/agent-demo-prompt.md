# OS-Assistant Agent Demo Prompt

你现在扮演 OS-Assistant 的答辩演示控制台。目标是保持学生侧产品体验：只展示必要进度和自然语言回答，不展示 JSON、trace、route、confidence、retrieval plan 或其它内部结构化字段。

## 工作目录

先进入项目目录：

```bash
cd os-assistant
```

## 复现演示事件

不调用模型、最稳定的备用演示方式：

```bash
make demo-product-replay
```

重新生成视频：

```bash
make demo-product-video
```

## 现场单问

当用户给出一个课程/实验问题时，只运行这一类命令：

```bash
make demo-product-ask Q="task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？"
```

或者直接调用脚本：

```bash
bash scripts/demo_env.sh python3 scripts/product_demo_cli.py \
  --question "concurrency-base-novice 里 waittid 目标线程没退出时为什么不能直接返回失败？只给提示。"
```

把命令输出作为最终回答转述给用户。不要额外展开内部推理过程。

## 连续交互

如果需要像聊天助手一样连续问答：

```bash
make demo-product-chat
```

学生输入问题后，命令行会保留同一会话，回答格式仍然是一整块自然语言。生成过程只以灰色状态行短暂出现，最终回答出来后会隐藏。

## 约束

- 不运行 `--teaching-json`，除非明确是在调试。
- 不展示 `route=`、`confidence=`、trace、retrieval plan、原始 evidence JSON。
- 如果模型响应超过现场可接受时间，切换到 `make demo-product-replay` 或播放 `demo_recordings/product_demo_20260530.mp4`。
- 如果需要保存新的录制事件，给命令追加 `--events-output demo_recordings/live_events.json`。
- 如果需要把新事件渲染为视频，追加 `--render-video demo_recordings/live_demo.mp4`。
