# 混元（腾讯 Hunyuan）模型系列

> 最后更新: 2026-12-26
> 所属厂商: 腾讯（Tencent Hunyuan）
> 产品类别: MaaS
> 状态: Published
> 公司 / 组织: [腾讯混元与 AI 研发体系](general_intro.md)

<!-- SUMMARY_START -->
**定位**: 腾讯混元 MoE 系列，聚焦专业软件操作、长程任务与日常高并发执行。
**当前主推**: Hy4（复杂视觉理解、Computer Use 与长程任务）／Hy4.1 flash（2026-12-24 接替 Hy4 flash，日常多模态与高并发处理）。
**开源**: Hy4（11-20）、Hy4 flash（11-18）、Hy4.1 flash（12-24）权重均已开放，协议为 Tencent Hy License（基于 Apache 2.0 附加 MaaS 商业条款，非 Apache 2.0）。
**适用**: 带图分析 / 复杂图表与文档、长文档与跨文件长程 Agent（Hy4）、高并发日常办公 / PPT / 深度搜索 / 文档处理（Hy4.1 flash）、办公协作与金融研究（WorkBuddy 83.18、金融众测开源第一）、专业软件操作（Blender / CAD）
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 优先选用场景 |
|------|------|--------------|
| **Hy4** | 旗舰（正式版） | 复杂视觉理解、专业软件操作与长程任务 |
| **Hy4.1 flash** | 轻量（2026-12-24，接替 Hy4 flash） | 日常办公、高并发多模态处理、前端原型、Computer Use |

> 存量及自部署型号不与现役 API 主推混列。Hy4 flash（2026-11-16）已由同价、更强的 Hy4.1 flash 接替，见下方专章；Hy4 / Hy4 flash / Hy4.1 flash 权重均已开放（Tencent Hy License）。

## Hy4（正式版）

### 基本信息

| 项 | 值 |
|---|---|
| 发布时间 | 2026-11-04（距 Hy4 preview 2026-08-28 约 68 天） |
| 参数 | 770B 总参 / 49B 激活（文本 49B + 视觉 1.23B）；78 层（1 层 dense + 77 层 MoE）、256 路由专家 + 1 共享专家（每 token 激活 top-8 + 共享）、ViT 1.23B、DFly2 drafter 3.3B（开源 README 口径） |
| 上下文 | 1M（TokenHub 侧最大输入 960K / 最大输出 64K） |
| 新增模态 | **视觉理解（首次）**：细粒度图像处理、复杂图表分析、多模态数学推理 |
| 新增能力 | **Computer Use（首次）**：命令行 + 图形界面双通道 |
| 权重状态 | **已开放**：2026-11-20 起 Hy4 / Hy4-FP8 / Hy4-base 上线 Hugging Face / ModelScope / AtomGit；协议 **Tencent Hy License**（基于 Apache 2.0 附加 MaaS 商业条款）；同步发布 Hy4 System Card |
| 获取渠道 | 腾讯云 TokenHub（OpenAI 兼容）、OpenRouter / Hermes / OpenCode、WorkBuddy / CodeBuddy、元宝、ima、企业微信"大圆" |
| 后续迭代 | Hy4 flash（11-16）→ Hy4.1 flash（12-24）接续轻量档；12-24 随 Hy4.1 flash 发布同步推送 Hy4 更新（降低过度思考、提升 token 效率，未改名）；QQ、王者荣耀、和平精英、微信读书、腾讯新闻陆续接入 |

> ⚠️ **权重时间线（易混）**：11-04 发生的是"发新模型 + 上 API"，当时**没有放权重**；正式版权重于 2026-11-20 才开放，且协议是 **Tencent Hy License**（非 preview 阶段的 Apache 2.0）——IT之家 11-20 报道称"Apache 2.0"，与官方仓库 LICENSE 不一致，以仓库 LICENSE 为准。Tencent Hy License 第 10 条：运营 MaaS 业务且任意连续 12 个月全球总收入超 5,000 万美元，或产品单月月活超 1 亿，须先取得腾讯书面授权；纯内部使用不适用。

### 两项"第一次"

| 能力 | 官方口径 |
|---|---|
| 视觉理解 | 视觉 + 推理 + 工具调用融合；官方演示：28 亿像素航拍图中定位约 2 米大小屋顶构件、重组 900 片拼图还原莫奈画作 |
| Computer Use | 命令行与 GUI 结合操作；针对 Blender / CAD 等专业软件专项训练；与腾讯云 Agent Runtime 共建沙箱，部署数百款应用供反复执行验证 |

### 生产力场景（官方数据）

| 场景 | 表现 |
|---|---|
| 办公协作（WorkBuddy） | 平均效果 **83.18** 分、任务通过率 **96.15%**；12 个场景中 9 个中国内地第一 |
| 金融分析 | 213 位专家（153 位外部）、579 个真实任务众测：Hy4 **3.04** > DeepSeek-V4.1-Flash-1017 2.97 > Kimi K3.1 Pro 2.68 = GLM-5.3 2.68；外部 iRaB 综合 61.63，较 preview +12.03 |
| 前端 / 游戏 | 相对 preview：GameDev **+19.1%**、GameLogic **+9.8%**；深度适配 UE / Unity / Godot，开始覆盖多人联机 |
| 科研 | TenureTrail（7 学科、123 项可执行任务）居开源首位；699 万细胞小鼠胚胎 3D 重建 1.5 小时无人干预；与北大数学团队找到 Méndez–Pinto–Villarreal 猜想反例并完成 Lean 形式化验证 |

### Benchmark（正式版 vs preview）

官方 Bench 附录为图片且未提供 HTML 表，下列为逐项转录值。**不可跨模型横比**——harness、推理档位、裁判模型各不相同，且相当比例任务集为内部自建。正式版的 WorkBuddy 内部评测不能与 preview 的 AutomationBench 分数直接比较；preview 的 HLE 分数也不能代表正式版。

