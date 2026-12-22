# Gemini

> 最后更新: 2026-12-22
> 所属厂商: GCP
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: Google 自研多模态大模型系列；家族覆盖文本、图像、音频、视频输入，输出模态因型号而异（通用型号以文本输出为主，实时音频由 Live 系列承接）
**当前主推**:
- **综合平衡**：Gemini 4 Neon——复杂且高频的工作流
- **最难任务**：Gemini 4 Carbon——长程推理、复杂工程与科学研究
- **高频执行**：Gemini Helium——高量 coding / parallel subagent / Agent workhorse
- **实时语音**：Gemini 4 Live / Live Translate
- **轻量高吞吐**：Gemini 3.5 Flash-Lite

**适用**: 多模态理解、企业知识管理、Agent 基础模型、代码生成、计算机操控与实时语音交互
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 上下文 | 当前状态 | 推出/更新时间 |
|------|------|------|------|------|
| **Gemini 4 Neon** | 深度与效率平衡档 | 1M | 公开 API / Antigravity | 2026.11.18 |
| **Gemini 4 Carbon** 🚩 | 旗舰、最难任务 | 1M（第三方口径，待官方确认） | 付费 API / Ultra 订阅 | 2026.10.28（11.10 API 开放） |
| **Gemini 4 Live** | 实时语音对话 | 128K 会话（Live API 口径） | 开发者侧 Preview | 2026.12.02 |
| **Gemini 4 Live Translate** | 实时语音翻译 | [⚠️ 待补充] | 已发布，可用性见专章 | 2026.12.02 |
| **Gemini Helium** | 高量 coding / parallel subagent 执行档 | 统一 1M | 全球滚动开放 | 2026.12.18 |
| **Gemini 3.5 Flash-Lite** | 轻量、高吞吐 | [⚠️ 待补充] | 在售 | 2026.07.21 |
| **Gemini Omni Flash** | 原生音视频多模态 | [⚠️ 待补充] | 在售；规格与定价待补 | 2026.05.19 |

> 定价统一见下方「定价概览」；Model ID、最大输出、知识截止与推理档在各型号专章记录。Carbon 公开 API Model ID、Omni Flash 完整规格仍待补充。

