# Prefill / Decode 瓶颈（Compute-bound 与 Memory-bandwidth-bound）

> 最后更新: 2026-12-01
> 领域: AI Infra / LLM Inference
> 状态: Published

<!-- SUMMARY_START -->
**一句话说明**: Prefill 一次处理 N 个 token，是矩阵×矩阵（GEMM），算力打满；Decode 一次处理 1 个 token，是矩阵×向量（GEMV），时间花在从显存读权重和 KV Cache 上——同一份权重、同一个模型，瓶颈资源完全不同
**核心价值**: 每个 GPU 推理优化手段只对某一种瓶颈资源有效；先判断卡在算力还是带宽，再选手段，否则会调错旋钮（如实测中调大 prefill budget 让 decode 略快、TTFT 与总吞吐反而变差）
**相关产品**: [vLLM](vllm.md), [SGLang](sglang.md), [Mooncake](Mooncake.md), [EPD 分离](epd-disaggregation.md), [推测解码](../speculative-decoding.md), [KVCacheStore](../../../alibaba-ai-hub/ai-infra/kvcachestore.md), [第一性原理教学页（交互）](qwen3.8-27b-deploymentTest/inference-first-principles.html)
<!-- SUMMARY_END -->

## 是什么

大模型推理分两个阶段：

- **Prefill**：一次性处理用户输入的全部 prompt，为每个 token 算出 K、V 并写入 KV Cache。输入长度 N 通常是几千到几十万 token
- **Decode**：逐个生成 token。每生成 1 个 token，都要把整个模型跑一遍前向计算，只是输入长度为 1

两个阶段用的是同一份权重，区别只在**一次喂多少 token**。这个差别决定了：Prefill 的瓶颈是 GPU 算力（compute-bound，功耗顶到 TDP），Decode 的瓶颈是显存带宽（memory-bandwidth-bound，功耗平稳、远低于峰值）。

## 核心原理

### 一个 decode 步骤里发生了什么

Decode 的主要工作是**读**，不是写（以 72B、bf16 模型为例，数值为按参数量推算）：

| 步骤 | 动作 | 数据量 |
|------|------|--------|
| 1. 读权重 | 把全部模型参数从显存读一遍 | 约 144 GB |
| 2. 读 KV Cache | 新 token 的 Query 与上下文中全部历史 token 的 K、V 做注意力 | 每 token 约 320 KiB × 上下文长度；128K 上下文 ≈ 40 GiB |
| 3. 算注意力 | Q·Kᵀ、softmax、加权求和 V | 计算量小 |
| 4. 算 FFN | 新 token 的隐状态过 MLP（矩阵×向量） | 计算量小 |
| 5. 采样 | logits 中选出下一个 token | 词表大小 × 几字节 |
| 6. 写 | 把新 token 的 K、V 追加到 KV Cache | 约 320 KiB |

读是 GB～TB 级，写是几百 KB 级。GPU 大部分时间在等数据从显存搬过来，Tensor Core 是闲着的。单 token KV 的估算公式 `2 × 层数 × KV 头数 × 头维度 × 元素字节数` 与 72B 模型的取值见 [KVCacheStore](../../../alibaba-ai-hub/ai-infra/kvcachestore.md)。

### 为什么是两种瓶颈：算术强度

算术强度 = 每从显存读 1 字节做多少次浮点运算（FLOP/byte）。GPU 有一个平衡点，高于它算力先耗尽，低于它带宽先耗尽。

- **Prefill（N 个 token 一起算）**：每个权重读 1 次，被 N 个 token 复用 → 强度 ≈ N FLOP/byte（bf16 下每权重每 token 做约 2 FLOPs、占 2 字节）。N 为几千时远高于平衡点 → compute-bound
- **Decode（batch 为 B）**：每个权重读 1 次，只服务 B 个 token → 强度 ≈ B FLOP/byte。单条请求时 B = 1 → memory-bound

平衡点的量级：H100 SXM 约 989 TFLOPS（BF16 稠密）÷ 约 3.35 TB/s ≈ 295 FLOP/byte（NVIDIA 公开规格值，取整用于估算）。也就是说 Decode 的 batch 要到约 300 才能把算力喂饱，而 batch 上限又被 KV Cache 容量卡住。

**单流 decode 上限的估算方法**（仅含权重读取，为理论上限）：每 token 读取量 ≈ 参数量 × 每参数字节数；上限 ≈ 显存带宽 ÷ 每-token 读取量。例：27B 参数、FP8 权重（1 字节/参数）→ 每 token 约 27 GB；显存带宽 1,344 GB/s（RTX PRO 5000 Blackwell 72GB，GDDR7，规格见[教学页](qwen3.8-27b-deploymentTest/inference-first-principles.html)）→ 约 50 tok/s。式子里没有任何算力项。

