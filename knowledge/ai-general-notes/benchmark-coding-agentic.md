# AI Agent Benchmark 三维度评估框架

> 最后更新: 2026-12-25
> 领域: AI Engineering / AI Coding
> 状态: Published

<!-- SUMMARY_START -->
**一句话说明**: 评估 AI Agent 需看三个正交维度：**操作执行力**（SWE-bench Pro / Terminal-Bench / OSWorld）、**学术推理力**（HLE）和**知识工作力**（GDPval-AA）
**核心价值**: 编码产品看操作执行力；科研场景看学术推理力；企业专业脑力劳动（法律/财务/医疗）看知识工作力。三者正交，不会 HLE ≠ 不会思考。智能体编程看双基准：FrontierCode-AA 2.0 评代码改动质量（PR 可维护性），Terminal-Bench 4.1 评长链路执行力。通用能力初筛看 AA Intelligence Index（九项综合，含编码/知识工作/科学），再回落到分维度榜单定位场景强弱
**相关产品**: [Claude API](../anthropic/claude-api.md), [Qwen](../../alibaba-ai-hub/maas/qwen.md), [Gemini](../google/maas/gemini.md), [GPT-5 系列](../openai/gpt-5-series.md)
<!-- SUMMARY_END -->

## 是什么

AI Agent Benchmark 是评估 AI 模型/Agent 自主完成任务能力的标准化测试集。评估需从三个正交维度切入：

**维度一：操作执行力**（Agent 能不能干活）——按交互界面递进：

| 层级 | Benchmark | 交互方式 | 核心能力 | 典型场景 |
|------|-----------|----------|----------|----------|
| 代码层 | SWE-bench Pro | 纯 CLI（读 repo → 生成 patch） | 跨文件代码修改 | AI Coding 工具 |
| 代码层 | FrontierCode-AA 2.0 | 纯 CLI（读 repo → 提 PR） | **代码改动质量 / PR 可维护性** | 高质量 patch、可合并性评估 |
| 终端层 | Terminal-Bench 4.1（全库统一对比口径） | CLI 终端（多步命令执行） | 系统操作能力 / **长链路执行力** | DevOps/SRE、多步工具链 Agent |
| 图形层 | OSWorld-Verified | GUI 桌面（鼠标/键盘/屏幕理解） | 图形界面操作 | RPA/Computer Use |

三层共享底层能力（长上下文理解 + 工具调用 + 多步规划），交互界面逐层升级。

**维度二：学术推理力**（Agent 能不能解专家级学术题）——独立于交互维度：

| Benchmark | 测什么 | 典型场景 |
|-----------|--------|----------|
| HLE（Humanity's Last Exam） | 博士级学科知识推理（数学/物理/生物/人文） | 科研辅助、学术问答、领域专家级知识推理 |

> ⚠️ **HLE ≠ 通用思考能力**：HLE 测的是“学术知识推理”——需要深厚领域知识才能作答的专家级题目。不会 HLE 不代表不会思考，模型可能在工程推理、策略推理、规划推理等其他维度表现优秀。HLE 只是推理能力光谱中的一个维度，不是推理能力的全部。

**维度三：知识工作力**（Agent 能不能做专业脑力劳动）——独立于前两个维度：

| Benchmark | 测什么 | 典型场景 |
|-----------|--------|----------|
| GDPval-AA（Gross Domestic Product Value - Artificial Analysis） | 对 GDP 贡献最大行业中的知识工作能力 | 法律文书、财务分析、医疗摘要、咨询报告 |

> 三个维度正交而非递进：一个模型可以“手巧但学问不深”（操作强 HLE 低），也可以“学问深但不太会办事”（HLE 高 GDPval-AA 低）。对企业客户来说，GDPval-AA 可能是最直接相关的指标。

## 核心原理

### 1. SWE-bench 家族三代演进

| 版本 | 提出方 | 时间 | 题目数 | 核心特点 |
|------|--------|------|--------|----------|
| SWE-bench | 普林斯顿 NLP（Carlos E. Jimenez 等） | 2023-10 | 2,294 | 12 个 Python 开源仓库的 GitHub Issue/PR，开源在 HuggingFace，MIT 协议 |
| SWE-bench Verified | OpenAI + SWE-bench 原作者 | 2024-08 | 500 | 从 2,294 题中人工筛选，确认描述清晰、可解、验证可靠 |
| SWE-bench Pro | Scale AI（Xiang Deng, Jeff Da 等） | 2025（ICLR 2026） | 1,865 | 分 Public(731) / Commercial(276) / Held-out(858) |

**数据污染已成事实**：OpenAI 2025 年公开声明不再评估 SWE-bench Verified，原因包括数据污染（2,294 道题全部来自公开 GitHub）、测试缺陷（flawed tests + shortcut-reward 导致分数虚高）、SOTA 已超 70% 区分度不足。

**SWE-bench Pro 三重抗污染设计**：
1. **GPL/Copyleft 许可证壁垒**：Public 集选用 GPL 等 copyleft 仓库，法律上不能用于商业训练
2. **Commercial 集**：276 道题来自创业公司私有代码库，完全未公开
3. **Held-out 集**：858 道题用不同仓库，保持私有用以检测过拟合

效果：前沿模型 Verified >70%，Pro Public 最高 ~23.3%，Commercial ~17.8%。

### 2. Terminal-Bench

- 提出方：斯坦福大学 CRFM + Laude Institute
- 核心人物：John Yang 等（SWE-bench 核心贡献者）
- 定位：评估 AI Agent 在真实终端环境中的操作能力（系统管理、安全、ML 训练等）
- 内置 canary GUID 检测数据泄漏
- 版本沿革（tbench.ai 发布日期）：**4.1**（2026-11-09，题集与 4.0 相同的 66 题，用加固验证器对 4.0 已存试次重评分，无 agent 侧变更；全库统一对比口径）→ **4.0**（2026-08-28，66 道真实工作类任务，重标资源、修正 19 题、移除 8 题，与 3.0 不可比）→ 3.0（2026-07-30，74 题 / 7 领域，曾以 FrontierBench 名义发布）→ 2.1（2026-05-06，89 题）→ 2.0（2025-11-07）/ 1.0（2025-05-19）。跨模型统一对比用 4.1；旧版仅作历史存档

### 3. OSWorld-Verified

