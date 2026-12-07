# Qwen4-35B-A3B：1P1D + Mooncake eRDMA 部署与排障手册

> 最后更新: 2026-12-07
> 状态: 4 GPU 下 MTP3 三档实测完成；输出 parity 与 1P:2D 扩容待验证
> 硬件: ecs.gn9gc-4x.32xlarge（4 × RTX PRO 5000 72GB）做 Prefill、ecs.gn9gc-2x.16xlarge（2 × 72GB）做 Decode，均 TP2；旧基线为两台 ecs.gn9gc.8xlarge（各 1 × 72GB）TP1
> 部署形态: 同构 TP1；SGLang 官方 Qwen4 Day-0 镜像 + Mooncake host-staged RDMA，以及 vLLM Mooncake NVFP4 PD
> 成本边界: 使用按量实例完成验证，未超过 1000 美元实验预算；本文不含报价

## 结论与验证边界

当前已验证的最小可用拓扑是 **1 Prefill : 1 Decode，两侧均 TP1**。SGLang 路线经 sgl-router 完成请求并返回 `OK`；vLLM 路线使用 Mooncake 官方 proxy。两种路线均确认使用 `erdma_0` 的 RDMA transport，并在真实请求期间收到 `RDMA ready ACK`。

| 项目 | 当前状态 | 证据 / 边界 |
|---|---|---|
| P、D 分别启动并通过 `/health` | 已通过 | 两端均完成 PD warmup，日志出现 `The server is fired up and ready to roll!` |
| Router readiness | 已通过 | `/readiness` 成功 |
| 简单文本请求 | 已通过 | 返回 `OK`；输入 27 tokens、输出 2 tokens；首轮 `cached_tokens=0` 符合预期 |
| eRDMA 原始链路 | 已通过，需标注参数 | 首轮 RC 测试约 29.57 Gbit/s；重建节点单 QP 约 0.5、16 QP 约 6.75 Gbit/s，不可跨参数直接比较 |
| Mooncake 实际传输层 | 已通过 | `Device erdma_0 ... available`、`Using RDMA transport`、真实请求的 `RDMA ready ACK` |
| 同会话第二轮缓存复用 | 已通过 | 长上下文双轮测试：第二轮 cached tokens 8,128，占首轮 prompt 的 99.27%；不代表跨节点输出 parity 已通过 |
| PD 与聚合模式逐 token 输出一致 | 待验证 | 功能连通不等于 hybrid 状态迁移正确 |
| 真实 AgentX 性能收益 | 4 GPU 下已测，PD 可用 | MTP3 c32 输出 1,441.16 tok/s、TTFT P50 0.53 秒；同配置 c16 较未开 MTP 输出 +14.8% |
| PD 下 MTP | 已验证，须两侧同时开启 | 仅 Decode 侧开启会导致 KV region 长度不一致、传输失败；两侧同开后 c16 输出 974.32 tok/s、TPOT P50 12.54 ms |
| 1P:2D / 2P:1D | 待压测，已有倾向证据 | c32 下 Prefill 功耗仅 1.8%、平均 0.59 个请求在跑，Decode 却有 6.43 个排队；扩 Decode 的预期收益高于扩 Prefill，仍需实测确认 |

**SGLang 方案不是 GPUDirect RDMA。** 它请求 Mooncake 的 host-staged 传输路径，但启动阶段仍会注册 GPU/DMA-BUF 区域，因此需要 `nvidia_peermem`；额外 host staging 开销必须由压测确认。vLLM Mooncake 使用 GPU buffer，但这不代表 NIXL 的 GPU MR 路径也可用。原始 RDMA 带宽不等于实际 KV 传输带宽。

## 拓扑与组件职责

```text
Client / AgentX
       │  x-smg-routing-key=<conversation-id>
       ▼
sgl-router :8000  (session_aware)
       │
       ├─► Prefill :8100  (TP1，计算 prefill 与 hybrid state)
       │           │
       │           └─ Mooncake RDMA / erdma_0 ─┐
       │                                        │ KV + hybrid state
       └─► Decode :8200  (TP1，decode 与响应) ◄─┘
```

- P 与 D 使用同一 checkpoint、同一镜像、同一 TP 配置，避免异构 TP 引入额外变量。
- Router 只负责入口路由和会话亲和；模型 tokenization 仍由 P/D 承担。
- 客户端请求的 `model` 必须与服务端 `--served-model-name` 完全一致。本方案两者都是 checkpoint 路径 `/data/models/Qwen4-35B-A3B-FP8`。
- 两节点应位于同一 VPC、同一可用区。业务私网走主网卡，RDMA 走显式挂载的 ERI 辅助网卡。

## 环境前置条件

| 层 | 已验证配置 |
|---|---|
| GPU | 每节点 1 × RTX PRO 5000 72GB，sm120 |
| 驱动 | NVIDIA 595.112.07；旧驱动曾出现 `cudaErrorUnsupportedPtxVersion` |
| 系统 | Ubuntu 22.04；镜像自带 eRDMA 内核模块与用户态工具，无需重复安装 OFED |
| 模型 | Qwen4-35B-A3B-FP8；55 个文件、33 个权重分片完整性校验通过 |
| 推理环境 | `lmsysorg/sglang:qwen4` 官方 Day-0 镜像 |
| Router | `/data/sglang-env/bin/sgl-router`，与推理容器环境分离 |
| RDMA | 每节点显式挂载 ERI；实例内枚举为 `erdma_0`，状态 ACTIVE |
| 端口 | P=8100，D=8200，Router=8000 |

不要把单机 vLLM 的 pip/nightly 环境与这里的 SGLang 容器环境混用。单机基线见 [single-node/README.md](../single-node/README.md)；共用压测与观测见 [AgentX](../agentx/README.md)。

## 部署步骤

### 可选：云助手远程执行

双节点远程工具已迁入 [qwen4_pd_remote.py](scripts/qwen4_pd_remote.py)：

```bash
python3 pd/scripts/qwen4_pd_remote.py prefill \
  'curl -sf http://127.0.0.1:8100/health && echo HEALTHY' 60
```

脚本按 `prefill`/`decode` 从 `/tmp/qwen4_pd_state.json` 选择实例，通过本机 `aliyun` CLI 的 `qwen4test` profile 执行命令。[provision_pd_nodes.py](scripts/provision_pd_nodes.py) 会生成该状态文件；状态文件和凭证均不进入仓库。远程工具只是操作通道，不是服务启动依赖。

### 1. 下载镜像并确认持续推进

在 P、D 两节点分别执行：

```bash
docker pull lmsysorg/sglang:qwen4
docker image inspect lmsysorg/sglang:qwen4 --format '{{.Id}}'
```

本次在 us-east-1 两节点下载成功。非 TTY 日志可能只显示分层完成而不显示实时速率，应结合镜像是否最终可 inspect 判断，不能因短时间没有新日志就认定卡死。

此前境内节点拉取 vLLM 镜像曾出现 manifest 可访问但 blob 下载为零；提高 ECS 公网带宽没有解决问题。遇到同类现象先区分镜像源、模型源与 ECS 带宽，不要直接购买带宽。

### 2. 开通并配置 ERI

gn9gc 支持 eRDMA，但“内核已加载 erdma/ib_uverbs/nvidia_peermem”不代表已有 RDMA 设备。本次实测有效路径：

1. 用 `CreateNetworkInterface` 创建 `NetworkInterfaceTrafficMode=HighPerformance` 的辅助 ERI 网卡。
2. 用 `AttachNetworkInterface` 在线挂载，**不要传 `NetworkCardIndex`**；本次显式传 0 或 1 均失败。
3. 实例内配置新网卡。以下地址和掩码仅作命令占位，必须替换为实际 ERI 地址：

```bash
ip addr replace <ERI_IP>/24 dev eth1
ip link set eth1 mtu 1400
ip link set eth1 up
```

4. 在两节点分别验证：

```bash
ibv_devices
rdma link show
```

必须看到 `erdma_0` 且状态为 ACTIVE。随后用同一 RDMA 工具的 server/client 模式做原始带宽测试（例如两节点都使用 `ib_write_bw`，一端以 server 模式监听，另一端指定对端 ERI 地址）。首轮环境 RC 测试平均约 29.57 Gbit/s；重建节点实测单 QP 约 0.5 Gbit/s、16 QP 约 6.75 Gbit/s，说明必须记录 QP 数、消息大小和工具参数，不能只报一个“RDMA 带宽”。不要混用 `ib_write_bw` 与 `ib_read_bw` 的两端角色。该结果只证明网卡 RDMA 可用，不证明 Mooncake 或模型状态迁移已成功。

**不要走的弯路：**

