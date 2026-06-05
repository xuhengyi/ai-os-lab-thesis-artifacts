# Stage1_v3 tg-rCore Salvage Harness 实验

本实验沿用 Stage1_v2 的 harness-first 框架，并增加一个定向的 false-negative guard：
对高风险 syscall/API/build-tooling mismatch，在 validator 返回 `not_confirmed` 前做一次
同函数 salvage pass。

目标是在保留 v2 低误报率的同时，恢复 v2 因过度保守而过滤掉的真 bug。

## 相对 v2 的核心变化

- Provider/model 仍为 DeepSeek 直连 `deepseek-v4-pro`。
- 状态仍保持简单：`confirmed`、`not_confirmed`、`inconclusive`、`error`。
- 证据来源仍作为字段：`qemu`、`checker`、`source_review`、`static`、`none`。
- bug 类型仍作为字段：`runtime`、`engineering`、`static`、`none`。
- validator prompt 增加 `Stage1_v3 Review Mode`。
- 高风险家族使用通用模式，而不是 Stage0 ID：
  invalid fd/id/flags、user buffer/path range、reachable panic/unwrap、
  error-path side effect、process/thread context、可复现 build-tooling。
- Stage0 的 51 个真 bug 不作为 prompt 示例或过滤规则，只在跑后 audit 使用。

## 为什么不是追求直接恢复 Stage0 的 51

Stage0 的 51 个真 bug 是人工从 210 个 mismatch 中复核出的结果，同时伴随 159 个误报，
误报率 75.7%。v3 的目标不是复制这个宽松候选池，而是回答：

- 框架自动声称找出了多少 bug；
- 其中有多少是真 bug；
- 误报率是否显著低于 Stage0；
- 真 bug 召回是否明显高于 v2。

因此 v3 预期真 bug 数会小于 Stage0，但应明显高于 v2。

## 预期指标

| 指标 | Stage1_v2 实际 | Stage1_v3 预期 |
|---|---:|---:|
| 框架声称 bug 数 | 14 | 28-36 |
| 高置信真 bug 数 | 13 | 24-30 |
| 误报率 | 7.1% | 10%-20% |
| Stage0 真 bug 精确重叠 | 9 | 18-24 |

## 运行

```bash
cd <repo>
export DEEPSEEK_API_KEY='<your-deepseek-api-key>'

bash experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/run-small.sh
bash experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/preflight.sh
bash experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/run-full.sh
```

默认 opencode slots 为 `4`，沿用 Stage1_v2 在服务器上的稳定设置。如果 DeepSeek
出现 rate limit、429 或 timeout，可在线降并发：

```bash
echo 3 > experiments/stage1-v3-tgrcore-deepseek-v4pro-20260508/artifacts/opencode-slots.txt
```

## 跑后评估

跑后需要报告：

- harness 声称 bug 数；
- 复核后的真 bug 数；
- 误报数和误报率；
- 与 Stage0 真 bug 的 exact overlap 和 family-level overlap；
- v2 的 false negative 中有多少被 v3 salvage 恢复；
- build/tooling 工程问题是否被合理恢复；
- 是否仍无人工 kill 或人工补 JSON。
