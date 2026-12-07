# Qwen4-35B-A3B 单机部署与基线

本目录只包含单机 TP1 部署、随机冷请求基线和真实 Agent traces 结果。PD 与双机工具见 [PD 文档](../pd/README.md)，两种部署共用的 AgentX 与观测工具见 [AgentX 文档](../agentx/README.md)。

## 1. 部署

### 官方 Docker 镜像（推荐入口）

```bash
bash single-node/scripts/deploy_qwen4_tp1.sh
docker logs -f qwen4-tp1
curl -sf http://127.0.0.1:8000/health
```

脚本使用 `vllm/vllm-openai:qwen4`、FP8 权重、NVFP4 KV、FP8 indexer、prefix caching 和 MTP=3。可用 `MODEL_PATH`、`IMAGE`、`MAX_MODEL_LEN`、`EXTRA_ARGS` 覆盖。

新节点先执行：

```bash
nohup bash single-node/scripts/setup_env.sh > /root/setup_env.log 2>&1 &
```

`setup_env.sh` 会格式化找到的未挂载 500GB 数据盘；仅在确认该盘没有数据时使用。模型通过 ModelScope 下载到 `/data/models/Qwen4-35B-A3B-FP8`。

### pip nightly 备用入口

```bash
nohup bash single-node/scripts/serve_pip.sh > /data/logs/vllm-serve.log 2>&1 &
```

该路线要求 nightly 提供的 `qwen4` tool/reasoning parser；不要使用缺少这些能力的旧 stable wheel。AgentX 环境要求 Python `>=3.11,<3.14`，与 vLLM 环境分开管理。

## 2. 随机冷请求稳态基线

```bash
bash single-node/scripts/run_baseline_bench.sh
python3 single-node/scripts/summarize_results.py /data/benchmark-results/qwen4-steady
```

服务健康后先执行 16 个 warmup 请求，不计入结果。缓存命中率取每轮前后 Prometheus counter 增量；随机冷请求的 0% 命中是设计预期。

| 负载（输入/输出） | 并发 | 完成请求 | TTFT P50 (ms) | TTFT P90 (ms) | TTFT P95 (ms) | TTFT P99 (ms) | TPOT P50 (ms) | 输出 tok/s | 总 TPM | 缓存命中 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 128 / 512 | 1 | 8 | 31.4 | 36.6 | 37.7 | 38.6 | 5.75 | 175.5 | — | 0% |
| 8K / 128 | 1 | 64 | 380.4 | 389.9 | 390.7 | 391.1 | 6.19 | 108.4 | 406,454 | 0% |
| 8K / 128 | 4 | 64 | 464.2 | 810.7 | 867.4 | 1,502.7 | 17.67 | 185.4 | 694,405 | 0% |
| 8K / 128 | 8 | 64 | 487.1 | 1,097.6 | 2,374.5 | 3,127.0 | 29.86 | 210.5 | 792,146 | 0% |
| 8K / 128 | 16 | 128 | 736.9 | 1,652.4 | 4,159.3 | 6,195.6 | 55.93 | 246.8 | 922,417 | 0% |
| 8K / 128 | 32 | 256 | 1,138.9 | 2,882.8 | 8,072.6 | 11,973.5 | 103.03 | 271.9 | 1,012,345 | 0% |
| 32K / 128 | 4 | 32 | 1,878.5 | 3,604.4 | 4,815.4 | 5,780.9 | 43.39 | 66.1 | 982,644 | 0% |
| 32K / 128 | 8 | 64 | 2,792.8 | 5,879.6 | 8,168.9 | 11,996.4 | 79.88 | 72.7 | 1,059,101 | 0% |

原始数据：[steady-summary.csv](results/steady-summary.csv)。早期含冷启动的 [baseline-summary.csv](results/baseline-summary.csv) 仅作历史对照，不用于稳态结论。

这组数据满足既有对外 TTFT 口径，但输入短且无缓存复用，不能外推真实 Coding 负载。

## 3. 真实 Agent traces

