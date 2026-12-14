# MFlashKV（KV Cache SSD 存储引擎）

> 最后更新: 2026-12-13
> 所属厂商: MiniMax（稀宇科技）
> 产品类别: 推理基础设施（KV Cache 存储引擎，开源）
> 状态: Published

<!-- SUMMARY_START -->
**定位**: MiniMax M4 的推理基础设施组件，让加速器直接对本地/远端 NVMe SSD 异步读写 KV Cache 块，把长上下文完整 KV 历史放到分离式 SSD 池、HBM 只留活跃工作集；核心是把「KV 选择时机」从系统问题改造成模型设计问题的模型–存储协同设计
**适用**: 稀疏注意力模型的长上下文多轮 Agent 服务、Prefill/Decode 分离架构、KV 历史超出 HBM 容量的高并发场景、需要降低 HBM/DRAM 依赖的部署
**不适用**: 稠密 KV 且读集先验的前缀复用场景（走 KV 分层缓存路线）、未做模型侧适配的第三方模型、小 batch 低延迟场景、非 Hopper+ 或非昇腾 950 AIV 硬件
**竞品**: Janus（推测式预取 + SSD）、HiSparse / ECHO（主机 DRAM 层）、SolidAttention（单节点本地 SSD）
**常搭配**: MSA2（MiniMax Sparse Attention 2）、MiniMax-M4、PD 分离架构、RoCEv2 分离式 NVMe SSD 池
<!-- SUMMARY_END -->

> 来源说明：本文事实取自 MFlashKV 论文（arXiv:2612.09588）、MiniMax 官方博客、GitHub 仓库 README 与 M4 技术报告 §3.3.2，2026-12-13 调研抓取，链接见参考资料。论文数据均为 MiniMax 自家 M4 + DeepSWE 回放口径，尚无第三方复现。

## 产品原理解析

### 一句话定位

MFlashKV 让 GPU / NPU 绕过 CPU 直接向 NVMe SSD 读写 4 KiB 的 KV 块，配合模型侧「提前两层定死最终读集」的改造，使长上下文 KV 历史可以放在便宜大容量的 SSD 上而不损失解码速度。

### 底层原理（通俗版）

**要解决什么**

稀疏注意力让长上下文可算，但多轮 Agent 会话靠 append prefill 不断累积 KV 历史，而每步相关的块又剧烈变化 → 必须保留全量 KV。实测并发暂停的 Agent 会话保留状态可达数十 TB，而单服务器节点 DRAM 上限约 4 TB，且 DRAM 单位成本约为 SSD 的 22×。把冷 KV 放到分离式 SSD 池能扩容量，但远端读延迟与稀疏选择的小随机读会把收益吃掉：

- 4 KiB 读 P50 从本地 32.3 μs 翻倍到 RoCEv2 远端 65.6 μs；串行取 16 块 802.1 μs，接近一个 decode 层的 812 μs；批量化后 64 块 137.0 μs（仅单读的 2.1×）
- 稀疏 KV 条目（256 B/token）小于 SSD 最小读粒度（4 KiB 页），单次 miss 仍传整页，浪费 93.8% 字节
- 1M 上下文 decode 时，索引器占每层耗时从 batch 2 的 16% 涨到 batch 64 的 56%、batch 128 的 63%
- 主 KV 卸载后，FP4 索引键仍从 64K 的 0.30 GiB 线性涨到 1M 的 4.78 GiB，占每请求 HBM KV 占用的 53%–95%

**四层协同设计**

1. **架构–存储协同（造时间窗口）**：训练 layer ℓ 的 indexer 从 layer ℓ−2 的 pre-MoE 状态直接产出**最终**读集，attention 直接消费，不再有目标层重索引与纠错读。于是「ℓ−2 的 MoE 块 + 整个 ℓ−1 层」构成约 1.5 层的时间窗口，只要选择 + 取数在该窗口内完成，attention 零等待。训练侧用 detach + 梯度隔离（不扰动主分支共享 RMSNorm）+ KL 损失对齐主分支注意力分布；无需从头训练，在中间 checkpoint 上分两阶段继续训练（先 lookahead 后 Softmax Pool），保留优化器状态与 LR schedule，切换前后 matched-batch LM loss 仅差 0.002。
   - 不训练直接用提前两层的状态选块，RULER-32K multi-key 准确率从 81.8% 掉到 70.2%——所以这一步必须做进训练。
