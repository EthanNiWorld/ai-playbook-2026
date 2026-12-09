# Mooncake（KVCache 中心的数据面基础设施）

> 最后更新: 2026-12-08
> 领域: AI Infra / LLM Inference
> 状态: Published

<!-- SUMMARY_START -->
**一句话说明**: 月之暗面为 Kimi 打造的 KVCache 中心分离式 serving 架构及其开源数据面组件（Transfer Engine / Mooncake Store）——PD 分离时代 KV cache 的"高速传输 + 分布式存储"层，不是推理引擎
**核心价值**: 把 KV cache 从"单卡显存里的临时状态"变成"集群内可流动、可共享的数据资产"：RDMA 零拷贝传输 + 闲置 CPU/DRAM/SSD 构建分布式 KV 池，真实流量下助 Kimi 多承载 75% 请求
**相关产品**: [vLLM](vllm.md), [SGLang](sglang.md), [EPD 分离](epd-disaggregation.md), [Kimi K 系列](../../moonshot/kimi-k-series.md), [GLM 系列](../../zhipu/glm-series.md)
<!-- SUMMARY_END -->

## 是什么

Mooncake 是 Moonshot AI（月之暗面）Kimi 的生产 serving 平台架构，论文获 **FAST'25 最佳论文**（2025.02，与清华 MADSys 合作）。⚠️ 关键定位：Mooncake **不是推理引擎**——它不含模型执行能力，开源的是"以 KVCache 为中心的数据面"：传输层（Transfer Engine）+ 存储层（Mooncake Store）。它与 vLLM/SGLang 是**互补分层**关系：引擎管计算，Mooncake 管 KV cache 的搬运与存放。2026.02 加入 PyTorch Ecosystem。

## 核心原理

### KVCache 中心的分离式架构

1. **PD 分离**：prefill（算力密集）与 decode（访存密集）拆成独立集群，各自扩缩容、互不阻塞
2. **分布式 KVCache 池**：利用 GPU 集群中闲置的 CPU/DRAM/SSD 构建分级 KV 池，跨实例共享
3. **KVCache 中心调度器**：以 KV cache 的位置/热度为中心调度请求，平衡吞吐与时延 SLO；过载时预测式早拒，避免把算力浪费在注定超 SLO 的请求上
4. 效果（论文口径）：长上下文模拟场景吞吐最高 **+525%**；真实流量下 Kimi 多承载 **75%** 请求

### 开源组件

| 组件 | 开源时间 | 职责 |
|------|---------|------|
| Transfer Engine | 2024.11 | RDMA 零拷贝传输库：多网卡带宽聚合、NVLink、TCP fallback；跨节点搬 KV / embedding / 权重 |
| Mooncake Store | 2025.03 | 基于 Transfer Engine 的分布式 KVCache 池（跨实例共享、GPU→DRAM→SSD 分级） |
| checkpoint-engine（P2P Store） | 2025.09 | 万卡训练权重秒级分发（Kimi-K2 1T 参数 ~20s） |
| 其他 | — | Conductor（调度）、TENT（Transfer Engine NEXT）、EP/PG 设计文档 |

### 与推理引擎的集成时间线（官方 updates）

| 时间 | 事件 |
|------|------|
| 2024.12 | vLLM 官方支持 Transfer Engine 做 disaggregated prefill + KV transfer |
| 2025.04 | SGLang 官方支持 Transfer Engine 作为 PD 分离传输后端；LMCache 支持 Mooncake Store 为 remote connector |
| 2025.05 | NIXL 支持 Transfer Engine 为后端插件；SGLang × Mooncake 发布 DeepSeek 96×H100 PD 分离部署指南 |
| 2025.07 | Kimi K2 128×H200 PD 分离 + 大 EP：prefill 224k / decode 288k tokens/s |
| 2025.09 | SGLang HiCache 接 Mooncake Store 分级存储；vLLM-Ascend 接入；checkpoint-engine 开源 |
| 2025.12 | Transfer Engine 进 vLLM v1 KV Connector 与 TensorRT-LLM；SGLang EPD 分离用其 RDMA 零拷贝传多模态 embedding |
| 2026.02 | 加入 PyTorch Ecosystem；SGLang Encoder Global Cache Manager（全局 ViT embedding 缓存） |
| 2026.04 | SGLang RDMA P2P 权重传输：Kimi-K2 1T 参数 53s→7.2s |
| 2026.05 | vLLM 官方 blog 推介 Mooncake Store |
| 2026.08 | 渗透 RL 训练数据面：Miles（rollout 数据传输后端）、Speculators（hidden state 经 RDMA 在 vLLM worker 与训练器间传输） |

