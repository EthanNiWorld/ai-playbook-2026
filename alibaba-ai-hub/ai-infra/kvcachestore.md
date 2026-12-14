# KVCacheStore（大模型推理 KVCache 存储）

> 最后更新: 2026-12-13
> 所属厂商: 阿里云
> 产品类别: 存储 / AI Infra
> 状态: Published（产品处于邀测阶段，规格与计费以官方定价页及开通后实际为准。2026-10 发布材料称"公测发布"，但 2026-12-10 产品页入口仍为"申请邀测"，两种口径不一致，对外以产品页为准、待官方确认）

<!-- SUMMARY_START -->
**定位**: 面向大模型推理场景的全自研高性能 KVCache 存储服务，架构上位于 G3.5 层（GPU 显存 G1/G2 之下、传统远端存储 G4 之上），以 EBOF 闪存池 + RDMA 承载，通过共享大容量池提升前缀缓存命中率、降低 TTFT 与推理成本
**适用**: 灵骏裸金属上自建推理集群（SGLang / vLLM）、长上下文（128K～10M+）、多轮对话与会话迁移、Prefill/Decode 分离、共享系统提示词复用、跨节点 KV 共享与弹性扩缩容
**不适用**: 非灵骏裸金属环境（当前仅支持灵骏裸金属挂载）；需要持久保证的数据（LRU 淘汰默认开启且不可关闭）；前缀复用率极低或前缀极短的负载（命中收益低于加载成本）
**竞品**: 本地 NVMe SSD、RDMA DRAM 池化、传统分布式文件系统 / 对象存储
**常搭配**: 智能计算灵骏裸金属、SGLang HiCache / vLLM Connector、PD 分离架构；与 CPFS（训练侧）、AgenticFS（Agent 运行时）构成阿里云 AI 存储分工
<!-- SUMMARY_END -->

> 来源说明：本文事实取自阿里云官方产品页与帮助文档（2026-12-01 调研抓取）及媒体信源，链接见参考资料；标注「推算」「推测」「媒体口径」处为非官方直接陈述，引用时请注意。2026-12-10 复核产品页状态并补充客户实践效果（来源为发布材料截图，未标注出处页面）。

## 产品原理解析

### 一句话定位

KVCacheStore 是把前缀 KV Cache 从「每台 GPU 服务器自己的显存和内存」搬到「所有节点共用的百 PiB 级闪存池」的存储服务——用「以存代算」让更多请求跳过重复的 prefill 计算。

### 底层原理（通俗版）

**在推理栈中的位置**：最热的 KV 放 GPU 显存（官方称 G1/G2 层），其次是主机 DRAM，再往下是 KVCacheStore（官方称 G3.5 层），更冷的数据进传统远端存储（G4）。「G3.5」的命名含义是位于本地 NVMe（G3）与传统远端存储（G4）之间。

**介质形态：EBOF（Ethernet Bunch of Flash）**：把 NVMe SSD 接入以太网交换机、经 NVMe-oF 协议连回服务器，实现存储与计算分离；与用 PCIe 交换机直连扩展 SSD 的 JBOF 相对，可理解为「以以太网 / RoCE 承载的 JBOF」。SSD 资源从服务器本地抽出组成可共享、可弹性伸缩的缓存池，经 RDMA 直接传输以逼近本地 NVMe 的访问体验。阿里云官方文档未使用「EBOF」一词，仅提及「直连磁盘（disk）后端」与「盘池化（CPFS）后端」两种后端；直连磁盘后端对应 EBOF 属合理推测，官方未明说。

**命中路径（以 SGLang HiCache 接入为例）**：

1. 请求到达，引擎按前缀依次查找 GPU 缓存（device）→ 主机内存缓存（host）→ 外部存储（storage）；响应 `meta_info.cached_tokens_details` 给出三层各自命中的 token 数
2. 存储命中 → 从 KVCacheStore 读取 KV，跳过该段 prefill；未命中 → 正常计算并回写
3. 官方示例启动参数为 `--hicache-write-policy write_through`（写穿透），`prefetch_threshold` 默认 64 token
4. 引擎重启后仍可命中存储层（需模型、`cache_scope`、`cache_identity` 一致）

**请求在 HBM / DRAM / KVCacheStore 三层间的流转**（实线为查找路径，按 ①→②→③ 自上而下；虚线为写回与淘汰路径）：