- 对主网卡调用 `ModifyNetworkInterfaceAttribute --NetworkInterfaceTrafficMode HighPerformance`，本次无论运行中还是停机后，API 都返回成功，但复查仍为 Standard。必须复查实际状态，不能只看 RequestId。
- 不要直接运行来源不明的 eRDMA auto-install 脚本。官方自动安装脚本可能连带替换 GPU 驱动与 CUDA；本次镜像已有软件栈，无需重复安装。

### 3. 启动 P 与 D

脚本：[start_sglang_pd_official.sh](scripts/start_sglang_pd_official.sh)。脚本内已逐项注释 Day-0 镜像、MTP 暂缓、RDMA 环境变量、Docker device/capability、cache report 与固定上下文的用途。

```bash
# Prefill 节点
nohup bash /root/start_sglang_pd_official.sh prefill \
  > /data/logs/sglang-official-prefill.log 2>&1 &

# Decode 节点
nohup bash /root/start_sglang_pd_official.sh decode \
  > /data/logs/sglang-official-decode.log 2>&1 &
```

```bash
curl -sf http://127.0.0.1:8100/health   # P 节点
curl -sf http://127.0.0.1:8200/health   # D 节点
```

关键启动参数及原因：

| 参数 | 为什么需要 |
|---|---|
| `--qsa-indexer-dtype fp8_e4m3` | 官方 Cookbook 推荐配置；原生 PyPI SGLang 1.0.0 会在 SM120 拒绝该参数，不能据此删除官方镜像中的推荐值 |
| `--reasoning-parser auto --tool-call-parser auto` | 与 Cookbook 一致；旧 pip 环境不识别 `qwen4` parser 名称 |
| `--disaggregation-mode prefill/decode` | 明确节点角色 |
| `--disaggregation-transfer-backend mooncake` | 使用已验证的 Mooncake 通道 |
| `--disaggregation-ib-device erdma_0` | 显式选择已验证的 ERI 设备 |
| `MOONCAKE_PROTOCOL=rdma` | 要求 RDMA，避免把 TCP 回退误当成功 |
| `MOONCAKE_RDMA_HOST_ONLY=1` | 请求 host-staged 传输；但不保证启动时跳过 GPU/DMA-BUF 注册，仍需加载 `nvidia_peermem` |
| `--enable-cache-report` | 让响应 usage 提供 cached-token 统计；它本身不负责开启 prefix cache |
| `--context-length 1048576 --mem-fraction-static 0.85` | 固定容量口径，与基线保持一致 |

当前脚本**没有加入 MTP/NEXTN 参数**。这是为了先验证非投机路径；不要在未做 parity 的情况下直接把单机 MTP 配置复制到 PD。

### 4. 启动会话亲和 Router

脚本：[start_pd_router.sh](scripts/start_pd_router.sh)。

```bash
export PREFILL_HOST=<P_NODE_PRIVATE_IP>
export DECODE_HOST=<D_NODE_PRIVATE_IP>
export MODEL_PATH=/data/models/Qwen4-35B-A3B-FP8

nohup bash /root/start_pd_router.sh \
  > /data/logs/sglang-router-official.log 2>&1 &

curl -sf http://127.0.0.1:8000/readiness
```

`--policy session_aware` 与 `--session-id-header x-smg-routing-key` 用于多轮会话亲和。无状态轮询代理会破坏跨轮缓存复用，不能作为等价替代；AgentX 的会话头也不能随意删除。

### 5. 发简单请求

```bash
curl -sS http://127.0.0.1:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H 'x-smg-routing-key: smoke-sglang' \
  -d '{
    "model": "/data/models/Qwen4-35B-A3B-FP8",
    "messages": [{"role": "user", "content": "Reply with exactly OK"}],
    "max_tokens": 32,
    "temperature": 0,
    "chat_template_kwargs": {"reasoning_effort": "none"}
  }'
```

本次实测关键字段：

```json
{
  "content": "OK",
  "finish_reason": "stop",
  "usage": {
    "prompt_tokens": 27,
    "completion_tokens": 2,
    "prompt_tokens_details": {"cached_tokens": 0}
  }
}
```

首轮 cached_tokens 为 0 不是缓存故障；需要另做同会话第二轮测试才能判断复用是否生效。

### 6. 验证“真的走了 RDMA”

不能只看 `/health` 或容器启动成功。至少检查：

```bash
docker logs sglang-pd-prefill 2>&1 | grep -Ei 'mooncake|rdma|erdma|transport'
docker logs sglang-pd-decode  2>&1 | grep -Ei 'mooncake|rdma|erdma|transport'
```

本次有效证据包括：

```text
Device erdma_0 port 1 is available
Using RDMA transport (RoCE/iWARP)
RdmaTransport: registered ... buffers
Received RDMA ready ACK.
```

其中 `RDMA ready ACK` 出现在真实请求期间，是比“设备存在”更强的端到端证据。若日志只有 TCP、没有 `erdma_0`，即使请求返回 `OK`，也不能标记为 RDMA 验收通过。

## vLLM NVFP4 Mooncake PD 实测（2026-12-07）

### 部署入口

```bash
# 两节点构建包含 Mooncake transfer engine 的镜像
bash pd/scripts/setup_vllm_mooncake.sh

# 分别在 P、D 节点启动
nohup bash pd/scripts/start_vllm_pd_nvfp4_mooncake.sh prefill \
  > /data/logs/vllm-fp4pd-mc-prefill.log 2>&1 &
nohup bash pd/scripts/start_vllm_pd_nvfp4_mooncake.sh decode \
  > /data/logs/vllm-fp4pd-mc-decode.log 2>&1 &
```

脚本默认使用本地派生镜像 `vllm/vllm-openai:qwen4-mooncake`，显式指定 `--entrypoint vllm`，避免 `docker commit` 保留构建容器命令导致启动入口错误。宿主机 ibverbs/eRDMA 库挂载路径与本次驱动环境绑定，其他环境必须按实际库版本调整。

P、D 健康后，在 Prefill 节点启动官方 proxy：

```bash
docker exec -d vllm-mc-pd-prefill sh -c \
  'python3 /vllm-workspace/examples/disaggregated/mooncake_connector/mooncake_connector_proxy.py \
  --host 0.0.0.0 --port 8000 \
  --prefill http://<P_PRIVATE_IP>:8100 8998 \
  --decode http://<D_PRIVATE_IP>:8200 \
  > /data/logs/vllm-mc-proxy.log 2>&1'
```

`--prefill` 必须使用 Decode 可访问的 Prefill 私网地址，不能填 `127.0.0.1`，否则 Decode 会向自身查询 bootstrap，找不到 Prefill engine ID。

### 实测结果


vLLM 的结果与上述 SGLang Day-0 限制不同：使用 `vllm/vllm-openai:qwen4`、`--kv-cache-dtype nvfp4` 和 `MooncakeConnector`，P/D 两端均成功启动并完成真实请求。两端日志均确认 `Using RDMA transport (RoCE/iWARP)`，Decode 在请求期间出现 `RDMA ready ACK`。因此，**SGLang 当前不支持 FP4 PD 的结论不能外推到 vLLM**。

本环境的 NIXL 路径另行实测失败：GPU buffer 报 `ibv_reg_dmabuf_mr Invalid argument`；CPU host staging 报 `NIXL host staging does not preserve CSA-linear shared tensors`。有效结果来自 Mooncake，而不是 TCP 回退。官方基础镜像还需补装 `mooncake-transfer-engine-cuda13`，并挂载宿主机 ibverbs/eRDMA 用户态库。

首次正式窗口中，默认约 30 秒的同步传输超时中断了多 GB 的长上下文传输，16 个正式请求全部失败，该轮不计入性能结果。将 `MC_TRANSFER_TIMEOUT` 调到 180 秒后重跑成功；等待仍计入 TTFT，调高超时本身不是性能优化。

| 指标 | vLLM NVFP4 Mooncake 1P1D（2 GPU） |
|---|---:|
| 请求数 / 失败 | **475 / 0** |
| 正式窗口 | 929.29 秒 |
| TTFT P50 | 12.09 秒 |
| TTFT P90 | 28.06 秒 |
| TTFT P99 | 87.68 秒 |
| TPOT P50 | 16.27 ms |
| 输出吞吐 | **364.67 tok/s** |
| 输入吞吐 | 64,595.44 tok/s |
| 输入 / 输出 tokens | 60,028,151 / 338,890 |

结果见 [vLLM c16 summary](results/vllm-fp4-mooncake-c16-summary.json)、[原始 artifacts](results/vllm-fp4-mooncake-c16-artifacts.tar.gz)，配置与连通性见 [兼容性记录](results/vllm-fp4-mooncake-compatibility.json)。该轮 proxy 未透出逐请求 `cached_tokens`，所以汇总中的缓存命中率是 `null`（未采集），不是 0%。后续已按约定增加 `--enable-prompt-tokens-details`，继续保留 `--disable-flashinfer-autotune`；重启后的重复请求返回 27 个 prompt tokens 中 26 个 cached tokens，确认字段已透出，但这不能代替完整 traces 的实际缓存命中率。