> 📌 **专用模型**：**Gemini 3.8 Flash Cyber**（2026.09.02，当前）与 Gemini 3.5 Flash Cyber（2026.07.21）——Flash 线网络安全专用模型：CyberGym 前沿级漏洞发现、CWE-Bench 修复 pass@1 47.2%（Pareto 前沿）、内部 20 语言漏洞发现成功率 >70%；经 **Fairwind Program** 向政府/关键基础设施/软件维护者等受信防御者开放，不公开售卖。2026-11-10 起 Fairwind 亦开放 **Carbon for cyber**（无护栏版，受信防御者申请制；公开版 Carbon 已 GA 且带完整护栏）
> Argon、Hydrogen 与旧 Flash 的迁移状态见[平台接入与生命周期](#平台接入与生命周期)。

## 核心能力

| 能力 | 说明 |
|------|------|
| **原生多模态** | 家族覆盖文本、图像、音频、视频输入；输出模态因型号而异，Helium / Neon 等通用型号仅输出文本，实时音频输出由 Live 系列承接 |
| **超长上下文** | Helium / Neon 覆盖 1M 级上下文；Carbon 的 1M 为第三方口径，Live 会话另计，不能按全系列统一理解 |
| **Agent 基座** | Gemini Enterprise Agent Platform 的核心引擎，ADK 2.0 默认模型 |
| **Computer Use** | 现役轻量档 3.5 Flash-Lite 带客户端内置工具；旧 Flash 的引入与评测见历史章节 |
| **TPU 原生优化** | 在 TPU 8t/8i 上推理效率极致优化，推理性价比领先 |
| **MCP 原生支持** | 通过 MCP 协议调用 GCP 全系服务 |

## 定价概览

| 模型 | 输入（$/1M tokens） | 输出（$/1M tokens） | 缓存读取（缓存输入 Cache Input） | 备注 |
|------|------|------|------|------|
| Gemini 4 Neon | $3.00 | $15.00 | $0.15 | 标准列表价 |
| Gemini 4 Carbon | $4.00 | $20.00 | $0.20 | 标准列表价 |
| Gemini Helium | $1.50 | $7.50 | $0.075 | 全窗口 flat；仅隐式缓存，不支持显式缓存 |
| Gemini 3.5 Flash-Lite | $0.30 | $2.50 | [⚠️ 待补充：缓存输入价格] | 以官方定价页为准 |
| Gemini Omni Flash | [⚠️ 待补充] | [⚠️ 待补充] | [⚠️ 待补充] | 主推表已收录，定价细目待补 |

> 定价来源：[Gemini Developer API pricing](https://aistudio.google.com/docs/pricing)（官方页仅取到搜索摘要）与各型号官方发布博客；具体信源状态见各专章。Gemini 4 Live / Live Translate 使用音频、文本、图像与视频分项计费，且不支持缓存，统一见 [Live 专章定价表](#gemini-4-live--gemini-4-live-translate2026-12-02gemini-audio-线)。

## Gemini 4 Live / Gemini 4 Live Translate（2026-12-02，Gemini Audio 线）

> 来源：[Google 官方发布博客](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-live-gemini-4-live-translate/)（2026-12-02，一手全文抓取）；[官方定价页](https://aistudio.google.com/docs/pricing) 与 [Live API 文档](https://aistudio.google.com/docs/live-api/capabilities)（仅搜索摘要，直抓 403）；[Gemini Live API Caching 官方论坛答复](https://discuss.ai.google.dev/t/gemini-live-api-caching/174701)（2026-07-14，仅搜索摘要）；[AA Speech to Speech 榜单](https://artificialanalysis.ai/speech-to-speech)（直连超时，数值经 [alphasignal](https://alphasignal.ai/news/google-s-gemini-4-live-answers-voice-calls-in-0-39-seconds) 转述）；[the-decoder](https://the-decoder.com/google-launches-real-time-audio-models-gemini-4-live-and-gemini-4-live-translate/) / [cekura](https://www.cekura.ai/blogs/gemini-live-api-pricing) 第三方交叉。

**基本信息**：
- 发布者：Gemini Audio Team（Bo Li、Evan Crew 署名）；前代为 Gemini 3.8 Live（2026-09-15）与 Gemini 3.5 Live Translate
- Model ID：`gemini-4-live`、`gemini-4-live-translate`
- **单模型替代前代两款**：3.8 Live 世代把标准对话与深度推理拆成两个模型（3.8 Live / 3.8 Live Extended Thinking），Gemini 4 Live 合并为一个模型、一个端点，按调用选思考档
- 会话上下文：Live API 原生音频输出模型上限 128k tokens，长会话中历史会被压缩（官方文档搜索摘要；Gemini 4 Live 单独规格页未取到）
- 计费：按会话上下文窗口内全部 token 逐轮计费；**缓存：Live API 不支持显式或隐式缓存**（官方开发者论坛 2026-07-14 口径，无缓存计费项；Gemini 4 Live 上线后是否有变化待核）
- **Gemini 4 Live**：首音频延迟 **0.39 秒**（上代超过 1 秒，官方称快 3 倍以上）；思考档可调，含可选 high 档；high 档 Tau Voice v2 **79.6%**（3.8 Live 为 65.1%）；多步工具调用时先即时回应、后台并行完成任务
- **Gemini 4 Live Translate**：初始翻译等待由 3 秒以上降至 **2 秒以内**；70+ 语言；回声抑制
- 开发者能力：**2,000+ 预置音色**；声音复刻仅对 Gemini API **Tier 3** 项目开放，带口头同意核验与安全护栏；**主动视频（proactive video）**——分析实时摄像头或屏幕画面，在场景变化时主动开口（AI Studio 开关可用，Live API 为 preview）
- 可得性：Gemini 4 Live——Gemini app（Gemini Live）、Search Live（多模态视觉输出，数周内全球推开）、Antigravity 桌面与 CLI 原生语音模式、AI Studio、Gemini Live API（开发者侧 preview）；Gemini for business "coming soon"；智能眼镜 12-10 上市。Live Translate——Google Translate（Android / iOS 全球）、Google Meet（符合条件的订阅者）；眼镜首发美国与韩国
- 合作伙伴：LiveKit、Agora、Stream（Live API / Gemini for business）；每条音频流带 SynthID 水印

**定价**（USD / 1M tokens，付费档。官方定价页仅取到搜索摘要，与 the-decoder（12-02）及 cekura 于 10-28 核实的 3.8 Live 费率卡三方一致——Google 称音频价格与前代相同）：

| 计费项 | Gemini 4 Live | Gemini 4 Live Translate |
|------|------|------|
| 音频输入 | $3.00（约 $0.005/分钟） | $3.50 |
| 音频输出 | $12.00（约 $0.018/分钟） | $21.00（官方合计约 $0.0368/分钟） |
| 文本输入 / 文本输出（含思考） | $0.75 / $4.50 | — |
| 图像与视频输入 | $1.00（约 $0.002/分钟） | — |
| 缓存 | 不支持 | 不支持 |

- 每分钟换算按 25 音频 token / 秒（Google 口径，cekura 转述）：1,500 token/分钟 × $3 ÷ 1,000,000 = $0.0045，输出 $0.018
- 历史背景：3.8 Live 的 "proactive audio" 常开，输入按会话全程聆听时间计费（cekura 引官方模型页）；Gemini 4 Live 是否沿用未核实

**独立评测（Artificial Analysis，经 alphasignal 转述并引 AA 推文与榜单；AA 页直连超时未取）**：

| 指标 | Gemini 4 Live（high 档） |
|------|------|
| Speech to Speech 综合指数 | 83.4，总榜第 4 |
| τ-Voice 2.0 | 79.6%，第 4–5（两媒体读图口径不一）；电信域 87.3% |
| Big Bench Audio | 98.3%，第 9（前九名相差 1.5 点以内） |
| Speech Agent Arena | 人类偏好第 19；任务成功率 90.7% |
| Full Duplex Bench | 94.5% |
| 首音频延迟 | 0.39s，第 2；对比模型 0.61–1.34s |
| 每小时输入音频成本（Big Bench Audio 归一化） | $4.15，对比 3.8 Live Extended Thinking high 档 $3.50 |

**厂商自跑评测**（官方博客，与独立评测不可混比）：Live Translate 在 1,500 段语音、12 个语言对（FLORAS、ACL 60/60、MCIF）上处于质量—延迟帕累托前沿，起始最快；主动视频在 OmniInteract 与 ProactiveVideoQA 上领先（ProactiveVideoQA 只测 WEB 与 EGO 子集，占全量 82.7% 轮次；竞品分数取自各自博客）。

**⚠️ 诚实弱点**：
- **95% 的响应以 "Let me…" 类填充语开头**（AA）——0.39s 量的是第一声应答，有效内容到达更晚。这与官方设计一致（官方原文：先即时确认、后台并行完成）。延迟评测应同时记录「首声」与「首个有效陈述」两个口径
- 官方博客正文只写自身提升、不写排名；配图中 τ-Voice 2.0 高于它的有 Phonic 1.1（87.1%）、LingX-Live-1（80.7%）、GPT-Live-1 Astra（80.4%）（the-decoder 读图）
- token 单价与前代持平，但每小时成本比 3.8 Live Extended Thinking 高约 19%——思考档增加 token 消耗
- Live Translate：起始最快（1.83 秒）、说话人相似度最高；但翻译质量（0.64 vs 0.66）与自然度（3.08 vs 3.23）略低于 Qwen 3.8 LiveTranslate，翻译中的持续延迟（S2S YAAL）4.81 秒，高于前代 4.00 秒与 OpenAI GPT-Realtime-Translate 4.43 秒（the-decoder 读 Google 对比图，非独立第三方）
- Live API 开发者侧为 preview；会话上下文 128k；不支持缓存

**技术亮点与独创性**（无已核实 🌟 首创）：

| 亮点 | 分级 | 依据 |
|------|------|------|
| 首音频延迟 0.39s（>3× 改善） | ⚙️ 工程优化 | 机制未披露；AA 发现 95% 的响应以填充语开头，改善的是「第一声应答」而非有效内容到达 |
| 单模型替代前代两款 + 实时模型内可调思考档 + 先应答后并行执行 | 🔧 组合创新 | 把文本模型的 thinking_level 范式迁移到实时音频；3.8 Live 世代需在两个模型间选；首创性待查证 |
| 主动视频（场景变化时主动开口） | 🔧 组合创新，首创性待查证 | 官方仅称"公开榜单已报告分数中领先"，不等于能力首创 |
| 2,000+ 预置音色、Tier 3 声音复刻 + 口头同意核验 | 📋 跟进对齐 | 声音复刻为业界成熟能力 |
| 回声抑制 | ⚙️ 工程优化 | 解决模型拾取并重复翻译自身扬声器输出的工程问题 |

**能力为什么更强**：官方点明语音 Agent 的固有取舍——快模型处理不了复杂请求，强模型让用户等待或听重复填充语。解法是思考档可调 + 即时确认后并行执行，属于**存量变强**（实时对话更快、复杂任务更可靠；τ-Voice 2.0 从 65.1% 升至 79.6%），主动视频属于向"无需提示即可介入"的交互形态扩展。

**成本为什么更低**：**本次没有降价**——token 单价与 3.8 Live 完全相同，属于"加量不加价"。按小时成本反而上升约 19%（AA：$4.15 vs $3.50），原因是思考档增加 token 消耗。按单次成功任务粗算，τ-Voice 成功率 65.1% → 79.6% 的提升与每小时成本上升大致相抵（两项口径不同，仅作方向判断，非严格测算）。架构内禀降本无任何披露。

## Gemini Helium（2026-12-18，当前高量执行档）

> 来源：[Google 官方发布](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/)、[Model Card](https://deepmind.google/models/model-cards/gemini-helium/)、[Gemini API 模型页](https://ai.google.dev/gemini-api/docs/models/gemini-helium)、[AA 独立分析](https://artificialanalysis.ai/articles/gemini-helium)。

**基本信息**：

| 字段 | 官方事实 |
|---|---|
| Model ID | `gemini-helium` |
| 发布 / 状态 | 2026-12-18，全球滚动开放 |
| 血统 | `adapted from Gemini Hydrogen`；具体蒸馏/后训练机制未公开 |
| 输入 → 输出 | 文本、图像、视频、音频、文档（PDF / Office / OpenDocument）→ 文本 |
| 上下文 / 最大输出 | 1M unified tokens；默认 64K，最高 1M |
| 知识截止 | 2026-03，部分领域可能更旧 |
| 推理控制 | minimal / low / medium / high / xhigh；默认 high；minimal 为重新引入 |
| 生命周期 | 当前高量执行档；Neon 规划协调、Helium 并行执行，最难任务仍由更大模型负责 |

- **可用性**：Gemini API、AI Studio、Antigravity、Gemini for business、Gemini app；Search AI Mode 面向 AI Pro / Ultra；部分 Workspace 功能滚动开放。标准价与缓存读取价统一见[定价概览](#定价概览)，仅隐式缓存，不支持显式缓存。
- **独立评测**：AA Intelligence Index **v5.1 = 55**（xhigh），较 Hydrogen xhigh 的 50 高 5 分，与 Opus 5.5 的 55 同分；总分相同不代表所有能力相同。
- **官方效率口径**：默认思考档匹配 Hydrogen 最高智能分，同时输出 token 少 40% 以上；内部 live coding 中 medium 估算成本低 20%–30%，xhigh 编码轮次最高快 2×。这些均为 Google 内部测试，不能外推为所有 API 负载的统一保证。

**官方关键结果**：

| 维度 | Helium | Hydrogen 对照 |
|---|---:|---:|
| AutomationBench v1.5 | 52.0% | — |
| AA-Briefcase（xhigh，Elo） | 1,753 | +190 |
| Agents’ Last Exam | 74.3% | 67.3% |
| GraphWalks 256K–1M | 86.8% | 58.5% |
| SWE-sweep（mini-SWE harness） | 9.1% | 5.3% |
| SWE-sweep（Antigravity CLI + parallel subagents） | 18.9% | 13.5% |
| Code Arena: WebDev（Elo） | 1,755 | 1,699 |

**技术亮点与独创性**：

| 亮点 | 分级 | 依据与边界 |
|---|---|---|
| 默认档匹配 Hydrogen 最高智能且输出 token -40%+ | ⚙️ 工程优化 | 效率幅度有官方数据，具体机制未公开 |
| 更少未请求动作、重复读取、取消/回退 | ⚙️ 工程优化 | 改善整个 Agent 轨迹，而非只提高解码速度 |
| Neon 规划协调 + Helium 并行 subagent | ⚙️ 组合延续 | Neon + Hydrogen 已有该拓扑，Helium 是更快更稳的 worker |
| minimal thinking 回归 | 📋 跟进/恢复既有能力 | 官方明确为 reintroducing，不是新发明 |
| 安全训练 + 实时外部监控 | 🔧 组合创新（治理工程） | 延续 Google 既有 safety stack，不标行业首创 |

- **能力为什么更强**：内部测试中未请求动作减少超过一半、捏造声明接近减半、重复文件读取减少 54%、开发者取消/回退减少 40%，说明端到端收益来自更少无效步骤与返工；GraphWalks 提升说明长文档与媒体跨引用也有收益。
- **成本归因**：输入、输出与缓存读取单价均与 Hydrogen 相同，不存在定价策略降本；每任务效率来自更少输出 token、更精准编辑、更少重复读取和回退。内部 live coding 与 Agent Arena 数字均属特定任务集，生产采购需按自有成功率、token、工具调用与回退率复测。
- **安全与局限**：官方称 Gray Swan 生物红队成功攻击较 Hydrogen 约减 3×，良性研究生科学问题拒答率 3.9%（Hydrogen 6.3%）；Indirect Prompt Injection 2.0 在 15 次尝试中的成功率 1.3%（Hydrogen 3.7%）。这些为官方口径，不等于风险消除；视频/3D/游戏案例是理解、代码与工具产物，输出模态仍为文本。

## Gemini 4 Neon（2026-11-18，Google 七周内第四款模型）

> 来源：[Google 官方发布博客](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/)（2026-11-18 发布、11-23 更新，2026-12-03 全文抓取）；[AA 官方分析文章](https://artificialanalysis.ai/articles/gemini-4-neon-intelligence-gain)（2026-11-18）；AA 四模型对照为 2026-11-19 快照（经 [valyu](https://www.valyu.ai/blogs/gemini-4-neon-vs-carbon-vs-hydrogen-vs-argon) 转述，AA 官网直连未取）

- **模型**：Gemini 4 Neon，Google 七周内第四款模型（Argon → Carbon → Hydrogen → Neon）
- **时间**：2026-11-18 发布，发布即公开 API + Gemini Enterprise Agent Platform + Antigravity（Pro/Ultra）
- **Benchmark**：AA Intelligence Index v5.0.1（xhigh）= **62，与 GPT-6.2 Astra 并列总榜第二**（仅次 Fable 5.2 65，2026-12-08 live 查询）；比 Carbon（high 60）高 2 分；官方博客发布时口径 xhigh=61（历史值，勿与 live 值混引）；Coding Agent Index 59（Antigravity CLI，Carbon 55）；GDP.pdf 33.4%（+5pt）；AA-Briefcase 1700 Elo（Presentation Quality 1771 超 Sonnet 5.5 居首）
- **定价**：标准价与缓存命中价见[定价概览](#定价概览)；成本对比统一采用标准列表价
- **上下文**：1M tokens
- **输入模态**：文本 + 图像 + 视频 + 语音
- **推理强度**：effort 四档（low / medium / high / xhigh）

**基本信息（官方博客）**：
- Model ID `gemini-4-neon`；知识截止 2026-03（Model Card 搜索摘要）；输入文本 / 图像 / 音频 / 视频 / PDF，输出仅文本；最大输出 64K 同步 / 1M long decode（AI Studio 模型目录搜索摘要）
- **血统**：Model Card 称 "adapted from Gemini 4 Carbon"（四个第三方来源一致引用，Model Card 页直抓仅取到导航，⚠️ 待直核）；同批第三方引述 Argon Model Card 称其"不是此前模型的改造或微调"——即 Argon 为独立训练、Hydrogen 与 Neon 为 Carbon 衍生
- 可得性：Gemini API 付费档（AI Studio / Android Studio）、Gemini for business、Antigravity（付费 Pro / Ultra）、Gemini app（Pro / Ultra）；Neon for cyber 经 Fairwind 向受信防御者开放
- **官方家族定位（原文小节 "Where Neon sits in the Gemini 4 family"）**：Carbon 负责最难的长程项目，Neon 平衡深度与效率；发布时 Hydrogen 负责快速日常执行，当前该角色由 Helium 接棒。Neon 可在 Antigravity 中作为 Orchestrator 调度并行执行模型

**技术亮点与独创性**（本次无 🌟 首创）：

| 亮点 | 分级 | 依据 |
|------|------|------|
| 同 AA 指数下速度与成本占优（high 档与 Carbon 同为 60，单任务成本低 32%） | ⚙️ 工程优化 | 机制官方未披露，无技术报告；血统为 Carbon 衍生，与 Hydrogen 蒸馏路线同构 |
| 三模型编排：Neon 任 Orchestrator 调度 Hydrogen 子代理 | 🔧 组合创新 | 此前 Orchestrator 为 Carbon↔Hydrogen 单轨迹双向切换；本次新增"Neon 指挥 + Hydrogen 执行"拓扑 |
| 可操控性（Agent Arena Index 第 2，1336 分，4,200+ 真实会话）、长会话上下文压缩可靠 | ⚙️ 工程优化 | 官方口径 |
| 网络安全：SEC-bench Pro 90.5% SOTA、AutoBaxBench hard 档 76% SOTA、WebExploitBench v1.2 51.26% SOTA（成本约为一半）、CWE-bench v2 70.7%（较 Carbon +3.4%）、ExploitGym 用 Carbon 一半 token | ⚙️ 工程优化 | 能力更强且成本更低，但 cyber 领域并非 Neon 首创（先行者为 3.8 Flash Cyber / Carbon / Argon） |
| Gray Swan IPI 0.0%（xhigh + 实时护栏） | 📋 跟进对齐（自家） | 官方原文 "matching the 0.0% attack success rate reached only by other Gemini models"；首创属 Carbon |
| 四档思考 | 📋 跟进对齐 | Hydrogen 已先行加入 xhigh |

**官方口径评测**（厂商自报，与独立评测不可混比）：
- 编码：AA Coding Agent Index 58.6 总榜第 1；Terminal-Bench **4.1** 65.2%（官方自报；官方 4.1 榜 61.21%，Antigravity CLI·xhigh，见 [Benchmark 统一口径](../../ai-general-notes/benchmark-coding-agentic.md)）；FrontierCode 2.0 46.2%（默认 high 档）；SWE-sweep mini-SWE harness 12.8%，Antigravity harness 39.0%
- 知识工作：Vals Index 第 2（70.9%）；Legal Research Bench 与 Tax Agent Bench 均 #1；Zapier AutomationBench 56.3% #1；Vending-Bench 2 $16,843 #1；Chartography 73.5%；Agents' Last Exam v1.1 75.8%
- 科学推理：Terminal-Bench Science 70.5%、RiemannBench 84.0%、HLE-Diamond 71.3%（官方称 best in class）
- 安全与对齐：Terminal-Bench 4.0 拒答率 1.98%、Terminal-Bench-Science 0%；TB 4.0 作弊率 0.0%；编码抄近路率 2.45%（Gemini 4 系最低）；失配动作率 0.09%；Agent 诚实评测通过率 99.2%；under-service 较 Carbon 再降 43%–56%，overreach 降 13%–35%

<details>
<summary>Gemini 4 四模型历史对照（Neon 发布期；非当前榜单）</summary>

**独立评测（Artificial Analysis，2026-11-19 快照，经 valyu 转述；AA 官网直连未取）**：

| 模型（评测档） | AA Intelligence Index v5.0.1 | AA Coding Agent Index（Antigravity CLI） | 编码任务均成本 | 输出速度 |
|------|------|------|------|------|
| Neon（xhigh） | 62（high 60 / medium 55 / low 44） | 58.64（#1） | $6.86 | 110 tok/s（high 101） |
| Carbon（high） | 60（medium 58） | 55.47 | $9.75 | 56 tok/s |
| Hydrogen（xhigh） | 54（high 51） | 52.32 | $4.45 | 170 tok/s（high 165） |
| Argon（high） | 50（medium 48） | 45.50 | $6.84 | 66 tok/s |

- 交叉验证：官方 Neon 博客称 xhigh = 61（2026-11-18 发布时口径）、Hydrogen 博客称 51 / 54；上表 Neon 已更新为 2026-12-08 AA live 值 62（+1）
- 首答案 token 时间（含思考，high 档）：Hydrogen 20.08s、Neon 40.64s、Argon 48.55s、Carbon 72.86s；xhigh 档 Hydrogen 45.22s、Neon 56.51s
- AA 将 Neon xhigh 与 Hydrogen xhigh 标为 verbose：全套评测输出 283M / 304M tokens，对比 Carbon high 205M、Argon high 113M
- Vals Index 2.2（2026-11-18 更新快照）：Neon 70.87%、Carbon 70.45%、Argon 69.39%、Hydrogen 68.49%

</details>

**能力为什么更强**：因果链 = 多步指令跟随与可操控性提升 + 长会话上下文压缩可靠 + 减少冗余文件读取 → 在长时间、重工具调用的 Agent 工作流中端到端保持表现 → 复杂工程 / 分析 / 研究类高频工作流以接近旗舰的可靠性运行。属于**存量变强**（同类场景更快、更省），无增量解锁的新场景。

**⚠️ 诚实弱点**：Vals HLAB-Vals-1.1 法律工作产出 19.6%，低于 Argon 27.1%（Argon 领先 7.5 点）；xhigh 档冗长，按输出计费的思考 token 显著高于 Carbon。

**成本为什么更低**：
- 标准列表价较 Carbon 低；具体费率见[定价概览](#定价概览)。比较单位费率与单任务成本时须分开，入门价或促销价不作为基线。
- 架构内禀降本：AA Intelligence Index 全套单任务成本 Neon xhigh $6.44 vs Carbon $7.76；官方称 high 档较 Carbon 低 32%。机制未公开，血统为 Carbon 衍生，方向与 Hydrogen 蒸馏降本一致，但无技术报告支撑 → 标注"降本机制未公开"

<details>
<summary>Gemini 4 Hydrogen（上一代 workhorse，2026-11-12）— 展开历史规格与迁移风险</summary>

> **状态**：已由 Helium 接棒。本节保留发布时技术细节与迁移风险，不作为当前首选。

> 来源：[Google 官方发布博客](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/) + [Antigravity 官方博客](https://antigravity.google/blog/gemini-4-hydrogen-in-google-antigravity/)（均 2026-11-12，2026-11-13 全文抓取）；[Model Card](https://deepmind.google/models/model-cards/gemini-4-hydrogen/) 与[官方开发者指南](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen)经搜索 snippet 核实（直连超时）；[AA 独立实测](https://artificialanalysis.ai/models/gemini-4-hydrogen-high/providers)；felloai/orcarouter 第三方交叉（细目已标注）。

**基本信息**：
- 2026-11-12 发布，stable 正式版（非 preview），Koray Kavukcuoglu 署名；Gemini 4 世代第三个模型（Argon 09-30 → Carbon 10-28 → Hydrogen 11-12），**首个公开可得的 Gemini 4 模型**
- 官方定位 "built for rapid execution across diverse agentic workflows"——日常编码/agent **执行档**，与 Carbon/Argon（深度长程推理）分工；可独立使用或作为多模型工作流的高效执行引擎
- **血统**：Model card 称 **"adapted from Gemini 4 Carbon"**（felloai 引 card）——旗舰衍生/蒸馏，非独立训练的小模型；解释了 AA 指数 31→51 的代际跳变
- **命名**：Gemini 4 世代延续元素代号，**Flash 品牌在 4 代退役**；Hydrogen 即事实上的 "Gemini 4 Flash"（官方从未用此名）；无 Gemini 4 Flash-Lite，轻量档仍由 3.5 Flash-Lite 承担
- Model ID：`gemini-4-hydrogen`；官方 lifecycle 页：无退役日期公布

**规格**（aistudio latest-model snippet + felloai 引 model card + 官方博客交叉）：
- **统一 1,048,576 token 窗口**：输入+思考+输出共享（3.8 Flash 为 1M 输入 / 64K 输出分离预算）——迁移陷阱源
- 输出默认上限 65,536；**background long decode 模式最高 1M**（承接 Argon 🌟 1M 输出 + Long Decode Continuation，首次下放公开档）
- 输入：文本/图像/音频/视频/PDF；输出：仅文本（不生成图像/音频）
- 知识截止：**2026-03**（Model Card snippet，与 Argon card 一致）
- **thinking_level 四档**：low / medium / **high（默认）** / **xhigh（新增）**；默认档由 3.8 Flash 的 medium 上调至 high（官方指南 snippet）；官方警告 xhigh "can cause overthinking on simpler prompts"；Gemini app 仅暴露 low/medium/high，xhigh 限 API/Antigravity（felloai）；对照 Carbon/Argon 默认 medium、上限 high

**存量定价**（官方博客 + [Cloud 定价页](https://cloud.google.com/model-garden/pricing) 摘要，非本轮复核）：输入 / 输出 / 缓存读取为 $1.50 / $7.50 / $0.075 每百万 tokens，全窗口同价；仅隐式缓存（≥4096 tokens 自动生效），不支持显式缓存，思考 token 按输出计费。历史数据政策口径：免费档数据用于产品改进，付费档不用于改进。

**可用性**（官方博客 + felloai 引官方帮助页）：Gemini API 免费+付费 / AI Studio / Android Studio / Gemini for business / Gemini app（**Plus $4.99 起可手选**；免费用户仅 Auto 路由命中时用到，多数 prompt 走 Flash-Lite）/ **Google Search 全球全用户**（官方称 Search 史上最大模型升级，query fan-out 增强）/ Antigravity（付费 Pro/Ultra）/ Sheets；已成为 Gemini Managed Agents 中 Antigravity agent 的默认模型（felloai）

**Orchestrator**（Antigravity 同日上线，官方博客）：
- **单轨迹内 Carbon↔Hydrogen 动态双向切换**：Carbon 只读探索依赖/消歧/定计划（含显式重规划触发器）→ Hydrogen 写码/改包/跑测试 → 遇阻交回 Carbon 检修计划再续跑；官方明确批评静态 model router（按首 prompt 猜难度一次性路由）在长运行 agent 上失效
- Terminal-Bench 近 Carbon 成功率、**quota -24%、速度 +19%**（主博客写 TB 4.0、Antigravity 博客写 TB 4.1，两处官方口径不一，引用需注明）
- 订阅分层：Ultra 得 Orchestrator (Carbon) + (Argon)，Pro 得 (Argon)；并行模式：Carbon 协调者 + Hydrogen worker/verifier 隔离工作区；Antigravity SDK 可显式编排多模型流水线（官方 demo：Hydrogen 做 issue 分诊/编码/UI 迭代，Carbon 做大重构/新特性/安全检查）

**技术亮点与独创性**（本次无 🌟 行业首创；首创属 Argon 1M 输出与 Carbon Gray Swan IPI 0%）：

| 亮点 | 分级 | 依据 |
|------|------|------|
| 旗舰蒸馏（adapted from Carbon）+ 继承 Gemini 4 后训练/安全栈 | ⚙️ 工程优化 | frontier→fast 蒸馏为业界成熟做法；新颖度在跳变幅度（AA +20 点） |
| Orchestrator 轨迹级动态双向切换 | 🔧 组合创新 | GPT-5 实时 router（2025）先行；新颖点在**单条长程轨迹内双向交接 + 摩擦触发回退旗舰**，并给出量化收益 |
| xhigh 第四思考档 | 📋 跟进对齐 | OpenAI reasoning_effort、Claude effort 五档先行 |
| 统一 1M 窗口 | ⚙️ 工程优化 | 非行业首创；简化预算管理，代价是长输入挤占输出 |
| 1M 输出 long decode 下放公开档 | 📋 跟进对齐（自家） | 🌟 首创属 Argon（09-30），Hydrogen 是普及化 |
| MKA benchmark（与 AA 共建） | 🔧 组合创新（评测治理） | 厂商+独立评测机构共建基准，非完全独立第三方，成绩解读需带折扣 |
| 原生并行批量 file-read/search | ⚙️ 工程优化 | 后训练使"先批量"成默认行为；合作伙伴实测 2–2.8× 提速 + token -12~23% |
| CoT 可读性 99.9%、20 万+ 审计轮次零欺骗性推理编辑 | ⚙️ 工程优化（规模化） | 延续 Argon 推理透明路线，扩到 20 万轮审计规模 |

**关键评测**：
- **AA 独立实测**：Intelligence Index high **51** / xhigh **54** vs 3.8 Flash high **31**（+20 点）；51 与 GPT-6.1 Terra 持平、超 Argon 50，低于 Carbon 60 / Sonnet 5.5 55（felloai 引 AA 2026-11-12 表）。输出速度 high ~236 tok/s、xhigh ~198 tok/s（AA，felloai/orcarouter 转述）；单任务成本 high **$1.87** / xhigh $3.16（AA providers 页直抓+交叉）；首答案 token high ~15–19s（AA 滚动窗口：14.96s 表值/18.89s FAQ 值）、xhigh ~41.1s vs 3.8 Flash ~17.1s（orcarouter 引 AA）
- **官方口径**：TB 4.1 **57% vs 3.8 Flash 18.2%**（>3×）；任务完成 **2.5× 快**（high 默认档）；捏造声明 **-5×**（缺上下文时标记而非猜测）；工具调用失败/搜索空结果自适应；合作伙伴 graph/SQL/数据密集工作流 **2–2.8× 提速 + token -12~23%**
- **领域领先项**（官方博客 + felloai 引 Google 对比表，混含厂商自跑/公开榜，不可与独立评测混比）：HLE-Diamond 58.8% 同级第一；Vals Tax Agent Bench 52.3% 总榜第一；Vals Legal Research Bench 55.8% 并列第一；AutomationBench-AA 76.1% 同级第一；MKA 53.4%；Agents' Last Exam v1.1 71.6%；SWE-sweep 13.5%（Sonnet 5.5 仅 3.1% / Terra 5.8%）；Chartography 66.6%；Vending-Bench 2 $14,549（高于 Sonnet $11,165 / Terra $9,107）；Agent Arena #5（arena.ai live）
- **安全**（官方博客）：overreach -81%、under-service -79%、失配动作/任务抄近路 -12×、越权绕过可能性 -2×、内部 agent 诚实率 94%（官方博客 2026-11-16 更新版文本；此前记录的 96.7% 已更正）、Gray Swan IPI 抗性 2.3×、HealthBench Pro 误拒 <0.4%

**⚠️ 诚实弱点**：
- Google 自家对比表 10 项中 3 项输给 Claude Sonnet 5.5：**TB 4.1 57% vs 63.9%、OSWorld-2.1 77.6% vs 83.9%、TB-Science 0.1 51.4% vs 59.9%**——终端编码/计算机操控/科学任务仍是 Sonnet 强项
- Model card：**无理由拒答率较 3.8 Flash +5.57pp**（多模态 prompt 尤甚）；image-to-text 安全 +7pp（felloai 引 card）
- **TTFT 更慢**："starts later, finishes earlier"——人盯首字的聊天界面 3.8 Flash 体感更快，agent 闭环按总时长计费则 Hydrogen 胜
- xhigh 简单 prompt 过度思考风险（官方警告）；AA 评 xhigh "very verbose"（$3.16/task vs high $1.87）
- 前沿风险评估：较 Argon 无实质能力增量，bio/cyber 低于 critical 阈值但触及 alert 阈值；完整 Safety & Security Report 待发（felloai 引 card）

**成本归因**：
- ⚠️ **token 单价并非更低**：$1.50/$7.50 与 3.8 Flash 标准价持平。"更便宜"成立于**单任务成本**口径
- **架构内禀降本（主因，可持续）**：AA 实测 $1.87/task（high）vs 3.8 Flash $7.77 / Argon 标准价 $9.95 / Carbon $7.76——**标准价持平但单任务成本不同**；机制 = 旗舰蒸馏 + 执行纪律 → 每任务输出 token 更少 + 成功率高减少重试；无技术报告，独立实测支撑"真实成本下降"
- **定价策略（辅因）**：Hydrogen 与 3.8 Flash 标准价均为 $1.50/$7.50；Batch/Flex 两者均 $0.75/$3.75、Priority 均 $2.70/$13.50；缓存命中价均为 $0.075（orcarouter 引 Google rate card [⚠️ 官方定价页待直核]）
- **系统级降本**：Orchestrator quota -24% / 速度 +19%（官方）——路由层节省，与模型单价无关
- TPU 自研推理栈为长期单位成本优势（KB 既有结论），本次发布无新披露，不作为本次降本归因证据

**迁移陷阱（3.8 Flash → Hydrogen）**（orcarouter 分析与官方指南 snippet 交叉；官方指南页直连超时，细目以第三方转述为主）：
- **四项静默失效（返回 200，行为已变）**：① temperature/top_p/top_k 被服务端静默忽略（3.7 起已废弃，调参 prompt 悄悄回到默认分布）；② 默认思考档 medium→high（延迟与输出计费变）；③ 统一窗口挤占（900K 输入只剩 ~148K 给思考+回答，长上下文任务截断自己的答案而非报错）；④ 显式缓存不支持（仅隐式 ≥4096 tokens、95% off——折扣相同但控制权丢失）
- **两项显式报错**：⑤ minimal 思考档报错（3.8 Flash 同样报错，存量问题）；⑥ 同步输出上限 64K/hop，>64K 需 `background: true` **且** `max_output_tokens > 65536`（上限 1M − 输入），只设 background 不提 max_output_tokens 仍停 64K；max_output_tokens 现在约束 thinking+output 总和
- **官方建议**：从 high 起步，xhigh 留给 high 解不出的多步问题；硬架构/调试/科学/安全审计用 Carbon。**迁移节奏**（orcarouter 建议）：agent/终端/长程负载可迁；聊天型/首字延迟敏感/显式缓存依赖者先做行为回归测试，按业务窗口安排

</details>

## Gemini 4 Carbon（2026-10-28 发布、2026-11-10 公开 API 开放，Gemini 4 世代第二个旗舰）🌟

> 来源：[DataLearner 汇总](https://www.datalearner.com/ai-models/pretrained-models/gemini-4-carbon)（含 Google 发布表原始口径、AA/Vals 独立评测，2026-11-03 核实）；[Google 官方 GA 公告博客](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-carbon-now-available/)（2026-11-10，一手，2026-11-13 全文抓取）。

**基本信息**：
- 2026-10-28 Google DeepMind 发布，Gemini 4 世代第二个模型（Argon 之后）；面向长期自主工程、编程与网络安全防御
- **2026-11-10 公开 API 开放**（官方公告博客）：向所有付费开发者/企业开放（AI Studio / Gemini for business）；Google AI Ultra 订阅者可在 Antigravity / Gemini app / Search AI Mode 使用。首发（10-28）曾为 Fairwind 受限，现 **Fairwind Program 仅覆盖 "Carbon for cyber" 无护栏版**（受信防御者申请制）——售前可承诺公开付费 API，无护栏版仍不可承诺
- 官方定位（11-10 博客，**Argon 11-13 弃用前的历史口径，非当前选型建议**）："our strongest model"；当时称 Argon 仍是多数软件工程与知识工作的首选，Carbon 面向测试智力极限的最难任务（复杂多步编码/调试、开放式科学研究），比 Argon 消耗更多 token 做彻底探索、深度推理与扩展验证循环
- 规格（第三方口径，待 Google 确认）：1M 上下文 + 最大输出 1M（Vals 评测配置）；文本+图像+音频+视频输入 → 文本；默认 high 思考档；参数量未公布；公开 API model ID [⚠️ 待补充]

**定价**：标准价与缓存命中价见[定价概览](#定价概览)。生产预算按标准价测算。

**2026-11-10 GA 公告新增事实**（官方公告博客）：
- **榜单与成本**：CursorBench 4.0 / Perplexity WANDR / Zapier AutomationBench 均 #1，单任务成本比次优外部模型低 2×+；MKA 榜 #2 且平均单任务成本比榜首低 6×+（**MKA 为 Google 与 Artificial Analysis 共建的新基准**——非完全独立第三方，成绩解读需带此折扣）
- **安全/对齐**：agentic honesty benchmark（375 任务）通过率 92%（Argon 70%），98% 情况下拒绝填补缺失实验数据、68% 情况下标记方法学缺陷；阻断 99% 自适应红队攻击轨迹，单次尝试突破率 0.8%（Argon 3.1%）；Gray Swan 自动化网络攻击查询成功率 2.17%（Argon 9.86%）；Trajectory Labs 132 小时 / 13,000+ 请求零新型通用越狱
- **/swarm**（Antigravity 并行 agent 团队）预览：上线数日即数万 swarm；Carbon 承担架构设计/协调/审计等最深推理角色，搭配轻量模型并行隔离工作区与对抗验证器
- **科学家计划**：面向受信研究者提供 Carbon 访问，每周滚动审核
- **科学推理案例**：AlphaProof Code 用 Carbon 生成数百万行 Lean 代码，数周内证明 Signal 密码协议关键安全性质（传统需专家团队数年）；CASP17 低同源蛋白家族同源检索平均提升 40×；Axiom Bio 将生产科学分析迁移至 Carbon/Argon

**独立评测与榜首**：
- **AA Intelligence Index v5.0 = 60**（2026-11-08 首页 live 值，当时 #1/76；10-28 宣布新榜首时为 59；⚠️ 2026-11-09 AA 收录 Claude Fable 5.2 = 65（v5.0.1）登顶，Carbon 退居其次）：Claude Opus 5.5 59、GPT-6 Astra 57、Gemini 4 Argon 50、Claude Fable 5.1 49。⚠️ AA 指数随新模型发布重校准，下方 Google 发布对比表保留 10-28 原始口径（59/58/57），跨时间引用需注明查询日期
- 官方 tbench 4.1 榜 Terminal-Bench 64.55%（Antigravity CLI·high，2026-12-02 快照）
- AA Coding Agent Index v2.0 = 59（Antigravity CLI）、AA-Briefcase 1609 Elo、AA-Omniscience v1.1 = 54（正确率 58%、幻觉率 11%）
- 标准价下 AA 实测 **$7.76/task**（比 Opus 5.5 max $10.04 低约 23%）、约 123K output tokens/task
- Vals Index v2.2 = 70.45%（2026-11-18 更新快照；10 月发布时口径 70.36%、当时 #2/28）

<details>
<summary>Carbon 发布时评测对照（不同 Harness 或评测者不可混比）</summary>

**Google 发布对比表（原始口径）**：

| 评测 | Carbon | Argon | GPT-6 Astra | Opus 5.5 |
|------|--------|-------|-------------|----------|
| AA Index v5.0 | **59** | 50 | 57 | 58 |
| Terminal-Bench 4.0 (AA) | **65.2** | 57.1 | 59.1 | 59.6 |
| FrontierSWE 2 | 61.2 | 55.0 | **65.5** | 62.3 |
| OSWorld 2.1 offline | 81.5 | 74.7 | 80.9 | **87.2** |
| AutomationBench (Zapier) | **53.9** | 51.3 | 41.4 | 42.5 |
| GraphWalks 256K–1M BFS F1 | **96.2** | 84.2 | 71.8 | 66.8 |
| SEC-bench Pro | **88.2** | 83.4 | 85.4 | — |
| ExploitGym (10h) | **54.8** | 42.0 | 42.4 | 34.5 |

</details>

**安全能力（最大亮点）**：SEC-bench Pro 88.2%、CWE-bench v1 71.0%、ExploitGym 54.8%（10h 预算；安全评测无护栏运行）；Gray Swan 间接提示注入攻击成功率 **0.0%**（Argon 为 0.7%）；内部安全代码生成成功率超 Argon 两倍（Google 内部口径，非独立排名）。

**存量迁移**：Carbon 是旧 Argon 请求的路由目标。不要把旧 ID 返回成功视为仍由 Argon 服务；详见[平台接入与生命周期](#平台接入与生命周期)。

## Gemini 3.5 Flash-Lite（2026-07-21，现役轻量档）

> 来源：[Google Blog — Introducing Gemini 3.6 Flash, 3.5 Flash-Lite, and 3.5 Flash Cyber](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-6-flash-3-5-flash-lite-3-5-flash-cyber/)（2026-07-21，官方一手）。Gemini 4 世代无 Flash-Lite 档，轻量档仍由本型号承担。

- **速度/价格**：350 output tok/s（AA 实测，3.5 系最快）；标准价与缓存待补充项见[定价概览](#定价概览)
- **能力跃升**（vs 3.1 Flash-Lite）：GDM-MRCR v2 72.2% vs 60.1%；GDPval-AA v2 1140 vs 642（双方均无 TB 4.1 榜单记录）
- **越级表现**：多项 Agent/Coding 评测超 3 Flash（SWE-Bench Pro 54.2% vs 49.6%；OSWorld-Verified 74.0% vs 65.1%）；Computer Use 内置
- **定位**：可配置 thinking level，低档跑高并发低时延任务，高档处理多步 subagent 工作负载；Gemini app 免费档主力

## 历史与限制访问模型

### Gemini 4 Argon

<details>
<summary>Argon 的长输出、历史评测与成本口径</summary>

> 来源：[Google 官方博客](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-argon/)（2026-09-30，Kavukcuoglu 署名）、[felloai 汇总](https://felloai.com/gemini-4-argon/)（AA/Vals/LMArena 第三方数据、Fairwind 细节、Bloomberg 内部质疑报道）；2026-10-09 合并入库。GA 状态 2026-11-13 更新：[digitalapplied](https://www.digitalapplied.com/blog/gemini-4-argon-generally-available-migration) 与 [felloai Hydrogen 汇总](https://felloai.com/gemini-4-hydrogen/) 一致报 10-13 公开 GA，官方 Model Card 页发布日期 10-13，官方 11-10 Carbon 博客口径佐证。

**基本信息**：
- 2026-09-30 发布，**Gemini 4 世代首个模型**、Google 自 Gemini 3.1 Pro（2026-02）以来首个旗舰（7 个月旗舰空窗；3.5 Pro 确认搁置）
- **"Argon"（氩）为首个代号式命名的 Gemini**，类比 OpenAI Astra/Sol/Luna 的天体命名；官方称 Argon 为 "early post-training output"
- 规格：**输出上限 1M tokens**（上代 64K，行业最高）；上下文 1M（Artificial Analysis 口径）；文本+图像输入（AA 列表另含 video/speech 输入）。**Model Card 已发布**（页面发布日期 2026-10-13，原"未发 model card"口径已过时）；知识截止 2026-03（Hydrogen 素材确认与 Argon card 一致）；官方 API model ID [⚠️ 待补充]

**生命周期**：首发时受限，2026-10-13 公开 GA；11-13 弃用公告时间来自第三方转述，原因未公布。旧 ID 路由与回归要求见[平台接入与生命周期](#平台接入与生命周期)。

**历史定价**：标准表曾列输入 / 输出 / 缓存读取 $4 / $20 / $0.20 每百万 tokens；不作为现有项目预算。旧 ID 自动路由后应核对实际计费模型。AA 历史任务成本待复核，不以促销单价估算。

**技术亮点与独创性**：
1. 🌟 **首创｜1M token 单响应输出上限**（行业首个；此前行业最高 128K——Claude/GPT 系，Gemini 3.x 为 64K）+ 配套 **Long Decode Continuation** API（超长输出暂停/续传，防请求超时）——此前无同类：输出上限从未被作为主打规格突破。专为"单次轨迹完成长程任务"设计：全库代码迁移、超长法律文书、数小时连续推理
2. 📋 **跟进对齐｜无护栏版 + 可信防御者受限访问（Fairwind）**：Anthropic Project Glasswing（Mythos 5）与 OpenAI Daybreak（Astra）先行——三大前沿厂商 2026 年内全部采用"最强 cyber 能力 → 受限分阶段发布"同构模式
3. ⚙️ **工程优化**：DeepSWE v1.1 **77.9% SOTA**（Opus 5.5 74.2 / Astra 74.1 / GPT-6 Sol max 68.8 / Gemini 3.7 Flash 65.3）；Vals Index 68.9% #1/41；AA 幻觉率 **15%（AA 实测领先模型最低**：Astra 51%、GPT-6.1 Sol 54%）——代价是事实题答对率 -13pp（更多拒答）；LMArena Text Arena #1（1525 分，coding/hard prompts/指令跟随/创意写作分类均第一）
4. 🔬 **独特路线**：CoT + 行为实时监控用于失配缓解（监控发现刻意不回流训练，防模型"学会规避监控"），公开呼吁全行业保持推理透明——与 Astra"书面推理更难监控"的困境形成 alignment 监控的两条路线对照

**能力领先项**：Harvey Legal Agent **19.6% vs Opus 5.5 3.8% / Astra 5.4%**（法律工作 ~5× 领先，最大单项差距）；Vals Finance Agent v2 65.4%；AutomationBench 51.3% #1（Opus 5.5 42.5、Astra 41.4）；GraphWalks 84.2%（长上下文）；LVBench 91.7%（长视频）；Gray Swan IPI 提示注入攻击成功率 **0.7%**（Opus 5.5 1.0%、Astra 8.5%）；CWE-bench v1 68% 并列第一；IOI 编程奥赛 100%（与 Astra 并列）。

**⚠️ 落后项（Bloomberg 报道内部质疑部分印证）**：Terminal-Bench 4.0 57.4% vs Opus 5.5 **66.4%**；FrontierSWE v2 55.0% vs Astra **65.5%**；Code Arena: WebDev 仅 #8（前端弱）；AA Intelligence Index 53 = Astra = Fable 5.1，低于 Opus 5.5 58 / Sonnet 5.5 56（均为 2026-09-30 Argon 发布时口径）。

**AA 成本实测**：[⚠️ 待复核]（历史低价口径不纳入知识库）；**62K output tokens/task（Astra 27K）——低成本主要来自单价而非省 token**。

**成本归因**：需区分 token 单价与单任务用量；AA 指出输出 token 用量为 Astra 的 2.3×，因此不能把低价简单归因于架构效率，第三方成本效率口径需按标准价重估。Google 自有 TPU 推理栈是长期单位成本优势（知识库已有结论），但本次发布无相关披露。

**与 Hydrogen 的关系（2026-11-13 更新）**：Hydrogen（adapted from Carbon）AA high 51 已超 Argon 50，且 🌟 1M 输出经其 long decode 下放公开档——Argon 的差异化收窄至单轮深度推理与最低幻觉率；官方定位仍称 "Argon remains the ideal choice for the majority of software engineering and knowledge work"（11-10 Carbon 博客）。AA 单任务成本 Argon 标准价 $9.95 vs Hydrogen $1.87（felloai 引 AA 2026-11-12 表）。

**保留的评测锚点**：Vals HLAB-Vals-1.1 法律工作产出，Argon 27.1%、Neon 19.6%（历史记录）。总指数更高不代表迁移后每类任务都更好，相关负载应做回归。

</details>

### Gemini 3.x Flash 线（2026-05 ~ 2026-09）

> 3.5 Flash → 3.6 Flash → 3.7 Flash → 3.8 Flash → 4 Hydrogen → Helium 是执行档的接棒顺序，不是同步退役顺序。3.7 / 3.8 Flash 的可用性见[平台接入与生命周期](#平台接入与生命周期)；3.5 Flash-Lite 仍是现役轻量档，不在此序列中。

<details>
<summary>3.x Flash 历史规格、标准价与评测锚点</summary>

| 模型 | 发布 | 状态 | 标准价（输入 / 输出） | 规格 | 核心信息 |
|------|------|------|---------------------|------|----------|
| **3.8 Flash** | 2026-09-02 | 已由 4 Hydrogen 接棒（11-12）；无退役日期、API 仍在售，Gemini app 已不列出 | $1.50 / $7.50 | 1M 输入 / 64K 输出（分离预算）；`thinking_level` 三档，默认 medium | AA high 31；TB 4.1 18.18%（官方 tbench 4.1 榜）；DeepSWE v1.1 73.7%；HLE-Verified 54.9%。设计 "works harder"：复杂任务执行更多推理步骤，高档位 token 消耗增加 |
| **3.7 Flash** | 2026-08-13 | 仍官方 fully supported，效率优先负载可选 | $1.50 / $7.50 | 1M / 64K；默认 medium | DeepSWE 65.3%（3.6 为 49.0%）；**API 断代变更自此起**：`thinking_level` 取代 `thinking_budget`、`temperature` / `top_p` / `top_k` 废弃、服务端 `previous_interaction_id`、移除 prefilled assistant turns |
| **3.6 Flash** | 2026-07-21 | 发布三周即被 3.7 取代 | $1.50 / $7.50（输出价由 $9.00 下调） | — | DeepSWE 49%；OSWorld-Verified 83.0%，Computer Use 内置工具；输出 token 效率较 3.5 Flash -17%（AA Index） |
| **3.5 Flash** | 2026-05-19 | 已被 3.6 Flash 取代 | $1.50 / $9.00（缓存 $0.15） | 1M / 64K；知识截止 2026-01 | 首次在 Agent/Coding 负载上超越自家上代 Pro（GDPval-AA 1656 vs 3.1 Pro 1314）；2026-06-24 率先内置 Computer Use |

</details>

- 3.8 Flash → Hydrogen 的六项迁移陷阱见 Hydrogen 专章；3.7 起的 API 断代变更延续至 3.8 Flash 与 Hydrogen
- `thinking_level` 的推理控制范式意义见 [推理深度控制](../../ai-general-notes/reasoning-effort.md)
- 3.8 Flash Cyber（2026-09-02）与 3.5 Flash Cyber（2026-07-21，基于 3.5 Flash 微调、CodeMender 多 Agent 合并报告）的评测数据见上方「专用模型」注

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 多模态企业知识库 | Helium / Carbon | Helium 的长上下文与多步工作流结果见专章；深度推理与最难任务选 Carbon |
| Agent 规模化部署 | Helium | 高量执行与 parallel subagent；Neon 可负责规划协调，效率数字需按自有任务复测 |
| 高吞吐批量/subagent 扩展 | 3.5 Flash-Lite | 350 tok/s，适合 agentic search/文档处理高并发；标准价见定价概览 |
| 复杂推理/学术难题 | Carbon / Neon | 最难任务选 Carbon；需要兼顾深度和效率时选 Neon |
| 实时音视频交互 | Gemini 4 Live / Omni Flash | Gemini 4 Live（2026-12-02）：单模型可调思考档、支持图像 / 视频输入与主动视频，Live API 开发者侧 preview；Omni Flash 为此前原生音视频模型 |
| 代码辅助 | Helium | 目标编辑、代码库调查、bug 修复与并行执行；官方 coding 结果见专章 |
| 前沿旗舰（公开可得） | 4 Carbon 🚩 / 4 Neon | AA v5.0.1 历史口径：Neon xhigh 62（2026-12-08 live）/ Carbon high 60；后续榜首已换代，当前座次见 [Benchmark 全库统一口径](../../ai-general-notes/benchmark-coding-agentic.md)；Carbon 11-10 API 开放；Argon 已弃用（12-15 起生效）；Fairwind 仅限无护栏 cyber 版 |

## 平台接入与生命周期

Gemini 不提供权重下载或私有化部署。开发者可走 Gemini API，或经 **Gemini Enterprise Agent Platform** 接入（见 [`vertex-ai.md`](../ai-platform/vertex-ai.md)）：

| 路径 | 接口 | 适用 |
|------|------|------|
| **Gemini API / AI Studio** | `google.genai` | 快速原型、单次推理、个人开发者 |
| **Agent Platform** | `vertexai`（原 Vertex AI API） | 企业级 Agent 构建、生产部署、治理优化 |
| **Gemini App / Search AI Mode** | 消费者界面 | Helium 在 App 面向全用户滚动开放，Search AI Mode 面向 AI Pro / Ultra；Gemini 4 Live 的客户端覆盖见 Live 专章。客户端可选不等于 API 可调用。 |
| **Antigravity 2.0** | 独立桌面 Agent IDE | Agent 开发者，对标 Claude Code / Cursor |

| 存量型号 | 渠道与状态（沿用既有记录） | 迁移注意事项 |
|---|---|---|
| **Gemini 4 Argon** | 2026-12-15 起 AI Studio 不可选，新项目不可调用；已有项目请求自动路由至 `gemini-4-carbon`。尚未公布最终关闭日。来源为 2026-12-22 官方弃用页搜索摘要，全文未直取。 | 核对实际路由并回归质量、延迟与用量。弃用表记录的旧名为 `gemini-4-argon`，完整调用规格未直核。 |
| **Gemini 4 Hydrogen** | 高量执行角色由 Helium 接替；既有官方生命周期记录未公布退役日。 | 核对工作流绑定的实际型号，尤其是思考档、共享窗口与缓存行为。 |
| **Gemini 3.8 Flash** | 上一代执行档；API 仍可调用，未公布退役日；Gemini app 已不列出。 | 从 Flash 迁移须回归窗口预算与思考默认档，详见 Hydrogen 的历史迁移记录。 |
| **Gemini 3.7 Flash** | 既有官方记录为 fully supported；存量效率优先负载可继续用。 | 迁移时留意从本代起的 API 参数变化，见 Flash 历史表。 |
| **更早通用型号** | 3.1 Pro、3 Pro、3.1／3.5／3.6 Flash 有既有可调用记录，本轮未复核。已弃用 `gemini-2.5-pro` 是否路由到 3.8 Flash，仅见第三方转述，待核实。 | 按项目和端点确认，不把历史调用记录当作当前可用性承诺。 |

> **新产品/能力**：
> - **Antigravity 2.0**：独立桌面 Agent 开发环境，支持并行子 Agent 执行、定时任务（后台自动化）、CLI + SDK，与 AI Studio / Android / Firebase 集成。Gemini CLI 用户可迁移至 Antigravity CLI。**Orchestrator**（2026-11-12 发布时口径）：单轨迹内 Carbon/Argon↔Hydrogen 动态双向切换；Argon 后续已弃用，存量配置需核对当前控制台。**/swarm**（11-10 预览）：并行 agent 团队；2026-11-18 起 Neon 可在 Antigravity 中作为 Orchestrator 调度并行 Hydrogen 子代理（官方博客）。
> - **Managed Agents**：单次 API 调用即可启动完整 Agent（推理 + 工具调用 + 代码执行），隔离 Linux 环境，跨调用持久化。2026-11-12 起其 Antigravity agent 默认模型为 Hydrogen（felloai）。
> - **Helium 编排角色**：2026-12-18 起 Helium 作为高量执行与 parallel subagent 档，可由 Neon 规划协调。
> **Gemini Spark**：个人 AI Agent，7×24 运行；3.7 Flash 发布后已部署至 Spark（覆盖 160+ 国家）与 Antigravity。

### 真实落地案例

| 客户 | 场景 |
|------|------|
| Shopify | 并行子 Agent 做全球商户增长预测 |
| Macquarie Bank | 100+ 页金融文档推理加速 onboarding |
| Salesforce Agentforce | 多子 Agent 企业任务自动化 |
| Ramp | 多模态 OCR 处理复杂发票 |
| Xero | 自主管理多周工作流（1099 税务表单） |
| Databricks | Agent 化监控与实时检索 |

<details>
<summary>旧 Flash 的历史弱点（不外推为当前型号表现）</summary>

> 以下数据基于 3.5 Flash 实测（3.6 Flash 对应数据待 Model Card 核实）：

| 弱点 | 说明 |
|------|------|
| 128k 密集上下文回忆 | MRCR v2 · 128k 输 3.1 Pro 7.6 分，"塞满 128k 全部精准回忆"场景慎用 |
| 学术推理 | Humanity's Last Exam 输 4.2 分、ARC-AGI-2 输 5.0 分（3.5 Flash vs 3.1 Pro 历史数据），极难学术问题选 Carbon / Neon（3.5 Pro 已官方搁置） |

</details>

> 📌 **Gemini 3.5 Pro 确认搁置（更新 2026-11-13）**：原预计 2026.06 发布，多次跳票后，Kavukcuoglu 于 2026-09-24 公开确认 "took a little bit of a step back"——重心转向 Flash 线与 Gemini 4，不应承诺 3.5 Pro。Gemini 4 当前型号与可用性见顶部主推表；Argon 已进入历史型号，不再作为新项目推荐。

## 参考资料

- [Google Blog — Introducing Gemini Helium](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-helium/)（2026-12-18，官方一手）
- [Gemini Helium Model Card](https://deepmind.google/models/model-cards/gemini-helium/)
- [Gemini Helium API 模型页](https://ai.google.dev/gemini-api/docs/models/gemini-helium) · [最新模型规格](https://ai.google.dev/gemini-api/docs/latest-model)
- [AA — Gemini Helium 分析](https://artificialanalysis.ai/articles/gemini-helium)
- [Google Blog — Introducing Gemini 4 Neon](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-neon/)（2026-11-18，官方一手）
- [Google Blog — Introducing Gemini 4 Live and Gemini 4 Live Translate](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-live-gemini-4-live-translate/)（2026-12-02，官方一手）
- [Gemini API deprecations / changelog](https://aistudio.google.com/docs/deprecations)（官方，Argon 弃用；页面直抓 403，仅搜索摘要）
- [Gemini Developer API pricing](https://aistudio.google.com/docs/pricing)（官方，仅搜索摘要）
- [AA Speech to Speech 榜单](https://artificialanalysis.ai/speech-to-speech)（直连超时，数值经 alphasignal 转述）
- [GitHub community discussion #213105 — Why is Gemini 4 Argon being deprecated?](https://github.com/orgs/community/discussions/213105)（2026-11-14，第三方，无官方答复）
- [the-decoder — Gemini 4 Live 发布报道](https://the-decoder.com/google-launches-real-time-audio-models-gemini-4-live-and-gemini-4-live-translate/)（2026-12-02，含 Google 对比图竞品读数）
- [alphasignal — Gemini 4 Live Answers Voice Calls in 0.39 Seconds](https://alphasignal.ai/news/google-s-gemini-4-live-answers-voice-calls-in-0-39-seconds)（2026-12-02，转述 AA 数据与填充语发现）
- [valyu — Gemini 4 Neon vs Carbon vs Hydrogen vs Argon](https://www.valyu.ai/blogs/gemini-4-neon-vs-carbon-vs-hydrogen-vs-argon)（2026-11-19，AA 快照与定价表转述；其"Argon 未弃用"一条已被官方 changelog 推翻）
- [Google Blog — Introducing Gemini 4 Hydrogen](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-4-hydrogen/)（2026-11-12，官方一手）
- [Google Antigravity Blog — Gemini 4 Hydrogen and Orchestrator](https://antigravity.google/blog/gemini-4-hydrogen-in-google-antigravity/)（2026-11-12，官方一手）
- [Google Blog — Gemini 4 Carbon is now available](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-carbon-now-available/)（2026-11-10，官方一手，Carbon GA）
- [Gemini 4 Hydrogen Model Card](https://deepmind.google/models/model-cards/gemini-4-hydrogen/)（知识截止 2026-03，snippet 核实）
- [Gemini 4 Hydrogen 官方开发者指南](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/guides/gemini-4-hydrogen)（model ID / 默认 HIGH / XHIGH / 迁移指引，snippet 核实）
- [Gemini 模型版本与生命周期](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions)（Hydrogen 2026-11-12、无退役日期）
- [AA — Gemini 4 Hydrogen (high) providers](https://artificialanalysis.ai/models/gemini-4-hydrogen-high/providers)（$1.87/task 独立实测）
- [felloai — Gemini 4 Hydrogen 汇总](https://felloai.com/gemini-4-hydrogen/)（model card 转述 / AA 11-12 表 / 订阅分层 / Argon GA）
- [orcarouter — Hydrogen vs 3.8 Flash 迁移分析](https://www.orcarouter.ai/ru/blog/gemini-4-hydrogen-vs-gemini-3-8-flash)（六项迁移变更 / 价格收敛细目）
- [Google Blog — Introducing Gemini 3.8 Flash and 3.8 Flash Cyber](https://blog.google/innovation-and-ai/models-and-research/gemini-models/3-8-flash-and-3-8-flash-cyber/)（2026-09-02，官方一手）
- [DataLearner — Gemini 4 Carbon 评测/价格/参数汇总](https://www.datalearner.com/ai-models/pretrained-models/gemini-4-carbon)（含 Google 发布表与 AA/Vals 独立评测，2026-11-03 核实）
- [Google Blog - Gemini 3.5](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-5/)
- [Google Blog — Introducing Gemini 3.6 Flash, 3.5 Flash-Lite, and 3.5 Flash Cyber](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-6-flash-3-5-flash-lite-3-5-flash-cyber/)（2026-07-21）
- [Gemini API Release Notes](https://ai.google.dev/gemini-api/docs/changelog)（3.6 Flash / 3.5 Flash-Lite GA 确认）
- [Google Blog — Introducing Gemini 3.7 Flash](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-gemini-3-7-flash/)（2026-08-13）
- [Gemini 3.7 Flash Model Card](https://deepmind.google/models/model-cards/gemini-3-7-flash/)
- [miraflow.ai — Gemini 3.7 Flash benchmarks 分析](https://miraflow.ai/blog/gemini-3-7-flash-explained-coding-benchmarks-2026)
- [Gemini 3.6 Flash Model Card](https://deepmind.google/models/model-cards/gemini-3-6-flash/)
- [Reuters — Google updates lightweight Gemini models, but flagship still delayed](https://www.reuters.com/business/google-updates-lightweight-gemini-models-flagship-still-delayed-2026-07-21/)（3.5 Pro 跳票归因）
- [Google Blog — Introducing computer use in Gemini 3.5 Flash](https://blog.google/innovation-and-ai/models-and-research/gemini-models/introducing-computer-use-gemini-3-5-flash/)
- [Gemini 3.5 Flash Model Card](https://deepmind.google/models/model-cards/gemini-3-5-flash/)
- [LLM Stats - Gemini 3.5 Flash Launch](https://llm-stats.com/blog/research/gemini-3.5-flash-launch)
- [Gemini Flash 产品页](https://deepmind.google/models/gemini/flash/)

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-22 | 合并：新增 Helium 当前高量执行档，刷新主推、定价、场景与 Neon 编排关系；Hydrogen 转上一代并折叠历史规格与迁移风险；同周校验修复：按官方弃用页摘要确认 Argon 路由口径；按 MaaS 模板集中 Argon、Hydrogen 与旧 Flash 的迁移信息，旧价与发布对照移出现役正文 |
| 2026-12-08 | 校验修复：Neon AA 指数 61 → **62**（2026-12-08 live），座次改为「与 GPT-6.2 Astra 62 并列第二」，官方发布时口径 61 保留为历史值；同步专章/AA 表/交叉验证/场景表 4 处 |
| 2026-12-04 | 精简：删除型号小节冗余「公司」字段（厂商专档头部已标明）；口径修订（全库 TB 4.1 规则）：3.8 Flash 改引官方 4.1 榜，移除 Neon「仅 4.1 不可并列」例外，补 Neon / Carbon 官方 4.1 榜值；合并 Gemini 4 世代复核素材：新增 Live 专章、更新 Neon 评测并修正 Argon 生命周期，同日完成可读性重构（摘要与主推表瘦身、新增统一定价概览、家族能力按型号限定、Argon 历史内容折叠），路由目标等待直核项保留 |
| 2026-11-24 | 校验修复：清理 Carbon/3.7/3.8 Flash 入门价、促销期与免费试用表述，仅保留标准价口径，历史任务成本标注待复核；同周校验修复（knowledge-verification-2026-11-23）：新增 Gemini 4 Neon 专章（11-18 发布，AA v5.0.1 xhigh=61 总榜第 3，$3/$15，七周内第四款），主推表与头部同步收录 Neon，index.md / README.md mindmap 同步代号 |
| 2026-11-20 | 口径修订（全库 TB 4.0 规则）：3.8 Flash 改引官方榜单 TB 4.0，3.5 Flash-Lite / 3.1 Flash-Lite 旧版 TB 相对量停用；校验修复：清理限时促销/免费额度等营销性信息，定价保留官方标准列表价口径 |
| 2026-11-13 | 合并：Gemini 4 Hydrogen 发布调研（inbox 20261113）——新增 Hydrogen 专章（workhorse，adapted from Carbon、AA 51/54、$1.50/$7.50 flat、统一 1M 窗口、四档思考、Orchestrator、迁移六陷阱）；**修正 Carbon/Argon 可得性：Carbon 11-10 公开 API 开放（官方一手）、Argon 10-13 GA [⚠️ 第三方信源]，Fairwind 仅限无护栏 cyber 版**；入门价至 11-30 [⚠️ 待核实]；3.8 Flash / 3.1 Pro 移出主推表入历史模型（3.8 Flash 无退役日期仍在售、2027-01-01 价格收敛）；场景/平台交付/参考资料同步；同周校验修复（knowledge-verification-2026-11-11）：AA 榜首口径同步——Fable 5.2（v5.0.1）2026-11-09 收录登顶，Carbon 60 改“曾榜首”历史口径（头部/主推表/专章/场景表 4 处），指向 benchmark 全库统一口径 |

<details>
<summary>历史记录（2026-11-08 及更早）</summary>

| 日期 | 变更内容 |
|------|-------|
| 2026-11-08 | 校验修复（knowledge-verification-2026-11-08）：AA Intelligence Index v5 刷新 Carbon 59→60（标查询日期；发布对比表保留 10-28 原始口径 59）；与 Argon 关系对比、头部/主推表同步，Argon 落后项行补口径日期；同周校验修复+补研（knowledge-verification-2026-11-03）：新增 Gemini 4 Carbon 专章并切为 🚩（AA v5 = 59 新榜首，Fairwind 受限）与 3.8 Flash / Cyber 专章（官方一手），workhorse 统一为 3.8、3.7 转为官方支持的效率优先选项（非简单取代），头部主推/历史关系/场景同步，解除 3.7/3.8 内部不一致 |
| 2026-10-19 | 校验修复（knowledge-verification-2026-10-19）：3.8 Flash 待补充处回填定价——入门价 $0.75/$3.75 至 2026-12-31（Google 官方云定价页 snippet 核实）；详细规格待 miner 补研 |
| 2026-10-09 | 合并四模型调研素材：**新增 Gemini 4 Argon 专章**（09-30 发布，🌟 1M 输出上限行业首个 + Long Decode Continuation、Fairwind 受限访问、DeepSWE 77.9% SOTA、AA 幻觉率 15% 最低、领先/落后项与成本归因全量）；主推表加 Argon（受限标注）并调整 3.1 Pro 为"公开可得旗舰"；**补记 3.8 Flash / 3.8 Flash Cyber 已存在**（[⚠️ 详情待补充]）；3.5 Pro 从"跳票预期"改为"官方确认搁置（09-24）"；头部当前主推重写 |
| 2026-08-17 | 合并：inbox 四模型调研 - 新增 Gemini 3.7 Flash 章节（2026-08-13 发布，新 workhorse 🚩：入门价 $0.75/$3.75 至 2026-12-31 / DeepSWE 65.3% / thinking_level 三值枚举等 4 项 API 变化 / 部署 Gemini Spark+Antigravity）；主推表重排（3.7 Flash 顶替 3.6 Flash，3.6 Flash 仅存活三周移入历史标注）；适用场景与平台交付表同步 |
| 2026-07-27 | 精简：3.5 Flash 深度分析章节（~80 行）压缩为"上代模型存档"小节，保留战略意义/关键参数/Computer Use 起源，删除过时 benchmark/定价详表；诚实弱点与平台交付口径同步 |
| 2026-07-27 | 合并：2026-07-21 三模型发布官网调研 — 新增 Gemini 3.6 Flash（新 workhorse 🚩，$1.50/$7.50，token 效率 -17%）/ 3.5 Flash-Lite / 3.5 Flash Cyber 章节；主推表重排（3.5 Flash 降为上代）；3.5 Pro 跳票与 Gemini 4 预训练启动；适用场景表同步 |
| 2026-06-29 | 合并：Gemini 3.5 Flash Computer Use 官网调研 — 新增 Computer Use 内置工具章节（2026.06.24 发布，跨平台支持，安全机制），核心能力表新增 Computer Use 行，当前主推描述更新 |
| 2026-06-09 | 合并：Gemini 3.5 Flash 深度分析 — 补充 benchmark 详细对比表（vs 3.1 Pro）、定价、战略意图、Antigravity 2.0、Managed Agents、Gemini Spark、真实落地案例、诚实弱点、3.5 Pro 预期、参考资料 |

</details>

<details>
<summary>历史早期记录（2026-05 ~ 2026-06 上旬）</summary>

| 日期 | 变更内容 |
|------|----------|
| 2026-06-09 | 修正：Gemini 3 Pro / 3.1 Pro 版本关系——3 Pro 为上代旗舰，3.1 Pro 为当前旗舰；适用场景表同步修正 |
| 2026-05-31 | 修正：Gemini 2.5→3.x 系列为最新代。新增 Gemini 3 Pro、3.5 Flash、Omni Flash、3.1 Pro/Flash。标注 Gemini 3.5 Pro 预计 2026.06 发布 |

</details>
