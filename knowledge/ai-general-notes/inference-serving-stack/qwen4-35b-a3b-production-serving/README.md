# Qwen4-35B-A3B 生产部署：单机与 PD 分离

> 最后更新: 2026-12-11
> 领域: AI Infra / LLM Inference
> 状态: Published（单机、SGLang/vLLM PD 功能与性能对照完成；vLLM 输出 parity、完整 traces 缓存命中率、PD 下 MTP 与业务质量回归待做）
> 成本说明: 基线使用 1 台按量 ecs.gn9gc.8xlarge；PD 使用 us-east-1 两台同规格实例。实验费用远低于 1000 美元阈值；后续扩容或长时压测如可能超过阈值，先确认。

## 快速导航

| 内容 | 入口 |
|---|---|
| 单机 TP1 部署、随机负载与真实 traces 基线 | [single-node/README.md](single-node/README.md) |
| 单机接入 KVCacheStore G3 的两组对照（接与不接；TTFT、缓存命中率、吞吐；含实测结果、技术架构与数据流、报错速查） | [single-node-with-kvcachestore-g3/README.md](single-node-with-kvcachestore-g3/README.md) |
| SGLang/vLLM PD 部署、RDMA、性能与排障 | [pd/README.md](pd/README.md) |
| 单机/PD 共用 AgentX、同步可观测采集与瓶颈诊断 | [agentx/README.md](agentx/README.md) |
| P50 TTFT ≤ 3s 约束下的优化思路、参数调整与 P:D 比例判据（含待实测项） | [agentx/optimization-playbook.md](agentx/optimization-playbook.md) |
| GPU 测试节点开通：200GB 系统盘、eRDMA、按流量带宽、多节点模型下载、DCGM | [provisioning/README.md](provisioning/README.md) |

## 模型与 GPU 选型

以下模型事实来自 vLLM 官方 Day-0 博客与 recipe，实测数据来自本项目。

| 维度 | 数值 / 机制 | 部署含义 |
|---|---|---|
| 总参数 / 激活 | 35B MoE，约 3B 激活 | Decode 权重读取量小于同档 Dense 模型，但调度与每步开销仍重要 |
| 层结构 | 40 层，30 层 Gated DeltaNet + 10 层 QSA | 只有 QSA 有常规 KV；PD 还必须迁移 recurrent/conv/QSA 等混合状态 |
| QSA | 16 query 头、2 KV 头，稀疏注意力 | 长上下文 Decode 的 KV 读取量显著低于全注意力 |
| N-gram 表 | 20B 参数，默认 pinned host memory | FP8 约 20.5GB 主机内存；host 查表和 CPU 调度需要观测 |
| 上下文 | 原生 1,048,576 tokens | 实际可用容量以启动日志为准，不以 `--max-model-len` 代替 |
| 精度 | FP8 权重 + 原生 NVFP4 KV + FP8 indexer | 官方默认路线；KV dtype 与权重精度独立 |
| MTP | 默认每步起草 3 tokens | 主要改善 Decode；PD 下 MTP 尚待单独验证 |

显存账本：

| 项目 | FP8 checkpoint | BF16 checkpoint |
|---|---:|---:|
| GPU 驻留权重 | 约 39.7GB | 约 72.7GB |
| 主机 N-gram 表 | 约 20.5GB | 约 41GB |
| 1M 上下文 KV | 约 8GiB（原生 NVFP4） | 同左 |

因此 **FP8 + NVFP4 KV 是当前默认路线**。BF16 权重不适合作为 72GB 卡上的生产配置。

### 官方验证与本项目机型

| GPU | 官方定位 | 本项目判断 |
|---|---|---|
| B200/B300/GB200/GB300 | 高端生产与性能上限 | 有官方基准，不与本项目消费级 Blackwell 直接混算 |
| H100 80GB / H200 141GB | FP8 TP1 成熟路线 | 合理生产档位，H200 也可做 BF16 对照 |
| RTX PRO 6000 96GB | 官方 recipe 有独立配置 | 工作站/入门生产 |
| AMD MI350X/MI355X | 官方多架构路线 | 生态需独立验证 |
| 昇腾 910B 等 | 官方 recipe 有对应配置 | 国产化场景按 recipe 验证 |

