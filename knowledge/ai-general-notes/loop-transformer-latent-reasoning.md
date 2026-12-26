# Loop Transformer 与隐式推理（循环深度）

> 最后更新: 2026-12-26
> 领域: LLM / AI Engineering
> 状态: Published

<!-- SUMMARY_START -->
**一句话说明**: Loop Transformer 让同一组层循环执行多遍，把「参数量」与「有效计算深度」解耦——独立权重不增、每 token 多算几遍；学术侧 2018 起源、2024 已有已训基座改造方法、2025 出现标志性规模化验证，工程侧 2026 年扩展到 Dory、GLM-5.4 与 xAI 披露的万亿参数级路线
**核心价值**: 给出「从头训 vs 改造已训基座」的深度 Scaling 路径判断，区分机制原创与工程规模推进，并覆盖门控、KV 复用、混合循环数等常见工程配套及其延迟代价
**相关产品**: [GLM 系列](../zhipu/glm-series.md), [Grok 系列](../xai/grok-series.md), [推理深度控制](reasoning-effort.md)
<!-- SUMMARY_END -->

## 是什么

标准 decoder-only Transformer 的每一层在一次前向计算中只执行一次，每个 token 经过的层数等于模型的物理层数。Loop Transformer 把中间连续的若干层划成一个块，隐状态穿过块后带着当前状态折返回块的第一层再走一遍，循环 \(R\) 遍才交给后续网络；每一遍复用同一套物理权重，变化的只有层间流动的隐状态。

结果是**参数量与有效计算深度解耦**：存下来的权重不变，但每个 token 实际经历的层计算次数随 \(R\) 线性拉长。

大白话：不加盖新楼层，而是让工人把同一层楼多跑几遍——图纸（参数）不变，活干得更细，但每趟花的时间更久。

### k 的含义与实现边界

把共享层块记为 \(F_\theta\)，跨轮更新可抽象为 \(H^{(t)}=F_\theta(H^{(t-1)})\)。\(k=2\) 只表示同一层块执行两遍，不是训练两个模型，也不是把总参数乘 2。

NVIDIA Dory1.0 给出了明确参照：72 个物理层分为 16 层输入块、40 层共享循环块、16 层输出块；有效深度为 \(32+40k\)，训练采样 \(k\in\{1,2,3,4\}\)。因此 \(k\) 是循环次数的通用记号，不属于 GLM 或 xAI。即使两个模型都写 \(k=2\)，仍需分别核对循环块范围、输入重注入、跨轮门控、KV Cache、固定 / 采样轮数和早退策略，不能外推为同一实现。

## 核心原理

### 两类任务的收益差异

1. **推理型任务受益于更多有效计算**：数学、长上下文、代码这类需要沿多步因果链持续推演的任务，推理链越长，循环带来的额外深度收益越大。
2. **记忆型任务受益于更多参数**：知识记忆类任务提升有限——loop 增加的是计算深度而非参数容量。

同时表现为**隐式推理**：一部分原本要写成思维链 token 的推演，转移到循环带来的额外深度中完成——官方消融中思维链平均缩短 10%-14%。

### 从头训的难点（官方口径）

权重共享虽提高参数效率，但**在同等预训练算力下，效果仍不如不共享权重的模型**。这是 loop 结构虽早被提出、却长期未成为主流的根本原因。

### 改造已训基座的三项工程配套

以 GLM-5.4 为样本，把一个已完成预训练的标准模型改造成 Loop Transformer 需要：

| 工程 | 解决的问题 | 做法 |
|------|-----------|------|
| 门控渐进更新 | 直接用每轮输出覆盖隐状态会使激活范数随轮数膨胀，后续层收到偏离原分布的表示 | 每轮独立逐 token 门控，按比例将该轮候选变化写回残差流；训练后形成「第 1 轮建全局草稿、第 2 轮精炼」的分工 |
| KV Cache 全局共享 + 滑窗独立 | 朴素做法为每轮保留一整份 KV，显存随轮数成倍增长 | 后一轮复用前一轮选出的稀疏 KV，仅为最近窗口保留新一轮 KV |
| 复用稀疏注意力索引 | 每轮重跑索引器增加检索开销 | 后一轮直接复用前一轮索引器生成的索引 |

