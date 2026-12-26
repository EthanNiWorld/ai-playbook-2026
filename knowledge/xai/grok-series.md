# Grok 系列

> 最后更新: 2026-12-26
> 所属厂商: xAI
> 产品类别: MaaS
> 状态: Published
> 公司 / 组织: [xAI（SpaceX Super Intelligence）](general_intro.md)

<!-- SUMMARY_START -->
**定位**: xAI 的 Grok 模型系列；本文覆盖当前在售旗舰 Grok 4.7，以及 2026 年 12 月披露的 Loop Transformer 训练路线（Grok 4.8 / 未命名 3.6T），不是全量现役型号清单。
**当前主推**: Grok 4.7（Model ID `grok-4.7`）——文本 + 图像输入 → 文本输出，500K 上下文，面向长时 coding、Agent 工具调用与知识工作。
**适用**: Grok 4.7 的选型、接入与报价；跟踪 Grok 4.8 的 1.8T looped 路线，以及未命名 3.6T looped 模型的训练与蒸馏 / RL 评估方向。
**不适用**: 需要 Grok 4.8 或 3.6T 的已发布规格、可调用接口或生产验收结论；两者均不能按已正式交付处理。
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 优先选用场景 |
|------|------|--------------|
| Grok 4.7 | 旗舰（当前主力） | Agentic 编码、长文档与知识工作；图像输入理解；需要 xAI 旗舰能力的通用对话 |
| Grok 4.7 Fast | 旗舰·高速档 | 同一模型部署在更快基础设施上，对输出速度敏感且能接受 2 倍单价的场景；官方文档称仅在 Cursor 与 Grok Build 提供 [⚠️ 待验证] |

> 规格与定价见下文「当前型号规格」「定价概览」。Grok 4.6 在售但非主力，Grok 4.8 与 3.6T 为路线图，均不列入本表。

> 📌 **路线图**：
> - **Grok 4.8 / 1.8T looped**：截至 2026-12-24 的 Musk 自报口径为已进入 RL，圣诞节后不久至少发布 beta；正式状态仍待官方产品文档确认。[⚠️ 待验证]
> - **未命名 3.6T looped**：截至 2026-12-25 处于训练阶段，约 20 天是预测而非完成实测；未公布正式名称、Model ID、API、定价或公开 benchmark。[⚠️ 待验证]

## 模型演进与迭代方向

**演进主线**: 本素材只确认 Loop 架构进入 Grok 4.8 的候选实现，并继续扩展到从头训练的 3.6T 模型；更完整的代际关系未公开。

| 模型 / 版本 | 发布或状态披露时间 | 关键技术变化 | 能力与成本影响 | 迭代方向 / 产品意图 |
|-------------|--------------------|--------------|----------------|---------------------|
| Grok 4.7 | 2026-09-21 | 官方推荐用于代码与对话；支持文本 + 图像输入；可调 reasoning effort | Agentic 编码类 benchmark 相对 4.6 明显提升（官方口径），数学类（FrontierMath、GPQA Diamond）第三方评测低于 4.6；价格与 4.6 持平 | 定位当前主力旗舰；Fast 变体以更高单价换输出速度 |
| Grok 4.8 / 1.8T looped | 2026-12-24 状态披露，非正式发布日期 | Musk 称由 1.7T unlooped 改选 1.8T looped，当时已进入 RL | “far outperformed”是厂商负责人自报，无公开对照 benchmark；成本未公开 | 官方负责人 X 口径：圣诞节后至少发布 beta，[⚠️ 待验证] |
| 未命名 3.6T looped | 2026-12-18 至 12-25 训练动态披露，非正式发布日期 | 从头训练；k=2；目标约 130T token horizon；上下文与独特数据目标相对 1.8T 扩大 | 训练速度与最终能力均无独立验收；Musk 称模型过大、不宜高效直接服务 | 官方负责人 X 口径：可能作为 teacher / RL evaluator；不得自行命名为 Grok 5 |

## 当前型号规格