| 分组 | Benchmark | preview | Hy4 | 变化 |
|---|---|---|---|---|
| Agentic Coding | DeepSWE v1.1 | 64.3 | **74.9** | +10.6 |
| Agentic Coding | SWE-Marathon v1.1 * | 31.9 | **43.8** | +11.9 |
| Agentic Coding | Terminal-Bench 4.0 | 26.3 | **44.4** | +18.1 |
| Agentic Coding | Hy-CompanyBench 2.0（internal） | 62.4 | **78.8** | +16.4 |
| Working Agent | APEX-Agents v1.1（pass@1） | 53.9 | **75.2** | +21.3 |
| Working Agent | Agents' First Exam-IF（internal） | 50.5 | **79.9** | +29.4 |
| STEM | Hy-FrontierMath T5（internal）* | 7.8 | **13.0** | +5.2 |
| AI4Research | Foundation Model Bench（internal）* | 13.6 | **28.1** | +14.5 |

首次开测（preview 列为空，属新增评测面而非能力从 0 起跳）：OSWorld 2.1 **78.9**、MMMU-Pro **78.6**、BuddyVQA Atlas 81.0（带工具）/ 55.6（不带）、FrontierCode 2.0 31.0、Agents' Last Exam 41.0、ZeroBench-main pass@5 55.4。

- 竞品列版本：GLM-5.3、DeepSeek-V4.1-Flash-1017、Kimi K3.1 Pro、GPT-6.1 Sol、Claude Opus 5.5。
- `*` = 发布时首次评测 / 腾讯自测；官方另注明 **preview 列分数可能因 harness、裁判模型与反作弊机制更新而与 8-28 公布值不一致**，故"提升 xx%"须先确认两端同口径。
- 旧基准（SWE-bench Multilingual 82.9、MCP-Atlas 83.7 等）仍为 **preview 口径**；Terminal-Bench 已统一按全库 TB 4.1 规则：preview 26.3（腾讯自报 TB 4.0）/ 19.09%（官方 4.1 榜）、正式版 44.4（腾讯自报 TB 4.0）/ 37.88%（官方 4.1 榜单），旧 preview TB 2.1 85.4 已停用。⚠️ 即使题集相同，腾讯自报值与官方榜单也差 3–7 分（harness 不同），对外须注明口径

### 可靠性与安全边界

- **幻觉**：官方自建测试中幻觉率 12.95% → **7.2%**（英文稿口径），猜测导致的错误率 23.1% → **5.6%**；中文渠道另有 15.76% → 5.45% 口径，官方未统一，引用时须注明来源渠道。
- **网络安全**：训练只纳入 PoC 生成、漏洞修复等防守性数据，剔除利用 / 逆向 / 渗透等攻击性内容；玄武与科恩实验室审计未发现突出进攻性风险。
- **生物安全**：Hy-BioExperimentBench **30.4/100**，开放式实验设计能力与前沿模型差距明显。
- **官方自认差距**：在前沿数学、长程开发、模型迭代、视觉问答等高难度内测集上，与顶尖闭源模型仍有较大差距。

### RSI（递归自我改进）

- 结合 **Hyra 2.0** 研发框架优化同架构小模型的预训练基础设施，自动训练出的 Jev 在多项评测中优于官方版本。
- 同步开源单细胞表征模型 **HyCell** 与物理场模型 **HyPDE**（这两个是开源资产，与 Hy4 权重无关）。
- 第三方 Agent Arena（11-04）：总榜 #14、8.5K+ 会话、净提升 +4.7%、进入 Pareto 前沿，任务成本 $0.55/task，并注明"权重放出后"才与 Kimi K3.1 Pro 并列为开源第一。

## Hy4.1 flash（轻量性价比档升级，2026-12-24）

### 基本信息

| 项 | 值 |
|---|---|
| 发布时间 | 2026-12-24（距 Hy4 flash 2026-11-16 约 38 天），发布并同步开源 |
| 定位 | Hy4 flash 的迭代升级版，官方主打「更快、更强、价格不变」；与 Hy4 flash 同架构，靠扩大后训练提升 |
| 总参 / 激活 | **220B / 12B**（155.5B 主干 + 63.5B Engram + 0.43B ViT + 0.85B DFly2.1；文本激活 11.3B + 视觉激活 0.43B） |
| 上下文 | 1M（1,048,576 tokens） |
| 多模态 | 文本 + 图像输入，文本输出 |
| 权重状态 | **已开放**：Hy4.1 flash 与 Hy4.1 flash-INT4 同步上线 Hugging Face / ModelScope / AtomGit；Tencent Hy License |
| 推理强度 | `reasoning_effort` 支持 `high`（默认，开启思考）与 `no_think`；推荐 `temperature=0.9`、`top_p=1.0` |
| 部署 | 官方预构建镜像 `vllm/vllm-openai:hy41-flash`、`lmsysorg/sglang:hy4.1-flash`（多架构 x86 / Arm）；官方示例用 INT4 + TP8 + DFly2.1 投机解码（7 draft tokens）；Transformers 支持待合入主干（PR #50903） |

### 架构与提升来源（官方 README）

架构与 Hy4 flash 一致：42 层（1 层 dense + 41 层 MoE）、hidden 3072、iHC 4 路残差；注意力为 Sparse（IndexPool）+ SWA 1:3 混合（12 稀疏 / 30 SWA 层，MLA）、LatentMoE（512 路由专家激活 16 + 1 共享）；Engram bigram/trigram（63.4B 嵌入表，概念谱系见 [Engram 与 N-gram 条件记忆](../ai-general-notes/engram-conditional-memory.md)）；ViT 为 SigLIP2-So400m-Patch16-Res512（27 层、0.43B）；内置 5 层 DFly2.1 drafter（0.85B，复用目标模型 KV 与稀疏索引，长上下文投机解码恒定成本）。

提升来自**扩大后训练规模**：把 WorkBuddy Harness 纳入 RL 循环 + 扩展常见工作任务训练数据。

### 能力提升（官方口径）