2. **注意力–存储协同（压窗口内工作量）**：
   - **Softmax Pool**：每层可学习 probe 对 4 个相邻索引键做加权池化（替代均匀 AvgPool），索引键存 FP4。每 token 每层索引从 FP16 的 256 B → FP4 的 72 B（含 scale）→ 池化后 18 B；16-token 块的索引从 4,096 B 降到 288 B（14.2×）。压缩后的索引全程常驻 HBM，选择永不读 SSD。
   - **页对齐 KV 布局**：共享 KV 的 MQA（128 个 query head 共享单条 256 维向量，RoPE 只作用于前 64 维，后 192 维免旋转直接当 value）+ FP8 存储 → 16-token 块正好 4,096 B = 一个对齐 4 KiB 页，**一次 miss = 一次 SSD 页读**。选 4 KiB 是因为 2 KiB 读与 4 KiB 读耗时几乎相同，而块过大又会带回未选中的邻居。
3. **GPU 驱动的跨节点 I/O（读不占 GPU 也不占 CPU）**：
   - 每 GPU 在目标 SSD 上独占 NVMe 队列对，KV 块按 4 KiB 条带化散到多盘，避免单盘成为长尾
   - **issue / finish 双 kernel 分离**：issue 写命令、敲门铃后立即返回，SSD 自主服务，**不留驻留轮询 kernel**；finish 在消费层前取完成队列并把页搬进预留 HBM 槽位
   - **链式单边 RDMA 提交**（SQ 写 → 读回排序 → fenced 门铃写）：提交耗时 55.26 μs → 16.22 μs（3.4×），整批延迟 151.39 → 110.11 μs（−27%）
   - 延后 finish 让 GPU 处理器留给模型 kernel，layer 31 前向省 16.0–75.2 μs（2.8%–5.6%），折合每 decode step 1.1–5.0 ms
   - 写复用同一协议，走低优先级队列 + FUA，不与关键路径读争抢窗口
   - **Host DRAM 不作为 KV 层**：存储端点只暴露 NVMe 队列、门铃与有界 staging 槽位，两端均无 per-I/O CPU 工作
4. **全局缓存规划器**：每 GPU 一个跨层跨请求共享的 exact-LRU 池（无分区）。最差层命中率 85.2% → 89.3%，最忙层每 step 读 3.1K 块（P99 4.3K），比按请求/层隔离分区少 30%。prefill 尾部 min(L_ext, 512) token 的选块做预热（≤544 MiB/请求，GPU-to-GPU RDMA），把每请求平均命中率从 81.6% 拉到 90.5%，decode 期 SSD 读量减 25%。配额从 64K 降到 12K 时读量涨 6×，但 step time 最多只涨 1.7%。

**单层读取路径**

