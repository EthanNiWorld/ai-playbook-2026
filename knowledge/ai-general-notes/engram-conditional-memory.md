# Engram 与 N-gram 条件记忆（Conditional Memory）

> 最后更新: 2026-12-25
> 领域: LLM
> 状态: Published

<!-- SUMMARY_START -->
**一句话说明**: Engram 是 DeepSeek 提出的**条件记忆**模块——用 n-gram 哈希查表替代部分矩阵乘，把静态短语知识存成 O(1) 可寻址的参数表；它是 MoE（条件计算）之外的第二条稀疏轴。
**核心价值**: 解释「容量与算力解耦」为什么能同时降本和涨点；判断谁原创（DeepSeek，2026-01）、谁跟进（Qwen、混元），以及各家「N-gram 表参数」为什么不能直接横比。
**相关产品（选填）**: [Qwen 系列](../../alibaba-ai-hub/maas/qwen.md)（N-gram Embedding，51B→328B）、[混元系列](../tencent/hunyuan.md)（Hy4 flash / Hy4.1 flash 的 Engram 64B）、[DeepSeek V 系列](../deepseek/deepseek-v-series.md)
<!-- SUMMARY_END -->

## 是什么

**Engram = 条件记忆（conditional memory）的具名实现**：在 Transformer 指定层挂一块「短语查表记忆」，输入最近 2～3 个 token，经多头哈希得到固定槽位，取出一组静态向量，再由当前隐状态算出的标量门控决定注入多少。

- **与 MoE 的分工**：MoE 是条件计算（每个 token 只算少数专家，负责动态推理）；Engram 是条件记忆（每个 token 只查少数槽位，负责静态知识/固定搭配）。两者共享同一池「稀疏参数」，构成容量分配问题。
- **与经典 N-gram 语言模型的区别**：不是计数式平滑模型，而是端到端训练的神经嵌入表 + 哈希碰撞缓解 + 上下文门控的现代模块。Engram 论文自述为 "modernizes classic N-gram embedding for O(1) lookup"。
- **与 RAG / 长上下文的区别**：RAG 是运行时外部检索、面向动态语料；Engram 是训练期固化进权重的静态参数记忆，零检索延迟、可按 token 确定性寻址。

## 论文溯源

### 原创归属

| 项 | 内容 |
|---|---|
| 论文 | *Conditional Memory via Scalable Lookup: A New Axis of Sparsity for Large Language Models* |
| 作者/机构 | Xin Cheng 等 21 人；DeepSeek（作者含北京大学王选计算机研究所合作者） |
| arXiv | 2601.07372，**v1 2026-01-12**，v2 2026-07-12 |
| 收录 | **ACL 2026 长文**（aclanthology 2026.acl-long.226） |
| 代码 | `deepseek-ai/Engram` |
| 结论 | **Engram 这一命名、模块设计与「条件记忆稀疏轴」框架均由 DeepSeek 提出** |

### 思想谱系（Engram 论文自述的前作）

| 时间 | 工作 | 贡献 |
|---|---|---|
| 1948 | Shannon N-gram 模型 | 论文明言 "Originating from Shannon's framework"；后续 Katz 1987、Kneser-Ney 1995 处理稀疏 |
| 2003 | Bengio et al. 神经语言模型 | 从计数查表转向神经表示 |
| 2016/2017 | **fastText**《Enriching Word Vectors with Subword Information》（Bojanowski et al.，arXiv:1607.04606，v1 **2016-07-15**，TACL） | 字符 n-gram 嵌入求和；Engram 称 "we revisit N-gram embeddings (Bojanowski et al., 2017) as a canonical instantiation" |
| 2017 | 《Hash Embeddings for Efficient Word Representations》（Tito Svenstrup et al.） | 多头哈希查表，Engram 的 K 头哈希直接沿用 |
| 2022-07-13 | **N-Grammer**《Augmenting Transformers with latent n-grams》（Google，arXiv:2207.06366） | 把 latent n-gram 增强接入 Transformer |
| 2025-01 | **Over-Tokenized Transformer**（ByteDance，arXiv:2501.16975，ICML 2025） | OverEncoding：n-gram 嵌入与词表嵌入平均；Engram 的主要基线 |
| 2025 | Byte Latent Transformer（Meta，Pagnoni et al.）、SCONE（Yu et al.）、Gemma 3n PLE（Google） | 同期前驱：字节级/句级静态嵌入、大规模 n-gram 表、逐层嵌入（PLE） |