## 关键认知框架

### 核心洞察 1：深度 Scaling 的两条路径——从头训 vs 改造

- 手里**没有**现成大模型、预算充足 → 从头预训练 loop 结构（Huginn / Ouro 路线）
- 手里**已有**大模型、预算有限 → 在已训好的基座上继续训练改造（GLM-5.4 路线），追加算力小得多，且门控留有退回原版的路径
- 为什么重要：GLM-5.4 的官方观测是同等预训练算力下 loop 从头训不如普通模型，因此改造是已有强基座时的低追加成本路径；但 Huginn、Ouro 与 xAI 披露的 3.6T 路线说明从头训仍在持续发展，不能把「改造」写成唯一现实路径
- 可迁移场景：评估任何厂商宣称的「参数量不变、智能上限提升」是否属于此类路线

### 核心洞察 2：收益集中在推理型任务，代价是延迟

- GLM-5.4 官方 30B 同参数量消融（训练算力 +约 10%）：AIME25 19.17 → 30.42、GPQA Diamond 47.58 → 56.26、AA-LCR 40.33 → 47.67，而 MMLU-Pro 仅 71.65 → 75.05；思维链平均缩短 10%-14%
- 规律：推理链越长收益越大（数学 / 长上下文 / 代码），知识记忆型任务收益有限
- 代价：每 token 延迟随循环轮数线性上升；GLM-5.4 固定跑 2 遍、不做早退
- 为什么重要：loop 不是「更便宜的推理」，而是「用延迟换深度」——与 reasoning_effort「用 token 换深度」是两种不同的深度来源
- 可迁移场景：延迟敏感场景不应默认选 loop 模型；批处理 / 深度调试场景更合适

### 核心洞察 3：口径陷阱——固定参数量 ≠ 固定算力

GLM-5.4 的消融固定的是参数量，循环版多花了 10% 训练算力、推理时还要多跑一段循环，因此它回答不了「同等算力下谁更划算」。读任何 loop 收益数据前先确认对照固定的是什么。

## 论文溯源：原创研究 vs 工程实现

| 节点 | 时间 | 性质 | 原创贡献 / 工程要点 |
|------|------|------|---------------------|
| Universal Transformers（Dehghani、Gouws、Vinyals、Uszkoreit、Kaiser；arXiv:1807.03819，v1 2018-07-10；ICLR 2019） | 2018 | 🌟 原创研究、严格意义首次实验 | University of Amsterdam、DeepMind、Google Brain 团队明确提出沿深度循环并共享 self-attention / transition 权重，加入逐位置 ACT 动态停止；论文自身已完成翻译、bAbI、LAMBADA 等实验 |
| Looped Transformers as Programmable Computers（Giannou et al.，arXiv:2301.13196，v1 2023-01-30；ICML 2023） | 2023 | 🌟 理论与可编程性研究 | 用固定 13 层 looped Transformer 模拟计算机和迭代算法；属于术语与理论谱系，不是现代开放权重 LoopLM 的首次训练 |
| Relaxed Recursive Transformers（Bae、Fisch、Harutyunyan、Ji、Kim、Schuster；arXiv:2410.20672，v1 2024-10-28；ICLR 2025） | 2024 | 🌟 方法原创 | 从标准预训练 Transformer 初始化，只保留一个重复执行的独立层块，再以 depth-wise LoRA 放松严格权重绑定；展示 recursive Gemma 1B，证明「已训基座改造」早于 GLM-5.4 |
| Huginn（Geiping et al.，arXiv:2502.05171，v1 2025-02-07） | 2025-02 | 🌟 标志性规模化公开验证 | ELLIS Institute Tübingen / Max Planck / Tübingen AI Center、University of Maryland、Lawrence Livermore 等合作；3.5B 参数 / 800B token；prelude–循环块–coda；训练随机采样轮数，测试时可展开到任意深度 |
| Ouro / LoopLM（Zhu et al.，arXiv:2510.25741，v1 2025-10-29） | 2025-10 | 🌟 规模化与自适应计算研究 | ByteDance Seed、UC Santa Cruz、Princeton、Mila、北京大学、CMU 等参与；7.7T token 预训练；1.4B / 2.6B；熵正则目标学习深度分配。Huginn 已从头预训练，Ouro 不是“第一次从头训” |
| ELR / Dory1.0（Ladhak、Acharya、Akle Serano、Sun、Ginsburg、Puvvada 等，NVIDIA；arXiv:2610.12582 / 2611.03998） | 2026-10 / 11 | 🌟 方法原创 + 工程实现 | ELR 引入门控状态更新、同一 optimizer update 混合循环数、loop index / budget 条件化与 last-loop KV；Dory1.0 将 4B 模型做成单一 checkpoint 支持 \(k=1,2,3,4\) |
| Inkling 2 Mini（Thinking Machines） | 2026-11 | 工程实现 | 26.4B looped Transformer，开源 |
| **GLM-5.4（智谱）** | 2026-11-23 | **工程实现（🔧 组合创新）** | 在数百 B 已训 GLM-5 基座上改造；中间 28 层固定循环 2 遍；逐 token 门控 + KV 远共享近重算 + 稀疏索引复用。官方明确承认 Universal Transformer 起源，不是架构首创 |
| Grok 4.8 / 1.8T 与未命名 3.6T（xAI / SpaceX） | 2026-12 | 厂商披露的工程路线 | 1.8T 被选为 Grok 4.8；3.6T 明确从头训练、\(k=2\)。若最终实现将推进规模记录，但机制不首创；截至 2026-12-26 未检索到技术报告或结构细节，不能断言其引用 / 采用某篇论文 |