本项目使用 ecs.gn9gc.8xlarge，单卡 RTX PRO 5000 72GB、SM120，官方 NVFP4 kernel 覆盖 SM12x。A100/SM80 不在原生 NVFP4 KV 支持列表；DGSpark/SM121 的限制与配置不能照搬。

## 单机结论

- 官方镜像单卡 TP1 已跑通，`--max-model-len auto` 实际为 1,048,576，KV 池 2,773,978 tokens。
- 随机 8K/32K 冷请求通过既有自建 SLA 口径，但随机短负载不能外推真实 Coding traces。
- 真实 Agent traces 的 c8 为当前单机基线：412 请求、0 失败，TTFT P50/P90/P99 为 238.7/914.9/16,454.9ms，输出 384.4 tok/s，缓存命中 93.05%。
- c16/c32 已过载，不能作为生产运行点；完整数据与启动命令见 [单机文档](single-node/README.md)。
- 接入 KVCacheStore G3 时，收益主要来自主机内存层；工作集超出显存加主机内存两层后，存储层才起作用。结论见 [KVCacheStore 对照](single-node-with-kvcachestore-g3/README.md)。重复运行后，中位数和吞吐的差距保持，但接 KVCacheStore 的那组有两次在预热阶段出现请求停滞（原因未定位），结果还不能当作可以重复出现的收益。

## PD 结论

### SGLang Day-0

| 指标 | 单 GPU 聚合 FP4 | PD BF16（2 GPU） | PD FP8（2 GPU） |
|---|---:|---:|---:|
| 请求 / 失败 | 211 / 0 | 26 / 0 | 76 / 0 |
| TTFT P50 | 0.62s | 226.28s | 208.98s |
| TTFT P90 / P99 | 43.08 / 89.44s | 386.39 / 588.95s | 259.99 / 272.13s |
| 输出吞吐 | 139.78 tok/s | 16.95 tok/s | 50.08 tok/s |

当前镜像在 PD 下自动退化为 BF16 KV，容量约为聚合的 29%；显式 FP4 PD 启动被拒绝，显式 FP8 PD 可用并明显改善吞吐，但仍未超过聚合。Decode running batch 和准入/传输仍有瓶颈，不能据此宣称 PD 架构本身无效。

### vLLM Mooncake

| 指标 | NVFP4 1P1D（2 GPU） |
|---|---:|
| 请求 / 失败 | **475 / 0** |
| TTFT P50 / P90 / P99 | 12.09 / 28.06 / 87.68s |
| TPOT P50 | 16.27ms |
| 输出吞吐 | **364.67 tok/s** |

vLLM 的 `MooncakeConnector` 已通过真实请求、RDMA 和完整 c16 验证，说明 **SGLang 的 FP4 PD 限制不能外推到 vLLM**。NIXL 在当前 eRDMA 环境仍有 GPU MR 和 Qwen4 host staging 限制，有效结果来自 Mooncake。

高输出吞吐不等于满足交互 SLA。当前 TTFT 长尾不适合直接交互；Mooncake 有效传输多在约 100–125MB/s，需要结合排队、Prefill、逐请求传输和 Decode 证据定位。完整 traces 的实际缓存命中率与输出 parity 尚待补齐。

部署、超时、排障与原始结果见 [PD 文档](pd/README.md)。

## 统一压测与可观测原则