Mooncake 指标显示有效传输吞吐多在约 100–125MB/s。高输出吞吐并不代表满足交互式 TTFT SLA；当前 P50/P90/P99 仍不适合直接交互。输出 parity 尚未完成，不能把性能结果视为正确性证明。完整 c16 未因新增缓存明细参数而重跑。

### MTP3 与多并发实测（4 GPU）

硬件换为 `ecs.gn9gc-4x.32xlarge`（4 × 72GB）做 Prefill、`ecs.gn9gc-2x.16xlarge`（2 × 72GB）做 Decode，两侧均 TP2。启动脚本新增 `MTP` 环境变量，`MTP=3` 时追加 `--speculative-config '{"method":"mtp","num_speculative_tokens":3}'`。

```bash
# Decode（2 卡）
MTP=3 TP=2 bash pd/scripts/start_vllm_pd_nvfp4_mooncake.sh decode
# Prefill（4 卡节点限用 GPU 0,1）
MTP=3 TP=2 GPUS='"device=0,1"' bash pd/scripts/start_vllm_pd_nvfp4_mooncake.sh prefill
```

**P、D 两侧必须同时开启 MTP。** 只在 Decode 侧开启时，KV region 长度不一致（local=6,488,064、remote=6,684,672），Mooncake 拉取直接失败并返回 500：

```text
Mooncake KV region length mismatch for homogeneous TP at region 0: local=6488064, remote=6684672
```

开启 MTP3 后 KV 池从 13,531,913 降到 10,528,187 tokens（−22.2%），1M 上下文最大并发从 12.91x 降到 10.04x。

| 指标 | c8 | c16 | c32 |
|---|---:|---:|---:|
| 请求数 / 失败 | 787 / 0 | 999 / 0 | 1,659 / 0 |
| 正式窗口 | 924.85 秒 | 926.04 秒 | 929.91 秒 |
| TTFT P50 | 0.31 秒 | 0.37 秒 | 0.53 秒 |
| TTFT P90 | 1.36 秒 | 2.46 秒 | 5.02 秒 |
| TTFT P99 | 15.96 秒 | 21.81 秒 | 20.76 秒 |
| TPOT P50 | 9.57 ms | 12.54 ms | 17.14 ms |
| 输出吞吐 | 693.95 tok/s | 974.32 tok/s | **1,441.16 tok/s** |
| 输入吞吐 | 95,188.67 tok/s | 128,810.54 tok/s | 221,771.37 tok/s |
| 输入 / 输出 tokens | 88.03M / 641.8k | 119.28M / 902.3k | 206.23M / 1.34M |

口径与旧基线一致：`MAX_CONTEXT=600000`、warmup=1/lane、900 秒 profiling、AgentX 1.0.14。

**与未开 MTP 的同配置 c16 对照**（同 4 GPU、同 TP2、同口径）：

| 指标 | 未开 MTP | MTP3 | 变化 |
|---|---:|---:|---:|
| 请求数 / 失败 | 908 / 1 | 999 / 0 | +10.0% |
| 输出吞吐 | 848.73 tok/s | 974.32 tok/s | +14.8% |
| 输入吞吐 | 116,671.75 tok/s | 128,810.54 tok/s | +10.4% |
| TPOT P50 | 14.81 ms | 12.54 ms | −15.3% |
| TTFT P50 | 268.74 ms | 367.65 ms | +36.8% |
| KV 池 | 13,531,913 | 10,528,187 | −22.2% |

MTP3 在这套负载上是净收益：输出吞吐 +14.8%、TPOT −15.3%，代价是 KV 池缩水 22.2% 和 TTFT P50 上升。

#### 硬件归因与 P/D 负载失衡

c32 的 DCGM 与 vLLM 指标（P、D 各 TP2，MTP3）：

| 指标 | Prefill | Decode |
|---|---:|---:|
| tensor active P95 | 28.2% | 20.0% |
| DRAM active P95 | 41.7% | 66.5% |
| 功耗 / 功耗上限 | **1.8%** | 69.9% |
| KV 占用 均值 / 峰值 | 1.92% / 23.15% | 40.71% / 71.61% |
| running 请求 均值 / P95 | **0.59 / 2** | 16.18 / 37 |
| waiting 请求 均值 / P95 | 2.32 / 13 | **6.43 / 26** |
| 传输中请求 均值 / P95 | — | 6.35 / 26 |
| 真实缓存命中率 | 92.7% | 91.9% |

缓存命中率取自 vLLM 自身的 `prefix_cache_hits_total / prefix_cache_queries_total`（P 侧 376,994,176 / 406,712,732）。**不要使用 proxy 响应里的 `cached_tokens`**：该字段在 PD 下把整个 prompt 记为已缓存，c32 汇总给出 100.0%，与 92.7% 的真实值不符。

两侧 GPU 都未饱和，但负载严重失衡：Prefill 平均只有 0.59 个请求在跑、功耗仅为上限的 1.8%，Decode 却有 6.43 个请求排队、6.35 个在等 KV 传输。瓶颈在 Decode 侧与 KV 传输，不在 Prefill 算力。

**提高整体 token 产出的三个方向**（均未实测）：

1. **1P : 2D**。Prefill 侧近乎空闲，具备带第二个 Decode 的余量；Decode 侧 running 16、waiting 6.4、KV 峰值 71.6% 已接近上限，扩 Decode 比扩 Prefill 更直接。代价是 Mooncake 传输 fan-out 翻倍，且各 Decode 副本的 prefix cache 相互独立，命中率可能下降，需实测。
2. **提高客户端并发**。c32 时 Decode 的 DRAM active 66.5%、功耗 69.9%、KV 峰值 71.6%，仍有余量；但 TPOT 已从 c8 的 9.57 ms 升到 17.14 ms，继续加并发会进一步牺牲单流延迟。
3. **不要靠降低 Prefill 配置来省卡**。Prefill 的价值在 KV 容量（承载 92.7% 的前缀命中），不在算力；TP2 降到 TP1 会让 KV 池从 13.5M 缩到约 2.8M tokens，命中率下降的代价可能超过省下的卡。

#### 观测脚本的三处修复

本轮首次在真正采到 DCGM 的场景下运行 `collect_observability.py`，暴露三个缺陷，均已修复：

- DCGM 的 `PROF_*` 序列嵌在 `scrape()` 返回的 `profiling` 子键，汇总按扁平键读取导致 `float(dict)` 崩溃。
- Prometheus 行解析用 `split(None, 1)`，而 dcgm-exporter 的标签值含空格（`modelName="NVIDIA RTX PRO 5000 72GB Blackwell"`），会把型号名切成数值并报 `could not convert string to float`。改为 `rpartition(" ")` 从行尾切分。
- `metric_value()` 在指标缺失时返回 `None`，调用方 `.get()` 崩溃；Decode 侧没有 Mooncake 传输直方图时必然触发。

`mooncake_effective_MBps_estimate` 不可引用：c32 算出 4,933 MB/s，远超 eRDMA 实际带宽，原因是直方图桶上界被当作精确值。c8 与 c16 的 DCGM 数据因采集器缺陷永久缺失，只有 c32 具备硬件归因。

#### Mooncake PD 的四条硬约束

以下四条均为 2026-12-07 在 vLLM + MooncakeConnector + 官方 proxy 上实测得到，任一条不满足都会导致请求 500 或指标失真。

**1. P、D 两侧的 KV 布局必须逐字节一致。** 决定布局的参数（`--speculative-config`、`--tensor-parallel-size`、`--kv-cache-dtype`、`--max-model-len`、`--attention-config.indexer_kv_dtype`）两侧必须相同。只在 Decode 侧开 MTP 时：

```text
Mooncake KV region length mismatch for homogeneous TP at region 0: local=6488064, remote=6684672
```

**2. 异构 TP 只在 KV 真正被切分时可用。** 当 `num_key_value_heads < TP` 时，vLLM 走 KV 复制而非切分，每卡 KV 长度不随 TP 变化，而 Mooncake 按 `tp_ratio` 期望长度成比例缩放，校验必然失败。P=TP2 / D=TP4 实测：

```text
Mooncake source KV region length does not match the consumer TP ratio at region 31:
local=2240, remote=2240, tp_ratio=-2.
```

推论：`num_key_value_heads=2` 的模型（本例 Qwen4-35B-A3B）在 PD 下只能用 P、D 同 TP，且该 TP 必须能整除两侧卡数。两台机器卡数不同（4 卡 + 2 卡）时无法测 TP4。