```mermaid
flowchart TD
    R[请求到达] --> H{"① HBM<br/>GPU 缓存 device"}
    H -- 命中 --> U[复用 KV，直接 decode]
    H -- miss --> D{"② DRAM<br/>主机内存 host"}
    D -- 命中 --> L1[加载到 HBM] --> U
    D -- miss --> T{前缀达到预取阈值?<br/>示例 64 token}
    T -- 否 --> C[GPU 重算 prefill]
    T -- 是 --> S{"③ KVCacheStore<br/>storage"}
    S -- 命中 --> L2[读取 KV 到 HBM<br/>跳过该段 prefill] --> U
    S -- 未命中 / 超时 / 已淘汰 --> C
    C --> W[回写 KV<br/>write-through]
    W -.-> D
    W -.-> S
    S -. 容量写满 LRU 淘汰 .-> X[被淘汰的 KV<br/>下次请求按未命中重算]
```

- **查找**：任何一层命中即止，不再向下查；三层都 miss 才由 GPU 重算
- **重算的触发不止「放不下」**：未写入过、被 LRU 淘汰、`cache_identity` 变更、前缀低于阈值、读写超时，全部按未命中处理
- **写回**：官方示例为 write-through，prefill 算完即写回主机内存与存储层，不是等上层满了才下沉

**为什么能提高命中率**：前缀缓存命中要求「前缀此前算过，且其 KV 此刻仍在本次请求可达的某一层」。拆开是三个因子，命中率受三者中的最短板约束：

| 因子 | HBM / DRAM 的瓶颈 | KVCacheStore 的放大 |
|------|-------------------|---------------------|
| 容量 | HBM 与权重、激活争抢；DRAM 每节点 TB 量级 | 起步 300 TiB，最大 100 PiB |
| 共享范围 | 节点局部；PD 分离、负载均衡、扩缩容、会话迁移、引擎重启都会让同前缀请求落到另一节点而 miss | 独立于算力部署，挂载同一实例的节点共享同一池，一个节点写入的 KV 可由其他节点读取 |
| 存活时间 | 引擎重启即丢；小容量 LRU 淘汰快 | 大池 + LRU，复用间隔更长仍能命中 |

**容量数量级（按官方公式推算，非官方 benchmark）**：官方单 token KV 估算公式为 `2 × 层数 × KV 头数 × 头维度 × 元素字节数`，Qwen2.5-72B bf16 约 320 KiB/token。

| 层级 | 可容纳 KV | 折合 128K 上下文段数 |
|------|-----------|---------------------|
| HBM（假设 20 GiB 余量） | 约 6.5 万 token | 不足 1 段 |
| DRAM 1 TiB | 约 336 万 token | 约 25 段 |
| KVCacheStore 最小规格 300 TiB | 约 10 亿 token | 约 7,600 段 |

**命中必须「比算快」**：只有加载 KV 的时间小于重算 prefill 的时间，命中才有收益。这是不直接用 CPFS / OSS 而要做 G3.5 层的原因（用户态 KV 接口、零拷贝、RDMA、亚毫秒延迟），也是引擎对 64 token 以下前缀跳过存储查询的原因。

**为什么可以放在尽力而为的廉价层**：KV Cache 是可再生资产——丢失只损失算力、不损失正确性。因此可以采用 LRU、超时即 miss、异步写回、有界队列丢弃等设计，把它放到成本更低、容量更大的闪存池上（媒体口径：用 SSD 替代高成本 DRAM，具体价差未公开）。训练 checkpoint 这类不可再生资产则不能这样处理。

> 跨厂商的 KV 分层路线（Mooncake / LMCache / NVIDIA CMX 等）见 [AI 存储超级周期](../../knowledge/ai-general-notes/ai-memory-supercycle.md)，本文不重复。

### 规格与核心限制

