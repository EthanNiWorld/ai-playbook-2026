# xAI（SpaceX Super Intelligence）

> 最后更新: 2026-12-28
> 状态: Published

<!-- SUMMARY_START -->
**定位**: Grok 模型与 AI 产品的研发主体；2026-02-02 起已被 SpaceX 收购，当前官方产品品牌为 SpaceX Super Intelligence（SpaceXSI）。
**核心产品**: Grok 模型、Grok Chat / Voice、Grok Build 与 API，以及 X 的产品和分发协同。
**当前重点**: 大模型与 Colossus 算力、X 分发渠道和 SpaceX 工程体系的垂直整合；按 2026 年 10 月公开楼栋配置，Colossus I / II 合计约 100 万颗自有 GPU，但这不是年末逐卡在线盘点；公开模型主线已推进到 Grok 4.7，Grok 4.8 与未命名 3.6T looped 仍属后续路线。
<!-- SUMMARY_END -->

## 公司概况

- **成立**: xAI 于 2023-07-12 对外发布，由 Elon Musk 发起。[Reuters](https://www.reuters.com/technology/elon-musks-ai-firm-xai-launches-website-2023-07-12/)
- **主要办公地点**: 官方 Colossus 招聘页列出 Palo Alto、Seattle、Memphis、London；法定注册地址未在本次素材中核实。[SpaceXSI Colossus](https://spacexsi.com/colossus)
- **性质与归属**: **SpaceX 已于 2026-02-02 收购 xAI**，因此 xAI 现在属于 SpaceX 体系，不是仅有合作或参股关系。[SpaceXSI 官方公告](https://spacexsi.com/news/xai-joins-spacex)；SpaceX 申报文件将收购生效日列为 2026-02-02。[SEC S-1](https://www.sec.gov/Archives/edgar/data/1181412/000162828026036936/spaceexplorationtechnologi.htm)
- **品牌口径**: 当前官方站点使用 SpaceX Super Intelligence / SpaceXSI，并称其构建 Grok 系列模型；本文以“xAI”记录研发谱系，以“SpaceXSI”记录当前产品和组织口径。[SpaceXSI 官网](https://spacexsi.com/)
- **主营业务**: 前沿模型训练、消费者与企业 AI 产品、开发者 API，以及与 X 和 SpaceX 的协同。

## 创始团队与核心领导层

> xAI 的 2023 年发布班底不等于当前任职名单；下表分开记录创始人、当前负责人和历史研究团队。

| 人物 | 创立时角色 / 现任职务 | 任职或变动时间 | 来源 |
|------|----------------------|----------------|------|
| Elon Musk | xAI 发起人；SpaceX 创始人、CEO | 2023-07 发起 xAI；2026-02 SpaceX 完成收购 | [Reuters 成立报道](https://www.reuters.com/technology/elon-musks-ai-firm-xai-launches-website-2023-07-12/) |
| Michael Nicolls | xAI President；此前负责 SpaceX Starlink 工程 | 2026-04 接任，媒体报道口径 | [Bloomberg](https://www.bloomberg.com/features/2026-elon-musk-xai-allies-spacex-ipo/) |
| 2023 发布班底 | Igor Babuschkin、Manuel Kroiss、Yuhuai Wu、Christian Szegedy、Jimmy Ba、Toby Pohlen、Ross Nordeen、Kyle Kosic、Greg Yang、Guodong Zhang、Zihang Dai；不与 Musk 之外的当前任职混同 | 2023-07 对外发布 | [Observer 团队名单](https://observer.com/2023/07/elon-musk-launches-xai/) |

## 愿景与使命

- 创立时使命是“理解宇宙的真实本质”（understand the true nature of the universe）；2024 年 Series B 官方公告仍沿用这一表述。[Series B 官方公告](https://spacexsi.com/news/series-b)
- 当前公司页进一步表述为“构建超级智能以理解宇宙”，并把加速人类科学发现作为应用方向。[xAI / SpaceXSI 公司页](https://x.ai/company)
- Musk 在发布时将其描述为“maximally curious”的 AI；这是创始人理念，不是可量化的模型能力或安全保证。[Reuters](https://www.reuters.com/technology/elon-musks-ai-firm-xai-launches-website-2023-07-12/)

## 关键产品矩阵

| 产品 / 系列 | 定位与分工 | 当前状态 | 产品档案 / 来源 |
|-------------|------------|----------|-----------------|
| Grok 4.7 | 官方旗舰，面向 coding、agentic tasks 与知识工作 | 2026-09-21 已发布并开放 API | [Grok 系列](grok-series.md) · [官方发布页](https://spacexsi.com/news/grok-4-7) |
| Grok Chat / Voice / 生成能力 | 消费者对话、语音和图像 / 视频生成入口 | 当前产品族 | [SpaceXSI 官网](https://spacexsi.com/) |
| Grok Build 与 Grok API | 终端开发与模型调用；支持第三方 harness 和路由平台 | 当前服务 | [Grok 4.7 发布页](https://spacexsi.com/news/grok-4-7) · [官方文档](https://docs.grok.com/developers/models) |
| X | 社交产品、实时信息与 Grok 分发协同 | 2025-03-28 被 xAI 收购，随后随 xAI 进入 SpaceX 交易范围 | [Musk 交易原帖](https://x.com/elonmusk/status/1905731750275510312) |
| 企业、政府与合作伙伴服务 | 面向组织和受监管场景的模型交付 | 当前业务线，细分合同与收入未公开 | [SpaceXSI 新闻索引](https://spacexsi.com/news) |

> 📌 **路线图**：Grok 4.8 / 1.8T looped 与未命名 3.6T looped 尚不能列入当前主推；训练状态与证据边界见 [Grok 系列](grok-series.md)。

## 战略动态

1. **从独立模型公司转为 SpaceX 的垂直整合业务**：2026-02 的收购把模型、X 分发、Colossus 算力和 SpaceX 工程体系放到同一组织边界内。[SpaceXSI 官方公告](https://spacexsi.com/news/xai-joins-spacex)
2. **模型 + 产品 + 基础设施同步扩张**：Grok 4.7 同时进入消费者、API、编程工具和第三方平台；Colossus 则承担从 Grok 3 起的官方旗舰训练。[Grok 4.7](https://spacexsi.com/news/grok-4-7) · [Colossus](https://spacexsi.com/colossus)
3. **Loop 是新增架构路线，不是 xAI 原创机制**：2026-12 披露的 1.8T / 3.6T looped 是规模与工程推进；截至 2026-12-26 未检索到对应技术报告，不能据此推断具体实现或最终能力。[Grok 系列](grok-series.md)

## 技术演进与研究影响力

### 模型技术创新演进

| 版本 / 阶段 | 核心技术变化 | 独创性 | 能力 / 成本影响 | 来源 |
|-------------|--------------|--------|-----------------|------|
| Grok-1 开放权重 | 2024-03 发布 314B MoE 的权重与架构 | ⚙️ 工程开放 | 为外部研究、优化和部署提供可检查资产 | [官方开放说明](https://x.ai/news/grok-os) |
| Grok 3 | 结合预训练知识、推理、代码解释器与互联网访问；官方称训练计算显著提升 | 🔧 组合创新 | 从对话模型向推理与工具使用扩展 | [Grok 3 官方发布](https://x.ai/news/grok-3) · [Colossus](https://spacexsi.com/colossus) |
| Grok 4 | 原生工具调用、实时搜索；使用 Colossus 200k GPU 集群进行 RL | ⚙️ 工程优化 | 强化推理和工具执行的协同训练 | [Grok 4 官方发布](https://spacexsi.com/news/grok-4) |
| Grok 4.7 | 更大的新基座、更长且更难的 RL、自我校验、长上下文管理和原生 Grok Bot harness 理解 | 🔧 组合创新 | 面向长时 coding 与知识工作；性能提升为厂商自测口径 | [Grok 4.7 官方发布](https://spacexsi.com/news/grok-4-7) |
| Grok 4.8 / 3.6T looped 路线 | 共享权重循环；3.6T 从头训练、k=2，配合自研 C/C++ 训练栈 | 📋 跟进对齐 + ⚙️ 规模工程 | 尚未发布，不能提前认定能力或成本收益 | [Grok 系列](grok-series.md) |

### 技术方向研判

- **持续投入**：大集群训练、推理与工具调用、消费者和企业产品共用一个 Grok 主线。
- **路线变化**：从开放 Grok-1 权重，转向闭源旗舰和 API / 产品分发；Loop 则提供参数量之外的有效深度扩展轴。
- **差异化**：核心不是单项模型论文，而是 Colossus、X、Grok Build / API 与 SpaceX 工程资源的组合。以上为基于公开产品动作的作者研判。

### 代表性论文与研究影响（选填）

Grok-1 的权重与架构开放是早期主要研究型公共资产；近年代际主要以官方博客、模型文档和系统材料披露，未检索到与 3.6T looped 对应的论文。不得把 Universal Transformer、Huginn、Ouro 等外部论文写成 xAI 原创成果；其谱系见 [Loop Transformer 与隐式推理](../ai-general-notes/loop-transformer-latent-reasoning.md)。

## 商业与经营数据（选填）

| 指标 | 数值、单位与统计期 | 状态与口径 | 来源 |
|------|--------------------|------------|------|
| Series B 融资 | 60 亿美元，2024-05 | 官方公告；Reuters 报道投后估值 240 亿美元 | [官方公告](https://spacexsi.com/news/series-b) · [Reuters](https://www.reuters.com/technology/elon-musks-xai-raises-6-bln-series-b-funding-round-2024-05-27/) |
| xAI 收购 X 的交易估值 | xAI 800 亿美元、X 330 亿美元，2025-03 | Musk 自报的全股票交易口径，不是独立审计估值 | [Musk 原帖](https://x.com/elonmusk/status/1905731750275510312) |
| SpaceX 收购 xAI 的交易估值 | xAI 约 2500 亿美元，2026-02 | Reuters 报道口径；官方公告确认收购，但未在该公告中列估值 | [Reuters](https://www.reuters.com/business/musks-spacex-merge-with-xai-combined-valuation-125-trillion-bloomberg-news-2026-02-02/) |
| 独立 ARR / 营收 | [⚠️ 待补充] | 未找到当前可比的独立披露；不与 SpaceX 集团财务混算 | — |

## 算力部署与规划（选填）

- **Colossus 已投运**：官方称从破土到首次训练为 122 天，之后再用 92 天扩展到 200k GPU；Grok 3 训练完成时使用 80k+ GPU，2025-02 完成该轮扩容。[SpaceXSI Colossus](https://spacexsi.com/colossus)
- **训练覆盖**：官方称 Grok 3 是首个在 Colossus 上训练的模型，此后每个 Grok 发布均在此训练。[同上](https://spacexsi.com/colossus)

### GPU 型号配置与资产属性

> 来源：用户提供的公开披露整理截图，整理时点为 2026-12-28；本次未独立回查原始公告，相关数字均为公开披露 / 配置口径 [⚠️ 待验证]。现役配置的资产属性按用户补充的“SpaceX 自持 Colossus 数据中心”口径记为自有 [来源: 用户口述] [⚠️ 待验证]。这里的“手头 GPU”不等于年末逐卡在线盘点，也不把规划采购计入现有规模。

| 集群与披露时点 | H100 | H200 | GB200 | GB300 | 合计 | 自持 / 租赁备注 |
|----------------|------|------|-------|-------|------|----------------|
| Colossus I，2026 年 9 月披露 | 15 万 | 5 万 | 3 万 | — | 约 23 万 | **自有**；SpaceX 自持数据中心 [来源: 用户口述] [⚠️ 待验证] |
| Colossus II，2026 年 9 月披露 | — | — | 11 万 | 44 万 | 约 55 万 | **自有**；SpaceX 自持数据中心 [来源: 用户口述] [⚠️ 待验证] |
| Colossus II，2026 年 10 月楼栋配置 | — | — | 11 万 | 66 万 | 约 77 万 | **自有**；公开配置而非在线盘点 [来源: 用户口述] [⚠️ 待验证] |
| Vera Rubin，规划采购 | — | — | — | — | 未披露 | **规划租赁采购**；SpaceX 公告预计 2027 年上半年开始交付，未计入现有 GPU [⚠️ 待验证] |

- **合计口径**：按 2026 年 9 月披露，Colossus I / II 合计约 78 万颗；若采用 Colossus II 的 2026 年 10 月楼栋配置，两集群公开配置合计约 100 万颗。两个时点不能重复累加，后者也不代表全部已在线可用。
- **未计入现有配置**：Gun Range 的 22 万颗 GB300 与 Spam 的约 20 万颗 GB300，素材未找到满配投运的公开确认；截至 2026-12-28，也未找到 Rubin 或 H20 在 Colossus 两个园区已装机的公开证据 [⚠️ 待验证]。
- **当前单次训练声明**：Musk 称未命名 3.6T looped 使用约 220k GB300、约 130T token horizon、约 20 天；这是单次训练的厂商声明，不能改写为 Colossus 的总装机量或已完成实测，资产属性按本节目的 SpaceX 自持数据中心口径记为自有。[Grok 系列](grok-series.md)
- **原规划口径**：官方招聘页写有“build toward 1M GPUs”，属于目标方向；上表约 100 万颗则是另一来源、另一时点的公开配置汇总，两者不能互相替代或视为同一验收口径。[Colossus](https://spacexsi.com/colossus)

## 企业文化与组织变动（选填）

- **第一性原理与高执行密度**：Colossus 官方复盘强调自行承担项目、逐项质疑需求、删除非必要环节；招聘页强调线下协作和快节奏项目。[Colossus](https://spacexsi.com/colossus)
- **组织重构**：SpaceX 收购后，Musk 任用具有 Starlink 工程背景的管理者负责 xAI，体现模型研发与 SpaceX 工程管理进一步融合；具体组织细节主要来自 Bloomberg 报道，而非完整官方组织图。[Bloomberg](https://www.bloomberg.com/features/2026-elon-musk-xai-allies-spacex-ipo/)

## CXO 核心观点（选填）

- **Elon Musk，2023-07**：xAI 的目标是构建“maximally curious”的 AI，以理解宇宙的真实本质。[Reuters](https://www.reuters.com/technology/elon-musks-ai-firm-xai-launches-website-2023-07-12/)
- **Elon Musk，2026-12**：将新训练周期归因于自研 C/C++ stack；旧 JAX stack 的 45k GPU 说法仅代表其内部旧系统经验，不能外推为 JAX 的通用上限。[原帖](https://x.com/elonmusk/status/2136508265571721228)

## 公司发展里程碑（选填）

| 时间 | 事件 |
|------|------|
| 2023-07-12 | xAI 对外发布 |
| 2023-11 | 首个 Grok 产品发布 |
| 2024-03 | 开放 Grok-1 权重与架构 |
| 2024-05 | 完成 60 亿美元 Series B |
| 2024-09 至 2025-02 | Colossus 首次训练并完成一轮 200k GPU 扩容 |
| 2025-03-28 | xAI 收购 X |
| 2025-07-09 | 发布 Grok 4 |
| 2026-02-02 | SpaceX 收购 xAI 生效 |
| 2026-09-21 | 发布当前官方旗舰 Grok 4.7 |
| 2026-12 | 披露 Grok 4.8 / 1.8T looped 与未命名 3.6T looped 路线，均未按正式发布处理 |

## 参考来源

- [SpaceXSI：xAI joins SpaceX](https://spacexsi.com/news/xai-joins-spacex)
- [SpaceX S-1：xAI 与 X 收购生效日期](https://www.sec.gov/Archives/edgar/data/1181412/000162828026036936/spaceexplorationtechnologi.htm)
- [SpaceXSI 公司页](https://x.ai/company)
- [SpaceXSI：Series B](https://spacexsi.com/news/series-b)
- [SpaceXSI：Colossus](https://spacexsi.com/colossus)
- [SpaceXSI：Grok 4.7](https://spacexsi.com/news/grok-4-7)
- [Grok 系列模型档案](grok-series.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-26 | 新建：确认 SpaceX 对 xAI 的收购归属与当前 SpaceXSI 品牌；补齐创始 / 现任团队、产品矩阵、融资交易、Colossus、技术演进、组织文化和里程碑 |
| 2026-12-28 | 合并用户提供的公开披露整理截图：补充 Colossus I / II 分型号 GPU 配置与分时点合计口径；按用户补充的 SpaceX 自持数据中心口径将现役 GPU 记为自有，Vera Rubin 单列为规划租赁采购，未投运项目不计入现有配置 |