### 与 PD 分离的关系：架构 / 接口 / 实现

三者要分开看：PD 分离是架构，传输层是接口，Mooncake 是接口的一种实现。

- **PD 分离（架构）**：把 prefill 与 decode 放进不同实例，分别调首字延迟与 token 间隔，并控制尾延迟。vLLM 官方文档明确说明 PD 分离本身不提升吞吐；SGLang 文档列出的动机是 prefill 打断 decode，以及 DP attention 下各 worker 负载不均。
- **传输层（接口）**：KV 在 Prefill 实例的显存里，Decode 要用就得有人搬过去。vLLM 把这一层做成接口，放在 `vllm/distributed/kv_transfer`，抽象为 Connector / LookupBuffer / Pipe，由 kv_consumer 从 kv_producer 取 KV；引擎自身不带高速传输。
- **Mooncake（实现之一）**："Mooncake"一词指三样东西——Moonshot 为 Kimi 做的 serving 架构（论文公开，平台未开源）、Transfer Engine、Mooncake Store（后两者见上方开源组件表）。Qwen4-35B-A3B 的 PD 实测只用到了 Transfer Engine，没有用 Mooncake Store 与 Mooncake 调度器。

传输实现可插拔，两个引擎都有多个选项：

| 引擎 | 可选传输实现 | Mooncake 的位置 |
|---|---|---|
| SGLang | `--disaggregation-transfer-backend`：`mooncake`（默认）、`mooncake_tcp`、`nixl`、`mori`、`ascend` | 默认后端 |
| vLLM | 文档列出 9 类 connector，含 NixlConnector、MooncakeConnector、LMCacheConnectorV1、MultiConnector、OffloadingConnector、FlexKVConnectorV1、MoRIIOConnector、ExampleConnector | 生产推荐 NixlConnector 或 MooncakeConnector 二者之一 |

两者不是互斥关系：NIXL 也可以把 Transfer Engine 作为自己的后端插件（见上方集成时间线）。因此 Mooncake 是 SGLang 的默认后端，而不是 PD 分离的必要条件。

### 案例：GLM-5.3 生产栈中的 Mooncake Transfer

智谱 2026-09-17/18 RSI 长文披露：GLM-5.3 驱动的 Infra Agent 在 10 万卡集群优化中发现——DeepEP v2.1 的 `intranode_dispatch`/`intranode_combine` 两处 C++ 调用未显式释放 GIL，导致同进程内负责 **Mooncake Transfer** 的 Python 线程拿不到 GIL，KV Transfer 调度被推迟、与后续计算的 overlap 被压缩；释放 GIL 后 Prefill+KV Transfer 吞吐大幅提升（端到端 3 倍优化的一部分）。由此确认 GLM-5.3 生产推理栈 = SGLang 基座引擎 + EPD 分离 + DeepEP + **Mooncake Transfer** + 10 万张国产芯片。

## 关键认知框架

### 核心洞察 1：PD 分离催生了独立的"KV 数据面"

- 分离后 KV cache 必须跨节点流动（1M 上下文单请求 KV 达 GB 级），引擎自带通信库不擅长异构大规模搬运 → 专门的传输/存储层成为刚需
- 类比：NCCL/RDMA 之于分布式训练；gRPC 之于微服务化
- 可迁移场景：任何 PD/EPD 分离方案必问"KV 传输层用什么"——目前主流答案是 Mooncake 或 NVIDIA NIXL

### 核心洞察 2：LLM 推理栈四层解耦框架