```mermaid
flowchart LR
    A["ℓ-2 层 pre-MoE 状态"] --> B["ℓ 层 lookahead indexer<br/>扫描 HBM 内 FP4 压缩索引"]
    B --> C["Top-k 块 ID = 最终读集<br/>无重索引 / 无纠错读"]
    C --> D["缓存规划器<br/>去重 · 命中映射 · 为 miss 预留槽位"]
    D --> E["issue kernel<br/>写命令 + 敲门铃后立即返回"]
    E --> F["SSD 自主服务<br/>GPU 无驻留轮询"]
    F --> G["finish kernel<br/>取完成队列 + 搬页进 HBM 槽位"]
    G --> H["ℓ 层 attention 执行"]
    I["ℓ-2 的 MoE 块"] -.窗口 1.-> B
    J["整个 ℓ-1 层"] -.窗口 2.-> F
```

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 开源范围 | 仅远端 NVMe SSD 读写引擎 + SSD 侧 target 内核模块 | 模型侧 lookahead indexer、Softmax Pool、cache planner 与 M4 权重绑定，未随本次开源开放；M4 权重官方称安全评测后「未来几周内」开放，许可证未公布 |
| 硬件门槛（CUDA） | Hopper 及以上、CUDA Toolkit 12.2+、DOCA 3.4、libibverbs / libmlx5、GPUDirect RDMA peer-memory | 远端路径需 RoCEv2 NIC；本地路径可免 RDMA 依赖 |
| 硬件门槛（Ascend） | Ascend 950 AIV、UDMA、CANN 9.2.0 + Bisheng、ACLSHMEM 源码与库、hcomm 9.2.2 的 HCCP 头文件、libRA / liburma | 构建已在 CANN 9.2.0 + hcomm 9.2.2 上验证 |
| 存储侧侵入性 | target 模块独占 NVMe 控制器 | 加载前需卸载文件系统、禁用该控制器 swap、停止对其所有 namespace 的 I/O；unbind 原生 nvme 驱动后 Linux 失去块设备访问 |
| 小 batch 读等待 | 最早几个 offloaded 层窗口偏短 | 其 lookahead 状态来自 M4 的 dense 层（0–3 层），窗口内计算量小，会有轻微读 stall，随 batch 增大消失 |
| 数据来源 | 全部为 MiniMax 自家 M4 + DeepSWE 回放 | 无第三方复现 |

## 实测性能

测试床：3 个 prefill 实例（pipeline）+ 1 个 decode 实例（16 路 DP attention + EP MoE），32 块 NVMe SSD 跨 4 节点 RoCEv2；回放 429 个 DeepSWE 会话（51,225 请求），平均 prompt 114.4K token、输出 0.77K token。

| 并发会话 | All-HBM | HiCache（HBM+DRAM） | MFlashKV(DRAM) | Janus（SSD） | MFlashKV（SSD） |
|---|---|---|---|---|---|
| 768（KV 装得下 HBM） | 38.8K tok/s | — | 37.0K | — | 38.5K（all-HBM 的 99.3%），read stall 1.7% |
| 1,152（超 HBM、装满 DRAM） | 2.1K（驱逐重算、prefill 饱和） | 38.6K（TPOT 涨 1.58× 至 23.3 ms） | 42.9K | — | 47.6K（+23.6%，TPOT 17.1 ms，read stall 0.8%） |
| 1,920（只有 SSD 装得下） | — | — | — | 约 20% decode 时间等读 | 53.8K；完成请求 70.0 req/s |

- **对 Janus**（推测预取 SSD 方案）：吞吐 1.5–1.8×，每输出 token 延迟降 48%–52%；768 并发时 read stall 1.7% vs Janus 23.4%（Janus 预测漏掉的块只能在精确选择后上关键路径补读）
- **对 HiSparse**（历史放主机 DRAM）：端到端峰值吞吐高 25.3%
- **固定 batch**：MFlashKV 达 all-HBM 的 95.1%–97.5%；128 req/rank 时 59.1K tok/s，比 MFlashKV(DRAM) 最佳（64 req/rank 的 51.2K）高 15.5%；layer 32 的 KV 比 attention 需要时早 0.12–0.28 ms 就绪
- **模型质量**：post-SFT 同配方下 AIME 88.52（baseline 87.39）、MMMU-Pro 73.37（73.86）、DeepSWE 43.48（40.22，三变体最高，+3.26 pp）；RULER-256K/512K、LongBio-512K 在约 420B token 继续训练后恢复至切换前水平或更好
- **成本**：官方称全国产 SSD 方案每 GB 成本比 HBM 低约 99.4%（单价按 2026 年 11 月均价）——这是每 GB 容量单价对比，不等于整体推理成本降 99.4%

## 适用边界分析

### ✅ 适用场景

| 场景 | 说明 | 典型客户/案例 |
|------|------|--------------|
| 长上下文多轮 Agent 服务 | 会话累积数十万 token，完整 KV 历史超出 HBM 与主机 DRAM 容量 | MiniMax M4 自家生产集群 [⚠️ 具名案例待补充] |
| Prefill/Decode 分离架构 | decode 侧从共享 SSD 池动态加载 KV，调度器可自由均衡各 DP rank | 同上 |
| 高并发长会话 | 更大的运行时请求容量上限把 decode 节点输出吞吐推高 | 同上 |
| HBM 受限硬件部署 | KV 不必全放 HBM，使 HBM 容量偏小的加速器也能承载长上下文 | 官方已适配昇腾 950DT |
| 降低 HBM/DRAM 依赖 | 官方定位为降低行业对 HBM 与 DRAM 的依赖 | — |