> 一句话：**N-gram 查表思想起于 Shannon 1948，神经嵌入经典是 fastText（2016/2017），进 Transformer 是 N-Grammer（2022），升级为「与 MoE 并列的第二条稀疏轴」并命名为 Engram 的是 DeepSeek（2026-01-12）**。

## 核心原理（Engram 论文口径）

1. **取 2/3-gram，不做 1-gram**：1-gram 已被输入层词的 embedding 覆盖；只取 [2, 3] 阶。
2. **多头哈希查表**：每阶用 K=8 个独立哈希头，各自映射到素数大小表中的槽位；映射函数为轻量乘法-XOR 哈希，**只依赖 token 序列、不依赖隐状态**（确定性寻址）。
3. **词表压缩**：先做满射投影 P: V→V′（NFKC + 小写化等），把语义等价但 ID 不同的变体合并；128k 词表**有效词表约 -23%**（附录 23.43%），降低碰撞并提高表容量利用率。
4. **上下文感知门控**：查询向量取当前隐状态 h_t（已聚合全局上下文）、键取查表向量，二者 RMSNorm 后做标量门控 α∈(0,1)（sigmoid，只能衰减不能反号），再加权 Value 残差写回，位于该层 Attention / MoE 之前。
5. **短卷积补长模式**：深度可分离 Conv1D（核 4、扩张率 = N = 3）捕捉比 3-gram 更长但仍局部的模式，参数极轻。
6. **插在哪层**：消融显示第 2 层优于第 1 层（门控需要一轮注意力提供上下文）；Engram-27B 插第 2、15 层（共 30 层）。
7. **多分支残差适配**：默认骨架为 mHC 多分支残差（M=4，arXiv:2512.24880）；W_V 共享、各分支独立 W_K，投影可融合成单个 FP8 GEMM。

### 容量分配律（论文核心贡献）

- 稀疏参数预算里，**MoE 份额 ρ 与 Engram 份额此消彼长**；测试拟合出 **U 型曲线**：最优 ρ ≈ **75%～80%**（Engram 约占稀疏参数预算 20%～25%），且该最优偏好在受检规模内稳定。
- 论文归因：Engram 把浅层从「静态模式重建」中解放出来（等效加深网络，LogitLens/CKA 佐证），并把注意力容量释放给全局上下文。

### 效果（Engram-27B vs 同参数量、同 FLOPs 的 MoE-27B）

- 知识类：CMMLU +4.0、MMLU +3.4（摘要）/ +3.0（正文表 1；两处口径不一致）
- 推理类更大：BBH +5.0、ARC-Challenge +3.7
- 代码/数学：HumanEval +3.0、MATH +2.4
- 长上下文检索：Multi-Query NIAH 84.2 → 97.0
- 消融（掉分最大三项）：去掉上下文门控、去掉多分支融合、去掉 tokenizer 压缩
- 基础设施：确定性寻址支持运行时从 host memory（PCIe）预取，与计算重叠，开销可忽略

## 关键选型维度（选填）