| 层 | 职责 | 代表 |
|---|------|------|
| 网关调度层 | 路由、负载均衡、SLO 控制、prefix 亲和 | SGLang Model Gateway、vLLM router、Mooncake Conductor |
| 计算面（引擎） | 模型执行、batching、并行 | vLLM、SGLang、TensorRT-LLM |
| KV 数据面（传输） | 跨节点 KV cache 零拷贝搬运 | **Mooncake Transfer**、NVIDIA NIXL |
| KV 存储面（分级池） | GPU→DRAM→SSD 分级缓存、跨实例共享 | Mooncake Store、LMCache、FlexKV（腾讯/NVIDIA） |

- 可迁移场景：评估任何推理方案按四层拆解，一眼看清架构完整度；售前讲国产芯片/EPD 分离/长上下文成本时，数据面是必备叙事组件

### 核心洞察 3：掌握 KV 数据面 = 解锁上层玩法

- 多级缓存、跨实例前缀共享、RL rollout 数据复用（权重广播、hidden state 传输）都建立在数据面之上；Mooncake 已从 serving 渗透进训练侧
- 多模态 embedding 传输与缓存是数据面第二战场：SGLang EPD 用 Mooncake RDMA 零拷贝传 ViT embedding、全局 embedding 缓存跨实例共享，疆域从 KV 扩展到多模态中间产物（详见 [EPD 分离](epd-disaggregation.md)）
- 可迁移场景：判断一家 infra 厂商的技术纵深，看它是否掌握数据面而非只做引擎封装

### 核心洞察 4：PD 的代价分三层，换传输引擎只作用于第一层

- **第一层，传输速度**：由网络带宽与传输实现决定，换后端或换网络可以改善。它并非永远不是瓶颈：DistServe 论文给出的量级是，OPT-66B 上单个 512-token 请求的 KV 约 1.13 GB，到达率 10 rps 时需要 11.3 GB/s（约 90 Gbps）才能让传输开销可以忽略；跨节点带宽不足时，DistServe 改为把同一实例的 prefill 与 decode 放在同一节点内走 NVLink，实测 95% 以上的请求传输时间低于 30 ms。
- **第二层，传输机制的副作用**：与传输快慢无关，换后端不一定能避开。
  - Decode 默认在 prefill 完成前就为每个请求预留目标 KV 槽位（SGLang 称为 `early` 策略），长 prefill 期间这些槽位被占用；可用 `--disaggregation-decode-allocation-policy prefill_complete` 延后预留，代价是 Prefill 侧 KV 保留更久，并失去分块 prefill 与传输的重叠。
  - vLLM 的 MooncakeConnector 是 push 模式，由 Prefill 侧发起传输；Prefill 侧按 `kv_lease_duration` 或 `VLLM_MOONCAKE_ABORT_REQUEST_TIMEOUT`（默认 480 秒）持有请求的 KV 块，直到 Decode 取走。
  - 两端 KV 布局必须逐字节一致，这是"按地址搬运显存"带来的约束。
- **第三层，架构约束**：与传输实现无关，例如 PD 模式下某些 KV dtype 不可用、Decode 侧的前缀缓存相互独立。
- 为什么重要：Qwen4-35B-A3B 的 PD 实测中，首字延迟的大头落在第二、三层，所以"传输不慢"与"PD 的首字延迟很差"可以同时成立；把问题归因到传输引擎会找错方向。
- 可迁移场景：排查任何 PD / EPD 方案的首字延迟时，先看单次传输耗时占首字延迟的比例，再查预分配与 KV 布局，最后查 dtype 与缓存策略。
- 未验证：`prefill_complete` 策略在 Qwen4-35B-A3B 长上下文负载下的效果未测；同框架、同 KV dtype 的"聚合 对 PD"对照尚未补测（现有对照跨了 dtype）。实测数据见 [qwen4-35b-a3b-production-serving/pd/README.md](qwen4-35b-a3b-production-serving/pd/README.md)。

## 常见误区

