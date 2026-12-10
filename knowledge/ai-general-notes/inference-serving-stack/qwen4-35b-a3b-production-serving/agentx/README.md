# AgentX 真实 traces 与可观测采集（单机 / PD 共用）

本目录是单机和 PD 共用的压测入口。`run_agentx.sh` 回放 SemiAnalysis Claude Code traces；`collect_observability.py` 在压测期间**只采样、不发送请求**，避免改变负载。汇总会排除 warmup，并按 profiling 请求起止时间裁剪观测数据。

## 1. 单机

```bash
# 在单机节点执行；MODEL、URL、AGENTX_BIN 可通过环境变量覆盖
OBS_ROLE=single \
OBS_METRICS="local=http://127.0.0.1:8000/metrics" \
bash agentx/run_agentx.sh single-c16 16

python3 agentx/summarize_agentx.py \
  /data/agentx-runs/single-c16/aiperf_artifacts \
  > /data/agentx-runs/single-c16/summary.json
```

`run_agentx.sh` 默认启用采集；设置 `OBSERVE=0` 可关闭。`OBS_ROLE` 默认是 `single`。

**只回放长会话。** AgentX 只有「最大上下文」筛选，没有下限；要测长上下文，先用 `filter_long_traces.py` 从数据集中选出峰值上下文足够长的会话（每个会话一个文件），再用 `DATASET_FILE` 指向这个目录。这种运行不是固定的公开数据集，AgentX 会把它标记为 `submission_valid=false`，不能用于官方提交，内部对比不受影响。

```bash
SRC=$(find /data/traces/hf/hub -name traces.jsonl | head -1)
/data/qwen4-agentx-env/bin/python agentx/filter_long_traces.py \
  --src "$SRC" --min-peak 524288 --out /data/traces/long-512k
OBS_ROLE=single DATASET_FILE=/data/traces/long-512k \
  bash agentx/run_agentx.sh long-c16 16
```

数据集共 393 个会话（2026-12-10 核对）。峰值不低于 512K tokens 的有 70 个，平均约 74.8 万 tokens。

## 2. PD 分离

先在 Decode 节点启动采集，再在 Prefill/代理节点启动 AgentX。两边的输出目录名必须分别是 `observability-decode` 和 `observability-prefill`。

Decode 节点：

```bash
python3 collect_observability.py \
  --role decode \
  --output /data/agentx-runs/pd-c16/observability-decode \
  --metrics-url local=http://127.0.0.1:8200/metrics
# 保持前台运行，压测结束后 Ctrl+C，会生成 summary.json
```

Prefill/代理节点：

```bash
OBS_ROLE=prefill \
OBS_METRICS="local=http://127.0.0.1:8100/metrics decode=http://<DECODE_PRIVATE_IP>:8200/metrics" \
bash agentx/run_agentx.sh pd-c16 16
```

Decode 节点的 GPU 与主机数据只在该节点可见。汇总前将整个 `observability-decode` 目录复制到 Prefill 节点的 `/data/agentx-runs/pd-c16/` 下，再执行：

```bash
python3 summarize_agentx.py \
  /data/agentx-runs/pd-c16/aiperf_artifacts \
  > /data/agentx-runs/pd-c16/summary.json
```

如果 Decode 的 `/metrics` 不可跨节点访问，去掉 `OBS_METRICS` 中的 `decode=...`，使用 Decode 本地采集即可；不要为了采集开放不必要的网络访问。

## 3. 输出与判读

每次运行包含：

- `aiperf_artifacts/`：AgentX 请求记录、服务端指标导出。
- `observability-*/samples.jsonl`：原始时间序列。
- `observability-*/summary.json`：采集全过程汇总。
- `observability-*/profiling-summary.json`：裁剪到正式 profiling 窗口后的汇总。
- `summary.json`：请求性能、缓存、观测数据和分阶段诊断。

| 证据 | 主要判读 |
|---|---|
| TTFT、queue time 升高，Prefill 计算耗时不高 | 优先检查排队和准入 |
| Prefill Tensor active 与功耗占比同时升高 | 支持 Prefill 算力饱和 |
| Decode DRAM active 高、Tensor active 较低 | 支持 Decode 显存带宽瓶颈 |
| Decode Tensor active 高 | Decode 算力或 kernel 开销需要进一步拆分 |
| KV usage 接近 95–100%，伴随等待或 preemption | 优先检查 KV 容量与实际上下文驻留量 |
| Prefill 耗时长但 GPU 不饱和 | 还需结合 Mooncake 逐请求传输、host staging 与调度数据 |
| GPU 与主机均不饱和 | 检查客户端供给、网络和观测覆盖，不直接增加 GPU |

`diagnose.primary` 是基于已采证据的判断，不是自动调参指令。没有 DCGM `PROF_*` 时会返回 `INSUFFICIENT_HARDWARE_DATA` 或低置信度结果，不能据此排除算力/带宽瓶颈。直方图分位数是桶上界近似值。

## 4. DCGM 与传输证据

已有 dcgm-exporter 时，将 `PROF_*` 字段暴露出来，并加入：

```bash
OBS_DCGM="local=http://127.0.0.1:9400/metrics" \
OBS_REQUIRE_DCGM=1 \
bash agentx/run_agentx.sh single-c8 8
```

默认 dcgm-exporter 字段集可能不包含 `DCGM_FI_PROF_*`；采集结果里这些字段为空时，应视为“未采集”，不是“GPU 空闲”。设置 `OBS_REQUIRE_DCGM=1` 后会按角色验收：Prefill 必须采到 Tensor，Decode 必须采到 DRAM，单机两者都必须采到；缺少所需字段时返回非零退出码，详情在 `observability-*.log`。`nsys/ncu` 等 profiler 可能独占 profiling 资源，压测前应关闭。

Mooncake 当前仍应保留 P/D 服务日志，用于确认 RDMA 和观察 `[Metrics] Transfer Engine Stats`。采集器还会读取 vLLM 的 `mooncake_xfer_time_seconds`、`mooncake_bytes_transferred`、`mooncake_num_descriptors` 直方图，以及失败传输 counter；这些是逐次传输的分布，不依赖 5 秒聚合日志，也不是原始 `ib_write_bw` 带宽。窗口内没有新传输时，分布字段为 `null`，不表示传输耗时为 0。

当传输 P90（桶上界）或平均传输耗时达到 5 秒或以上，且不低于 Prefill 耗时时，诊断返回 `KV_TRANSFER_BOTTLENECK`。同时已采到传输耗时而 Prefill 仍占主导时，返回 `PREFILL_BOTTLENECK_SUSPECTED`，继续用 DCGM 判断是否为算力饱和。平均字节数除以平均传输耗时可辅助估算有效传输速率，但两项来自直方图，不等同于严格逐请求配对测量。

## 5. 缓存与历史结果

vLLM 需要启动参数 `--enable-prompt-tokens-details` 才能在响应中返回 `cached_tokens`。汇总也兼容 SGLang 的逐请求缓存字段和服务端 counter。字段没有采集时输出 `null`，不是 0%。

旧结果若没有 `observability-*`，性能汇总仍可运行，但不会补造硬件或阶段诊断。

## 6. 基于实测的优化思路

在 P50 TTFT ≤ 3s 约束下提升吞吐的参数调整、KV 容量与卸载、PD 比例判据和实验顺序，见 [optimization-playbook.md](optimization-playbook.md)。其中标注「待实测」的方向均未验证。