| 项目 | 指标 |
|------|------|
| 单 KVCacheStore 最大容量 | 100 PiB |
| 起步容量 / 扩容步长 | 300 TiB / 300 TiB |
| KV 数 | 5000 亿 |
| 单 KVCacheStore 吞吐 / IOPS | 数十 TB/s / 亿级 |
| 单客户端吞吐 / IOPS | 40 GB/s / 百万级（4K 随机读） |
| 延迟 | 亚毫秒 |
| 访问接口 | 用户态 KV 接口：Put/BatchPut、Get/BatchGet、Exist/BatchExist、Delete/BatchDelete；零拷贝、零内核切换 |
| 挂载方式 | 智能计算灵骏裸金属节点；计算节点经本机 `kvcs-efc` 数据面代理访问 |
| 引擎集成 | SGLang（HiCache，`KvcsHiCacheStorage` 适配器）、vLLM（Connector） |

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 数据生命周期 | LowLevel 模式默认启用 LRU 淘汰，不可关闭 | 容量写满时按最近最少使用回收，业务必须按「未命中重算」设计 |
| 计费口径 | 按配置容量 × 使用时长，按小时结算 | 公式：配置容量（GiB）× 月单价（元/GiB/月）÷ 30 ÷ 24；容量按大粒度规划，按业务总量评估 |
| 标准单价 | [⚠️ 待补充：配置容量标准单价，以官方定价页为准] | 中国站产品 |
| 部署环境 | 仅支持灵骏裸金属节点挂载 | 跨地域或公网访问会增加读写延迟，要求与计算节点就近部署 |
| 前缀阈值 | SGLang 示例 `prefetch_threshold` 64 token | 低于阈值的前缀不查存储 |
| 缓存标识 | 模型权重或影响 KV 的配置（RoPE、量化）变更需更新 `cache_identity` | 否则不复用旧缓存 |

## 适用边界分析

### ✅ 适用场景

| 场景 | 说明 | 典型客户/案例 |
|------|------|---------------|
| 长上下文推理加速 | 上下文迈向 1M+，KV Cache 线性膨胀；卸载至百 PiB 存储层突破显存瓶颈，降低 TTFT | [⚠️ 待补充] |
| 多轮对话与会话迁移 | 历史前缀跨节点、跨重启可复用 | [⚠️ 待补充] |
| Prefill / Decode 分离架构 | 跨节点访问 KV，无需数据迁移或预热任务 | [⚠️ 待补充] |
| 共享前缀与系统提示词复用 | System Prompt、Few-shot 示例等相同前缀跳过重复计算 | [⚠️ 待补充] |
| 推理集群弹性扩缩容 / 故障迁移 | 新节点按 key 直接读取，未命中自动重算并回写 | [⚠️ 待补充] |

### 客户实践效果（发布口径）

| 指标 | 发布口径 | 说明 |
|------|---------|------|
| 缓存命中率 | 提升 20% | 未说明是相对提升还是绝对百分点 |
| TTFT | 缩短 54% | 同下 |
| 推理吞吐 | 提升 20% | 同下 |

- 来源为 2026-10 发布材料（截图口径，出处页面未标注），三项指标未披露客户、模型、负载与对比基线，引用时须注明「发布口径、非 SLA」
- 具名客户案例仍为 [⚠️ 待补充]

### ❌ 不适用场景

| 场景 | 不适用原因 | 替代方案 |
|------|-----------|----------|
| 需要持久保证的数据存储 | LRU 默认开启且不可关闭，已写入数据可能随时被回收 | CPFS / OSS |
| 非灵骏裸金属环境 | 当前仅支持灵骏裸金属节点挂载 | 引擎本地层级缓存（显存 + 主机内存） |
| 前缀复用率极低 / 前缀极短的负载 | 命中收益低于加载成本，引擎本身也跳过短前缀的存储查询 | 不接入，依赖本地缓存 |
| 训练侧数据 / Checkpoint 读写 | KVCacheStore 面向推理阶段，解决 KV Cache 容量与命中率问题 | CPFS |

### ⚠️ 常见误解

| 误解 | 事实 |
|------|------|
| HBM 和 DRAM 满了才会把 KV 放到 KVCacheStore | 官方 SGLang 示例是 write-through，prefill 时即写入存储层；查找顺序才是自上而下。是否「满了才下沉」取决于写策略（write_through / write_back 等） |
| KVCacheStore 放不下去才需要 GPU 重算 | 重算发生在任何一层 miss：前缀未写入、被 LRU 淘汰、模型版本 / 配置变化、前缀低于 64 token 阈值、读写超时——官方明确「未命中是正常语义而非异常」 |
| KVCacheStore 是第四层远端共享存储 | 它定位于 G3.5 层，性能优于远端共享存储，介于本地 NVMe 与传统远端存储之间 |
| 命中率提升只来自容量变大 | 容量、共享范围、存活时间三个因子同时被放大；共享范围解决了 PD 分离 / 扩缩容 / 重启场景下的跨节点 miss |

## 关键配置与最佳实践

> 本节为官方文档中的接入规范与示例配置的要点摘录，链接见参考资料。