### 长上下文下的第二道墙

Decode 每步不仅要读全部权重，还要读全部 KV。KV 读取随上下文长度线性增长：128K 上下文时光读 KV 约 40 GiB，按 3.35 TB/s 约 12 ms，与权重读取同量级。这是 KV 压缩（FP8 KV、MLA、稀疏注意力）和 KV 分层存储价值的来源。

## 关键选型维度

> 先定位阶段与瓶颈资源，再选择优化手段。

| 瓶颈表现 | 阶段 / 资源 | 有效手段 | 无效或可能有害的手段 |
|----------|-------------|----------|----------------------|
| TTFT 长，Prefill 功耗顶到 TDP | Prefill / 算力 | 提升算力（更多卡、更高 FLOPS）；前缀缓存减少重算；PD 分离让 Prefill 不被 Decode 拖累 | 提高显存带宽 |
| 单流生成慢（TPOT 高） | Decode / 带宽 | 更高显存带宽；减小每 token 读取量（权重量化、KV 压缩、稀疏注意力）；MTP / 投机解码提高每次读取的产出 | 换算力更强但带宽不变的 GPU |
| 聚合吞吐上不去 | Decode / 算术强度低 | 增大 batch；但受 KV 容量限制，需 KV 分层存储扩容 | 只加卡不调 batch |
| 长上下文越聊越慢 | Decode / KV 读取 | KV 压缩、稀疏注意力 | 加算力 |
| 调大 prefill budget 后 Decode 略快、TTFT 与总吞吐变差 | Prefill 与 Decode 争抢同一 GPU | PD 分离 | 继续加大 prefill budget |

最后一行的知识库实证（[NATIVE_SWEEP_README 4.1](qwen3.8-27b-deploymentTest/NATIVE_SWEEP_README.md)，Qwen3.8-27B NVFP4、TP2 单实例、FP8 KV、MTP=3，并发 25）：`max-num-batched-tokens` 从 32768 提到 40960，TPOT P50 34.63 ms → 31.98 ms，但 TTFT P50 7.08 s → 10.12 s、总 TPM 440,997 → 422,791（-4.1%）。

## 最佳实践

### 可迁移场景（推荐）

- 凡是「每次只处理 1 个样本，却要读全部模型」的 serving 场景（召回、 embedding 服务、小 batch 在线推理）都适用同一判断：先算算术强度，再决定加算力还是加带宽
- 读压测报告时先用功耗与 TTFT / TPOT 的形态反推瓶颈类型，再判断某个参数调整是否对症

## 常见误区

| 误区 | 事实 |
|------|------|
| Decode 逐字生成是在往内存写 | 主体是从显存读全部权重和全部 KV；写入只有新 token 的 K、V，几百 KB 级 |
| GPU 功耗远低于 TDP 说明推理没跑满、有问题 | Decode 是带宽瓶颈，算力空闲是正常现象；Prefill 才会顶到 TDP |
| 换算力更强的 GPU 能加快单流 decode | 单流 decode 上限由显存带宽 ÷ 每-token 读取量决定，与 FLOPS 无关 |
| Prefill 一定是算力瓶颈 | 算力瓶颈成立的前提是每次调度的 token 数足够多；很短的 prompt 或很小的 batch 下强度同样上不去 |
| batch 越大越好 | 大 batch 提高算术强度，但加重队头阻塞、拉长 TTFT；总吞吐、TTFT、TPOT 三条曲线要一起看 |
| 生成的是一个个汉字 | 生成的是 token，一个 token 可能是一个字、半个词或一个英文单词的一部分 |

## 参考资料

- [知识库实测] [NATIVE_SWEEP_README](qwen3.8-27b-deploymentTest/NATIVE_SWEEP_README.md) — prefill budget 对照
- [知识库教学页] [推理第一性原理（交互计算器）](qwen3.8-27b-deploymentTest/inference-first-principles.html)
- [知识库文档] [AI 存储超级周期](../ai-memory-supercycle.md) — decode 带宽墙；[KVCacheStore](../../../alibaba-ai-hub/ai-infra/kvcachestore.md) — KV 容量与 batch 上限
- [官方规格] NVIDIA H100 Tensor Core GPU - https://www.nvidia.com/en-us/data-center/h100/ （TFLOPS 与显存带宽取整用于估算）
- [论文] Pope et al., *Efficiently Scaling Transformer Inference*, arXiv:2211.05102 — KV Cache 与 prefill/decode 算术强度的经典分析 [⚠️ 待验证：本次未抓取原文，引用前核对编号]

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-01 | 创建：decode 步骤拆解、算术强度推导、瓶颈—手段对照表、常见误区；省略「各厂商实现对照」节（物理瓶颈与厂商无关，无对应素材） |