| 误区 | 事实 |
|------|------|
| "Mooncake 是一个新的推理引擎" | 它是数据面基础设施（传输 + KV 存储），不含模型执行，须搭配 vLLM/SGLang 等引擎 |
| "做 PD 分离就必须用 Mooncake" | SGLang/vLLM 的 PD 传输也支持 NVIDIA NIXL；Mooncake 是主流选项而非唯一 |
| "KV cache 只是显存里的临时数据，不值得专门系统" | PD 分离后它是要跨节点流动的资产；长上下文单请求 KV 达 GB 级，传输与共享直接决定成本 |
| "Mooncake 只服务 Kimi" | 已开源并被 vLLM/SGLang/TRT-LLM/LMCache/腾讯 FlexKV 等广泛集成，GLM-5.3 生产栈亦在用 |
| "P、D 可以各自选不同的 TP 或 MTP 配置" | 两侧 KV 布局必须逐字节一致，任一布局参数（TP、MTP、KV dtype、max-model-len）不同都会让 KV 传输直接失败；MTP 尤其容易只在 Decode 侧开启而踩坑 |
| "TP 越大每卡 KV 越少，异构 TP 总能对上" | 仅当 `num_key_value_heads ≥ TP` 时 KV 才被切分；`num_key_value_heads < TP` 走复制，region 长度不随 TP 变化，Mooncake 的 `tp_ratio` 校验必然失败 |
| "PD 分离能直接提升吞吐" | vLLM 官方文档明确说明 PD 分离不提升吞吐，其目的是分别调首字延迟与 token 间隔、控制尾延迟 |
| "PD 的首字延迟差，说明传输层慢" | PD 的代价分传输速度、传输机制副作用、架构约束三层；先看单次传输耗时占首字延迟的比例，再查预分配与 KV dtype（见核心洞察 4） |

## 参考资料

- [官方文档] Mooncake Documentation — https://kvcache-ai.github.io/Mooncake/ ；GitHub — https://github.com/kvcache-ai/Mooncake
- [论文] Mooncake: A KVCache-centric Disaggregated Architecture for LLM Serving（FAST'25 Best Paper） — https://arxiv.org/pdf/2407.00079 ；ACM — https://dl.acm.org/doi/10.1145/3773772
- [官方] Mooncake Joins PyTorch Ecosystem（2026-02-12） — https://pytorch.org/blog/mooncake-joins-pytorch-ecosystem/
- [媒体/官方] 智谱 GLM-5.3 RSI 长文（InfoQ，2026-09-18） — https://www.infoq.cn/news/O1uIfJx3CF5SZz3ayuaI ；新浪科技转载 — https://news.sina.cn/ai/2026-09-18/detail-inisfpqz3367455.d.html
- [官方文档] GLM-5.3-Flash EPD 架构 — https://docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash
- [官方文档] vLLM Disaggregated Prefilling — https://docs.vllm.ai/en/stable/features/disagg_prefill/
- [官方文档] vLLM MooncakeConnector Usage Guide — https://docs.vllm.ai/en/stable/features/mooncake_connector_usage/
- [官方文档] SGLang PD Disaggregation — https://docs.sglang.ai/advanced_features/pd_disaggregation.html
- [论文] DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving（OSDI'24） — https://arxiv.org/html/2401.09670v3

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-09-20 | 新建文档：Mooncake 定位（数据面非引擎）、KVCache 中心架构、开源组件、引擎集成时间线、GLM-5.3 案例与四层解耦框架 |
| 2026-09-20 | 联动：EPD 分离独立成文（epd-disaggregation.md）——核心洞察 3 补"embedding 传输/缓存是数据面第二战场"，相关产品新增交叉引用 |
| 2026-12-07 | 补充 PD 工程约束两条：两侧 KV 布局须逐字节一致、异构 TP 受 KV head 数限制；Qwen4-35B-A3B 实测见 [qwen4-35b-a3b-production-serving/pd/README.md](qwen4-35b-a3b-production-serving/pd/README.md) |
| 2026-12-08 | 合并：inbox 概念洞察 - 新增「与 PD 分离的关系」（架构 / 接口 / 实现三层与两引擎的可选传输后端）和核心洞察 4（PD 代价三层）；常见误区补两条；参考资料补 vLLM、SGLang 的 PD 官方文档与 DistServe 论文；`prefill_complete` 策略效果与同 dtype 的「聚合 对 PD」对照列为未验证 |