- **Key 设计**：包含模型、版本与前缀内容哈希，如 `model-a/v1/prefix/<hash>`；不同模型用独立前缀避免冲突
- **容量规划**：单 Token KVCache × 平均缓存序列长度 × 期望缓存的前缀数量
- **必须用 Batch 接口**：单 key 操作无法发挥百万级 QPS，Batch 摊薄单次 RTT 与元数据开销
- **读写设置 deadline（建议 3～10 秒），超时按未命中处理**：KVCache 可重算，任何读路径异常都降级为重算，不阻塞推理
- **写回异步化**（高并发长序列生产场景）：buffer 独占直至写回完成、有界队列 + 队列满即丢弃、per-key 写失败率与丢弃率接入监控
- **SGLang 接入**：`--enable-hierarchical-cache` + `--hicache-storage-backend dynamic`，通过 `hicache.json` 指定 `efc_socket`、`cache_scope`、`cache_identity`

### 踩坑记录

| 问题 | 原因 | 解决方案 | 记录日期 |
|------|------|----------|----------|
| 引擎重启后以为缓存全部丢失 | 只看了显存 / 主机内存两层 | 存储层仍可命中，保持模型、`cache_scope`、`cache_identity` 一致即可 | 2026-12-01 |
| 更换权重后仍读到旧前缀或不命中 | `cache_identity` 未随权重或 RoPE / 量化配置更新 | 更新 `cache_identity`，旧缓存由后端回收 | 2026-12-01 |
| 同步写回拖慢推理 | prefill 后写回数据量大（长序列单请求 MB～GB 级），同步等待把存储耗时加进推理延迟 | 写回移出关键路径，异步 + 有界队列 | 2026-12-01 |
| 异步写回后命中率下降无法定位 | 写失败无同步消费者，静默累积 | 写失败率、丢弃率接入监控 | 2026-12-01 |

## 竞品快速对照

| 维度 | KVCacheStore（G3.5 层） | 本地 NVMe SSD（G3） | RDMA DRAM 池化 | 传统分布式存储（G4） |
|------|------------------------|---------------------|----------------|----------------------|
| 容量 | 起步 300 TiB，最大 100 PiB，可弹性扩缩 | 采购时固定，配少难扩、配多闲置 | 池化后仍可能装不下持续增长的 KV Cache | 大 |
| 与计算的距离 / 性能 | 近计算部署，亚毫秒，单客户端 40 GB/s | 最近 | 近 | 更远，经完整文件系统 / 网络 / 协议栈 |
| 跨节点共享 | 支持，挂载同一实例即共享 | 不支持 | 支持 | 支持 |
| 适用阶段 | 推理 | 推理 | 推理 | 训练 / 通用 |

> 替代方案的瓶颈描述来自 DOIT 报道中的阿里云展台口径（媒体）与官方「什么是 KVCacheStore」文档（G3.5 层可提供优于远端共享存储的性能）。

## 技术路线对照：稀疏注意力路线（MFlashKV）

> 本节说明 KVCacheStore 与 MiniMax MFlashKV 的路线差异与影响量级判断。**两者不构成同类竞品**：KVCacheStore 服务于 dense KV、读集在执行前已知的前缀复用与 PD 分离；MFlashKV 解决稀疏注意力下读集依赖 hidden state、必须保留全量 KV 历史的容量问题。MFlashKV 技术细节见 [MFlashKV](../../knowledge/minimax/mflashkv.md)，本节不复制。

### 路线差异

| 维度 | KVCacheStore | MFlashKV |
|------|-------------|----------|
| 性质 | 分层缓存的产品化工程（G3.5 层，可购买） | 模型架构 + 存储的协同设计范式（论文 + 开源引擎） |
| 前提 | 读集在执行前已知（dense KV） | 读集依赖每层 hidden state（稀疏注意力） |
| 解决的问题 | 重复 prefill 不用算（前缀复用 / PD 分离 / 跨节点共享） | 长历史 KV 不用全放 HBM（容量换并发） |
| 模型侧改造 | 不需要，引擎侧接入即可 | 必须训练进模型（2-layer lookahead + Softmax Pool） |
| 适用面 | 现有 dense / MoE 模型零改造接入 | 仅做过模型侧适配的模型可用 |
| 成熟度 | 邀测阶段，可购买 | 开源仅覆盖 I/O 引擎，数据全来自 MiniMax 自家回放 |
| 产业指向 | 降低 TTFT 与推理成本，不改变 HBM 依赖结构 | 直指 HBM / DRAM 依赖 |