- **日常知识工作**：PPT 编辑、Word 文档处理、表格处理显著强于 Hy4 flash
- **前端开发**：单 prompt 生成可用前端；SVG、2D 动画、Code2Img、视觉设计等任务超过 Hy4
- **Computer Use**：上线 WorkBuddy；OSWorld 2.1 任务成功率 **74.9%**（较 Hy4 flash +6.8 个百分点）；官方自认跨应用协作与精细化专业工作流仍有提升空间
- **效率**：在用户自愿反馈案例中相对 Hy4 flash **提速 25%、总 token 消耗减少 30% 以上**（官方口径，非公开基准）

### 评测与口径

- **Base 模型 few-shot 预训练评测**：MMLU 88.7 / MMLU-Pro 71.1 / SimpleQA 37.5 / MMMU-Pro 52.0 / TextVQA 73.4——多数知识类低于 Hy4 Base（91.6 / 73.9 / 57.2 / 59.6 / 78.2）；官方注明 base 因中期训练混入大量合成指令数据，few-shot 可能不遵循答案格式而影响分数
- **第三方独立榜单**（AA / Terminal-Bench 4.1）收录情况 [⚠️ 待核实]；官方未发布指令版完整 benchmark 表，公开分数以 OSWorld 2.1 74.9% 为主
- **定价**：与 Hy4 flash 相同（Hy4 定价不变，见定价概览）
- **官方自认短板**：跨应用协作、精细化专业任务仍待提升；长程软件工程等复杂任务仍推荐 Hy4

## Hy4 flash（轻量性价比档，2026-11-16；已被 Hy4.1 flash 接替）

### 基本信息

| 项 | 值 |
|---|---|
| 发布时间 | 2026-11-16（距 Hy4 正式版 11-04 仅 12 天） |
| 总参数 / 激活 | **224B（含 64B Engram 参数）/ 12B** |
| 上下文 | 1M |
| 多模态 | 支持多模态输入（含视觉理解） |
| 权重状态 | 已开放：2026-11-18 起 Hy4 flash / Hy4 flash-FP8 / Hy4 flash-base 上线 Hugging Face / ModelScope / AtomGit（Tencent Hy License）；2026-12-24 起同价档由 Hy4.1 flash 接替 |
| 获取渠道 | 腾讯云 TokenHub、WorkBuddy、元宝、企业微信、QQ、ima、Marvis；OpenRouter 即将接入 |
| 官方选型建议 | 大部分日常任务（深度搜索、文档处理、PPT 生成、简单前端展示、Computer Use）推荐 flash；长程软件工程等复杂任务推荐 Hy4 |

### 架构与工程选择（官方口径）

| 环节 | 做法 | 量化效果 |
|---|---|---|
| 预训练 | 混合注意力 + LatentMoE + Engram | KV cache 仅为 Hy3 的 **1/24**、Hy4 的 **1/6** |
| 后训练 | 自蒸馏 Hy4 + 强化学习 | 端到端任务平均输出 token **-50%** |
| 推理 | Megakernel + 4bit 量化 + DFly | 解码速度 **>150 tokens/s** |
| 评测 | 自建 WorkIndex（内部）+ 人类盲测 | 面向交付质量 / 单轮输出长度 / 任务耗时，而非公开榜单分数 |

### 效果与成本（厂商口径）

- **综合效果略优于 Hy4 preview（770B/49B）**——注意是"略优"，卖点在成本与速度而非能力代际跃升。
- **WorkIndex**（8 个内部评测集：PPT 制作 / PPT 编辑与人机共写 / Markdown 人机共写 / 文档编辑 / 表格修复 / 音视频处理 / 视觉理解）：得分 **42.1**（Hy4 preview 39.7、Hy4 51.4），单任务成本为 Hy4 preview 的 **1/13**、Hy4 的 **1/20**、DeepSeek-V4.1-Flash-1017（Max 档、高峰时段价）的 **1/8**。
- **盲测**：85 位 WorkBuddy 内部用户 × 27 类 259 个日常任务，用户满意度**接近 Claude Haiku 5.5**（未超越；2.79/4 vs 2.81/4，中位端到端完成时间 6.7 分钟、单任务成本 ¥0.26，均为开源 README 口径），单任务成本为参评模型中最低、任务耗时最短。
- ⚠️ **口径隔离**：官方另附 7 个公开 agent 评测集（DeepSWE、ProgramBench、Terminal-Bench 4.0、APEX-Agents、AutomationBench、HLE、OSWorld 2.1），但分数为图片形式、本文未逐项转录；WorkIndex 与盲测均为**内部闭集，不可外部复现、不可跨模型直比**。发布时未见 AA 等第三方收录。
- **2026-12-08 复核（第三方已收录）**：官方 TB 4.1 榜已收录 Hy4 flash **11.82%**（2026-12-06 快照；榜内靠后，与官方自报的公开集分数不可混比）；AA Intelligence Index **24**（v5.0.1，2026-12-08 live），与 WorkIndex「日常任务性价比档」定位一致，非智能上限型号

### 已知限制

| 限制 | 说明 |
|---|---|
| 已被接替 | 2026-12-24 Hy4.1 flash 同价发布并开源（官方称提速 25%、token 消耗 -30%+）；新项目改选 Hy4.1 flash，存量调用按平台升级节奏 |
| 内部评测为主 | WorkIndex + 内部盲测不可外部复现；公开 bench 分数为图片形式未逐项转录，选型须自行压测 |
| 能力上限 | 官方定位日常任务档；长程软件工程等复杂任务仍需 Hy4；盲测满意度仅"接近"Haiku 5.5 |
| 开源协议非 Apache | Tencent Hy License 第 10 条：运营 MaaS 业务且年营收 > $50M 或产品月活 > 1 亿需另行书面授权 |

## 历史与限制访问模型

Hy4 preview 后续由 Hy4 正式版接替。预览期开放权重是历史事实，不代表正式版权重已开放，也不作为新项目推荐。

<details>
<summary>Hy4 preview：架构沿革、评测口径与旧权重记录</summary>

> 下列技术与评测为预览期材料，不代表现役规格；正式版官方未重申全部架构参数。

### 基本信息

