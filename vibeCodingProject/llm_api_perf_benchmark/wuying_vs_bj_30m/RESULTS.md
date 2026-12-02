# qwen4-max 30M TPM 压测：无影网关 vs 百炼北京 TEST workspace

- 日期：2026-12-02
- 负载：单请求输入 ~62K tok + 输出 ~780 tok（max_tokens 800），会话内多轮前缀复用，思考关闭（`enable_thinking=false`），会话唯一 salt 防跨会话共享缓存
- 方法：闭环控制并发锁定目标 TPM；两端点**同时并行**压测 600s（同一时间窗口）；BJ 另做一次单独复测 300s；另补 1M TPM 低负载基线 180s 作对照
- 脚本：`tpm_bench_two_endpoints.py`（负载构造复用 `../qwen3.8-max-100M-TPM-TEST/qwen38_max_tpm_benchmark.py`），对比表：`compare.py`
- steady 口径：按轮次发起时刻落在统计窗口内计算，剔除爬坡与排空期；各节标注自己的窗口（第 1 节为 [30s, 600s)，第 3 节为 [900s, 1500s)）

## 1. 30M TPM 档（600s，并行，快速爬坡：起始并发按估算一次性投放）

| 指标 | 无影网关 | 百炼北京 TEST（并行） | 百炼北京 TEST（单独复测 300s） |
|---|---|---|---|
| 实际 TPM（全程均值） | **28.2M** | 4.7M | 5.5M |
| 峰值 TPM（30s 窗） | 47.5M | 7.3M | 7.4M |
| 峰值 RPM | 752 | 118 | 118 |
| 成功 / 失败轮次 | 4,456 / 71 | 753 / 590 | 441 / 606 |
| 成功率 | **98.43%** | 56.07% | 42.1% |
| TTFT p50（steady） | 17.94 s | 11.08 s | 6.10 s |
| TTFT p90（steady） | 39.44 s | 25.49 s | 13.60 s |
| TTFT p99（steady） | 142.82 s | 47.18 s | 26.85 s |
| TPOT p50 / p90（steady） | 16.85 / 24.41 ms | 12.59 / 20.61 ms | 7.32 / 10.12 ms |
| 单请求生成速度 avg（steady） | 69.9 tok/s | 86.7 tok/s | 136.4 tok/s |
| 缓存命中率（全部轮次） | 70.15% | 55.29% | 59.76% |
| 缓存命中率（round ≥ 1） | 95.6%~98.0% | ~98.5% | — |
| 平均并发 | ~150~430（锯齿） | ~11~90 | ~13~90 |

说明：
- BJ 的 TTFT / TPOT 仅统计**被服务端接受**的请求，存在幸存者偏差；被 `429 Throttling.ServiceOverloaded`（"Too many requests"）拒绝的请求不计入延迟。
- 缓存命中率"全部轮次"受 round0 占比影响（round0 必然 0%）。BJ 因大量会话在 round0 被拒而中止，round0 占比更高，故整体命中率偏低；两端 round ≥ 1 的命中率均在 95% 以上，缓存机制本身都正常生效。
- 无影失败 71 轮：63 次 `APIConnectionError`（连接被重置）+ 8 次超时；其中 38 次发生在并发爬坡段（t < 211s），其余零散分布在整个稳态期；全程无 429。
- 无影 TPM 在 10M~41M 间锯齿波动（排队-泄放循环），均值 ≈ 28M；峰值 47.5M 出现在排空期的积压泄放段，不代表持续能力。

## 2. 1M TPM 低负载基线（180s，并发 ≤ 6）

| 指标 | 无影网关 | 百炼北京 TEST |
|---|---|---|
| 成功率 | 100% | 100% |
| TTFT p50（steady） | 5.14 s | 3.07 s |
| TTFT p90（steady） | 9.67 s | 5.71 s |
| 端到端延迟 p50（steady） | 11.80 s | 9.50 s |
| TPOT p50 / p90（steady） | 7.42 / 10.21 ms | 7.17 / 9.71 ms |
| 单请求生成速度 avg（steady） | 131.8 tok/s | 134.5 tok/s |
| 缓存命中率（round ≥ 1） | ~98.5% | ~98.5% |