| 维度 | 选项 A | 选项 B | 怎么选 |
|------|--------|--------|--------|
| 记忆放哪 | 驻留显存（HBM） | Host DRAM + 预取（offload） | 显存紧张、表大（几十～几百 B）选 offload；时延敏感且显存充裕可驻留 |
| 记忆形态 | 静态查表（Engram / PLE / N-gram Embedding） | 动态检索（RAG / 长上下文） | 固定搭配、世界知识、感知容量走查表；可变、时效性语料走 RAG |
| 容量分配 | 偏记忆（ρ↓） | 偏计算（ρ→100% 纯 MoE） | 论文口径最优 ~75-80% MoE；两端都掉点（U 型），不要「全换查表」 |
| 插入层 | 浅层（如第 2 层） | 中层（如第 15 层 / Hy 的第 21、31 层） | 浅层承担早期卸载、中层提供强门控，通常双层搭配 |

## 关键认知框架（选填）

- **判断**：N-gram 查表是「参数容量」的新来源，不是「算力」的新来源。
  **依据**：Qwen 4-35B-A3B 的 20B 表默认放 pinned host memory（FP8 约 20.5 GB），可异步预取；NVIDIA GB300 实验标题的 "176B" = 125B 主干 + 51B N-gram 表（总足迹而非激活）。 **适用边界**：表能卸载不代表免费——host 内存与 CPU 查表调度会成为新瓶颈。
- **判断**：门控与词表压缩等配套，比「表本身」更决定成败。
  **依据**：去掉门控 / 多分支融合 / tokenizer 压缩是消融掉分最大三项；OverEncoding（简单平均进输入层）在稀疏 MoE 上无显著收益。 **适用边界**：不建在 MoE 主干的纯稠密模型，结论需重新验证。
- **判断**：这类模块的价值不止知识问答，**推理/长上下文收益反而更大**。
  **依据**：Engram 论文 BBH +5.0、Multi-Query NIAH 84.2→97.0 高于 MMLU 增幅；机理为浅层卸载 + 注意力容量释放。 **适用边界**：均为论文内部评测，公共 harness 尚未统一，跨厂商横比仍应看同任务 PoC。

## 各厂商实现对照（选填）

| 实现 / 项目 | 机制差异 | 适用前提 / 取舍 | 来源 |
|-------------|----------|-----------------|------|
| **DeepSeek Engram**（2026-01-12） | 原始方案：[2,3]-gram × 8 哈希头 + 标量门控 + 短卷积 + mHC 多分支；给出 U 型分配律 | 论文与官方代码；Engram-27B/40B 实验，未标注随某个商用型号上线 | arXiv:2601.07372 |
| **Qwen N-gram Embedding**（2026-08-26 起） | 确定性查表、不进每 token 矩阵乘预算、可卸载 host memory 异步预取，**仅前部一层**；Qwen3.8-Flash 51B → Qwen4-Max 328B → Qwen4-35B-A3B 20B | 官方自认受 Gemma 3n PLE / DeepSeek Engram 启发；适配信息不足时硬件/框架层需注意 pinned host memory | Qwen 官方博客，见 [qwen.md](../../alibaba-ai-hub/maas/qwen.md) |
| **腾讯混元 Engram**（2026-11-16 起） | bigram+trigram、按阶 8 头、每头哈希词表 10.3M、每阶 768 维（8×96）、嵌表参数 63.4B；插在 0-indexed 第 1/11/21/31 层 | Hy4 flash 224B（含 64B Engram）/ Hy4.1 flash 220B（含 63.5B Engram）；与混合注意力 + LatentMoE 组合，官方口径 KV cache 仅为 Hy3 的 1/24 | 官方 README，见 [hunyuan.md](../tencent/hunyuan.md) |
| **Google Gemma 3n PLE**（2025） | Per-Layer Embeddings：逐层小嵌入表，从 host memory 取用 | Qwen 官方并列引用的另一条启发来源 | Engram 论文参考文献；Qwen 官方博客 |

> 其他同期工作：Byte Latent Transformer（Meta）、SCONE（Yu et al., 2025，偏推理且需额外 f-gram 模型，未被 Engram 用作基线）。

## 常见误区