| 项 | 值 |
|---|---|
| 发布时间 | 2026-08-28（距 Hy3 正式版 7-06 仅 53 天） |
| 总参数 / 激活 | 770B / 49B |
| 层数 / 隐藏维度 | 78 层（第 1 层标准 FFN，余 77 层 MoE）/ 6144 |
| MoE 结构 | 256 路由专家 + 1 共享专家，每 token 激活 top-8 + 共享 |
| 注意力 | Gated DeepSeek Sparse Attention（Gated DSA）+ IndexCache 跨层复用稀疏索引 |
| 残差 | iHC（identity Hyper-Connections），残差流 4 路 |
| MTP | 原生 1 层，10B 总参 / 0.7B 激活，支持投机解码 |
| 上下文 / 词表 | 1M tokens / 120832 |
| 多模态 | **纯文本**（preview 阶段；正式版已补视觉理解） |
| 开源 | Apache 2.0，BF16 + FP8 权重（HF / ModelScope / GitCode / CNB） |
| 推理强度 | 默认 `high`（深度思维链）；可传 `reasoning_effort: no_think` 直接回答 |
| 获取渠道 | 开源权重 / 腾讯云 TokenHub / OpenRouter / WorkBuddy、CodeBuddy、元宝、ima |

### 技术亮点与独创性

| 分级 | 亮点 | 判断依据 |
|------|------|----------|
| 🌟 **首创**（官方宣称，待第三方复现） | **模型参与自身研发流程的早期 RSI 闭环**：首次参与自身训练方法、数据策略、评测框架与底层算子的自动化优化（提出方案 → 跑实验 → 按结果迭代，代码/日志/反馈进入下一轮）；并**自主分析自身推理系统瓶颈**，完成算子融合与通信优化多轮迭代，端到端吞吐相对基线 **+31.8%** | OpenAI GPT-6 Astra 披露的是"前代模型监督新一代训练"（模型作为监督信号）；Hy4 是**模型作为研发执行者改写自身训练/推理栈并给出量化收益**。公开材料中尚无其他厂商披露同等颗粒度的闭环证据。⚠️ 厂商自述，未见独立审计 |
| 🔧 组合创新 | Gated DSA + IndexCache + iHC 三件套 | 官方明示"受到 DeepSeek 和 GLM 的启发"：稀疏注意力加门控、IndexCache 做跨层稀疏索引复用、iHC 扩成 4 路残差通路。属已有技术的新组合 |
| ⚙️ 工程优化 | 770B/49B + 1M + MTP；首发即有 vLLM/SGLang 官方镜像、FP8 变体、微调指南、AngelSlim 压缩工具链 | 工程可用性对齐开源头部 |
| ⚙️ 工程优化 | **轻量版（2026-09-01）**：权重从约 1.5TB 压到 **214GB**；与 prima.cpp 验证异构联合推理（单卡 4090 笔记本 + 四卡 A4000 服务器，合计 80GB 显存 + 64GB 内存，跨局域网调度 MoE 层） | 大幅降低自部署门槛 |
| 📋 跟进对齐 | 生产力 Co-design + 163 位专家 × 203 真实工程任务盲测 | 沿用 Hy3 方法论；**内部闭集，任务集与评分细则未公开，不可外部复现** |

### 能力表现与制衡点

| Benchmark | Hy4 preview | Hy3 | 同代参照 |
|---|---|---|---|
| SWE-bench Multilingual | **82.9** | 75.8 | GLM-5.3 81.3、Kimi K3 80.8、DeepSeek-V4-Pro 77.3 |
| SWE-bench Pro (Public) | **65.7** | 57.9 | DeepSeek-V4-Pro 55.4 |
| DeepSWE v1.1 | **64.3** | 28.0（2.3×） | GLM-5.3 68.96、Kimi K3 68.51（**落后**） |
| Terminal-Bench 4.1 | **26.3**（腾讯自报 TB 4.0）/ 19.09%（官方 4.1 榜） | 未公布 | 正式版 Hy4 44.4（自报 TB 4.0）/ 37.88%（官方 4.1 榜）；DeepSeek-V4-Pro 6.67% |
| MCP-Atlas | **83.7** | 79.1 | Kimi K3 82.3、DeepSeek-V4-Pro 74.2 |
| Toolathlon-Verified | **74.1** | 56.8 | — |
| SWE-Marathon | 31.9 | — | GLM-5.3 42.5、Kimi K3 42.0（**明显落后**） |
| GPQA Diamond | 92.3 | 90.4 | Kimi K3 91.92 |
| HLE（工具 / 无工具） | 55.4 / 43.4 | 53.2 / 37.0 | GLM-5.3 62.5、Kimi K3 59.8（**落后**） |
| AutomationBench | 32.1（第 20/30） | — | **办公自动化短板** |
| CyberGym | 78.4 | — | 安全类中游 |

- **存量变强**：DeepSWE 翻倍级提升（28.0 → 64.3）、Terminal-Bench 71.7 → 85.4，长程开发的调试与验证能力是主要受益面。
- **增量解锁**：1M 上下文下的跨文件长程开发；一句话生成可玩游戏原型并接引擎多轮迭代；科研场景（AI 研发、分子动力学、凝聚态物理、基础数学）。
- **专家盲测**：163 位内部专家 × 203 任务，Hy4 preview 2.99/4 vs GLM-5.3 2.92（胜 46.8% / 平 12.8% / 负 40.4%）、Kimi K3 2.94（胜 51.2% / 平 7.9% / 负 40.9%）——领先幅度接近，非压倒性。
- ⚠️ **制衡点**：单点仓库修复领先，但**长程马拉松（31.9 vs 42.5）与知识型推理（HLE 55.4 vs 62.5）反而落后**；办公自动化（32.1）偏弱；纯文本。全部数字为厂商口径，**截至 2026-10-19 未见 Artificial Analysis 稳定收录**（OpenRouter 对比页标 Not available）。

### 成本归因

- **架构内禀降本**：49B 激活承担 770B 容量；Gated DSA + IndexCache 降低长上下文注意力成本；MTP 投机解码提升吞吐——三者叠加让 1M 上下文在工程上可支付。
- ⚠️ **未公开项**：训练成本与算力规模均未披露，无法判断是效率红利还是份额补贴。官方自认"复杂任务长思考、过度自我验证"，agent 场景实际 token 账单可能抵消单价优势。