## 3. 慢爬坡复测（起始并发 4，+20 并发/分钟，1500s，两端并行；steady = [900s, 1500s)）

| 指标 | 无影网关 | 百炼北京 TEST |
|---|---|---|
| 实际 TPM（steady） | **28.3M**（30s 窗 20.4~33.5M） | 5.4M（4.2~6.7M） |
| steady 并发（中位数） | 94 | 15 |
| steady 成功 / 失败轮次 | 4,457 / 0 | 858 / 50 |
| 首次失败时刻 | t=594s（并发 96，~27M TPM） | t=73s（并发 19，3.9M TPM） |
| TTFT p50（steady） | 4.78 s | 3.07 s |
| TTFT p90（steady） | 7.16 s | 5.29 s |
| TTFT p99（steady） | 12.55 s | 12.90 s |
| TPOT p50 / p90（steady） | 8.92 / 12.25 ms | 8.84 / 12.07 ms |
| 单请求生成速度 avg（steady） | 109.4 tok/s | 109.7 tok/s |
| 缓存命中率（全部轮次） | 74.36% | 72.07% |
| 缓存命中率（round ≥ 1） | 94.6%~97.7% | ~98.5% |
| 全程失败 | 141（均为 APIConnectionError，无 429） | 193（151 次 429 ServiceOverloaded + 42 次连接错误） |

说明：
- 无影慢爬坡至 t≈560s 达到 27~29.5M TPM 且零失败；t≈594~650s 出现一次 141 轮的连接重置（非 429），并发从 96 回落到 20 后自动恢复，稳态期零失败。
- 快速爬坡（起始 85 并发）时无影需要 ~330 并发、TTFT p50 17.9 s；慢爬坡只需 ~94 并发、TTFT p50 4.78 s。同等 TPM 下 TTFT 差距来自快速爬坡造成的排队积压。
- BJ 慢爬坡下在并发 19、3.9M TPM 时即出现 `Throttling.ServiceOverloaded`，之后被回退压在 10~20 并发；限流与爬坡速度无关。

## 5. 换 workspace 对照：DASHSCOPE_API_KEY_CN_TEST（另一个北京 workspace）

参数：起始并发 4，每 5 秒 +20 并发（240/分钟），900s，steady = [300s, 900s)。与第 3 节 BJ TEST 的爬坡速率与时长不同，仅作量级对照。

| 指标 | 百炼北京 CN_TEST | 百炼北京 TEST（第 3 节） |
|---|---|---|
| 实际 TPM（全程均值） | 5.4M | 5.1M |
| 峰值 TPM（30s 窗） | 6.8M | 6.8M |
| 成功 / 失败轮次 | 1,289 / 133 | 2,014 / 193 |
| 成功率 | 90.65% | 91.26% |
| 首次失败 | t=60s（并发 15，2.5M TPM） | t=73s（并发 19，3.9M TPM） |
| TTFT p50 / p90（steady） | 3.76 / 6.00 s | 3.07 / 5.29 s |
| TPOT p50（steady） | 8.77 ms | 8.84 ms |
| 缓存命中率（全部轮次） | 71.90% | 72.07% |
| 失败类型 | 132 次 429 Throttling.ServiceOverloaded + 1 次连接错误 | 151 次 429 + 42 次连接错误 |

说明：CN_TEST 先以每分钟 +20 并发跑到第 192s（并发 19、6.5M TPM 时已出现 19 次失败），随后改为每 5 秒 +20 重跑，结果相同。两个北京 workspace 的上限与失败类型一致，问题不在单个 workspace。

## 6. Token Plan 端点（token-plan-url / token-plan-api-key，新加坡）