| 模型 | Model ID | 输入模态 → 输出模态 | 知识截止 | 推理控制 |
|------|----------|---------------------|----------|----------|
| Grok 4.7 | `grok-4.7` | 文本、图像 → 文本 | 2026-05 | 支持 reasoning effort 调节（如 `reasoning={"effort": "high"}`） |
| Grok 4.8（路线图） | [⚠️ 待补充：未公布] | [⚠️ 待补充] | [⚠️ 待补充] | [⚠️ 待补充] |
| 未命名 3.6T looped（训练中） | [⚠️ 待补充：正式名称与 Model ID 均未公布] | [⚠️ 待补充] | [⚠️ 待补充] | [⚠️ 待补充] |

## 定价概览

| 模型 | 输入价格 | 输出价格 | 缓存读取（缓存输入 Cache Input） | 备注 |
|------|---------|---------|----------------------------------|------|
| Grok 4.7 | $2.00 /1M tokens（prompt ≤ 200K）；$4.00 /1M tokens（prompt > 200K） | $6.00 /1M tokens | $0.50 /1M tokens | 长上下文阶梯按 prompt token 是否超过 200K 划分；Grok 4.7 Fast 为标准价 2 倍、长上下文请求 1.5 倍，缓存隐式 / 显式口径未直抓 [⚠️ 待验证] |
| Grok 4.8（路线图） | [⚠️ 待补充：官方标准输入价] | [⚠️ 待补充：官方标准输出价] | [⚠️ 待补充：缓存输入价格] | 未发布，不得从其他 Grok 型号外推 |
| 未命名 3.6T looped（训练中） | [⚠️ 待补充：官方标准输入价] | [⚠️ 待补充：官方标准输出价] | [⚠️ 待补充：缓存输入价格] | 是否提供直接 API 服务未公布 |