### 已知限制（preview 阶段）

| 限制 | 说明 |
|---|---|
| 已被取代 | 2026-11-04 正式版发布后不再作为主推，行为与接口可能变动 |
| 纯文本 | 无图像/视频/音频输入（正式版已补视觉） |
| 独立评测缺位 | benchmark 全为厂商口径，第三方榜单未收录 |
| 过度推理 | 复杂任务长思考、过度自我验证，token 消耗偏高 |
| 部署门槛 | BF16 约 1.5TB；轻量版 214GB 仍需多卡或异构集群 |

</details>

### Hy3（上一代正式版）

Hy3 仍有 Apache 2.0 权重，可作为自部署备选；其纯文本与旧接口能力不应套用到 Hy4。

<details>
<summary>Hy3：开源规格、代际评测与可靠性锚点</summary>

#### 基本信息

- **模型**：Hy3（2026-07-06 正式发布，取代 2026-04-22 的 Hy3-preview）
- **尺寸**：295B（MoE），激活参数 21B，MTP 层 3.8B
- **架构**：80 层主网络、192 个路由专家（每层激活 8 个 + 1 个常驻共享专家）、64 GQA 查询头 + 8 KV 头、隐藏维度 4096
- **上下文**：256K tokens
- **开源**：Apache 2.0，BF16 + FP8 权重均开放
- **多模态**：纯文本
- **思考模式**：`reasoning_effort` 在 no_think / low / high 之间切换（默认 no_think）
- **场景**：Agent 开发、编码辅助、工具调用、办公生产、金融建模、前端设计、游戏制作、私有化部署

#### 核心升级（vs Hy3-preview）

1. **后训练数据质量与多样性提升 + RL 算力规模扩大**：以较小尺寸首次比肩国内外 2～5 倍参数规模的旗舰模型
2. **Co-design 方法论**：以扎实模型底座为前提，用真实应用场景构建 Eval、以数据回流反哺训练，借助大模型泛化性把单产品沉淀的能力迁移到其他产品
3. **270 位专家盲测**：Hy3 均分 2.67/4，优于 GLM-5.1（2.51/4），前端/数据与存储/CI-CD 优势显著
4. **生产级稳定性**：工具调用错误恢复能力大幅提升，跨脚手架（CodeBuddy/Cline/KiloCode）SWE-bench Verified 标准差 ≤4%
5. **幻觉率大幅下降**：12.5% → 5.4%，常识错误率 25.4% → 12.7%
6. **多轮对话能力增强**：多轮问题率 17.4% → 7.9%，MRCR 42.9% → 75.1%
7. **Apache 2.0 协议**（preview 为 Tencent Hunyuan Community License）

#### 核心能力（Benchmark）