**3. 官方 proxy 只实现 `/v1/chat/completions`。** `/health`、`/v1/models`、`/metrics` 均返回 404，不能拿这些端点做健康检查或指标采集；健康检查应直接打 P、D 各自的端口（8100 / 8200），指标也应直接从两侧 `/metrics` 采。

**4. proxy 响应里的 `cached_tokens` 在 PD 下不可信。** 它把整个 prompt 记为已缓存，c32 汇总给出 100.0%，而 vLLM 自身的 `prefix_cache_hits_total / prefix_cache_queries_total` 实际为 92.7%。缓存命中率必须从 vLLM `/metrics` 取。

### 1P:2D 实测（同机混部）

Prefill 侧近乎空闲（c32 下平均 0.59 个请求在跑、功耗为上限的 1.8%），因此把 4 卡节点的另外两张卡也用于 Decode，形成 1P:2D：

| 位置 | 角色 | 配置 |
|---|---|---|
| 4 卡节点 GPU 0,1 | Prefill | TP2 + MTP3，端口 8100 |
| 4 卡节点 GPU 2,3 | Decode #1 | TP2 + MTP3，端口 8200 |
| 2 卡节点 | Decode #2 | TP2 + MTP3，端口 8200 |

官方 proxy 原生支持多 Decode（内部用 `itertools.cycle` 轮询），只需重复传 `--decode`：

```bash
docker exec -d vllm-mc-pd-prefill sh -c \
  'python3 /vllm-workspace/examples/disaggregated/mooncake_connector/mooncake_connector_proxy.py \
   --host 0.0.0.0 --port 8000 \
   --prefill http://<4卡节点私网IP>:8100 8998 \
   --decode http://<4卡节点私网IP>:8200 \
   --decode http://<2卡节点私网IP>:8200 \
   > /data/logs/vllm-mc-proxy.log 2>&1'
```

**c32 对照**（两侧均 MTP3、同口径）：

| 指标 | 1P:1D（4 GPU） | 1P:2D（6 GPU） | 变化 |
|---|---:|---:|---:|
| 请求数 / 失败 | 1,659 / 0 | 2,098 / 0 | +26.5% |
| 输出吞吐 | 1,441.16 tok/s | **1,869.47 tok/s** | **+29.7%** |
| 输入吞吐 | 221,771.37 tok/s | 275,820.30 tok/s | +24.4% |
| TPOT P50 | 17.14 ms | 11.56 ms | **−32.6%** |
| TTFT P50 | 531.0 ms | 900.8 ms | +69.7% |
| TTFT P90 | 5,015.2 ms | 6,704.0 ms | +33.7% |
| 输入 / 输出 tokens | 206.23M / 1.34M | 255.47M / 1.73M | +23.9% / +29.2% |

Decode #2 侧的负载明显减轻：KV 占用峰值从 71.61% 降到 42.61%，running 均值从 16.18 降到 6.58，waiting 均值从 6.43 降到 3.28。代价是 TTFT 上升（P 要同时服务两个 D），以及 Decode #2 的缓存命中率从 91.9% 降到 88.9%。

**观测局限**：P 与 Decode #1 同机时，DCGM 只能采到整机 4 张卡的聚合值，无法区分两者各自的 tensor/DRAM 活跃度；上表中 Prefill 与 Decode 的硬件指标不可分开引用。

Decode #2 在另一台机器上，可以单独归因。下表取自 c32 的复测轮（`max-num-batched-tokens` 为默认值），对照的是 1P:1D 下 4 GPU 的 Decode：

| Decode 侧指标 | 1P:1D（4 GPU） | 1P:2D 的 Decode #2 | 变化 |
|---|---:|---:|---:|
| running 均值 | 16.18 | 7.01 | −56.7% |
| KV 占用峰值 | 71.61% | 54.88% | −16.7 个百分点 |
| tensor active P95 | 20.0% | 20.15% | 持平 |
| DRAM active P95 | 66.5% | 67.58% | 持平 |
| 功耗 / 上限（均值） | 69.9% | 63.8% | −6.1 个百分点 |

running 均值可以作为负载分配的交叉验证：同一轮里 Decode #1 的 running 均值是 8.68，两个 Decode 合计 15.69，与 1P:1D 下单个 Decode 的 16.18 接近。功耗均值受采集窗口里空闲时段占比的影响，两轮的窗口不同，这一行仅供参考。

**负载减半，但 Decode 的 DRAM 活跃度没有下降。** Decode 每一步都要把全部权重读一遍，这部分带宽与 batch 大小无关；batch 变小只是让每个 token 摊到更多的权重读取。所以再加 Decode 副本时，每个副本的单位 token 成本会上升，1P:2D 的 +29.7% 吞吐是用了 +50% 的 GPU 换来的，不是线性扩展。P95 类指标（tensor、DRAM 活跃度、KV 占用峰值）取的是高位的样本，受空闲时段影响小，持平的结论以这几行为依据。

#### 启动脚本的 GPU 绑定修复

同机混部时发现 `--gpus '"device=2,3"'` 实际不生效：容器带 `--privileged`，会挂载宿主机全部 `/dev/nvidia*`，容器内 `nvidia-smi` 仍能看到 4 张卡，vLLM 默认从 0 号开始选卡，于是 Decode #1 启动在已被 Prefill 占用的 GPU 0,1 上并 OOM：

```text
torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 256.00 MiB.
GPU 1 has a total capacity of 71.13 GiB of which 190.94 MiB is free.
Including non-PyTorch memory, this process has 6.43 GiB memory in use.
```

`docker inspect` 显示 `DeviceRequests` 确实是 `["2","3"]`，但容器内 `CUDA_VISIBLE_DEVICES` 为空、`/dev/nvidia0`~`/dev/nvidia3` 全部存在。脚本已改为从 `GPUS` 解析设备号并显式注入 `-e CUDA_VISIBLE_DEVICES`，修复后容器内 `CUDA_VISIBLE_DEVICES=2,3`，不再 OOM。

### P 侧 max-num-batched-tokens 对照：8192 对 16384

P 侧有请求排队（c32 下 waiting 均值 3.66、`request_queue_time` 均值 1.64 秒）而 GPU 大部分时间空闲，怀疑是每步 token 预算 `--max-num-batched-tokens` 卡住了准入。P 的启动命令没有显式传这个参数，日志确认实际生效值是 vLLM 默认的 **8192**。

按平均输入 121,772 tokens、缓存命中 93% 估算，每个请求需要实际计算的新 tokens 约为 8,900，略高于 8192，也就是每个请求要跑两步才能完成 prefill。当时的假设是：把预算翻倍到 16384，单个请求一步完成，prefill 耗时可以减半。

**实测结果不支持这个假设。** 两轮均为 1P:2D、c32、两侧 MTP3，仅 P 的该参数不同：

| 指标 | 8192（默认） | 16384 | 变化 |
|---|---:|---:|---:|
| 请求数 / 失败 | 2,104 / 1 | 2,053 / 0 | — |
| 输出吞吐 | 1,863.90 tok/s | 1,837.54 tok/s | −1.4% |
| 输入吞吐 | 275,026 tok/s | 264,516 tok/s | −3.8% |
| TTFT P50 | 780.9 ms | 706.0 ms | −9.6% |
| TTFT P90 | 6,820.8 ms | 6,928.4 ms | +1.6% |
| TTFT P95 | 9,575.9 ms | 11,241.0 ms | +17.4% |
| TPOT P50 | 11.48 ms | 11.40 ms | 持平 |
| P 侧 running 均值 | 0.76 | 1.10 | +43.9% |
| P 侧 waiting 均值 | 3.66 | 3.27 | −10.8% |
| P 侧 queue_time 均值 | 1.644 s | 1.375 s | −16.3% |
| P 侧 prefill_time 均值 | 0.547 s | 0.778 s | **+42.1%** |
| P 侧排队 + 计算 | 2.191 s | 2.153 s | −1.7% |
| P 侧 KV 占用 均值 / 峰值 | 2.82% / 22.57% | 4.30% / 40.46% | 均值翻倍 |
| Mooncake 单次传输均值 | 27.3 ms | 35.9 ms | +31.7% |
| P 侧 KV 池 | 10,528,187 | 10,154,418 | −3.6% |

**为什么假设错了**：prefill 的耗时由需要计算的 token 数决定，不由步数决定。一个请求分两步（8,192 + 708）和一步（8,900）的计算量相同，预算翻倍只省下一次调度开销。实测 prefill_time 反而增加 42%，因为一步里装进了更多 token；排队时间相应减少，两者相加几乎不变（2.19 秒对 2.15 秒）。请求在 P 侧的总停留时间没有变化，端到端 TTFT 也就没有可信的改善：P50 的 −9.6% 小于同一配置两轮之间的波动（−13.3%），P95 反而变差。