- 原始 OSWorld 论文：CMU/OSU 研究者 2024 年提出，369 个真实桌面任务（Ubuntu/Windows/macOS）
- OSWorld-Verified：人工验证的高质量子集（类似 SWE-bench → SWE-bench Verified 的模式）
- 发布时间为 2026-06-09 [来源: 用户口述] ⚠️ 待官方验证
- 核心场景：需要登录、输入用户名密码、通过图形验证码等 GUI 操作任务 [来源: 用户口述]

### 4. Humanity's Last Exam（HLE）

- 提出方：Center for AI Safety + Scale AI（2025-01，Nature 正式发表）
- 规模：2,500 道专家级题目，覆盖数学、自然科学、人文学科等数十个领域
- 设计目标：测试 AI 是否具备顶尖领域专家的推理能力
- 当前 SOTA：Claude Opus 4.8 57.9%（带工具），远未饱和
- 与操作执行力 benchmark 的本质区别：操作类测“手巧”（不同界面下的任务执行），HLE 测“学术知识深度”（博士级学科推理），两者正交而非递进。不会 HLE ≠ 不会思考，只代表学术知识推理这个特定维度不够强

### 5. GDPval-AA（Gross Domestic Product Value - Artificial Analysis）

- GDPval：OpenAI 2025 年 9 月推出，灵感来自宏观经济指标 GDP [来源: 用户口述]
- 设计目标：衡量 AI 在对美国 GDP 贡献最大的行业中完成知识型工作的能力 [来源: 用户口述]
- AA：Artificial Analysis（第三方独立评测机构），该评测的执行方 [来源: 用户口述]
- 覆盖：9 大行业、44 个职业、1,320 个任务
- 评分：Elo 评分制
- 与 HLE 的本质区别：HLE 测“你能不能通过博士资格考试”（学术知识深度），GDPval-AA 测“你能不能胜任律师/分析师/咨询顾问的日常工作”（专业办公能力）

### 6. FrontierCode-AA 2.0

- 题目来源：Cognition 的 FrontierCode 2.0，**132 道私有软件工程任务**，取自真实开源仓库；私有题集使其成为抗污染能力最强的编码基准之一
- 执行方：Artificial Analysis 用自家开源 harness **Stirrup** 统一跑（每题 3 次取平均，任务等权）；**“-AA”后缀即表示 AA 自有 harness 口径**，与 Cognition 官方发布的同题分数不一致，不可混用
- 评分方式：**rubric 加权 + 阻断项（blocking criteria）**，判“这个 PR 是否可合并（mergeable）”——代码质量与可维护性占权重，**不是“测试通过就满分”**
- 定位：代码层的**产出质量**基准，与 Terminal-Bench 的**过程执行力**互补（见核心洞察 5）
- 分数量级：整体远低于 SWE-bench / TB（开源第一仅 30+、头部闭源 40+），天花板远，区分度充足
- 已纳入 AA Intelligence Index 的九项评测之一

### 7. Artificial Analysis Intelligence Index（通用智能综合指数）

- 定位：AA 独立实测的**通用能力综合分**，把知识工作、编码、科学、通用知识九项评测合成单一分数，用于跟踪模型整体智能进展；**不是纯编码榜**，不能替代 TB / FrontierCode 判断 Agentic Coding 能力
- 当前九项构成（2026-12-25 页面口径）：AA-Briefcase v1.1、AutomationBench-AA v1.5、Terminal-Bench 4.1、FrontierCode-AA 2.0、AA-Omniscience v1.1、GDP.pdf v1.1、HLE-Diamond、FrontierPhysics、Terminal-Bench-Science 0.1
- 跨维度价值：它把本文件三个维度（操作执行力 / 学术推理力 / 知识工作力）的多个底层基准打包，适合作为**通用能力初筛**，再由分维度榜单定位具体场景强弱
- 使用约束：①指数逐版本重校准且会更换构成项（如 CritPt v2 Hard Subset → FrontierPhysics），**跨版本分数不可比**；②同一模型有 max / xhigh / high 等不同 reasoning effort 条目，分数不属同一工况；③各模型文档只引「本模型分 + 版本或快照日 + 查询日」，全榜座次仅在本文件维护

## 关键认知框架

### 核心洞察 1：三个维度对应五类真实场景

**操作执行力维度**（按交互界面选择）：

| 场景类型 | 适用 Benchmark | 为什么选这个 |
|----------|---------------|-------------|
| AI Coding 工具（Qoder/Claude Code） | SWE-bench Pro | 核心工作是读代码 → 改代码 → 跑测试 |
| DevOps/SRE 自动化 | Terminal-Bench | 核心工作是在终端执行多步系统操作 |
| 企业 RPA / Computer Use / 桌面自动化 | OSWorld-Verified | 核心工作是操作 GUI（登录、填表、验证码） |

**学术推理力维度**（独立判断）：

| 场景类型 | 适用 Benchmark | 为什么选这个 |
|----------|---------------|-------------|
| 科研辅助 / 学术问答 / 领域专家级知识推理 | HLE | 需要博士级学科知识推理能力，解决前沿学术问题 |

**知识工作力维度**（独立判断）：

| 场景类型 | 适用 Benchmark | 为什么选这个 |
|----------|---------------|-------------|
| 法律文书 / 财务分析 / 医疗摘要 / 咨询报告 | GDPval-AA | 需要专业脑力劳动能力，而非学术知识或代码能力 |

### 核心洞察 2：Benchmark 生态红皇后效应

- 模型变强 → 旧 benchmark 被刷爆（SWE-bench Verified > 70%）→ 需要更难的
- 公开数据集天然被污染 → 必须引入私有集 + 法律壁垒（GPL）+ canary GUID
- OpenAI 2025 弃用 Verified 是行业转折信号
- 新一代 benchmark 共同特征：抗污染设计 + 人工验证 + 区分度保持

### 核心洞察 3：SWE-bench Pro 和 Terminal-Bench 走势"和谐"的原因

1. 都测 Agentic Coding 不同侧面：Pro = 跨文件代码修改（软件工程），TB = 终端多步操作（系统操作）
2. 共享底层能力：长上下文理解 + 工具调用 + 多步规划 + 代码生成
3. 都做了抗污染设计，保持了区分度
4. 互补而非重叠：两者同时高 = 全能型 Coding Agent

### 核心洞察 4：延迟类指标要区分「首声」与「首义」