| 误区 | 事实 |
|------|------|
| Engram 是 Qwen 先做的（因 Qwen4 的 328B N-gram Embedding 很显眼） | 原始论文是 DeepSeek 2026-01-12（ACL 2026）；Qwen 2026-08 起跟进并自认受 Gemma 3n PLE / DeepSeek Engram 启发 |
| 就是传统 N-gram 统计语言模型 | 是端到端训练的神经哈希嵌入表 + 上下文门控，不是计数平滑模型 |
| 加了 N-gram 表就能涨点 | 消融显示门控、词表压缩、多分支融合是关键配套；简单平均进输入层（OverEncoding）在稀疏 MoE 上收益有限 |
| 参数容量越多越好、可以把专家全换成查表 | U 型分配律：最优 MoE 份额约 75-80%，两端都掉点 |
| 涨的主要是知识类任务 | 推理 / 代码 / 数学 / 长上下文检索增幅更大（浅层卸载 + 释放注意力） |
| 各家「N 亿 N-gram 参数」可直接横比 | 口径不同：Qwen 报「总足迹」（125B 主干 + 51B 表 = 176B）、混元报「含 Engram 的总参」（224B 含 64B）、DeepSeek 用同参数量同 FLOPs 对比 |

## 参考资料

- [原论文] Conditional Memory via Scalable Lookup - https://arxiv.org/abs/2601.07372（arXiv abs 与 HTML 全文；作者、v1 2026-01-12、ACL 2026）
- [收录版] ACL Anthology 2026.acl-long.226 - https://aclanthology.org/2026.acl-long.226.pdf
- [官方代码] deepseek-ai/Engram - https://github.com/deepseek-ai/Engram
- [前作] fastText: Enriching Word Vectors with Subword Information - https://arxiv.org/abs/1607.04606（v1 2016-07-15）
- [前作] N-Grammer: Augmenting Transformers with latent n-grams - https://arxiv.org/abs/2207.06366（v1 2022-07-13，Google）
- [前作] Over-Tokenized Transformer: Vocabulary is Generally Worth Scaling - https://arxiv.org/abs/2501.16975（arXiv:2501.16975；ByteDance；ICML 2025）
- [二手解读] Engram 完全拆解：条件记忆——MoE 之外的第二条稀疏轴 - https://pinghaoyang.com.cn/articles/insights/posts/engram-conditional-memory/（设计细节交叉核对；文中「摘要 +3.4 / 表 1 +3.0」不一致已标注）
- [厂商实现] Qwen 系列（N-gram Embedding 51B / 328B / 20B） - [qwen.md](../../alibaba-ai-hub/maas/qwen.md)
- [厂商实现] 混元 Hy4 flash / Hy4.1 flash（Engram 63.5B、8 头、10.3M 哈希词表） - [hunyuan.md](../tencent/hunyuan.md)
- [工程侧] DeepSeek 推理基础设施（TileKernels 含 Engram 算子；昇腾适配暂不支持 Engram CPU offload） - [deepseek-inference-infra.md](../deepseek/gpu-infra/deepseek-inference-infra.md)
- [工程侧] Qwen4-35B-A3B 生产部署（20B N-gram 表默认 pinned host memory，FP8 约 20.5 GB） - [README.md](inference-serving-stack/qwen4-35b-a3b-production-serving/README.md)
- [关联概念] 开源权重下的 API 定价下限（N-gram / PLE 类容量卸载） - [open-weights-api-pricing-floor.md](open-weights-api-pricing-floor.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-25 | 新建：从「Engram 是谁先搞的」问答沉淀——论文溯源（DeepSeek arXiv:2601.07372，v1 2026-01-12，ACL 2026）、思想谱系（Shannon 1948 → fastText → Hash Embeddings → N-Grammer → OverEncoding → Engram）、Engram 设计要点与 U 型分配律、三家实现对照（DeepSeek / Qwen / 混元 + Gemma 3n PLE）与参数口径误区 |