数据源为 [SemiAnalysis cc-traces-weka-062126](https://huggingface.co/datasets/semianalysisai/cc-traces-weka-062126)，使用 `agentx-harness==1.0.14`。保留会话顺序和 `x-smg-routing-key`，使用 `--inter-turn-delay-cap-seconds 0` 持续施压，因此属于压测口径，不是官方 submission。

```bash
OBS_ROLE=single \
bash agentx/run_agentx.sh single-c8 8

python3 agentx/summarize_agentx.py \
  /data/agentx-runs/single-c8/aiperf_artifacts
```

正式 profiling 窗口约 900 秒；warmup 记录全部排除。c8 的历史结果使用默认预热，c16/c32 使用工具允许的最小 1 请求/lane，预热口径差异必须随结果披露。

| 并发 | 完成 / 失败 | TTFT P50 (ms) | TTFT P90 (ms) | TTFT P99 (ms) | TPOT P50 (ms) | 输出 tok/s | 新输入 tok/s | 缓存命中 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 8 | 412 / 0 | 238.7 | 914.9 | 16,454.9 | 15.28 | **384.4** | 3,937 | **93.05%** |
| 16 | 103 / 0 | 4,380.5 | 171,943.9 | 194,286.9 | 17.96 | 121.8 | 10,865 | 47.25% |
| 32 | 218 / 0 | 399.7 | 372,981.3 | 443,864.2 | 23.23 | 122.4 | 13,482 | 50.02% |

结果文件：[c8](results/agentx-c8-cap0-summary.json)、[c16](results/agentx-c16-minwarmup-summary.json)、[c32](results/agentx-c32-minwarmup-summary.json)。

**结论**：当前以 c8 为真实 traces 的单机基线。c16 已出现严重 TTFT 长尾，c32 同样过载；P50 很低也不能掩盖 P90/P99。缓存命中从 c8 的 93.05% 降至 c32 的 50.02% 时，新 Prefill 输入显著增加，说明缓存和 KV 容量是该负载的核心变量。

### autotune 对照

此前单机 c16 去掉 `--disable-flashinfer-autotune` 后，输出由 121.83 降至 117.85 tok/s，P90 TTFT 未改善，因此当时没有采纳。该结果仅适用于当时的单机负载与运行时，不能直接外推到 PD。后续 PD 按用户要求保留 `--disable-flashinfer-autotune`。

原始数据：[autotune summary](results/agentx-c16-autotune-summary.json)。

## 4. TTFT / TPS 调优顺序

1. 固定输入长度、输出长度、并发、首 token 定义和缓存冷热状态。
2. 先看 TTFT P50/P90/P99 与 TPOT，再看总吞吐；不使用单流结果代替高并发。
3. 先确认实际缓存命中与新增 Prefill tokens，再考虑增加算力。
4. 单变量调整 `--max-num-batched-tokens`、`--max-num-seqs`，每轮记录队列、KV 容量和 GPU 证据。
5. MTP 用于 Decode 调优，关注平均接受长度，不把 MTP 当作 Prefill/TTFT 优化。
6. 第二张卡用于独立 TP1 副本、TP2 或 PD 时，必须分别实测，不能沿用 Qwen3.8-27B 的参数结论。

同步采集与判读方法见 [AgentX 文档](../agentx/README.md)。

## 5. 可选：云助手远程执行

本次测试使用的单机远程工具已迁入 [qwen4_remote.py](scripts/qwen4_remote.py)：

```bash
python3 single-node/scripts/qwen4_remote.py \
  'curl -sf http://127.0.0.1:8000/health && echo HEALTHY' 60
```

脚本通过本机 `aliyun` CLI 的 `qwen4test` profile 调用云助手，从 `/tmp/qwen4_ecs_state.json` 读取地域和实例标识。它不会创建实例，也不会把凭证写入仓库；实例状态文件属于本机临时运行态，不应提交。

## 6. 单机排障记录

- 境内 ECS 拉取 `vllm/vllm-openai:qwen4` 曾出现 manifest 可通但 blob 零速率；提高公网带宽没有解决，模型下载与容器镜像下载是两条独立链路。
- stable vLLM 缺少所需 `qwen4` parser，本项目使用匹配的 nightly/官方镜像。
- nightly kernel 曾因驱动过旧触发 `cudaErrorUnsupportedPtxVersion`，升级驱动并重启后解决。
- Qwen4 tokenizer 需要 `--tokenizer-trust-remote-code`。
- vLLM 未启用 `--enable-prompt-tokens-details` 时，不能把缺失的 `cached_tokens` 当作 0% 命中。
- `nvidia-smi` 的 util 不能证明算力饱和；区分算力与带宽需要 DCGM `PROF_*`。