**副作用**：每步处理的 token 翻倍，激活显存峰值上升，P 的 KV 池缩小 3.6%（同一配置多次启动之间该值本身也有约 0.5% 的波动，远小于这个差异）；驻留在 P 侧的 KV 占用均值翻倍。

**结论：保留默认的 8192，不采用 16384，也不再往上测 32768。** P 侧的排队不是被这个参数限制住的，调整它只是在排队和计算之间挪动时间。P 侧真正的限制还需另外定位（例如 D 侧拉取 KV 的速度，或 `--max-num-partial-prefills` 对分块推进的限制），本轮未验证。

**一次未复现的崩溃**：16384 的第一轮在 profiling 开始约 9.5 分钟后，Decode #1 报 `CUDA error: an illegal memory access was encountered`，EngineCore 退出、容器停止。栈落在输出拷贝的同步点上，日志注明 kernel 错误是异步上报的，无法定位到具体 kernel；崩溃前无 OOM 或 KV 占满的预警。随后请求在 P 侧堆积，KV 租约到期释放，83 个请求的响应流中断，该轮在 445 秒处中止。重启 Decode #1 后原样重跑一轮完整通过（926 秒、0 失败），Decode #2 两轮均正常。一轮崩溃加一轮通过，无法判断它与 16384 有关，还是与 Decode #1 同机回环传输有关，这里只记录现象。崩溃日志保存在节点的 `/data/logs/vllm-mtp3-d1-tp2-crash-bt16384-r1.log`。

**对照时要注意的观测口径**：

- 端到端指标在同一配置的两轮之间就有波动，上例中 TTFT P50 相差 13.3%，小于这个幅度的差异不能当作参数效果。
- 均值类的采样指标（running、KV 占用、功耗）取决于采集器运行了多久。采集器若在 profiling 结束后才停止，多出来的空闲时段会把均值拉低。上表 16384 那一轮的采集器多运行了数分钟，Decode 侧的均值和功耗因此偏低，没有放进表里。
- 8192 那一轮 P 侧的请求耗时直方图只覆盖了 2,104 个请求中的 1,571 个，16384 那一轮覆盖了 2,056 个。

启动脚本通过 `MAX_BATCHED_TOKENS` 传入该参数，留空则使用默认值：

```bash
MAX_BATCHED_TOKENS=16384 MTP=3 TP=2 GPUS='"device=0,1"' \
  bash start_vllm_pd_nvfp4_mooncake.sh prefill
```

### P 侧排队的定位（c32，默认参数）

对上面 8192 那一轮的数据逐请求核对，先排除两个方向：

| 观测 | 结果 |
|---|---|
| P 侧首字时间的构成 | 排队累计 2,583 秒，prefill 计算累计 860 秒，排队占 74.7% |
| 有请求排队时 P 的状态 | 71 条采样里，「有排队但 P 没有在处理任何请求」为 0 条，说明不是准入被卡住 |
| KV 传输 | 单次传输均值约 30 毫秒，最慢不超过 0.5 秒 |
| 首字超过 10 秒的请求 | 88 个，占全部首字时间的 28% |

长尾与巨型首轮请求在时间上对应：88 个里有 60 个出现在某个输入不少于 15 万 tokens 的首轮请求发出后 60 秒内，占长尾时间的 77%。

| 巨型首轮请求发出时刻（UTC） | 输入 tokens | 其后 60 秒内首字超过 10 秒的请求数 | 占全部首字时间 |
|---|---:|---:|---:|
| 14:32:38 | 435,380 | 30 | 14.9% |
| 14:37:37 | 172,236 | 13 | 3.0% |
| 14:37:07 | 199,723 | 11 | 2.4% |
| 14:31:33 | 272,307 | 5 | 1.2% |

P 的日志与这张表吻合：14:32:47 到 14:34:07 期间，P 的在处理请求数一直是 1，排队数在 12 到 26 之间。

**单独测量巨型请求**：并发 1，经 proxy 发送，每轮换新的随机内容，发之前确认 P 上没有请求。三轮冷请求之后把第三轮的内容原样重发一次。

| 请求 | 输入 tokens | 首字时间 |
|---|---:|---:|
| 冷请求 1 | 436,116 | 22.20 s |
| 冷请求 2 | 435,903 | 22.20 s |
| 冷请求 3 | 435,623 | 22.17 s |
| 冷请求 3 原样重发 | 435,623 | 0.70 s |

P 的日志确认三轮测量期间只处理这一个请求、没有排队、前缀命中率为 0。由这组数得到三条结论：

- **巨型冷请求的首字时间下限是 22.2 秒，其中约 21.5 秒是计算**，折合 Prefill 速度约每秒 2.0 万 tokens。同一规模的请求在 c32 下是 30.7 秒，多出的 8.5 秒来自负载下的等待。
- **0.70 秒是前缀全部命中时的下限**，包含分词、前缀匹配、KV 传输和 Decode 的第一步。c32 下后续轮次请求的首字中位数是 0.71 秒，已经贴着这个下限。
- **调度手段只能缩短被巨型请求挡住的其他请求的等待，缩短不了巨型请求自身的 22 秒**，后者由 Prefill 的计算速度决定。按上面的时间对应关系估算，调度能改善的部分约占全部首字时间的两成，落在 P90 及以上。

尚未确认的部分：

- 巨型请求与其后的长尾是时间上的对应，还不是因果证明。
- 88 个长尾请求里有 28 个（占全部首字时间 6%）归不到这个原因上。
- 巨型请求的 21.5 秒计算花在哪里，见下一节的 GPU 指标；其中卡间同步占多少还没有确定。

读这组数据时有两个口径容易读错：

- 正式压测的第一个请求比日志里 `AIPerf System is PROFILING` 那一行晚约 4 分钟。按日志时间截取采样会混入预热阶段，应按请求记录里的 `benchmark_phase` 过滤。
- 日志里的 `Avg prompt tput` 把一个请求的全部 prompt tokens 计入它完成时所在的 10 秒窗口，不能当作瞬时计算速率。

### 巨型请求处理期间 P 的 GPU 指标

测量方法：临时起一个每秒采集一次的 dcgm-exporter（在常驻实例的参数上加 `--address :9401 --collect-interval 1000`），用并发 1 发三个约 43.6 万 tokens 的冷请求，取每个请求发出 1.5 秒后到首字前 0.5 秒之间的样本。Decode #1 所在的两张卡在同一时段的各项指标为 0，说明读到的是 P 自己的情况。两张 Prefill 卡的数值一致，下表是一张卡的数值。

| 指标 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 对应的 DCGM 指标 |
|---|---|---|---|---|
| 首字时间 | 22.16 s | 22.29 s | 22.29 s | 客户端测得 |
| GPU 有任务在执行的时间占比 | 0.995 | 0.999 | 0.999 | `DCGM_FI_PROF_GR_ENGINE_ACTIVE` |
| 张量计算单元活跃的时间占比 | 0.278 | 0.278 | 0.278 | `DCGM_FI_PROF_PIPE_TENSOR_ACTIVE` |
| 处理器核心活跃的时间占比 | 0.741 | 0.742 | 0.742 | `DCGM_FI_PROF_SM_ACTIVE` |
| 处理器核心的占用率 | 0.237 | 0.237 | 0.237 | `DCGM_FI_PROF_SM_OCCUPANCY` |
| 显存带宽活跃的时间占比 | 0.428 | 0.427 | 0.425 | `DCGM_FI_PROF_DRAM_ACTIVE` |
| 功耗（上限 350 W） | 300 W | 306 W | 310 W | `DCGM_FI_DEV_POWER_USAGE` |
| 时钟频率 | 2,497 MHz | 2,490 MHz | 2,482 MHz | `DCGM_FI_DEV_SM_CLOCK` |
| 触发功耗限频或温度限频的时间占比 | 0 | 0 | 0 | `DCGM_FI_DEV_POWER_VIOLATION`、`DCGM_FI_DEV_THERMAL_VIOLATION` |

`nvidia-smi` 读到的利用率为 100%，限频原因为空，与上表一致。请求发出后 1 秒内各项指标就升到表中的水平，直到首字前一直稳定，没有中间停顿。

由此得到的结论：

- **两张卡没有空闲，但时间主要没有花在矩阵乘法上。** GPU 一直在执行任务，张量计算单元活跃的时间只占约 28%。
- **可以排除三类原因：** 矩阵算力用满、功耗或温度限频、显存带宽用满。
- **还不能确定的部分：** 不做矩阵乘法的那部分时间里，多少是注意力、归一化、专家路由这些必要计算，多少是两张卡之间的数据同步。现有指标里没有卡间通信量，这两种分不开。
- **对「给 Prefill 加卡」的影响：** 加卡加快的主要是矩阵乘法，而这部分只占约 28% 的时间，所以加速幅度很可能明显低于卡数的增幅。这一点是推断，需要对照测试验证。