参数同 CN_TEST（起始并发 4，每 5 秒 +20，900s），跑到第 403s 手动终止（并发堆到 300 以上也没有意义）。

| 观察项 | 结果 |
|---|---|
| qwen4-max 可用性 | 可用（/models 共 31 个模型；qwen4-max-preview 也可调用） |
| 62K 输入请求完成速率 | 始终 12 RPM、约 75 万 TPM，与并发无关（并发从 4 堆到 320，速率不变） |
| 短请求（~30 tok）瞬时并发 | 16 并发全成功；32 并发成功 24 个；64 并发成功 24 个 |
| 被拒请求的返回 | 429，`type/code = limit_requests`，"API-Key Requests rate limit exceeded" |
| 短请求处理能力 | 8 并发 2.66s 全部完成；~15K 输入 4 并发 3.05s 全部完成 |

判断：Token Plan 这把 Key 在 qwen4-max 上受请求速率限制（突发约 24 个，持续约 12 RPM），不是 TPM 总量限制。62K 输入下单请求约 12s，12 RPM 对应约 75 万 TPM，与 30M 相差约 40 倍。完整稳态报告未生成（运行被终止）。

## 7. TPM 阶梯爬坡（稳定爬坡到 30M 的逐级数据）

方案调整：目标 TPM 不再一开始就设为 30M，而是按 5M → 10M → 15M → 20M → 25M → 30M 逐级上升，每级 180s（末级 300s），级间前 40% 时间平滑过渡；每级只取后 50% 时间统计。起始并发 4，并发增速上限每 5 秒 +20。三组测试：无影 qwen4-max 与 BJ TEST qwen4-max 同时并行，BJ TEST qwen3.8-max 单独跑作对照。

| 目标 TPM | 指标 | BJ TEST · qwen3.8-max（对照） | BJ TEST · qwen4-max | 无影 · qwen4-max |
|---|---|---|---|---|
| 5M | 实际 TPM | 6.8M | 4.8M | 5.5M |
| 5M | 成功率 | 100.00% | 95.37% | 100.00% |
| 5M | TTFT P50 / P90 | 2.98 / 4.78 s | 3.48 / 6.13 s | 4.62 / 6.46 s |
| 10M | 实际 TPM | 14.0M | 6.0M | 11.6M |
| 10M | 成功率 | 100.00% | 94.33% | 100.00% |
| 10M | TTFT P50 / P90 | 3.04 / 4.92 s | 3.45 / 5.47 s | 4.47 / 6.39 s |
| 15M | 实际 TPM | 16.5M | 5.7M | 17.1M |
| 15M | 成功率 | 100.00% | 87.66% | 100.00% |
| 15M | TTFT P50 / P90 | 3.05 / 5.58 s | 4.05 / 5.94 s | 4.40 / 6.51 s |
| 20M | 实际 TPM | 21.7M | 5.6M | 23.2M |
| 20M | 成功率 | 100.00% | 87.90% | 100.00% |
| 20M | TTFT P50 / P90 | 3.58 / 6.17 s | 3.78 / 5.68 s | 4.49 / 6.75 s |
| 25M | 实际 TPM | 28.0M | 5.4M | 27.2M |
| 25M | 成功率 | 100.00% | 88.81% | 100.00% |
| 25M | TTFT P50 / P90 | 2.99 / 6.21 s | 3.69 / 5.82 s | 4.89 / 7.89 s |
| 30M | 实际 TPM | 32.5M | 5.0M | 28.4M |
| 30M | 成功率 | 99.75% | 88.16% | 98.64% |
| 30M | TTFT P50 / P90 | 3.66 / 6.75 s | 4.22 / 6.60 s | 4.97 / 8.87 s |
| 30M | 并发（中位数） | 182 | 26 | 215 |
| 30M | TPOT P50 | 22.16 ms | 9.56 ms | 9.77 ms |
| 30M | 缓存命中率 | 79.25% | 70.79% | 68.66% |