> 定价来源：[xAI 官方模型与定价页](https://docs.grok.com/developers/models)、[Grok 4.7 开发者指南](https://docs.grok.com/developers/grok-4-7)；核查日期：2026-12-26。官方站点当日本机网络不可达，数值由 [BenchLM](https://benchlm.ai/xai/api-pricing)、[FullStack](https://www.fullstack.com/blog/grok-4-7-vs-grok-4-6-what-changed-and-when-to-switch)、[TechJack](https://techjacksolutions.com/ai-brief/xai-grok-4-7-500k-context-window-api-pricing/) 等多方转述交叉一致，官方页可达后须复核。

## 型号深度笔记

### Grok 4.7

- 发布：2026-09-21 上线，同时提供 Responses API 与 Chat Completions；与 Grok 4.6 同价、同 500K 上下文，官方定位为代码与对话的推荐型号。
- 模态与推理：文本 + 图像输入 → 文本输出；支持 reasoning effort 调节，第三方实测输出速度约 72 tokens/s（4.6 约 65），实际响应时间随 effort 档位变化。
- Benchmark（口径分开看）：官方自报 Terminal-Bench 4.0 38.0%、AA Harvey LAB v1.0 19.6%；Terminal-Bench 4.1 榜单 38.8%；Artificial Analysis 独立测得 GDPval-AA 60.7%。第三方对比称其 Agentic 编码显著高于 4.6，但 FrontierMath、GPQA Diamond 低于 4.6，数学 / 科研重推理场景不宜默认选用。
- 定价边界：prompt 超过 200K token 后输入价翻倍至 $4，长文档场景须按阶梯测算；Fast 变体为同一模型、更快基础设施，价格 2 倍（长上下文 1.5 倍）。
- 证据边界：以上官方规格均经第三方转述交叉，未直接读取 xAI 官方页面；缓存隐式 / 显式口径待官方页可达后补齐。

### Grok 4.8 / 1.8T looped

- 来源：Elon Musk 的 X 状态披露，非正式技术报告或发布说明。
- 核心变化：厂商在 1.8T looped 与 1.7T unlooped 之间选择前者；公开信息未说明总参 / 激活参口径、循环层范围、跨轮状态更新、KV Cache 或训练配方。
- 能力判断：缺少对照 benchmark，不能把“far outperformed”全部归因于 Loop，也不能据此量化能力或成本优势。

### 未命名 3.6T looped

- 来源：Musk 于 2026-12-18、12-24、12-25 的连续 X 披露；CellCog 仅用于时间线与口径交叉核对。
- 已公开训练口径：3.6T 参数规模的激活 / 总参定义未拆；looped（k=2）；从头训练；约 130T token horizon；约 220k GB300；约 20 天为预测。
- **与 GLM-5.4 的关系**：二者同属共享权重的循环深度路线，但 GLM-5.4 是在已训 GLM-5 基座上改造，3.6T 则明确从头训练。Grok 的循环层位置、门控、KV 与注意力设计均未公开，不能称为同一实现。详见 [Loop Transformer 与隐式推理](../ai-general-notes/loop-transformer-latent-reasoning.md)。
- **训练声明归因**：Musk 将提速归于自研 C/C++ stack，并称旧 JAX stack 只能扩至约 45k GPU、需要超过六个月。该经历不能外推为 JAX 的通用规模上限；Loop 会增加层执行次数，也不是 20 天的直接降本解释。
- **粗略拆解**：若把六个月按 182.5 天、20 天按目标值，整体加速约 9.1 倍；GPU 数从 45k 到 220k 提供约 4.89 倍规模差。在理想线性扩展假设下，剩余每卡有效吞吐差约 1.87 倍。实际分布式训练并非完美线性扩展，该计算只用于口径拆解。
- **数据口径**：130T token horizon 不等于 130T 独特 token；Musk 只表示独特数据更多，未给出唯一 token 数。
- **服务边界**：CellCog 转述 Musk 此前称 3.6T“too big to serve efficiently”，更可能作为 teacher / RL evaluator；这不等于已确认不会提供 API，正式交付方式仍待官方公布。

## 参考资料

- [xAI 官方：Grok 模型与定价](https://docs.grok.com/developers/models)（本机不可达，待复核）
- [xAI 官方：Grok 4.7 开发者指南](https://docs.grok.com/developers/grok-4-7)（本机不可达，待复核）
- [xAI 官方：Grok 4.7 发布博文](https://x.ai/news/grok-4-7)（本机不可达，待复核）
- [BenchLM：Grok API 定价表（2026-12-25 更新）](https://benchlm.ai/xai/api-pricing)
- [BenchLM：Grok 4.7 benchmark 汇总](https://benchlm.ai/models/grok-4-7)
- [FullStack：Grok 4.7 vs Grok 4.6 对比评测](https://www.fullstack.com/blog/grok-4-7-vs-grok-4-6-what-changed-and-when-to-switch)
- [Musk：Grok 4.8 改选 1.8T looped、3.6T 开训](https://x.com/elonmusk/status/2136222634945790377)
- [Musk：3.6T / k=2 / 约 130T token horizon / 220k GB300 / C/C++ stack](https://x.com/elonmusk/status/2136508265571721228)
- [Musk：3.6T 从头训练及上下文、独特数据目标](https://x.com/elonmusk/status/2133751013802668205)
- [CellCog：原帖时间线、20 天预测属性、未命名说明与粗略算力拆解](https://cellcog.ai/blog/spacex-3-6t-model-20-days-training/)
- [智谱 GLM-5.4 官方研究博客](https://www.zhipuai.cn/zh/research/164)
- [xAI 公司与组织档案](general_intro.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-26 | 新建：收录当前主推 Grok 4.7 专章（主推表 / 演进 / 规格 / 定价 / 深度笔记）与 Grok 4.8 / 1.8T looped、未命名 3.6T looped 的训练路线；区分厂商自报、路线图和正式发布状态。xAI 官方页当日本机不可达，Grok 4.7 规格与定价为第三方交叉口径，缓存细分待复核；同日关联公司 / 组织档案 |