1. AgentX 使用同一套脚本回放真实 traces，保留 `x-smg-routing-key` 和会话顺序。
2. warmup 记录排除；观测数据按正式 profiling 请求起止时间二次裁剪，避免混入模型加载和 warmup。
3. 同时采集请求侧 TTFT/TPOT、服务端 queue/prefill/decode、KV 容量、GPU 功耗/频率和主机 CPU。
4. 有 DCGM `PROF_*` 时才区分 Prefill Tensor 算力与 Decode DRAM 带宽；没有硬件证据时只给疑似结论。
5. PD 额外保留 Mooncake 传输吞吐、RDMA 日志和逐次传输直方图；原始 `ib_write_bw` 不能代替 KV 有效带宽。
6. 采集器只采样、不发压，避免污染 AgentX 结果。

工具与判读见 [AgentX 文档](agentx/README.md)。

## 当前建议

- 先以单机 c8 作为真实 Coding traces 的基线，再按业务输入长度和 SLA 调整准入。
- PD 生产采用前必须完成 vLLM 输出 parity、完整 traces 缓存命中率和业务质量回归。
- 不要仅凭总吞吐决定扩容；先区分排队、Prefill、传输、Decode 和容量瓶颈。
- 不把 MTP 当作 TTFT 优化项，也不把跨框架、不同 dtype/容量的数字当作严格 A/B。

## 待验证

- [ ] vLLM PD 与聚合的输出及 hybrid state 迁移一致性。
- [ ] 增加 `--enable-prompt-tokens-details` 后的完整 traces 缓存命中率。
- [ ] PD 下 MTP、1P:2D/2P:1D 与更细并发拐点。
- [ ] DCGM 与 Mooncake 逐次传输直方图的联合归因实测（采集能力已接入）。
- [ ] FP8 + NVFP4 KV 的准确率、代码通过率和 JSON 合法率回归。

## 参考资料

- [vLLM 官方 recipe](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B)
- [vLLM Day-0 博客](https://vllm.ai/blog/2026-12-04-qwen4-35b-a3b)
- [ModelScope 模型页](https://modelscope.cn/models/Qwen/Qwen4-35B-A3B)
- [SGLang 官方 Cookbook](https://docs.sglang.io/cookbook/autoregressive/Qwen/Qwen4-35B-A3B)
- [Prefill/Decode 瓶颈](../prefill-decode-bottlenecks.md)
- [EPD 分离](../epd-disaggregation.md)
- [Mooncake](../Mooncake.md)

## Changelog

| 日期 | 变更内容 |
|---|---|
| 2026-12-06～07 | 完成单机稳态与真实 traces 基线、SGLang/vLLM PD、RDMA、FP4/FP8 兼容性及性能对照；原始数据保留在对应路线目录 |
| 2026-12-07 | 目录重组为 single-node / pd / agentx；统一 AgentX 与无负载污染的伴随观测采集，按 profiling 窗口汇总阶段证据；历史过程入口已清理，单机与 PD 云助手工具分别迁入对应 scripts |
| 2026-12-07 | 新增 provisioning：GPU 测试节点开通脚本与说明（200GB 系统盘、辅助 ERI、按流量带宽、模型测速/分片下载/合并、含 PROF 字段的 DCGM exporter） |
| 2026-12-07 | 新增 AgentX 实测基础上的优化思路：准入并发、KV 池、Prefill 预算、MTP 步数、KV 卸载、同卡数对照与 P:D 比例判据，待实测项单独列出 |
| 2026-12-10 | 新增 single-node-with-kvcachestore-g3：在单机基线上对照「显存 / 加主机内存 / 加 KVCacheStore G3」三组的 TTFT、命中率与吞吐，G3 在普通 GPU 节点上手动部署并通过验收，正确性闸门通过，完成真实 traces 的三组对照；每组只跑一次，镜像含 SDK 兼容补丁，预配置性能的单价未核对 |
| 2026-12-11 | KVCacheStore 对照补测：长上下文正确性、存储命中路径的 TTFT，并重复运行 16 GiB 配置；重复运行中发现接 KVCacheStore 的那组会在预热阶段请求停滞，原因未定位 |
