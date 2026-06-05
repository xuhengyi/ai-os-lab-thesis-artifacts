# Codex-FMAgent tgrcore v2 启动检查点

## 结论

本轮已经启动一个新的 tgrcore-only Codex-FM-Agent-compatible run。它不复用 `pty5` 工作目录，也不读取原 FM-Agent 51 条真 bug benchmark。原 benchmark 只允许在本轮生成自己的 bug inventory 后用于最终对照。

## 运行目录

`repro/codex-fmagent-tgrcore-v2-20260511-v2a`

## 本轮改造

- 新增单目标 bootstrap：`scripts/init_codex_fmagent_tgrcore_v2.sh`
- 新增稳定后台启动：`scripts/start_fmagent_target_session.sh`
- 监控支持单目标：`scripts/monitor_codex_fmagent_triplet.py --targets tgrcore`
- 新增确定性 Stage2 checkpoint：`harness/generate_tgrcore_fmagent_stage2.py`
- 新增 inline spec 模式：`FM_AGENT_CODEX_INLINE_SPEC=1`

## 为什么要改

原 FM-Agent Stage2/Stage5 都假设模型会自己读写目标文件。本环境里的 nested `codex exec` 在文件工具上会失败，表现为 `exec_command ... Rejected("Failed to create unified exec process")`。因此 v2 改成：

1. 父进程确定性生成 `phases.json` 和 domain context；
2. 父进程读取 batch prompt 和函数源码；
3. Codex 只返回 JSON 形式的 `[SPEC]` / `[INFO]`；
4. 父进程写回 extracted function；
5. 继续使用原 FM-Agent reasoner 和 bug validator。

这保持了 FM-Agent 的 top-down caller-driven spec / reasoning / validation 主流程，同时增加可恢复中间态并减少耗时。

## 当前状态

| item | value |
| --- | --- |
| target | `tgrcore` |
| pid | `1763328` |
| process | alive |
| extracted functions | `1293` |
| specced functions | `10/1293` |
| verdicts | `MATCH=7`, `MISMATCH=2`, `ERROR=0`, `SKIPPED=0` |
| inline response files | `2` |
| confirmed bugs | no summary yet |

## 继续监控

```bash
cd <workspace>
python3 scripts/monitor_codex_fmagent_triplet.py \
  repro/codex-fmagent-tgrcore-v2-20260511-v2a \
  --targets tgrcore
```

## 如需恢复

如果进程因 quota 或网络停止，先保留 run dir，然后用：

```bash
env FM_AGENT_RESUME=1 \
  FM_AGENT_CODEX_INLINE_SPEC=1 \
  FM_AGENT_CODEX_REASONING_EFFORT=high \
  FM_AGENT_SPEC_BATCH_SIZE=5 \
  FM_AGENT_MAX_PENDING_BATCHES=1 \
  FM_AGENT_MAX_WORKERS=3 \
  scripts/start_fmagent_target_session.sh \
  repro/codex-fmagent-tgrcore-v2-20260511-v2a tgrcore
```