| 能力 | 指标 | 来源 |
|------|------|------|
| 编码（SWE-bench Verified） | 78.0%（高推理强度 + 工具） | [DataLearner](https://www.datalearner.com/ai-models/pretrained-models/tencent-hy3) |
| 编码（SWE-bench Multilingual） | 75.8% | 同上 |
| 编码（SWE-bench Pro） | 57.9% | 同上 |
| 编码（DeepSWE） | 28.0% | 同上 |
| 数学推理（IMO-AnswerBench） | 90.0% | 同上 |
| 科学推理（GPQA Diamond） | 90.4%（高推理强度） | 同上 |
| 高难度推理（HLE） | 37.0（无工具）/ 53.2（工具） | 同上 |
| 浏览/信息检索（BrowseComp） | 84.2%（联网 + 工具） | 同上 |
| Agent 工具调用（MCP-Atlas） | 79.1% | 同上 |
| Agent 工具调用（Terminal-Bench 4.1） | 未公布 | 官方榜单与 Vals 均无 Hy3 记录；旧 TB 2.1 分数已停用 |
| Agent 工具调用（Tool Decathlon） | 48.5% | 同上 |
| 长上下文（AA-LCR） | 73.4% | 同上 |
| 开源部署 | 21B 激活参数，Apache 2.0 免费商用 | [GitHub](https://github.com/Tencent-Hunyuan/Hy3) |

#### 生产可靠性（vs preview）

| 指标 | preview | Hy3 正式版 | 说明 |
|------|---------|-----------|------|
| 幻觉率 | 12.5% | 5.4% | 基于真实产品内部评测 |
| 常识错误率 | 25.4% | 12.7% | 细粒度数据清洗 + 训练约束 |
| 多轮问题率 | 17.4% | 7.9% | 指代消解 / 省略还原 / 多轮约束继承 |
| MRCR（长对话理解） | 42.9% | 75.1% | 长程交互中复杂意图保持 |
| 跨脚手架标准差 | — | ≤4% | SWE-bench Verified 在 CodeBuddy/Cline/KiloCode 上 |

</details>

## 模型演进与迭代方向

| 维度 | Hy3 | Hy4 preview | Hy4（正式版） | Hy4 flash（轻量档） | Hy4.1 flash（轻量升级） |
|---|---|---|---|---|---|
| 总参 / 激活 | 295B / 21B | 770B / 49B | 770B / 49B（文本 49B + 视觉 1.23B） | 224B（含 64B Engram）/ 12B | 220B（155.5B 主干 + 63.5B Engram + ViT/DFly）/ 12B |
| 上下文 | 256K | 1M | 1M（输入 960K / 输出 64K） | 1M | 1M |
| 注意力 | GQA（64 查询头 / 8 KV 头） | Gated DSA + IndexCache | Gated DSA + IndexCache（78 层、256 专家 top-8） | 混合注意力 + LatentMoE + Engram | 同 Hy4 flash |
| 多模态 | 纯文本 | 纯文本 | **首次支持图像输入** | 支持多模态输入 | 文本 + 图像输入 |
| 电脑操作 | 无 | 无 | **首次支持 Computer Use** | 支持 | 支持（WorkBuddy，OSWorld 2.1 74.9%） |
| 默认推理强度 | no_think | high（思维链） | high（思维链） | 官方未披露 | high（可 no_think） |
| 研发闭环 | 无 | 参与推理栈优化，吞吐 +31.8% | Hyra 2.0 + Jev / HyCell / HyPDE | 自蒸馏 Hy4 + RL（输出 token -50%） | 扩大后训练 + WorkBuddy Harness 进 RL 循环 |
| 权重开放 | Apache 2.0 | Apache 2.0（已开源） | Tencent Hy License（11-20 已开源） | Tencent Hy License（11-18 已开源） | Tencent Hy License（12-24 已开源） |
| 主评测 | TB 4.1 未公布 / DeepSWE 28.0 | TB 4.0 26.3（自报）/ 官方 4.1 榜 19.09% / DeepSWE 64.3 | 见上方 Benchmark 节（自报与官方 4.1 榜并列） | WorkIndex 42.1 + 官方 TB 4.1 榜 11.82%（AA 24） | OSWorld 2.1 74.9%（+6.8）；base few-shot 表；第三方待核实 |

> 演进逻辑：Hy3 走"小激活 + 极致性价比"，Hy4 转向"大容量 + 长上下文 + 生产力上限"，价格带整体上移；Hy4 flash 以 12B 激活 + Engram 补回轻量高并发档，把 API 价格下限拉到 ¥0.5/¥2（低于 Hy3），形成"flash 日常档 + Hy4 上限档"双档格局。11-18/11-20 两份权重相继以 Tencent Hy License 开放（补上 11-04 发布时的开源欠账，但不再是 preview 的 Apache 2.0）；12-24 Hy4.1 flash 在不改价前提下以扩大后训练接替 Hy4 flash，并把 Hy4 同步更新（降低过度思考、提升 token 效率）。

## 核心能力

| 能力 | 说明 |
|------|------|
| 视觉理解 + 工具调用 | Hy4 首次支持图像输入，可做细粒度图像处理、复杂图表分析与多模态数学推理（具体分数见上方 Benchmark 节） |
| Computer Use | 命令行 + GUI 双通道，针对 Blender / CAD 等专业软件专项训练 |
| 长程 coding / 终端任务 | 1M 上下文支撑跨文件长程开发与多轮工具调用，DeepSWE / SWE-Marathon 均为 10 分以上量级提升 |
| 生产力 Co-design | CodeBuddy / WorkBuddy 真实任务数据回流，办公 / 游戏 / 金融 / 安全专家共建语料 |
| Agent 工具调用 | APEX-Agents 等工作型 Agent 基准为量级提升；Hy4.1 flash 为轻量高并发档 |
| 轻量高并发日常档 | Hy4.1 flash：同 Hy4 flash 架构（12B 激活 + KV cache 压缩 + 解码 >150 tok/s），扩大后训练后在 PPT 编辑 / Word / 表格、单 prompt 前端、Computer Use（OSWorld 2.1 74.9%）上提升；单任务成本为 Hy4 的 1/20（WorkIndex 内部口径，上一代 Hy4 flash） |
| 研发流程自我优化 | Hy4 结合 Hyra 2.0 优化同架构小模型预训练，产出 Jev 与 HyCell / HyPDE |

## 定价概览

| 模型 | 输入（/1M） | 输出（/1M） | 缓存命中（/1M） | 备注 |
|------|------------|-------------|----------------|------|
| **Hy4**（国内刊例） | ¥6 | ¥18 | ¥0.3 | 腾讯云 TokenHub；12-24 更新后定价不变 |
| **Hy4**（海外刊例） | ≈$0.90 | ≈$2.70 | ≈$0.045 | 官方英文稿 approx 口径 |
| **Hy4.1 flash**（国内刊例） | ¥0.5 | ¥2 | ¥0.02 | 与 Hy4 flash 同价，系列最低价档 |
| **Hy4.1 flash**（海外刊例） | ≈$0.070 | ≈$0.281 | ≈$0.003 | 官方 README「priced the same as Hy4 flash」，海外沿用 Hy4 flash approx 口径 |
| Hy4 flash（上一代，已被接替） | ¥0.5 | ¥2 | ¥0.02 | 2026-12-24 起同价档由 Hy4.1 flash 接替 |

> 定价来源：[Hy4 官方英文新闻稿](https://www.tencent.com/tencent-launches-hy4-joining-the-ranks-of-the-worlds-leading-open-source-ai-models/)（海外刊例）+ 官方中文发布页（国内），核实日期 2026-11-06；Hy4 flash 来自 [官方英文新闻稿](https://www.tencent.com/tencent-launches-hy4-flash-to-power-high-speed-cost-efficient-ai-deployment-for-everyday-workflows/) + 新浪/快科技报道 + [TokenHub 模型价格页](https://cloud.tencent.com/document/product/1823/130055)，核实日期 2026-11-18；Hy4.1 flash 与 Hy4 定价不变来自 [Hy4.1 flash 官方 README](https://modelscope.cn/models/Tencent-Hunyuan/Hy4.1-flash) + [IT之家 12-24 报道](https://www.ithome.com/1/046/799.htm)（¥0.5/¥2/缓存 ¥0.02），核实日期 2026-12-25。⚠️ 第三方平台实际挂价可能低于刊例，对外报价前必须回查官方页当期值。

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 带图分析（图表 / 文档 / 多图） | Hy4 | 首次视觉能力，图表解读与细粒度定位是主场景 |
| 专业软件操作（Blender / CAD 类） | Hy4 | Computer Use + 专业软件专项训练 |
| 长文档 / 跨文件长程 coding | Hy4 | 1M 上下文（输入 960K），Hy3 仅 256K |
| 办公协作与金融研究 | Hy4 | WorkBuddy 83.18、金融众测开源第一，且有外部 iRaB 交叉 |
| 游戏 / 前端原型 | Hy4 | GameDev +19.1%、GameLogic +9.8%，已适配 UE / Unity / Godot |
| 高并发日常任务（摘要/抽取/分类/办公） | Hy4.1 flash | 与 Hy4 flash 同价（¥0.5/¥2），12B 激活；官方称较 Hy4 flash 提速 25%、token 消耗 -30%+ |
| 深度搜索 / 文档处理 / PPT 编辑 / 简单前端 / Computer Use | Hy4.1 flash | 官方推荐日常档（PPT 编辑 / Word / 表格增强、单 prompt 前端、OSWorld 2.1 74.9%）；复杂长程任务再升级 Hy4 |
| 自部署综合旗舰 | Hy4（2026-11-20 开放权重） | 770B 需大集群，Tencent Hy License（年营收 > $50M 的 MaaS 需另行授权） |
| 自部署轻量多模态 | Hy4.1 flash（2026-12-24 开放权重） | 官方示例 INT4 + 8 卡；Tencent Hy License 同前 |
| 自部署纯文本模型 | Hy3（上一代备选） | 上一代 Apache 2.0 开放权重备选；不等同于 Hy4 正式版能力 |

## Co-design 方法论

混元的迭代方法论（来源：[腾讯混元解决方案](https://hunyuan.tencent.com/solutions)）：

1. **以扎实模型底座为前提**：Hy3 的 295B MoE + 快慢思考；Hy4 的 770B/49B + 1M 上下文
2. **用真实应用场景构建 Eval**：从 50+ 腾讯业务团队收集反馈，专家盲测（Hy3 270 位 / Hy4 preview 163 位 / Hy4 正式版金融众测 213 位）
3. **以数据回流反哺训练**：WorkBuddy / 元宝 / ima / Marvis 等产品的真实日志与反馈用于 SFT + RL
4. **借助大模型泛化性迁移能力**：单产品沉淀的能力（意图理解、工具调用）迁移到其他产品

> 本质是**模型-产品协同进化**：模型能力提升 → 产品体验改善 → 更多用户 → 更多真实数据 → 模型继续提升。Hy4 进一步把这个闭环向内延伸——让模型参与训练方法、评测框架与推理栈的优化。

<details>
<summary>Hy3 发布期市场快照（2026 年第二季度，不作当前选型依据）</summary>

- Preview 上线以来日均 token 消耗量增长 **20 倍**
- 连续三周登顶 OpenRouter 周榜（2026.04.27–05.11）
- Token 调用量达上一代 Hy2 的 10 倍
- 代码与智能体场景增幅超 16.5 倍
- 2026-06-11 OpenRouter 周 Token 量 3.3T，排名 #2（仅次于 DeepSeek V4 Flash）
- WorkBuddy 上自主选择 Hy3 的用户数增长 **6 倍**
- 已接入 WorkBuddy/CodeBuddy、元宝、Marvis、ima 等多个腾讯业务

### 为什么市场认可度高

1. **价格碾压**：输出价远低于同级别旗舰，OpenRouter 用户以个人开发者和小团队为主，价格极度敏感
2. **能力"够用"且持续进步**：SWE-bench Verified 从 preview 的 74.4% 提升到 78.0%
3. **开源可自部署**：295B MoE 仅 21B 激活，Apache 2.0 免费商用
4. **Co-design 飞轮**：腾讯多元产品矩阵提供真实反馈 → 模型优化 → 反哺所有产品

</details>

## 关键技术论文

[⚠️ 待补充]——Hy4 / Hy4 flash / Hy4.1 flash 权重已开放，但仍无独立技术报告；官方以 GitHub / ModelScope README 披露架构规格（Hy4 README 引用的 Gated DSA arXiv:2512.02556、IndexCache arXiv:2603.12201 为方法来源，非本系列技术报告）；Hy3 的架构与训练细节以官方发布页与 GitHub README 为准。

## 参考资料

- [Hy4.1 flash 官方 README（ModelScope）](https://modelscope.cn/models/Tencent-Hunyuan/Hy4.1-flash)（架构规格 / 能力口径 / 部署 / Tencent Hy License，2026-12-25 核验）· [GitHub](https://github.com/Tencent-Hunyuan/Hy4.1-flash) · [HuggingFace](https://huggingface.co/tencent/Hy4.1-flash)
- [IT之家：腾讯混元发布 Hy4.1 flash（提速 25%、价格不变）](https://www.ithome.com/1/046/799.htm)（2026-12-24，国内定价与产品接入）
- [证券时报：腾讯混元发布并开源 Hy4.1 flash](https://www.stcn.com/article/detail/4394275.html)（2026-12-24）
- [Hy4 官方 README（ModelScope）](https://modelscope.cn/models/Tencent-Hunyuan/Hy4)（770B/49B 完整规格、权重开放清单；Tencent Hy License）· [LICENSE](https://modelscope.cn/models/Tencent-Hunyuan/Hy4/file/view/master/LICENSE)
- [Hy4 flash 官方 README（ModelScope）](https://modelscope.cn/models/Tencent-Hunyuan/Hy4-flash)（同架构规格、WorkIndex 42.1 / 盲测 2.79 等数值）
- [IT之家：腾讯 Hy4 正式开源，混元 LLM 系列实现全量开放](https://www.ithome.com/1/029/841.htm)（2026-11-20；注：该报道写 Apache 2.0，与仓库 LICENSE 不一致）
- [沐曦股份：曦云C系列 GPU 完成 Hy4 flash Day 0 适配](https://www.metax-tech.com/ndetail/12697.html)（2026-11-18，提及腾讯混元当日宣布开放 Hy4 flash 权重）
- [Hy4 flash 官方英文新闻稿](https://www.tencent.com/tencent-launches-hy4-flash-to-power-high-speed-cost-efficient-ai-deployment-for-everyday-workflows/)（2026-11-16，规格 / 海外定价 / WorkIndex 与盲测 / 开源计划）
- [Hy4 flash 官方发布页](https://hy.tencent.ai/research/hy4-flash)（JS 渲染，正文经英文稿交叉）
- [新浪科技：Hy4 flash 正式发布报道](https://finance.sina.com.cn/tech/roll/2026-11-16/doc-iniyxcif2487771.shtml)（快科技，发布日期与国内定价）
- [腾讯云 TokenHub 模型价格](https://cloud.tencent.com/document/product/1823/130055)
- [Hy4 官方发布页](https://hunyuan.tencent.com/research/hy4)（2026-11-04，视觉 / Computer Use / 定价 / Bench 附录；JS 渲染，正文经搜索快照与英文稿交叉）
- [Hy4 官方英文新闻稿](https://www.tencent.com/tencent-launches-hy4-joining-the-ranks-of-the-worlds-leading-open-source-ai-models/)（发布时口径：海外定价、安全边界与场景数据；“计划开源”已于 11-20 兑现）
- [OpenRouter: tencent/hy4](https://openrouter.ai/tencent/hy4)（第三方平台挂价与上下文）
- [Hy4 正式版 Bench 附录逐项转录与口径拆解](https://www.cnblogs.com/foxcharon/p/23557908)（第三方；含星号/† 脚注、harness 分配与开源口径对比）
- [腾讯云开发者社区：Hy4 正式版解读](https://developer.cloud.tencent.com/article/2776227)（场景细节与接入方式，腾讯系转载）
- [腾讯官方新闻稿 — Hy4 preview 发布并开源](https://www.tencent.com/tencent-releases-and-open-sources-tencent-hy4-preview/)（2026-08-28，含海外定价与自我改进闭环披露）
- [Hy4-preview GitHub README](https://github.com/Tencent-Hunyuan/Hy4-preview/blob/main/README_CN.md)（完整架构规格、部署方案、Apache 2.0）
- [HuggingFace: tencent/Hy4-preview](https://huggingface.co/tencent/Hy4-preview) · [ModelScope](https://modelscope.cn/models/Tencent-Hunyuan/Hy4-preview)
- [DataLearner — Hy4 preview 评测与定价](https://www.datalearner.com/ai-models/pretrained-models/hy4-preview/analysis)
- [Hy3 官方发布页](https://hy.tencent.com/research/hy3)（官方博客）
- [腾讯混元解决方案](https://hunyuan.tencent.com/solutions)（Co-design 方法论）
- [Tencent Hunyuan Hy3 GitHub](https://github.com/Tencent-Hunyuan/Hy3)（Apache 2.0）
- [HuggingFace: tencent/Hy3](https://huggingface.co/tencent/Hy3) · [ModelScope](https://modelscope.cn/models/Tencent-Hunyuan/Hy3)
- [新浪财经：Hy3 正式发布报道](https://finance.sina.com.cn/stock/relnews/hk/2026-07-06/doc-inifwfpy8675405.shtml)
- [DataLearner: Hy3 评测与定价](https://www.datalearner.com/ai-models/pretrained-models/tencent-hy3)
- [新京报：Hy3 API 定价](https://www.bjnews.com.cn/detail/1783323355129516.html)
- [腾讯云 TokenHub](https://console.cloud.tencent.com/tokenhub/models/detail?modelId=hy4)
- [AI Studio 在线体验](https://aistudio.tencent.com/)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-26 | 关联：新增腾讯混元与 AI 研发体系公司 / 组织档案入口；不改变 Hy4 / Hy4.1 flash 主推、定价与评测口径 |
| 2026-12-25 | 合并：**Hy4.1 flash 开源（2026-12-24 发布）** 新增专章（220B/12B 同架构、扩大后训练、OSWorld 2.1 74.9%、提速 25%/token -30%+、同价、Tencent Hy License；Hy4.1 flash / INT4 已开源），主推表切换；同周开源纠偏：Hy4（11-20，Hy4/Hy4-FP8/Hy4-base）、Hy4 flash（11-18，flash/FP8/base）权重已开放且协议为 Tencent Hy License（非 Apache 2.0，第 10 条 MaaS 附加条款），清除"权重未放出/计划开源"过期表述；Hy4 参数改为官方 README 口径 770B/49B；Hy4 flash 降为上一代并补 WorkIndex 42.1 / 盲测 2.79 数值；代际演进/核心能力/定价/场景/论文/参考联动 |
| 2026-12-24 | 结构整理：现役、存量自部署和历史预览分层，保留代际评测锚点并折叠旧市场快照；同周精简：删除平台接入与生命周期汇总章节 |
| 2026-12-08 | 校验修复：Hy4 flash 新增「第三方已收录」复核条（官方 TB 4.1 11.82% / AA v5.0.1 24），与官方自报公开集分数口径隔离；代际表主评测行同步 |
| 2026-12-03 | 口径修订（全库 TB 4.1 规则）：Hy4 preview / 正式版改引官方 4.1 榜（腾讯自报 TB 4.0 值并列标注）；Hy3 未公布口径同步 |
| 2026-11-20 | 口径修订（全库 TB 4.0 规则）：preview 表与代际演进表的 TB 2.1 行改为 4.0（腾讯自报 + 官方榜单并列），删除旧 preview 85.4 与正式版 44.4 不可比的跨版警告改写为 harness 差异提醒；校验修复：清理限时促销/免费额度等营销性信息，定价保留官方标准列表价口径；同周**新增 Hy4 flash（2026-11-16 发布）**：轻量性价比档专章（224B/12B 含 64B Engram、多模态 + 1M、>150 tok/s、¥0.5/¥2、WorkIndex 与盲测口径），主推表 / 代际演进 / 定价 / 场景联动，清除"Hy4 Flash 未发布"过期表述，信源为官方英文稿 + 新浪/快科技交叉 |
| 2026-11-06 | **Hy4 正式版增量升级**：主推切至 Hy4（11-04 GA，首次视觉 + Computer Use），新增正式版专章；preview 降为历史版本；补入权重仍在"计划开源"状态、定价与 Bench 口径差异；信源以官方英文稿与 Bench 附录第三方转录交叉 |
| 2026-07-08 | Hy3 正式版（2026-07-06 发布）全面更新：Benchmark、生产可靠性、Co-design 方法论、API 定价、业务接入。**文件重命名**：hy3-preview.md → hy3.md |
| 2026-06-11 | 初始创建：Hy3-preview 产品知识提炼 |