**趋势判断**：已工程化的机制包括权重共享循环块、三明治层布局、门控状态更新、混合循环数、last-loop KV 与跨轮稀疏 KV 复用；尚未收敛的是自适应 / 弹性轮数在旗舰规模上的稳定收益、循环数与模型规模继续增加后的收益，以及不同 KV 策略在统一算力口径下的比较。Ouro 与 Dory 已探索自适应或弹性轮数，GLM-5.4 的固定两轮与开放问题不能代表全行业尚未工程化。

## 各厂商实现对照

| 实现 | 训练路径 | 公开规模 | 轮数 | 工程机制 / 未知项 |
|------|----------|----------|------|------------------|
| Relaxed Recursive Transformers | 已训标准模型改造 | recursive Gemma 1B 等 | 重复独立层块 | depth-wise LoRA 放松严格绑定 |
| Huginn | 从头预训练 | 3.5B / 800B token | 训练随机采样，测试可变 | prelude–共享循环块–coda |
| Ouro / LoopLM | 从头预训练 | 1.4B / 2.6B，7.7T token | 熵正则学习深度分配 | 自适应退出与知识操纵研究 |
| Dory1.0 | 先以 \(k=1\) 预训练，再引入混合轮数 | 4B | 单一 checkpoint 支持 \(k=1,2,3,4\) | 16+40+16 层块；last-loop KV |
| GLM-5.4 | 已训 GLM-5 基座改造 | 官方博客称约 750B | 中间 28 层固定 2 遍 | 逐 token 门控；稀疏 KV 远共享近重算；索引复用 |
| Grok 3.6T | 从头训练 | 3.6T，未拆总参 / 激活参 | \(k=2\) | 循环块、门控、KV、注意力与早退均未公开 |

> 产品事实分别见 [GLM 系列](../zhipu/glm-series.md) GLM-5.4 小节与 [Grok 系列](../xai/grok-series.md) 型号深度笔记。

## 最佳实践

### 可迁移场景（推荐）

- **售前判断厂商「深度 Scaling」叙事**：先问「是从头训还是改造基座」「对照固定的是参数量还是算力」，两个问题即可定位技术成色
- **选型**：需要深度调试 / 多步推理且可容忍延迟 → loop 模型；需要按量计费 API 或低延迟 → 非循环模型（loop 模型常先以订阅制落地）
- **非 AI 类比**：迭代法求解——同一套算子反复施加直至收敛，算子不变、迭代次数换精度

## 常见误区