实时语音 / Agent 的「首包延迟」可被「先应答、后干活」策略优化：模型先吐一句填充语（如 "Let me…"），有效内容到得更晚。实例：Gemini 4 Live 官方称首音频延迟 0.39 秒，AA 发现其 95% 的响应以填充语开头——该数字量的是「第一声应答」而非「第一个有效陈述」。启示：① 跨厂商比延迟前，先对齐量的是首声还是首义；② 评测时同时记录两个口径，对外引用须注明。详见 [Gemini](../google/maas/gemini.md)。

### 核心洞察 5：智能体编程双基准——FrontierCode 评改动质量，Terminal-Bench 评执行力

两者同为 Agentic Coding 基准但不重叠：**FrontierCode-AA 2.0 评“产出质量”（PR 可维护性），Terminal-Bench 4.1 评“过程执行力”（长链路把活干完）**。

| 维度 | FrontierCode-AA 2.0 | Terminal-Bench 4.1 |
|------|---------------------|--------------------|
| 评什么 | 代码改得好不好、PR 能否被 maintainer 合并 | 能否在终端里把一件真实工作从头干到尾 |
| 任务分布 | 纯软件工程（改 bug / 实现特性），私有 132 题 | 跨领域终端任务（软件/ML/科学/运维/安全/硬件），公开 66 题 |
| 评分 | rubric 加权 + 阻断项，质量与可维护性占权重 | 自动验证器判任务完成与否，不管过程是否优雅 |
| harness | AA 统一 Stirrup，跨模型可比性强 | 各家自带 harness 提交，同模型不同 harness 差 2–8 分 |
| 分数量级 | 普遍 20–50，天花板远 | 头部 65–70%，区分度在收窄 |

**按场景分配权重**：

- 写代码如果是“给一个明确 issue，产出高质量 patch”→ **FrontierCode 权重可以放大**
- AI 更新知识库（联网检索 → 多步核实 → 读写多个文件 → 跑脚本生成产物）本质是**长链路终端/工具操作**，几乎没有“PR 可维护性”这一说 → **更应该看 Terminal-Bench**

**判读规则**：两榜都高 = 全能型 Coding Agent；只在 FrontierCode 高的模型，放到 Agent 长跑任务里未必稳；只在 TB 高的模型，产出 patch 的可维护性需另行抽查。实例见下方 FrontierCode 分数表与 TB 4.1 榜的对照（MiniMax-M4 与 Kimi K3.1 Pro 在两个榜上的相对座次正好相反）。

## 各厂商实现对照

### 前沿模型三维度表现

**操作执行力**：

| 模型 | Terminal-Bench 4.1（官方榜单，2026-12-24 复核） | 其他 harness / 厂商自报（旁证） | OSWorld 2.1（offline） |
|------|:---:|:---:|:---:|
| **Claude Opus 5.6** | **70.30%**（Claude Code·max，2026-12-21） | 73.0%（厂商自报 TB 4.1） | [⚠️ 待补充] |
| **Claude Sonnet 5.6** | **69.40%**（Claude Code·max，2026-12-21） | 67.9%（厂商自报 TB 4.1） | [⚠️ 待补充] |
| **GPT-6.3 Astra** | **68.20%**（Codex·max，2026-12-11） | 67.3%（厂商自报 TB 4.1） | [⚠️ 待补充] |
| **Claude Opus 5.5** | **65.76%**（Claude Code·max） | 59.6%（AA）/ **66.4%**（厂商自报 TB 4.0） | **87.2%** |
| **Claude Fable 5.2** | **65.76%**（Claude Code·max） | — | 89.3%（官方自报，offline set, partial） |
| **Gemini 4 Carbon** | 64.55%（Antigravity CLI·high） | 65.2%（AA）/ 63.13%（Vals Mini-SWE-agent） | 81.5% |
| **Claude Sonnet 5.5** | 63.94%（Claude Code·max） | 70.6%（厂商自报 TB 4.0） | 83.9%（Google 对比表） |
| **GPT-6.2 Astra** | 62.12%（Codex·max） | 63.13%（Vals） | [⚠️ 待补充] |
| **GPT-6.2 Sol** | 61.52%（Codex·max） | 60.61%（Vals） | [⚠️ 待补充] |
| **Gemini 4 Neon** | 61.21%（Antigravity CLI·xhigh） | 65.2%（厂商自报 TB 4.1） | [⚠️ 待补充] |
| **GPT-6 Astra** | 60.30%（Codex·max） | 59.1%（AA） | 80.9% |
| **Kimi K3.1 Pro** | 59.70%（Claude Code·max） | 65.7%（厂商自报 TB 4.0） | 79.6%（官方 max） |
| **Claude Fable 5.1** | 57.27%（Claude Code·max） | 52.0%（AA） | 76.8% |
| **Gemini 4 Hydrogen** | 56.36%（Antigravity CLI·high） | 57%（厂商自报 TB 4.1） | 77.6%（Google 对比表） |
| **Gemini 4 Argon** | 55.45%（Antigravity CLI·high） | 57.1%（AA） | 74.7% |
| **Qwen4 Max** | 45.15%（mini-swe-agent·xhigh） | 48.5%（厂商自报 TB 4.0）/ 48.48%（Vals） | [⚠️ 待补充] |
| **腾讯 Hy4（GA）** | 37.88%（Claude Code·max） | 44.4%（厂商自报 TB 4.0） | [⚠️ 待补充] |
| MiMo-V2.6-Flash | 16.06%（mini-swe-agent·none） | 23%（AA） | [⚠️ 待补充] |

> 注（2026-12-24 复核）：① Carbon / Argon / Astra / Opus 5.5 / Fable 5.1 的 AA 与 OSWorld 数值来自 Google 2026-10-28 发布对比表（DataLearner 转述原始口径）；② K3.1 Pro 来自 Moonshot 官方发布（Claude Code harness），Opus 5.5 66.4% 来自 Claude 系发布口径（同 harness 可比）；③ **SWE-bench Pro 列已移除**——Scale Leaderboard 持续 403 无法复核，上代分数见下方存档；④ OSWorld 2.1 offline 为离线子集，与旧 OSWorld-Verified 不直接可比；⑤ **首列以 2026-12-02 官方快照为基线，并于 2026-12-24 据 tbench 官方搜索摘要补入 Opus 5.6 / Sonnet 5.6 / GPT-6.3 Astra 三条新记录，其余条目未全量重刷**；GitHub Copilot Fusion 71.21% 为 agent 级条目，未列入表内；第二列只作旁证，对外引用须注明 harness 与查询日期。