### ❌ 不适用场景

| 场景 | 不适用原因 | 替代方案 |
|------|-----------|----------|
| 稠密 KV 前缀复用 / 跳过重复 prefill | 读集在执行前已知，属于另一条技术路线（dense KV 分层缓存）；MFlashKV 解决的是稀疏注意力读集不可先验的问题 | KV 分层缓存（Mooncake / LMCache 等路线） |
| 未做模型侧适配的第三方模型 | 2-layer lookahead 与 Softmax Pool 必须训练进模型，存储侧无法单独提供 | 引擎本地层级缓存 |
| 小 batch 低延迟场景 | lookahead 窗口随 batch 变小而缩短，KV 读等待无法完全掩盖 | 全 HBM 部署 |
| 非 Hopper+ / 非昇腾 950 AIV 硬件 | 仓库当前只提供 CUDA 与 Ascend 两条 initiator 路径 | — |

### ⚠️ 常见误解

| 误解 | 事实 |
|------|------|
| MFlashKV 输出吞吐比全 HBM 高 39% | 1.39× 出自论文 Table 3，是 25 ms 中位 TPOT 目标下的最高可持续吞吐（53.8K vs all-HBM 38.8K），对照的是被 HBM 容量卡死、并发只能开到 768 路的 all-HBM。同等 batch 下 MFlashKV 只有 all-HBM 的 95.1%–97.5% |
| SSD 方案让单请求更快 | SSD 的价值不在单请求速度，而在容量换并发：KV 装得下时收益几乎为零（99.3%），装不下时 all-HBM 崩塌到 2.1K tok/s（约为 MFlashKV 的 1/22） |
| 整体推理成本降 99.4% | 99.4% 是每 GB 容量单价对比（HBM vs 国产 SSD，2026 年 11 月均价），不是整体推理成本 |
| MFlashKV 已完整开源 | 开源的是远端 NVMe SSD 读写引擎与 target 内核模块；模型侧 lookahead indexer、Softmax Pool、cache planner 未开放 |
| 把整个模型放到 SSD | 官方明确 MFlashKV 搬走的是推理时反复读取的 KV Cache，不是模型权重 |

## 关键配置与最佳实践

### 构建要求（仓库 README 口径）

| 组件 | 要求 | 命令 |
|------|------|------|
| CUDA 本地 | Linux x86-64、Hopper+、C++17、CUDA 12.2+、GPU 可访问 SSD doorbell | `make -j cuda-local DEPTH=256` |
| CUDA + RoCE | 同上，另需 RoCEv2 NIC（DOCA GPUNetIO verbs）、DOCA 3.4、libibverbs / libmlx5、GPUDirect RDMA peer-memory | `make -j cuda DEPTH=256` |
| Ascend initiator | Linux AArch64、Ascend 950 AIV、UDMA、CANN + Bisheng、ACLSHMEM、hcomm 9.2.2 HCCP 头文件、libRA / liburma | `make -j ascend` |
| SSD target | 与运行内核匹配的内核构建树；verbs / UBCORE / local 三种传输 | `make target TRANSPORT=verbs\|urma\|local` |
| CUDA HBM target | verbs 或 local target 要求 + CUDA Toolkit | `make target-hbm` |

- `DEPTH` 选择最大队列深度（256 / 512 / 1024 / 2048，默认 2048），调用方须用相同的 `MFLASHKV_IO_DEPTH` 编译
- Ascend 路径用两个 ACLSHMEM rank（DEVICE 持有链路、PEER_DEVICE 参与对称分配），每对 rank 需换新的 endpoint 文件与 bootstrap 端口

### 踩坑记录