完整逐级指标（含 P99、生成速度、缓存命中率）见 `compare_steps_all.md`。

说明：
- 同一个 BJ TEST workspace、同一套阶梯：qwen3.8-max 逐级跟上直到 30M（全程 6 次失败），qwen4-max 从 10M 级起就停在 5~6M，成功率 88%~95%（180 次 429 ServiceOverloaded）。workspace 本身没有问题，上限是 qwen4-max 这个模型在该端点上的。
- 无影 qwen4-max 逐级跟上到 30M：5M~25M 各级成功率 100%，30M 级 98.64%（全程 125 次连接错误 + 7 次超时，无 429）。
- 低档位存在超调（如 qwen3.8-max 目标 5M 实测 6.8M、目标 10M 实测 14.0M）：单个并发的吞吐粒度大，闭环调节在低档位不够细，高档位收敛更好。
- 各级 TTFT 都在 3~5 秒，说明只要不被拒绝，排队不深；被拒绝的请求不计入 TTFT。

## 8. 结论

1. **30M TPM 可达性**：无影网关可以承接 30M TPM（慢爬坡稳态 28.3M、成功率 100%）；BJ TEST workspace 三次测试均被 `Throttling.ServiceOverloaded` 限流，慢爬坡也只能到 ~5.4M TPM（峰值 7.4M），30M 不可达。
2. **TTFT**：慢爬坡 30M 负载下无影 TTFT p50 4.78 s / p90 7.16 s；低负载下无影比 BJ 慢约 2 s（p50 5.14 s vs 3.07 s），为网关链路的固有开销。
3. **解码速度**：两端 TPOT 在低负载和各自稳态下基本一致（~7~9 ms，约 110~130 tok/s）。
4. **缓存命中率**：两端多轮会话 round ≥ 1 命中率均在 94% 以上，`prompt_tokens_details.cached_tokens` 字段经无影网关可正常透出。
5. 两个北京 workspace（BJ TEST 与 CN_TEST）在 qwen4-max 上均只能到 5~7M TPM，失败均为 `Throttling.ServiceOverloaded`，与爬坡速度（一次性投放 / 每分钟 +20 / 每 5 秒 +20）无关；需向平台侧确认 qwen4-max 在该节点的限流或服务容量。
6. Token Plan 端点受 `limit_requests` 请求速率限制（持续约 12 RPM），62K 输入下只能到约 75 万 TPM，30M 不可达。
7. 阶梯爬坡对照确认：BJ TEST workspace 用 qwen3.8-max 能稳定爬到 30M（成功率 99.75%），用 qwen4-max 只能停在 5~6M；需向平台侧确认 qwen4-max 在北京节点的限流或服务容量。无影 qwen4-max 可稳定爬到 30M。

## 文件

- `results_30m_wuying.{txt,json}` / `results_30m_bj_test.{txt,json}`：30M 档并行压测
- `results_30m_bj_test_retest.{txt,json}`：BJ 单独复测
- `results_30m_{wuying,bj_test}_slowramp.{txt,json}` / `compare_30m_slowramp.md`：慢爬坡复测（1500s）
- `results_30m_cn_test_ramp240.{txt,json}`：CN_TEST workspace 对照（每 5 秒 +20 并发，900s）
- `run_30m_token_plan_ramp240.log`：Token Plan 压测日志（运行至第 403s 终止，未生成报告）；探针 `probe_token_plan.py` / `probe_token_plan_limit.py`
- `steps_*.{txt,json}` / `compare_steps_all.md`：TPM 阶梯爬坡（无影 qwen4-max、BJ TEST qwen4-max、BJ TEST qwen3.8-max 对照）；对比脚本 `compare_steps.py`
- `results_1m_{wuying,bj_test}.{txt,json}`：1M 基线
- `compare_30m.md` / `compare_1m.md`：并排对比表
- `probe_wuying.py` / `probe2.py` / `probe_429.py`：接入与限流探针