> 📌 **2026-12-24 官方榜补充**：Opus 5.6、Sonnet 5.6 与 GPT-6.3 Astra 已补入首列，原厂商自报口径保留在第二列，不与官方值或不同 harness 的结果比大小。DeepSeek-V4.1-Flash-1214 仍仅有厂商自报 TB 4.1 **61.1**，未见官方榜记录，继续只作旁证。

> 📐 **Terminal-Bench 版本口径规则（2026-11-08 确立，2026-11-20 / 12-03 修订：统一口径改为 TB 4.1）**
> ① **统一对比口径 = TB 4.1**：跨模型横向对比只用官方 tbench 4.1 榜单分数，不与 2.0 / 2.1 / 3.0 混排（不同版本难度天差地别，同表并列会得出反向结论）。TB 4.1（2026-11-09）题集与 4.0 相同（66 题），仅用加固验证器对 4.0 已存试次重评分，35 个条目均落在 4.0 的 95% 置信区间内；2026-11-09 之后提交的模型（Fable 5.2、GPT-6.2 Astra / Sol、Gemini 4 Carbon / Neon / Hydrogen、Qwen4 Max 等）只有 4.1 分数，故全库统一用 4.1。
> ② **TB 4.0 发布（2026-08-28）之前上市的老模型，同样只引用 TB 4.1 榜单分数**：官方 4.1 榜单已收录旧代际模型在同一 66 题上的实测（见下表），故 Qwen3.8-Max、GLM-5.3、Claude Opus 4.8、Kimi K3、Gemini 3.8 Flash、DeepSeek-V4-Pro、MiniMax M3、Gemini 3.1 Pro 等**一律改用 TB 4.1 数值描述能力**；TB 2.x / 3.0 分数仅作"发布时口径"的历史注记，不进入任何对比表，也不与 4.0 分数比大小。
> ③ **仍无 TB 4.1 榜单记录的模型写"未公布"**：GPT-5.5、Claude Opus 4.7、Kimi K2.6、Hunyuan Hy3、Qwen3.7-Max / Qwen3.7-Plus、Doubao-Seed-2.1-260628、GLM-5.1 / GLM-5.2、Step 3.7 Flash —— **不得用旧版分数顶替，也不得换算补算**；Step 5 / Step 5 Preview 仅有厂商自报的 TB 4.1 分数（44.4% / 33.8%），无官方榜单记录，引用须标注「厂商自报」。
> ④ **同为 4.1 仍可能 harness 不同**（官方 tbench 榜单提交 / Vals AI 独立 harness / 厂商自报 Claude Code）：并列标注，跨厂商对比优先取官方榜单值；对外引用必须注明 harness 与查询日期。
> ⑤ **数据源优先级**：官方 tbench 4.1 榜单（tbench.ai / harbor leaderboard）为主口径；2026-12-02 快照为既有基线，2026-12-24 新增三条来自 tbench 官方搜索摘要。官方 4.0 榜单仅作历史存档；Vals AI 独立 harness 为旁证；AA 评测页本机不可直连，其数值须经可核实镜像或截图确认后才引用。

**旧代际模型的 TB 4.1 分数（TB 4.0 / 4.1 之前上市，官方 4.1 榜单已重评分；原 TB 2.x / 3.0 分数不再作为对比依据）**：

| 旧代际模型 | 发布时口径 | **TB 4.1（官方榜单）** | Vals 独立 harness（旁证） |
|------------|-----------|:---:|:---:|
| GLM-5.3 | TB 3.0 | **41.21%**（Claude Code·max） | 38.89% |
| GLM-5.3-Flash | 未公布 | 36.97%（Claude Code·max） | 37.37% |
| DeepSeek-V4.1-Flash-1017 | TB 4.0（自报 42.3） | 38.48%（OpenRouter 提交·max） | 31.82% |
| Qwen3.8-Max-0902 | TB 2.1 | **26.97%**（Claude Code·max） | 34.34% |
| Claude Opus 4.8 | TB 2.1 | **23.64%**（Claude Code·max） | 23.23% |
| Kimi K3 | TB 2.1 | **23.03%**（Claude Code·max） | 17.17% |
| Gemini 3.8 Flash | TB 2.1 | **18.18%**（mini-SWE-agent·high） | 19.70% |
| MiniMax M3 | TB 2.1 | **7.58%**（mini-swe-agent·none） | 1.01% |
| 腾讯 Hy4 preview | TB 2.1（自报 26.3） | 19.09%（Claude Code·max） | [⚠️ 待补充] |
| DeepSeek-V4-Pro（0813） | TB 2.1（自报） | **6.67%**（Claude Code·max） | 14.14% |
| Gemini 3.1 Pro | TB 2.1 | **2.73%**（Antigravity CLI·high） | 2.52% |
| 其他旧代际 | — | **未公布** | 未公布 |