| 问题 | 原因 | 解决方案 | 记录日期 |
|------|------|---------|----------|
| 加载 target 后 Linux 看不到盘 | target 模块独占 NVMe 控制器，unbind 原生驱动后块设备访问消失 | 加载前卸载文件系统、禁用该控制器 swap、停止所有 namespace 的 I/O；只读会话结束后 stop target、卸载模块、重新绑定原生驱动即可恢复原分区 | 2026-12-13 |
| 写示例可能毁掉文件系统 | 写路径绕过文件系统，从 namespace 1 起始按 4 KiB 块计数覆写 | 块内可能含分区表或文件系统元数据，覆写后重新绑定驱动也无法撤销；只在可覆写的离线专用 SSD 上跑写示例 | 2026-12-13 |
| endpoint 文件泄漏访问密钥 | target 导出的 endpoint 文件含访问密钥 | 使用全新的私有目录存放 endpoint 文件 | 2026-12-13 |
| 4 KiB 块大小前提不成立 | 块大小依赖主机页大小 | 加载 target 前用 `getconf PAGESIZE` 确认 SSD 主机为 4096 | 2026-12-13 |
| Ascend 构建依赖对不上 | 需要与已安装库同源码 revision 的 ACLSHMEM 头文件，HCCP 头文件来自 hcomm 9.2.2 | `make -C src/ascend check-deps` 只能检查路径，不能验证硬件支持与版本兼容性 | 2026-12-13 |

## 竞品快速对照

| 维度 | MFlashKV | Janus | HiSparse / ECHO | SolidAttention |
|------|----------|-------|-----------------|----------------|
| KV 层级 | HBM + 分离式远端 SSD 池（无 DRAM 层） | 本地 SSD | 主机 DRAM | 单节点本地 SSD |
| 模型侧是否改造 | 是（2-layer lookahead + Softmax Pool 训练进模型） | 否（模型当黑盒，推测预取 + 纠错读） | 否 | 否 |
| 读集何时确定 | 提前约 1.5 层，由模型直接给出最终读集 | 提前 d 层预测，目标层再精确重选 | 本层选择后才取数 | 跨步复用选择 |
| 关键路径上的读 | 无（纠错读被消除） | 有（预测漏掉的块） | 有 | 部分 |
| 实测对照 | — | MFlashKV 吞吐 1.5–1.8×、TPOT 降 48%–52% | MFlashKV 峰值吞吐高 25.3% | 论文列为相关工作，未给对照数据 |

> 论文把 Mooncake / LMCache / Strata / FlatCake / Tutti 归为「dense KV、读集在执行前已知」的 KV 存储路线，服务于前缀复用与 PD 分离；稀疏注意力每层读集依赖 hidden state，打破了这一前提。两者解决不同问题，不构成同类竞品。

## 参考资料

- [MFlashKV 论文（arXiv:2612.09588）](https://arxiv.org/abs/2612.09588) · [全文 HTML](https://arxiv.org/html/2612.09588v1)
- [MiniMax 官方博客：开源 MFlashKV](https://www.minimax.io/blog/mflashkv-open)
- [代码仓库 MiniMax-AI/MFlashKV](https://github.com/MiniMax-AI/MFlashKV)
- [MiniMax-M4 技术报告（§3.3.2 MFlashKV）](https://arxiv.org/html/2612.11484v1)
- [财联社：MiniMax 开源 MFlashKV（开源时间、99.4% 成本口径）](https://www.cls.cn/detail/2555540)
- 相关文档：[MSA 稀疏注意力](msa-sparse-attention.md)（上代 MSA，arXiv:2606.13392）· [MiniMax M 系列](minimax-series.md)（M4 规格与定价）

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-13 | 新建：合并 inbox/ai-knowledge-by-qoder-ai-native-agent-20261213.md 的 MFlashKV 事实问答条目，覆盖定位与开源范围、四层协同设计、实测性能、适用边界、构建要求与踩坑记录、竞品对照；模板「适用场景」表的典型客户列无公开案例，标 [⚠️ 待补充]；未收录阿里云视角的选型与打法内容（按内容归属红线，该部分归 alibaba-ai-hub/ai-infra/kvcachestore.md） |