dcgm-exporter 没有设置采集间隔时默认每 30 秒采一次，一个 22 秒的请求可能完全落在两次采样之间：同样的三个请求，常驻实例在第一轮里读到的张量计算占比是 0。给单个请求做归因时要临时起一个高频采集的实例，测完删除。

原始采样保存在节点的 `/data/logs/heavy_gpu_metrics.jsonl`，测量脚本是 `/root/collect_heavy_gpu.py`。

## PD 与聚合模式 c16 对照

三组均使用官方 SGLang 镜像、TP1、非 MTP、相同模型权重、`MAX_CONTEXT=600000`（338/393 traces）、c16、配置 900 秒 profiling、warmup=1/lane，warmup 35 条记录排除。BF16/FP8 PD 两组仅 KV dtype 不同。聚合组为单张 GPU，PD 组为两张 GPU；这是资源上限对 PD 更有利的对照，不是相同 GPU 总量的横向扩容测试。

| 指标 | 聚合 FP4（1 GPU） | PD BF16（2 GPU） | PD FP8（2 GPU） |
|---|---:|---:|---:|
| 正式窗口请求数 / 失败 | 211 / 0 | 26 / 0 | 76 / 0 |
| TTFT P50 | 0.62 s | 226.28 s | 208.98 s |
| TTFT P90 | 43.08 s | 386.39 s | 259.99 s |
| TTFT P99 | 89.44 s | 588.95 s | 272.13 s |
| TPOT P50 | 14.94 ms | 7.50 ms | 7.41 ms |
| 单请求 TPS（1000 ÷ TPOT P50） | 66.9 tok/s | 133.3 tok/s | 134.9 tok/s |
| 聚合输出吞吐 | 139.78 tok/s | 16.95 tok/s | 50.08 tok/s |
| 聚合输入吞吐 | 24,367.87 tok/s | 4,151.94 tok/s | 10,639.71 tok/s |
| 实际缓存命中率 | 61.36% | 8.37% | 36.93% |
| 输入 / 输出 tokens | 22,347,507 / 128,187 | 3,702,404 / 15,117 | 9,874,523 / 46,476 |

原始数据：[聚合 artifacts](results/sglang-aggregated-c16-artifacts.tar.gz)、[聚合 summary](results/sglang-aggregated-c16-summary.json)、[BF16 PD artifacts](results/pd-mooncake-rdma-c16-artifacts.tar.gz)、[BF16 PD summary](results/pd-mooncake-rdma-c16-summary.json)、[FP8 PD artifacts](results/pd-fp8-rdma-c16-artifacts.tar.gz)、[FP8 PD summary](results/pd-fp8-rdma-c16-summary.json)。

**结论：当前官方 Day-0 镜像的默认 BF16 1P1D 不适合这批长上下文、多轮、强前缀复用 traces。** 显式 FP8 使 KV 容量提升到 1,239,744 tokens，输出吞吐较 BF16 提升至 2.96 倍，TTFT P90/P99 和缓存命中也明显改善；但 FP8 输出吞吐仍仅为单 GPU 聚合的约 35.8%，Decode running requests 中位数仍为 1。**这不能外推为 PD 架构本身无收益**：容量是已证实的重要因素，但剩余预分配/传输与缓存损失仍需继续拆分。

聚合 c16 也不满足对外 TTFT P90/P99 目标，因此不能标为推荐生产点；同一 SGLang 环境的 c8/c12 仍需补测。此前 vLLM 单卡数据使用不同运行时和未过滤数据集，只作历史参考，不与本表直接计算提升比例。

NIXL 对照在同一镜像和主机上启动失败：UCX 只枚举 `eth0/eth1/lo` 的 TCP transport，`erdma_0:1` 不可用，`createBackend` 返回 `NIXL_ERR_BACKEND`。因此 NIXL 本轮记为“当前环境不可用”，没有 RDMA 性能结果；这不等于 NIXL 在所有 eRDMA/模型组合上都不可用。聚合启动脚本为 [start_sglang_aggregated.sh](scripts/start_sglang_aggregated.sh)。

## 可观测数据：瓶颈究竟在哪里

### 1. 同一请求对照：decode 有收益，但被首字阶段抵消

PD 的 26 个正式请求全部能按 `source_trace_id + outer/inner index + turn_index` 在聚合组找到相同请求，两组输入总量均约 370 万 tokens，排除了“PD 恰好抽到更长请求”的解释。

| 同 26 个请求的中位数 | Mooncake PD | 聚合 |
|---|---:|---:|
| TTFT | 225.98 s | 2.27 s |
| Decode duration | 2.11 s | 17.82 s |
| 请求总耗时 | 226.53 s | 21.46 s |
| 缓存读取 tokens | 0 | 30,080 |

逐请求累计（不等同于并发墙钟时间）：decode 从聚合的 1,325.08 s 降至 PD 的 117.41 s，节省约 1,207.67 s；但 TTFT 从 381.58 s 增至 6,052.33 s，增加约 5,670.75 s。**PD 的 decode 优化真实存在，只是跨机首字阶段的代价大得多。** 两组输出 token 总量也完全相同（15,117），原始计算见 [同请求对照数据](results/pd-bottleneck-same-requests.json)。

### 2. 更底层：PD 自动失去 FP4 KV，容量只剩约 29%

启动日志给出了决定性差异：

| 配置 | 聚合 | Mooncake PD |
|---|---|---|
| 自动解析后的 KV dtype | `torch.float4_e2m1fn_x2` | `torch.bfloat16` |
| KV 池 token 容量 | 2,153,280 | 629,376 |
| 相对容量 | 100% | 29.23% |

当前官方镜像的 `arg_groups/model_overrides/qwen4_exp.py` 将 `cfg.disaggregation_mode != "null"` 放进 `fp4_kv_unsupported_features`。因此相同 `kv_cache_dtype=auto` 在聚合模式启用 FP4，在 PD 模式却不启用；显式指定 `fp4_e4m3_block16` 还会报错：`PD disaggregation or host KV tiers yet` 不支持。这是当前 Day-0 实现限制，不是 Mooncake 独有，也不能靠换 NIXL 自动解决。

**2026-12-07 已做显式启动实测，不只是源码推断。** P、D 均设置 `KV_CACHE_DTYPE=fp4_e4m3_block16` 后，在权重加载前以 Exit 1 退出，错误均为：`--kv-cache-dtype fp4_e4m3_block16 does not support prefill context parallelism, --enable-nvidia-megakernel, PD disaggregation or host KV tiers yet`。因此当前镜像没有可继续测量的 FP4 PD 服务。结果见 [pd-fp4-compatibility.json](results/pd-fp4-compatibility.json)。同次日志还直接出现 `Radix cache is disabled for decode server`，这是当前多轮缓存表现需要单独修正和验证的配置因素。

**FP8 KV 则已实测可用。** 显式设置 `KV_CACHE_DTYPE=fp8_e4m3` 后，P/D 均成功分配 `torch.float8_e4m3fn` KV cache，容量均为 1,239,744 tokens，约为 BF16 PD 的 1.97 倍、聚合 FP4 的 57.6%。两端 health、router readiness 均通过，真实请求返回 `OK`，Decode 日志出现 `RDMA ready ACK`。这证明当前镜像支持 FP8 KV 的 PD 连通路径，但长上下文性能和输出 parity 仍需分别验证。记录见 [pd-fp8-compatibility.json](results/pd-fp8-compatibility.json)。

### 3. Decode 不是算不动，而是 running batch 起不来

正式窗口的 scheduler 日志汇总见 [pd-bottleneck-scheduler-summary.json](results/pd-bottleneck-scheduler-summary.json)，解析脚本见 [analyze_pd_bottleneck.py](scripts/analyze_pd_bottleneck.py)。

| 正式窗口指标 | PD BF16 Decode | PD FP8 Decode | 聚合 Decode |
|---|---:|---:|---:|
| running requests 中位数 / 最大值 | **1 / 2** | **1 / 3** | 4 / 18 |
| full-token usage 中位数 / P90 | 79% / 94% | 87% / 98% | 25% / 96% |
| preallocated requests 中位数 | 17 | 10 | 不适用 |
| transfer requests 中位数 | 3 | 6 | 不适用 |
| queue requests 中位数 | 0 | 0 | 0 |