### 影响量级判断

**MFlashKV 的影响更大，但属于范式级、滞后的影响；KVCacheStore 是当期可兑现的影响。** 判断依据：

1. MFlashKV 定义了新问题而非优化旧问题——「稀疏注意力 × 分层存储」正成为独立赛道，论文把 HiSparse、ECHO、Janus、SolidAttention、IndexCache、Multi-layer indexer 等列为相关工作，而它是目前唯一连模型侧一起改的方案。
2. HBM→DRAM→SSD 分层 + RDMA 池化这条路 Mooncake / LMCache / NVIDIA CMX 都在做（见 [AI 存储超级周期](../../knowledge/ai-general-notes/ai-memory-supercycle.md)），KVCacheStore 的贡献是产品化；MFlashKV 的「把 KV 选择时机变成模型设计选择」此前无同类。
3. 它的命题是降低行业对 HBM 与 DRAM 的依赖，并使 HBM 容量偏小的加速器也能承载长上下文。

**时间尺度上的边界**：短期（12 个月内）KVCacheStore 实际影响更大——今天可买、覆盖几乎所有现有模型、已有 SGLang HiCache / vLLM Connector 标准接入；MFlashKV 强依赖模型侧训练改造，第三方模型无法直接套用。

### 战略信号

若稀疏注意力成为主流（MiniMax MSA2、DeepSeek sparse、GLM 均在走），dense KV 前缀复用的边际收益会下降，KVCacheStore 需要向「动态读集」演进，否则可能在新范式下被绕过。这是 MFlashKV 影响真正会传导过来的路径。

### 可借鉴的工程点

与存储服务选型无关，属纯工程改进：GPU 直驱 NVMe + 两端零 CPU 中继；让 KV 块大小凑整 4 KiB 页（消除子页读放大）；issue / finish 双 kernel 分离，不留驻留轮询 kernel。

### 待验证

- MFlashKV 尚无第三方复现，其「HBM 容量换并发」的收益曲线在非 MiniMax 栈上未验证。
- 本节不做成本换算对比：KVCacheStore 配置容量标准单价未公布，MFlashKV 的 99.4% 是每 GB 容量单价对比。

## 参考资料

- 产品页：https://www.aliyun.com/product/kvcachestore
- 什么是 KVCacheStore：https://help.aliyun.com/zh/kvcachestore/product-overview/what-is-kvcachestore
- SDK 接入最佳实践：https://help.aliyun.com/zh/kvcachestore/best-practices-for-integrating-the-kvcachestore-sdk
- SGLang 接入 KVCacheStore：https://help.aliyun.com/zh/kvcachestore/sglang-integrates-with-kvcachestore
- 计费方式：https://help.aliyun.com/zh/document_detail/3047153.html
- EBOF 定义：开放智算产业论坛《吉瓦（GW）级开放智算中心框架技术报告》（2026-07）https://www.octc.net/uploadfile/2026/0710/20260710041316257.pdf
- DOIT《阿里云基于 RDMA 构建了 G3.5 层的 KV Cache 存储》（2026-09-24，媒体信源）：https://www.doit.com.cn/storage/852282731081797.html
- 相关文档：[AgenticFS](agenticfs.md) · [GPU 产品线选型](gpu-product-line.md) · [AI 存储超级周期](../../knowledge/ai-general-notes/ai-memory-supercycle.md)

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-01 | 创建：基于官方文档与媒体信源整理 KVCacheStore 定位（G3.5 层）、规格、命中率三因子原理、EBOF 介质、计费口径、常见误解与接入最佳实践；同周补充命中路径节的 HBM / DRAM / KVCacheStore 三层请求流转 Mermaid 图与三条路径说明 |
| 2026-12-13 | 补充：新增「客户实践效果（发布口径）」节（测试条件未披露、具名案例仍待补充；状态行记录发布材料「公测发布」与产品页「申请邀测」入口不一致，对外暂以产品页为准）；同周合并 inbox/ai-knowledge-by-qoder-ai-native-agent-20261213.md，新增「技术路线对照：稀疏注意力路线（MFlashKV）」节，说明 KVCacheStore 与 MFlashKV 不构成同类竞品、影响量级判断与战略信号（MFlashKV 技术细节引用 knowledge/minimax/mflashkv.md 不复制） |