> 上表「其他旧代际」含 GPT-5.5（原 TB 2.0）、Claude Opus 4.7（原 TB 2.1）、Kimi K2.6、Hunyuan Hy3、Qwen3.7-Max / Plus、Doubao-Seed-2.1-260628、GLM-5.1 / 5.2、Step 3.7 Flash —— 官方榜单与 Vals 均无其 4.1 记录，按规则③写「未公布」，不用旧版分数顶替。⚠️ 同一模型官方榜单与 Vals 常差 2–8 分（harness 不同），跨厂商对比优先取官方榜单值并注明 harness。
> 数据源：[tbench 4.0 榜单（harbor）](https://hub.harborframework.com/datasets/terminal-bench/terminal-bench/latest?tab=leaderboard&leaderboard=4-0-0)、[Vals AI Terminal-Bench 4.0](https://www.vals.ai/benchmarks/terminal-bench-4)。TB 4.1 既有分数取自官方 4.1 榜（2026-12-02 快照，经 benchlm 镜像；[4.1 发布说明](https://www.tbench.ai/news/terminal-bench-4-1)）；2026-12-24 新增三条来自 [tbench 官网](https://www.tbench.ai/)搜索摘要。

**操作执行力（代码改动质量维度）——FrontierCode-AA 2.0（AA Stirrup harness 统一口径）**：

| 模型 | FrontierCode-AA 2.0 |
|------|:---:|
| Claude Fable 5.2 | **48.8** |
| Claude Opus 5.5 | 46.9 |
| GPT-6.2 Sol | 44.4 |
| Gemini 4 Neon | 44.4 |
| **MiniMax-M4** | **33.0（开源权重第一）** |
| DeepSeek-V4.1-Flash-1017 | 28.2 |
| **Kimi K3.1 Pro** | **25.5** |
| GLM-5.3 | 21.6 |

> 数据源：转引自 [MiniMax-M4 技术报告](https://arxiv.org/html/2612.11484v1) Table 2（2026-12-07，报告注明该列为 Artificial Analysis 以 Stirrup 跑分）；AA 评测页本机直连超时，数值经 BenchLM 镜像口径交叉确认。⚠️ 该口径与 Cognition 官方 FrontierCode 2.0 榜单分数不同，不得混用；Qwen4-Max / GLM-5.4 / DeepSeek-V4.1-Flash-1214 暂未见该口径公开值，写「未公布」，不以其他编码榜分数推算。

**学术推理力**：

| 模型 | HLE |
|------|:---:|
| **Kimi K3.1 Pro** | **70.0%**（w/ tools; max，官方发布口径） |
| **Gemini 3.8 Flash** | 54.9%（HLE-Verified，官方） |
| **Gemini 4 Neon** | 71.3%（HLE-Diamond，官方自报，称 best in class） |
| Claude Opus 5.5 / Gemini 4 Carbon / GPT-6 Astra | [⚠️ 待补充——AA v5 已切换 HLE-Diamond 子集] |

> 注：HLE 分数受测试条件影响（是否带工具、harness 配置、Full / Verified / Diamond 子集）。AA Intelligence Index v5.0 已纳入 HLE-Diamond；上代 HLE 分数（Opus 4.8 57.9% 等）见下方存档，不与本表混排。
>
> **AA Intelligence Index 当前座次（全库统一引用口径，2026-12-25 live 快照，29 / 111 模型）**：
>
> | 模型 | AA 指数 | 模型 | AA 指数 |
> |------|:---:|------|:---:|
> | **Claude Opus 5.6（max）** | **65**（#1） | Muse Ember 1.1（max） | 37 |
> | Claude Fable 5.2（max） | **62** | GLM-5.4（max） | 37 |
> | GPT-6.3 Astra（max） | **61** | Mistral 5 Flash（max） | 37 |
> | Gemini 4 Neon（xhigh） | 59 | Amazon Ergo | 35 |
> | Claude Sonnet 5.6（max） | 59 | Grok 4.7（xhigh） | 34 |
> | Gemini 4 Carbon（high） | 55 | Claude Haiku 5.5（max） | 34 |
> | Gemini Helium（xhigh） | 55 | Tencent Hy4 | 32 |
> | GPT-6.2 Sol（max） | 54 | Muse Glimmer 1.5（xhigh） | 31 |
> | GPT-6.1 Terra（max） | 47 | Inkling 2 Small | 28 |
> | Muse Wonder Full（max） | 46 | GPT-6 Luna（max） | 24 |
> | **MiniMax-M4（max）** | **43** | Qwen4 35B A3B（xhigh） | 24 |
> | **Kimi K3.1 Pro（max）** | **43** | Solar Mini 4.5 | 23 |
> | Muse Wonder（max） | 40 | Beam 1.0 | 15 |
> | **DeepSeek V4.1 Flash 1214（max）** | **40** | Nemotron 3.5 Super VL | 13 |
> | Qwen4 Max | 39 | — | — |
>
> ⚠️ **口径警告**：①本快照九项评测构成见「核心原理 §7」，与 v5.0.x 构成不同（CritPt v2 Hard Subset 已换为 FrontierPhysics），且页面未标注指数版本号，**不与下方任何历史快照并表或比大小**；②括号内为 reasoning effort 档位，max / xhigh / high 不属同一工况；③各模型文档只保留「本模型分 + 快照日 + 查询日」，全榜座次仅在本文件维护（见瘦身约定）。
> 数据源：[AA Intelligence Index](https://artificialanalysis.ai/evaluations/artificial-analysis-intelligence-index)（2026-12-25 页面截图，29 / 111 模型视图）。

<details>
<summary>📦 AA Intelligence Index 历史快照（v5.0.1 / v5.0.2 / v5.1，2026-12-08～22，勿与当前快照混排）</summary>

> **v5.0.1（2026-12-08 live 查询）**：
>
> | 模型 | AA 指数 | 模型 | AA 指数 |
> |------|:---:|------|:---:|
> | Claude Fable 5.2 Max | **65**（#1） | Meta Muse Wonder Full | 50 |
> | GPT-6.2 Astra Max | **62** | MiniMax-M4 | 47 |
> | Gemini 4 Neon Xhigh | **62**（并列第二） | Kimi K3.1 Pro | 47 |
> | Gemini 4 Carbon High | 60 | Meta Muse Wonder | 44 |
> | Claude Opus 5.5 | 59 | Qwen4 Max | 43 |
> | GPT-6.2 Sol | 57 | GLM-5.4 Max | 42 |
> | Claude Sonnet 5.5 | 55 | Step 5 | 40 |
> | Gemini 4 Hydrogen Xhigh | 54 | Claude Haiku 5.5 | 37 |
> | GPT-6.1 Terra | 51 | Meta Muse Ember | 36 |
> | Gemini 4 Argon High | 51 | Tencent Hy4 | 35 |
> | Ling 3.2 Flash | 33 | MiMo-V2.6-Flash | 27 |
> | DeepSeek V4.1 Flash 1017 | 32 | Qwen4 35B A3B Xhigh | 25 |
> | MiMo-V2.6-Pro | 30 | Hy4 Flash | 24 |
> | Ling-3.2-air | 23 | DeepSeek V4 Pro 0813 | 23 |
>
> ⚠️ **版本警告**：AA 指数逐版本重校准（v4.3.2 → v5.0 → v5.0.1），跨版本分数不可比。旧口径（2026-11-08 v5.0 首页 live：Astra 57 / Sol 55 / K3.1 Pro 46 / MiMo 38）已全部过期，以本表为准。各模型文档只保留「本模型分 + 版本 + 查询日」，全榜座次仅在本文件维护（见瘦身约定）。
>
> 历史快照：2026-11-19 经 valyu 转述的 Gemini 4 世代值（Neon 61 / Argon 50）已被本次 live 值取代（Neon 62 / Argon 51），原文不再保留。

> **v5.0.2（2026-12-11 起）新增数据点——与上表 v5.0.1 跨版本不可比，不得混表**：
>
> | 模型 | AA 指数（v5.0.2） | 每任务成本 |
> |------|:---:|:---:|
> | Claude Fable 5.2 | 64.8 | $26.54 |
> | **GPT-6.3 Astra（max）** | **64.0**（总榜第 2） | $6.13 |
> | Gemini 4 Neon | 61.5 | $6.44 |
> | Claude Opus 5.5 | 59.1 | $10.04 |
> | **DeepSeek V4.1 Flash 1214（max）** | **41**（>150B 开源权重第 2，中位 25） | $0.86 |
>
> ⚠️ **为何不并入上表**：本次仅取得上述 5 个数据点（来自 OpenAI 官方对比表与 AA 模型页），**未取得 v5.0.2 全榜 live 快照**，故不重刷上表；待取得全榜快照后统一重刷。
> ⚠️ **观察**：v5.0.2 与 v5.0.1 的同模型数值差异极小（Fable 5.2 65→64.8、Opus 5.5 59→59.1、Neon 62→61.5），疑为小数位精度披露而非大幅重校准；AA 未说明两版差异 [⚠️ 待确认]。在取得官方说明前，仍按既有规则视为跨版本不可比。
> ⚠️ **v5.0.2 评测构成（九项）**：AA-Briefcase v1.1、AutomationBench-AA、Terminal-Bench 4.1、FrontierCode-AA 2.0、AA-Omniscience v1.1、GDP.pdf、HLE-Diamond、CritPt v2 Hard Subset、Terminal-Bench-Science 0.1。
> ⚠️ **模型文档引用规则不变**：各模型文档只保留「本模型分 + 版本 + 查询日」，全榜座次仅在本文件维护。
>
> **v5.1（2026-12-18～22 新模型数据点——非全榜快照，跨版本不可比）**：
>
> | 模型 | AA 指数（v5.1） | 模型 | AA 指数（v5.1） |
> |------|:---:|------|:---:|
> | **Claude Opus 5.6** | **65** | Claude Sonnet 5.5 | 52 |
> | Claude Fable 5.2 | 62 | Gemini 4 Hydrogen Xhigh | 50 |
> | **Claude Sonnet 5.6** | **59** | Kimi K3.2 Flash | 43 |
> | Claude Opus 5.5 | 55 | Kimi K3.1 Pro | 43 |
> | Gemini Helium Xhigh | 55 | MiniMax M4 Max | 43 |
> | DeepSeek V4.1 Flash 1214 Max | 38 | — | — |
>
> ⚠️ 本轮仅取得上述数据点，来源为 Anthropic / Google / Moonshot 官方发布与 AA 对应分析，**不重刷 v5.0.1 / v5.0.2 历史表，也不推导未收录模型座次**。Opus 5.6 的当前榜首有 AA 官方账号交叉；Kimi 数值来自 AA 官方文章搜索摘要、页面直连超时。各模型文档继续只引用「本模型分 + 版本 + 查询日」。

</details>

**知识工作力**：

| 模型 | GDPval-AA (Elo) |
|------|:---:|
| Claude Opus 4.8 | **1,890** |
| GPT-5.5 (xhigh) | 1,769 |
| **Kimi K3.1 Pro** | **1,846**（v2.1，2026-10 AA；95% 区间 1820–1872） |
| MiniMax M3 | 1,668 (open-weight highest) |
| Gemini 3.5 Flash (high) | 1,656 |
| DeepSeek-V4-Pro (reasoning, high) | 1,558 |
| Qwen3.7-Max | 1,541 |
| GLM-5.1 (reasoning) | 1,535 |
| Qwen3.7-Plus | 1,517 |
| Gemini 3.1 Pro | [⚠️ 待补充] |

> Source: [AA GDPval-AA Leaderboard](https://artificialanalysis.ai/evaluations/gdpval-aa) (queried 2026-06-14；K3.1 Pro 为 2026-10 v2.1 口径，DataLearner 转述)。⚠️ v2 与 v2.1 为同系列不同期口径，跨期比较需谨慎；GDPval-AA 当前官方标注版本仍为 v2.1（2026-11-03 核实）。
> Detailed product analysis: see vendor-specific documents

<details>
<summary>📦 上代模型三维度分数存档（SWE-bench Pro / OSWorld-Verified / 旧版 AA，2026-06~09 口径，勿与当前口径混排）</summary>

**操作执行力（旧口径，TB 列已按 2026-11-20 规则移除，TB 4.1 见上方旧代际座次表）**：

| 模型 | SWE-bench Pro | OSWorld-Verified |
|------|:---:|:---:|
| Claude Opus 4.8 | **69.2%** | **83.4%** |
| GPT-5.5 | 58.6% | 78.7% |
| Qwen3.7-Max | 60.6% | — |
| MiniMax M3 | 59.0% | [⚠️ 待补充] |
| GLM-5.1 | 58.4% | [⚠️ 待补充] |
| Gemini 3.5 Flash | 55.1% | 78.4% |
| Gemini 3.1 Pro | 54.2% | 76.2% |
| DeepSeek-V4-Pro | 52.1% | [⚠️ 待补充] |
| Qwen3.7-Plus | 57.6% | 73.3% |

**学术推理力（旧口径）**：

| 模型 | HLE |
|------|:---:|
| Claude Opus 4.8 | **57.9%** (w/ tools) / 49.8% (no tools) |
| GPT-5.5 | 52.2% (w/ tools) / 41.4% (no tools) |
| Gemini 3.1 Pro | 44.4% |
| Qwen3.7-Max | 41.4% |
| Gemini 3.5 Flash | 40.2% |
| Qwen3.7-Plus | 34.7% |

> 旧注：TB 旧版（2.0 / 2.1 / AA TB-Hard 等）分数已于 2026-11-20 按全库规则清理，统一改引 TB 4.1（见上方旧代际座次表）。Claude Opus 4.8 的 HLE 57.9% 来自 Anthropic 自报（带工具），AA 独立评测（纯文本）为 45.7%。

</details>

## 最佳实践

### 技术选型决策树

```
你的 Agent 场景需要什么能力？
│
├── 通用能力初筛（跨编码/知识工作/科学）→ 看 AA Intelligence Index（九项综合），再按下述分维度定位
│
├── 操作执行力（Agent 干活）
│   ├── 纯代码修改（读 repo → 生成 patch）→ 看 SWE-bench Pro
│   ├── 高质量 patch / PR 可维护性        → 看 FrontierCode-AA 2.0
│   ├── 终端命令执行（DevOps/ML 训练）    → 看 Terminal-Bench
│   ├── 多步工具链知识整理（检索→核实→读写多文件→跑脚本）→ 看 Terminal-Bench
│   └── GUI 桌面操作（登录/填表/RPA）      → 看 OSWorld-Verified
│
├── 学术推理力（Agent 解学术题）
│   └── 博士级学科知识推理（科研/学术）  → 看 HLE
│
└── 知识工作力（Agent 办事）
    └── 专业脑力劳动（法律/财务/医疗/咨询）→ 看 GDPval-AA
```

### 可迁移场景

- **企业 Agent 采购评估**：不应只看单一 benchmark，应根据实际工作流选择对应维度。对企业客户，GDPval-AA（知识工作力）可能是最直接相关的指标
- **Benchmark 可信度判断**：优先参考有抗污染设计的 benchmark（Pro > Verified），避免被虚高分数误导
- **模型迭代跟踪**：三个维度的 benchmark 同时提升 = 真正的全面进步，仅一个维度提升可能是针对性优化

## 常见误区

| 误区 | 事实 |
|------|------|
| SWE-bench Verified 高分 = 强编码能力 | Verified 已被数据污染，>70% 分数区分度不足，OpenAI 2025 年已公开弃用 |
| SWE-bench Pro 高分 = 什么都会 | Pro 只测代码修改（CLI），不测终端操作和 GUI 操作 |
| Terminal-Bench 和 SWE-bench 是竞争关系 | 两者互补：Pro 测软件工程，TB 测系统操作，共享底层能力 |
| FrontierCode 高 = Agent 执行力强 | 不一定：FrontierCode 评 PR 改动质量，不测长链路终端执行；TB 高也不代表 patch 可维护性好，两榜须同看 |
| AA Intelligence Index 高 = 编码强 | 不一定：它是九项综合分（含知识工作、科学、通用知识），编码只占其中两项；编码选型须回落到 TB 4.1 / FrontierCode-AA 2.0，且跨版本与不同 reasoning effort 档位分数不可比 |
| OSWorld 就是 Terminal-Bench 的图形版 | 不完全对：OSWorld 测通用桌面操作（浏览器、桌面应用），Terminal-Bench 测纯命令行系统操作，任务类型本质不同 |
| HLE 高分 = 强 Agent | HLE 测的是学术知识推理，不测工具调用和多步执行；HLE 高但 SWE-bench/TB 低 = “学术强但干活一般” |
| 不会 HLE = 不会思考 | HLE 只是推理能力光谱中的一个维度（学术知识推理）；工程推理、策略推理、规划推理等同样重要，HLE 不覆盖这些 |
| 四层 benchmark 是递进关系 | 操作执行力、学术推理力、知识工作力是三个正交维度，不是“从低到高”的递进 |
| HLE 和 GDPval-AA 测的是同一回事 | HLE 测学术知识深度（博士考题），GDPval-AA 测专业办公能力（律师/分析师日常工作），两者完全不同 |

## 参考资料

- [SWE-bench Pro 论文] https://arxiv.org/html/2509.16941v1
- [SWE-bench 官网] https://www.swebench.com/
- [Scale AI Leaderboard] https://labs.scale.com/leaderboard/swe_bench_pro_public
- [OpenAI 弃用声明] https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/
- [Terminal-Bench 官网] https://www.tbench.ai/
- [Terminal-Bench 4.0 榜单（官方 harbor）] https://hub.harborframework.com/datasets/terminal-bench/terminal-bench/latest?tab=leaderboard&leaderboard=4-0-0
- [Vals AI Terminal-Bench 4.0] https://www.vals.ai/benchmarks/terminal-bench-4
- [AA Terminal-Bench 4.0 评测页] https://artificialanalysis.ai/evaluations/terminalbench-4-0 （2026-11-20 本机抓取连续超时，未直取；其数值须经可核实镜像或截图确认后引用）
- [OSWorld 论文] https://arxiv.org/abs/2404.07972
- [OSWorld 官网] https://os-world.github.io/
- [Gemini Flash 页面] https://deepmind.google/models/gemini/flash/
- [Claude Opus 4.8 页面] https://www.anthropic.com/news/claude-opus-4-8
- [HLE 论文] https://arxiv.org/abs/2501.14249
- [HLE Nature 发表] https://www.nature.com/articles/s41586-025-09962-4
- [HLE 官网] https://agi.safe.ai/
- [GDPval-AA 教育视角解读] https://fullstackeducator.substack.com/p/the-ai-benchmark-that-finally-matters
- [AA Intelligence Index（通用智能综合指数）] https://artificialanalysis.ai/evaluations/artificial-analysis-intelligence-index
- [AA FrontierCode-AA 2.0 评测页] https://artificialanalysis.ai/evaluations/frontiercode-2-0 （2026-12-25 本机直连超时，未直取）
- [BenchLM FrontierCode 2.0 (AA) 镜像] https://benchlm.ai/benchmarks/aafrontiercode2
- [AA FrontierCode 介绍文章] https://artificialanalysis.ai/articles/frontiercode
- [MiniMax-M4 技术报告（Table 2 转引 FrontierCode-AA 2.0 分数）] https://arxiv.org/html/2612.11484v1

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-25 | 合并：追加 AA v5.1 局部数据点与 Claude 5.6 自报 TB 旁证（Kimi AA 页直连超时，保留搜索摘要标记）；补三款新模型官方 TB 榜记录并清除过期表述，座次不全量重刷；新增 FrontierCode-AA 2.0 专章与核心洞察 5（双基准分工与场景权重举例），维度一表/决策树/误区/参考资料联动，分数转引 MiniMax-M4 报告，AA 页直连超时经 BenchLM 镜像核对口径；新增核心原理 §7 AA Intelligence Index 专章，统一座次重刷为 2026-12-25 live 快照（页面未标版本号、构成项有更替，旧三段移入存档不混排），SUMMARY/决策树/误区同步 |
| 2026-12-18 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261218.md - 新增 AA Intelligence Index **v5.0.2** 独立注记块（GPT-6.3 Astra 64.0 / DeepSeek V4.1 Flash 1214 41 等 5 个数据点 + 九项评测构成），明确与 v5.0.1 座次表跨版本不可比、未取得全榜快照故不重刷；操作执行力表下方补 6.3 Astra 与 1214 的厂商自报 TB 4.1 值（无官方榜单记录，按规则③④仅作旁证） |
| 2026-12-08 | 校验修复：AA 统一座次整段重刷为 2026-12-08 live 快照（28 个模型，含 Neon 62 / Astra 62 / Sonnet 55 / K3.1 Pro 47 / GLM-5.4 42 / Qwen4 35B A3B 25）；删除 2026-11-19 valyu 转述段（已被 live 值取代）；新增版本警告与「各模型文档只留本模型分」的瘦身约定 |
| 2026-12-03 | 口径修订（全库 TB 4.1 规则）：统一对比口径由 TB 4.0 改为官方 4.1 榜（2026-12-02 快照，经 benchlm 镜像，其中 10 条经官方 4.1 发布说明交叉核对），操作执行力表首列改官方 4.1 榜并补当前代模型，旧代际座次表改 4.1 值，移除 Gemini 4 Neon 例外条款；同周合并 Gemini 4 世代复核素材（新增核心洞察 4 延迟指标区分首声/首义与 Gemini 4 Live 实例，TB 口径规则③补 Gemini 4 Neon 仅公布 TB 4.1 的处理方式，AA 统一座次补 Gemini 4 世代快照经 valyu 转述，HLE 表补 Gemini 4 Neon） |
| 2026-11-24 | 校验修复：Qwen3.8 Max 的 AA Intelligence Index 由旧 v5.0 的 45 统一为 v5.0.1 的 34，与 qwen.md 主文档对齐 |
| 2026-11-20 | 口径修订：TB 4.0 之前上市的老模型一律改引 TB 4.0（官方 tbench 榜单已收录旧代际实测），新增「旧代际模型 TB 4.0 座次表」；仍无 4.0 数据的模型写「未公布」，禁用旧版分数顶替；存档表移除 TB 旧版列。数据源为官方榜单 + Vals AI 镜像（AA 页本机超时未直取） |
| 2026-11-11 | 校验修复（knowledge-verification-2026-11-11）：TB 4.1 已发布注记（版本号核实、榜单数值 JS 空表待复核，统一对比仍用 4.0）；AA 统一座次补 Fable 5.2 登顶（v5.0.1，其余总分待全量复核）；Changelog 折叠最早 1 条 |
| 2026-11-08 | 校验修复（knowledge-verification-2026-11-08）：**确立 TB 4.0 统一对比口径规则**（适用范围 2026-09 起前沿模型，TB 4.0 之前的模型不追溯更新），TB 表补 tbench.ai 榜单值并明确 harness 并列原则，新增 AA Intelligence Index v5 live 座次行（6 模型，全库统一引用口径），Changelog 最早 2 条折叠；同周重刷（knowledge-verification-2026-11-03 B 组，三维度表按 TB 4.0 / 新官方口径统一重刷为当前世代模型，SWE-bench Pro 列移除因 Scale 403，GDPval 表新增 K3.1 Pro 1846 v2.1，上代表整体移入 details 存档不混排）；同周校验修复（TB 当前版本改为 4.0 官网首页口径，补 AA Intelligence Index v5.0 切换 2026-10-27 纳入 TB 4.0 / FrontierCode 2.0 / HLE-Diamond 等 9 项、GDPval-AA 当前 v2.1，三维度分数表保留 TB 2.1 / 旧版 AA 口径并加「待统一重刷、勿混排」提醒，未擅自重刷分数） |
| 2026-09-17 | 校验修复（knowledge-verification-2026-09-17）：DeepSeek-V4-Pro Terminal-Bench 2.1 待确认项回填 87.9%（厂商自报 GA 0813 口径，非 AA 统一 harness，与表内 AA harness 分数不完全可比） |
| 2026-07-20 | 校验修复：Qwen3.7-Max TB 69.7[v2.0] → 74.5（AA harness v2.1）；GLM-5.1 TB 63.5[v2.0] → 58.7（Claude Code harness v2.1）；DeepSeek-V4-Pro 移除 v2.0 数值待确认 v2.1 |
<details>
<summary>历史早期记录（2026-06-14 建档阶段）</summary>

| 日期 | 变更内容 |
|------|----------|
| 2026-06-14 | 初始创建：SWE-bench 三代演进 + Terminal-Bench 2.1 + OSWorld-Verified 三层能力光谱；含用户口述 OSWorld-Verified 发布时间与 GUI 登录场景判断 [ 来源: 用户口述] |
| 2026-06-14 | 新增 HLE：四层能力光谱完整化；补充 HLE 基本信息、各模型得分 |
| 2026-06-14 | 架构重构：“四层光谱”→“双维度评估框架”（操作执行力 + 学术推理力），因 HLE 与前三层不在同一维度，正交而非递进 |
| 2026-06-14 | 修正 HLE 定位：“深度推理力”→“学术推理力”，HLE 测博士级学科知识推理而非通用思考能力，不会 HLE ≠ 不会思考 |
| 2026-06-14 | 新增维度三知识工作力（GDPval-AA）：三维度评估框架完整化；补充 GDPval-AA 基本信息、各模型 Elo 得分、与 HLE 的区别 [来源: 用户口述] |
| 2026-06-14 | GDPval-AA 分数修正与补充（AA 独立评测交叉验证）：MiniMax M3 从 1,495 修正为 1,668（原误用 M2.7 分数）；新增 DeepSeek-V4-Pro 1,558 / Qwen3.7-Max 1,541 / GLM-5.1 1,535 / Qwen3.7-Plus 1,517（均来自 artificialanalysis.ai） |
| 2026-06-14 | 三维度对照表补全 9 模型：操作执行力新增 GPT-5.5 / Gemini 3.1 Pro / MiniMax M3 / GLM-5.1 / DeepSeek-V4-Pro；学术推理力新增 Gemini 3.1 Pro，补充 AA text-only HLE 对比；知识工作力统一按 AA 独立评测 Elo 排序 |

</details>