FP8 的 scheduler 数据见 [pd-fp8-scheduler-summary.json](results/pd-fp8-scheduler-summary.json)。容量提升后，preallocated requests 中位数从 17 降到 10、并发 transfer 从 3 增到 6，但 running requests 中位数仍为 1，说明剩余瓶颈不能只靠继续压缩 KV 来解释。

Prefill 侧 `#bootstrap-req` 中位数为 16，说明大量请求在等待 Decode 接收；Decode 的 `queue=0` 并不代表没有排队，请求实际停在 preallocation/transfer 路径。Prefill 输入吞吐中位数约 17.5k tokens/s，与聚合的 17.1k 接近，不能把现象主要归因于“Prefill GPU 算得慢”。

**默认 auto 路径的因果链：PD 下 FP4 不可用 → 自动退到 BF16、KV 容量缩至约 29% → 长上下文预分配/占用高、Decode running batch 仅 1～2 → P 侧 bootstrap 积压和长 TTFT → 多轮缓存复用进一步下降。** 显式 FP8 把容量提升到 BF16 的约 1.97 倍，并显著改善同一负载结果，验证了容量是重要因素；但 running batch 仍低，说明传输/预分配与 Decode cache 仍是独立待解问题。

### 4. 仍缺少的证据与下一步公平实验

- 本轮 SGLang 对照未启用 Mooncake `MC_TE_METRIC`，也没有 DCGM 的 `PROF_PIPE_TENSOR_ACTIVE / PROF_DRAM_ACTIVE`，所以不能可靠给出“传输耗时占 TTFT 多少”或“GPU 算力/带宽是否饱和”。后续 vLLM Mooncake 已开启传输指标；共用 AgentX 现可采集 `mooncake_xfer_time_seconds` 等逐次传输直方图，完整算力/带宽归因仍需 DCGM。
- 最关键的补充对照是：聚合模式显式使用 **FP8 KV**，使其与当前 PD 的 dtype 和容量一致，再跑同一 traces。BF16 聚合可作为补充，但 FP8 聚合能直接延续本轮有效配置。这才能回答“排除 dtype/容量差异后，PD 本身是否仍有收益”。
- 第二个实验才是开启传输指标与 DCGM，按请求拆分 queue、prefill、state transfer、decode；并单独验证 Decode cache 配置，而不是预设某个参数能修复。

## 排障沉淀：这次实际踩过的坑

历史 pip/NIXL 失败脚本已清理；本节保留错误现象、根因和有效处理方式，当前部署与复现以本文保留的官方镜像和 Mooncake 入口为准。

| 现象 | 根因 | 正确处理与验证 | 不应做什么 |
|---|---|---|---|
| 境内拉 vLLM 镜像长期不动，提升带宽无效 | 镜像 blob 通道问题，不是模型下载或 ECS 带宽瓶颈 | 分离测试镜像、模型源与网络；本次在海外节点成功拉取 SGLang 官方镜像 | 不要继续盲目扩公网带宽 |
| nightly kernel 报 `cudaErrorUnsupportedPtxVersion` | 驱动 580 不支持预编译 kernel 的 CUDA 工具链 | 升级到实测 595.112.07 并重启，再跑 GPU/kernel smoke | 不要误判为模型权重损坏 |
| SGLang 报 `--reasoning-parser: invalid choice: qwen4` | 原生 PyPI 1.0.0 的 parser 集合与 Cookbook 环境不一致 | 使用官方 Day-0 镜像及 Cookbook 的 `auto` parser | 不要继续在旧环境猜 parser 名称 |
| Transformers 报不识别 `qwen4_moe` | 配置注册与版本/加载路径不匹配 | 官方 Day-0 环境包含配套配置适配；vLLM 能跑不代表 Transformers AutoConfig 也能跑 | 不要仅凭“SGLang 支持 Qwen4”就认为任意 SGLang 版本都可用 |
| 升级 Transformers 后出现依赖冲突 | SGLang 1.0.0 精确锁定 Transformers 5.19.0；单独升级不是完整修复 | 本次 5.22.2 仍不识别，5.26.0 虽能返回 `Qwen4MoeConfig`，但引入 SGLang 依赖冲突，且不等于模型配置已完整适配 | 不要把“AutoConfig 成功”当作服务一定能启动 |
| 手工加 `Qwen4ExpForConditionalGeneration` 别名后报缺少 `layers_block_type` | 别名只绕过架构注册表，没有把 Qwen4Moe 配置规范化为 Qwen4-Exp 配置 | 使用官方 Day-0 配置适配；相关实现见 SGLang PR #55674 | 不要恢复 `--json-model-override-args` 手工别名 |
| 原生 SGLang 报 FP8 QSA indexer 只支持 SM90/SM100 | 该版本 guard 未覆盖当前 Cookbook 的 SM120 路径 | 在官方 Day-0 镜像中保留 Cookbook 推荐参数 | 不要把 stock 版本限制泛化成“SM120 永远不支持” |
| 有 erdma 内核模块但 `ibv_devices` 为空 | 未显式挂 ERI；软件栈存在不等于设备存在 | 创建 HighPerformance 辅助 ERI、无索引挂载、配置 eth1，再复查 ACTIVE | 不要直接判定云规格不支持 RDMA |
| 修改主网卡模式返回成功，但模式不变 | 该修改路径在本环境为假成功 | 用 `DescribeNetworkInterfaces` 复核，改走辅助 ERI 路径 | 不要以 API RequestId 作为验收 |
| NIXL 只看到 TCP，即使系统已有 `erdma_0` | pip 包 bundled libibverbs 与宿主 eRDMA provider 不匹配 | 实验性链接只能用于定位 provider 问题，成功枚举设备不等于 KV 传输成功 | 不要把 lab 软链当生产修复 |
| `ibv_reg_dmabuf_mr` 对约 25GB CUDA 区域返回 `Invalid argument` | 当前 eRDMA/NIXL 的 GPU MR 注册路径不兼容 | 当前改用 Mooncake host-staged RDMA；直接 GPU MR 不作为本方案已支持能力 | 不要把“GPU 支持 GDR”当作端到端 GDR 可用 |
| vLLM 改 `kv_buffer_device=cpu` 后报 `NIXL host staging does not preserve CSA-linear shared tensors` | Qwen4 hybrid 共享张量不能按该 NIXL host-staging 路径迁移 | 不再采用该 vLLM 路径；切换 SGLang + Mooncake host-only | 不要把 GPU 失败后的任何 CPU buffer 都视为等价降级 |
| vLLM TCP 下短请求成功，但 AgentX 卡住并 `ProfileAborted` | 短请求连通不能证明长上下文、缓存与传输路径正确；一根 warmup 请求曾阻塞约 1984 秒 | 分层验收：短请求→多轮缓存→parity→真实 traces；失败后查服务日志，不只重跑压测 | 不要用一次 `OK` 或一次 cache HIT 宣称 PD 性能验证完成 |
| 多轮请求每轮都全量 prefill | 代理无会话状态，或没有传递会话 ID | 使用 `session_aware` 和 `x-smg-routing-key`，再做第二轮 cached-token 验证 | 不要换成无状态轮询后继续比较命中率 |
| 压测报告缓存命中恒为 0 | 客户端未获得可靠 cached-token 统计 | 服务端开启 cache report；vLLM 基线使用 Prometheus 增量，SGLang 使用响应 usage | 不要在指标不可用时把 0% 当真实命中率 |
| 把 PD 直接加上 MTP 后结果异常 | speculative state 迁移引入额外变量 | 先通过非 MTP 的 PD parity，再单独开启 MTP 做 A/B | 不要把单机 MTP 成功当作 PD MTP 成功 |
| 新节点 Mooncake 注册报 `ret=-202` / `Operation not supported` | NVIDIA 驱动已安装，但 `nvidia_peermem` 未加载；host-only 也会注册 DMA-BUF 区域 | 启动 P/D 前执行 `modprobe nvidia_peermem`，确认 113 个区域注册成功 | 不要误判为 ERI 不兼容，也不要退回 TCP |
| profiling 中途实例消失、结果丢失 | 按量实例的自动释放时间在长压测中生效 | 长测使用 `QWEN4_PD_RELEASE_HOURS=0`；结束后由用户确认释放，未完成不得自动释放 | 不要把中断前的日志当作完整性能结果 |
| 长请求出现 Mooncake `batch_transfer_sync returned -1` | Mooncake 同步传输默认只等 30 秒，大 hybrid state 未传完 | 用 `MC_TRANSFER_TIMEOUT` 匹配数据规模，同时记录实际传输与排队成本 | 延长等待不等于提升带宽，也不得删除慢请求美化结果 |
| router 报 `504 upstream timed out` | router 上游首包默认超时为 300 秒 | 用 `--request-timeout-secs` 等参数覆盖测试窗口，等待仍计入 TTFT | 不要把客户端取消误判为 P/D 进程死亡 |
| 日志报 `KVPoll.Bootstrapping` 超时 | SGLang PD bootstrap/waiting 默认各 300 秒 | 设置 `SGLANG_DISAGGREGATION_BOOTSTRAP_TIMEOUT` 和 `SGLANG_DISAGGREGATION_WAITING_TIMEOUT` | 只改 router 超时不能覆盖这一层 |
| AgentX warmup 报 `no_prefill_workers_available` | P/D 容器重建后 router 未同步重启，保留旧 worker 状态 | 每次重建 P/D 都重启 router，并用真实请求验收后再压测 | 不要把 `/readiness` 单独当作 worker 可转发证明 |
| 输入 64 万/69 万 tokens 被服务拒绝 | 配置为 1M 上下文，但当前 KV 池实际只支持约 62.9 万 tokens | AgentX 显式设置 `MAX_CONTEXT=600000` 留输出余量；本子集为 338/393 traces | 不要开启 auto-truncate 后把截断请求算完整成功 |