| 误区 | 事实 |
|------|------|
| Loop Transformer 是智谱或 xAI 首创 | 2018 Universal Transformer 是机制源头，2025 Huginn / Ouro 推动规模化；GLM-5.4 与 Grok 均属后续工程路线 |
| GLM-5.4 是第一个改造已训基座的模型 | 2024 Relaxed Recursive Transformers 已有明确方法与 recursive Gemma 1B；GLM-5.4 的贡献必须限定为数百 B 旗舰规模及 KV / 索引配套 |
| 两个模型都写 k=2，就是同一实现 | k 只表示循环次数；循环层范围、跨轮状态、KV、训练路径与早退均可能不同 |
| Loop 省算力 | 减少独立权重规模不等于训练 / 推理计算量下降；每 token 层执行与延迟随轮数增加 |
| 参数量不变 = 没有成本 | 训练追加算力、推理多跑循环、KV 需专门复用设计 |
| Loop 收益数据可直接横向比较 | 需确认对照固定的是参数量还是算力（GLM-5.4 固定参数量，训练多花约 10%） |
| Loop 与 reasoning_effort 是同一类旋钮 | 前者在架构内部用循环换深度，后者在 token 流中用思考长度换深度 |

## 参考资料

- [学术论文] Dehghani et al., Universal Transformers, arXiv:1807.03819, v1 2018-07-10, ICLR 2019 - https://arxiv.org/abs/1807.03819
- [学术论文] Giannou et al., Looped Transformers as Programmable Computers, arXiv:2301.13196, v1 2023-01-30, ICML 2023 - https://arxiv.org/abs/2301.13196
- [学术论文] Bae et al., Relaxed Recursive Transformers, arXiv:2410.20672, v1 2024-10-28, ICLR 2025 - https://arxiv.org/abs/2410.20672
- [学术论文] Geiping et al., Scaling up Test-Time Compute with Latent Reasoning: A Recurrent Depth Approach, arXiv:2502.05171, v1 2025-02-07 - https://arxiv.org/abs/2502.05171
- [学术论文] Zhu et al., Scaling Latent Reasoning via Looped Language Models, arXiv:2510.25741, v1 2025-10-29 - https://arxiv.org/abs/2510.25741
- [学术论文] Ladhak et al., One Model to Loop Them All: Elastic Latent Recurrence for Language Models, arXiv:2610.12582, v1 2026-10-08 - https://arxiv.org/abs/2610.12582
- [学术论文] Fishman et al., Dory1.0-4B: A Looped Normalized-GPT, arXiv:2611.03998, v1 2026-11-02 - https://arxiv.org/abs/2611.03998
- [官方文档] 智谱 GLM-5.4 官方研究博客（Loop 架构、三项改动、30B 消融）- https://www.zhipuai.cn/zh/research/164
- [厂商负责人披露] Musk，Grok 4.8 改选 1.8T looped 与 3.6T 开训 - https://x.com/elonmusk/status/2136222634945790377
- [厂商负责人披露] Musk，3.6T / k=2 / 约 130T token horizon / 220k GB300 - https://x.com/elonmusk/status/2136508265571721228
- [厂商负责人披露] Musk，3.6T 从头训练 - https://x.com/elonmusk/status/2133751013802668205
- [第三方核对] CellCog，Grok 3.6T 时间线、预测属性与未命名说明 - https://cellcog.ai/blog/spacex-3-6t-model-20-days-training/
- [技术分析] Tianyang Liu, Looped Transformer（GLM-5.4 层布局 / 门控 / KV 细节）- https://leoii22.com/blog/2026/looped-transformers/zh/ [⚠️ 待官方文档核对]

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-26 | 合并：补充 Relaxed Recursive Transformers、ELR / Dory 与 Grok 工程节点；纠正基座改造首创、首次从头预训练和自适应计算尚未工程化的过宽表述；新增 k 口径与跨厂商实现对照 |
| 2026-11-30 | 新建：从 inbox/ai-knowledge-by-qoder-ai-native-agent-20261130.md 提炼（GLM-5.4 调研附概念洞察），含两种收益机制、改造已训基座三项配套、三条认知框架、论文溯源表与工程吸收趋势 |