### 代码中的对应注释

- [start_sglang_pd_official.sh](scripts/start_sglang_pd_official.sh)：官方镜像不可替换为 stock 1.0.0、MTP 暂缓、RDMA 环境变量的作用与验收证据、Docker RDMA 权限、cache report 的真实含义。
- [start_pd_router.sh](scripts/start_pd_router.sh)：会话亲和、AgentX 会话头、model-id 与 served-model-name 的一致性，以及三层超时的验收边界。
- [start_sglang_aggregated.sh](scripts/start_sglang_aggregated.sh)：非 PD 对照必须保持镜像、模型参数和非 MTP 口径一致。
- [run_agentx.sh](../agentx/run_agentx.sh)：AgentX 的 Python 版本约束、按服务容量过滤 traces，以及禁止自动截断后冒充完整成功。

## 上线前验收清单

- [x] 两节点权重完整性和 GPU/驱动 smoke
- [x] ERI 枚举、ACTIVE 状态与原始 RDMA 带宽
- [x] P/D health、PD warmup、router readiness
- [x] 简单请求返回 `OK`
- [x] Mooncake 启动日志和真实请求确认 RDMA
- [x] 同一会话第二轮 `cached_tokens > 0`，并确认没有异常全量重算（8,128 cached tokens，复用比例 99.27%）
- [ ] 不同会话隔离测试，防止会话头复用导致上下文串用
- [ ] PD 与聚合模式的同输入、同采样参数输出 parity；至少覆盖长上下文和 hybrid state
- [x] AgentX c16 真实 traces：TTFT P50/P90/P99、TPS、输出吞吐、缓存命中率、失败数
- [x] 非 PD 单 GPU 聚合对照（已证当前 PD 配置无收益，但不是等量 GPU 扩容测试）
- [ ] 两张 GPU 总量的双聚合副本对照（量化线性扩容，不影响当前 PD 的否定结论）
- [ ] 非 MTP 通过后再开 MTP，重做正确性、接受长度和性能测试
- [ ] 故障测试：P/D 单节点退出、传输中断、请求超时后的恢复行为

## P:D 比例与扩容判据

当前只承诺 **1P:1D 已完成功能连通**，不根据“35B 模型”直接推导固定比例。实际比例由输入长度、输出长度、缓存命中率、P/D 的队列与利用率决定。

| 观测 | 判断 | 下一步 |
|---|---|---|
| P 的 queue/TTFT 持续升高，D 输出仍有余量 | Prefill 不足 | 做 2P:1D 对照，确认 P 扩容后 TTFT 改善且 D 不成为新瓶颈 |
| D 的运行批次和 TPOT 持续升高，P 等待或利用率偏低 | Decode 不足 | 做 1P:2D 对照，观察聚合输出吞吐与 TTFT 尾延迟 |
| P、D 同时持续高负载 | 整体容量不足 | 按相同比例扩容，而不是只加某一角色 |
| 缓存命中率显著变化 | 新 prefill 需求改变 | 重新测 P/D 比例；高命中通常减少 P 工作量，但不能直接换算成固定比例 |

扩容实验必须保持同镜像、同 TP、同输入数据和统计窗口，并同时报告总吞吐与尾延迟。只提升总 tok/s、却使 TTFT P90/P99 超标的配置不构成生产收益。

## 已知限制

1. SGLang 是 host-staged RDMA，不是零拷贝 GPUDirect；额外 staging 开销需要实测。vLLM Mooncake 的 GPU buffer 路线已通过请求验证，但 NIXL GPU MR 在当前环境仍失败。
2. 原始 `ib_write_bw` 带宽高度依赖 QP 数和消息大小；它不能直接当 KV 有效带宽，也不能跨不同测试参数直接比较。
3. 简单请求只覆盖短上下文，不覆盖 1M 上下文和完整 hybrid state 的压力迁移。
4. 官方 Day-0 环境属于快速支持路径；升级镜像 tag 前必须重新跑本手册的验收清单。
5. 单机 MTP 官方命令不能直接视为 PD 已验证配置。单机参考命令见 [SGLang Cookbook](https://docs.sglang.io/cookbook/autoregressive/Qwen/Qwen4-35B-A3B)，PD 中开启前需另行验证。

## 参考资料

- [SGLang Qwen4-35B-A3B Cookbook](https://docs.sglang.io/cookbook/autoregressive/Qwen/Qwen4-35B-A3B#hw=rtxpro6000&variant=35b-a3b&quant=fp8&strategy=mtp)
- [SGLang Day-0 支持与镜像环境实例](https://github.com/sgl-project/sglang/issues/55490)
- [SGLang qwen4/qwen4_moe 配置适配 PR #55674](https://github.com/sgl-project/sglang/pull/55674)
- [阿里云：在 GPU 实例上启用 eRDMA](https://help.aliyun.com/zh/ecs/user-guide/on-the-gpu-instance-configuration-erdma)
- [Mooncake Transfer Engine Python API：`MC_TRANSFER_TIMEOUT` 默认 30 秒](https://kvcache-ai.github.io/Mooncake/api-reference/python/transfer-engine.html)
- [单机基线、真实 traces 与调优结论](../single-node/README.md)
- [共用 AgentX 与可观测采集](../agentx/README.md)

## Changelog

| 日期 | 变更内容 |
|---|---|
| 2026-12-08 | 新增 P 侧排队的逐请求定位、巨型冷请求的单请求测量，以及处理期间的 Prefill 侧 GPU 指标：排队来自巨型首轮请求独占 Prefill，已排除准入、KV 传输、矩阵算力用满、限频与显存带宽用满；记录三个读取口径（压测起始时刻、日志吞吐字段、采集器默认间隔） |
| 2026-12-07 | 新增 P 侧 `max-num-batched-tokens` 两档对照，结论为保留默认值；记录 Decode #1 一次未复现的 CUDA 崩溃现象，以及同配置轮次波动与采集窗口对均值的影响 |
| 2026-12-07 | 新增 1P:2D 同机混部实测与 Decode #2 硬件归因；修复启动脚本在 `--privileged` 下 GPU 绑定失效的问题，并补全 Decode 节点 dcgm-exporter 缺失的指标文件挂载 |
| 2026-12-07 | 新增已验证的 1P1D 官方镜像部署流程、eRDMA 开通步骤、分层验收清单与完整排障表；同步标注脚本中的修复原因和失效边界，明确性能与 parity 仍待验证 |
| 2026-12-07 | 补充多轮缓存通过证据、`nvidia_peermem` 前置条件、三层长上下文超时、实际 KV 容量过滤和长测自动释放事故；原始带宽增加 QP/消息大小口径 |
| 2026-12-07 | 完成 Mooncake 1P1D 与单 GPU 聚合 c16 对照及原始 artifacts 归档；记录 NIXL 当前环境不可用，结论为当前 PD 配置不推荐 |
| 2026-12-07 | 通过同请求、KV 容量和 scheduler 日志定位 Day-0 PD 瓶颈；显式 FP4 PD 启动实测确认 P/D 均被拒绝，并记录 Decode radix cache 默认关闭 |
| 2026-12-07 | FP8 KV PD 通过端到端连通与 RDMA 验证；c16 输出由 BF16 的 16.95 提升至 50.08 tok/s，但仍低于单 GPU 聚合，剩余 running batch 瓶颈已归档 |
| 2026-12-07 | 完成 vLLM NVFP4 Mooncake RDMA 与 c16 实测：475 请求、0 失败、输出 364.67 tok/s；记录 NIXL 失败边界、30 秒传输超时、缓存明细参数及 TTFT 长尾 |
| 2026-12-07 | 将 qwen4_pd_remote.py 从通用压测目录迁入 pd/scripts，补充按 prefill/decode 执行远程命令的 CLI 与状态文件边界 |
