# Step 系列（StepFun）

> 最后更新: 2026-12-03
> 所属厂商: StepFun（阶跃星辰）
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: StepFun 语言基模主线——Step 5 为当前旗舰（面向 Agentic Work：编程、专业知识工作、设计创作，延续 Preview 架构并提升智能与 Token 效率），Step 3.7 Flash 延续"Agent 效率"路线（低激活参数 + 原生多模态 + 工具增强），服务终端/Agent 成本时延敏感场景
**当前主推**: Step 5 🚩（2026-12-01，1M，权重开放 ⚠️ 待验证）+ Step 3.7 Flash（效率型，2026-05-29，开源）
**适用**: Agent/Coding 工作流、专业知识工作与网页/3D/交互式应用创作、多模态理解与执行（GUI/文档/图表）、Web+视觉搜索、高吞吐低成本推理
**不适用**: 追求绝对旗舰智力上限的场景（距 GPT 5.5 / Claude Opus 4.7 有差距）
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 | 推出时间 |
|------|------|--------|------|----------|
| Step 5 🚩 | 当前旗舰（Agentic Work：编程/知识工作/设计创作） | 1M | 延续 Preview 稀疏 MoE 架构，原生文本+图片+视频输入，最大输出 64K，推理强度五档；权重开放 ⚠️ 待验证 | 2026-12-01 |
| Step 3.7 Flash | 效率型（Flash 低成本） | 256K | 198B MoE / 11B 激活，原生图像+视频理解，开源 | 2026-05-29 |

> 📌 **历史模型**：Step 3（2025-07 WAIC 发布，首个全尺寸原生多模态推理模型）、Step 3.5 Flash（Step 3.7 Flash 前代，各项 benchmark 已被全面超越）、Step 5 Preview（2026-09-20，Step 5 前代：稀疏 MoE 600B/27B 激活、1M/64K，2026-10-15 开放 BF16/FP8 权重，协议 StepFun Model License 1.0；官方 12-01 口径 AA Intelligence Index 29、Terminal-Bench 33.8%）。仍可调用（定价页保留行，与 Step 5 同价），但已被后继型号取代，不建议新项目选用；不作为当前能力或服务承诺依据。
> 📌 **路线图（已兑现）**：原「Step 3.5 → Step 4 系列」规划（印奇 2026-01 专访披露）已由 **Step 5 Preview（2026-09-20）→ Step 5（2026-12-01）** 落地接棒，Step 4 不再是当前路线图口径。
> 📌 **版本代际**：Step-1（2023，千亿参数）→ Step-2 → Step 3（2025-07）→ Step 3.5 Flash → Step 3.7 Flash → Step 5 Preview → **Step 5（当前旗舰）**。

### Step 5

- 模型：step-5
- 公司：StepFun（阶跃星辰）
- 时间：2026 年 12 月 1 日正式发布（IT之家署名日期；官方发布页本次 403 未能直抓）；百炼已收录（`stepfun/step-5`，北京节点，上架日期以官方「模型上架与更新」表为准）
- 架构：官方口径"延续 Step 5 Preview 架构"（稀疏 MoE 600B/27B 激活；正式版参数量未在官方文档单独公布，为媒体转述沿用）
- 上下文 / 输出：1M / 64K tokens
- 多模态：原生文本 + 图片 + 视频输入（图片单次 ≤60 张；视频 MP4/QuickTime/Matroska，URL 单文件 <128MB、建议 <5 分钟），文本输出
- 定位：面向 Agentic Work 的最新旗舰，以更低 Token 消耗和任务成本完成复杂工作；覆盖软件工程、专业办公、网页设计、3D 场景与交互式应用，并拓展科学推理、网络安全与 AI 研发
- 推理控制：reasoning_effort 五档（low/medium/high/xhigh/max；Chat Completions 用 `reasoning_effort`、Messages API 用 `output_config.effort`、Responses API 用 `reasoning.effort`）；支持流式、工具调用、结构化输出（JSON Mode/Schema）、提示缓存
- 相对 Preview 提升（官方口径，媒体转述）：AA Intelligence Index 29 → 40；单任务输出 Token -53%、单任务 API 成本 -36%；Terminal-Bench 4.1 33.8% → 44.4% [来源: IT之家 / unite.ai 转述官方发布，2026-12-03 核实]
- 定价（官方开放平台，人民币）：输入 ¥7 / 输出 ¥20 / 缓存命中 ¥0.70（每百万 tokens，与 Preview 持平）
- 开源：正式版权重开放状态未公布 [⚠️ 待验证]（HF 页面本次直连超时）
- 渠道：阶跃开放平台、阿里云百炼（北京）、腾讯云 TokenHub、OpenRouter、Qoder、TRAE、Step Code 等

### Step 3.7 Flash

- 模型：step-3.7-flash
- 公司：StepFun（阶跃星辰）
- 时间：2026 年 5 月 29 日
- 尺寸：198B 总参数（196B 语言骨干 + 1.8B ViT），激活 11B。⚠️ 注意"196B"仅指语言骨干，总参数官方口径为 198B
- 上下文：256K tokens
- 场景：生产级 Agent / Coding / 多模态工作流
- 特点：原生图像+视频理解；reasoning_effort 三档（low/medium/high，Messages API 用 `output_config.effort`）；Advisor Mode（小模型主执行 + 大模型拐点顾问）
- 定价：输入 $0.20 / 输出 $1.15 per 1M tokens（缓存命中输入 $0.04）
- 开源：GitHub / HuggingFace / ModelScope

## 核心能力与限制

### 核心能力

| 能力 | 说明 |
|------|------|
| Agentic Work 旗舰（Step 5） | 延续 Preview 架构，AA Intelligence Index 40（Preview 29），单任务输出 Token -53%、API 成本 -36%；强化网页设计、3D 场景与交互式应用创作 |
| 原生多模态理解与执行 | 图像/视频/GUI/文档/图表理解后直接写代码或调用工具执行 |
| Web + 视觉搜索增强 | 搜索规划、证据过滤、信息合成为原生推理环节；视觉搜索补偿小模型参数知识不足，视觉识别达 5 倍规模模型水平 |
| 可靠工具调用与编排 | 驱动终端/浏览器/Office/搜索，长程运行保持连贯 |
| Agent 生态兼容 | 兼容 Claude Code、OpenClaw、Hermes Agent、KiloCode 等主流 Harness 与 Skills |
| Advisor Mode | 达 Claude Opus 4.6 97% coding 性能，单任务成本约 1/9（$0.19 vs $1.76） |
| 组合泛化涌现 | 视觉工具与非视觉工具组合使用、代码+GUI 自测行为，训练中未显式引导 |

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 旗舰能力差距 | Terminal-Bench 4.1 未公布（Step 3.7 Flash 与 GPT 5.5 均无 4.1 榜单记录） | Flash 定位换效率，绝对上限不及顶级闭源旗舰 |
| 参数知识容量 | 11B 激活 | 依赖 test-time 搜索/视觉工具补偿，弱网/无工具场景能力受限 |
| 开放式研究能力 | RSI Bench 39 题子集 10.7%（Step 5） | 定义明确的应用任务表现强，开放式研究任务仍弱 [来源: unite.ai 转述官方，2026-12-03] |
| 正式版参数量与权重 | 未单独公布 / 未公布 | Step 5 官方仅表述"延续 Preview 架构"，权重开放状态待验证 |

### 关键 Benchmark（官方博客，2026-05-29）

| Benchmark | Step 3.7 Flash | 参照 |
|-----------|---------------|------|
| SWE-Bench Pro | 56.3 | 超 DeepSeek V4 Flash 55.6、Gemini 3.5 Flash 55.1 |
| Terminal-Bench 4.1 | 未公布 | Step 3.7 Flash 与 GPT 5.5 均无官方 4.1 榜单记录；旧 TB 2.1 分数已按全库规则停用；Step 5 / Step 5 Preview 仅有厂商自报的 TB 4.1 分数（见下方对比表） |
| HLE w/ tool | 47.2% | — |
| ClawEval-1.1 | 67.1% | — |
| SimpleVQA w/ tool | 79.2% | 打平 GPT 5.5（79.1%） |

> 完整对比数据见官方博客 benchmark 表。

### Step 5 相对 Preview（官方口径，2026-12-01，媒体转述）

| Benchmark | Step 5 Preview | Step 5 |
|-----------|---------------|--------|
| Artificial Analysis Intelligence Index | 29 | 40 |
| Terminal-Bench 4.1（厂商自报，无官方榜单记录） | 33.8% | 44.4%（每任务输出 Token -63%） |
| Terminal-Bench-Science 0.1 | 2.4% | 22.9% |
| SEC-bench Pro | 19.67% | 64.48% |
| AutomationBench-AA（部分得分率） | 51.0% | 65.5% |
| 12 种编程 Agent 框架平均通过率 | 59.8% | 69.2% |
| RSI Bench（39 题子集） | — | 10.7%（局限） |

> 来源：IT之家（AA 指数、Token 与成本降幅）与 unite.ai（逐项 benchmark，转述官方发布）；均为官方自报口径，官方发布页本次 403 未能直抓，tbench 榜单与 AA 页面未独立核实。
> ⚠️ 口径提示：Preview 列与 Step 5 列为同版本基准的官方同批评测，可直接横比；Preview 的 AA Intelligence Index 官方口径为 29，与本库 2026-10-19 记录的「AA 指数 44」不是同一指数（后者疑为 Coding Index，AA 页面超时未能复核），勿混用。

## 定价概览

| 模型 | 输入价格 | 输出价格 | 缓存价格 | 备注 |
|------|---------|---------|---------|------|
| step-5 | ¥7 /1M tokens | ¥20 /1M tokens | ¥0.70 /1M tokens（输入缓存命中） | 官方开放平台人民币口径；百炼北京节点同价，新加坡节点未上架 |
| step-3.7-flash | $0.20 /1M tokens | $1.15 /1M tokens | $0.04 /1M tokens（输入缓存命中） | 国际平台美元口径 |

> 定价来源：Step 5 — https://platform.stepfun.com/docs/zh/guides/pricing/details （2026-12-03 核实；定价页同时保留前代 step-5-preview 行，同价）；Step 5 国际平台美元口径 $1.00 / $2.70 / $0.10（缓存命中）[来源: unite.ai 转述官方定价，2026-12-03，国际站定价页待核实]；Step 3.7 Flash — https://platform.stepfun.ai/docs/en/guides/models/step-3.7-flash （2026-07-27 核实）

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 旗舰编程 / 复杂专业知识工作 | Step 5 | 当前旗舰，1M 上下文 + 64K 输出，覆盖跨文档问答与深度研究；同价位下较 Preview 单任务成本 -36% |
| 网页设计 / 3D 场景 / 交互式应用 | Step 5 | 正式版重点强化视觉设计与交互创作 |
| Agentic Coding | Step 3.7 Flash | 兼容主流 Harness，Advisor Mode 进一步提质 |
| 多模态 Agent（GUI/文档/图表） | Step 3.7 Flash | 原生视觉输入 + 工具执行闭环，含 Phone-use GUI 操作 |
| 深度搜索/研究 | Step 3.7 Flash | 搜索类 benchmark 接近更大规模模型 |
| 高并发低成本推理 | Step 3.7 Flash | 11B 激活、Flash 定价，终端/高频调用场景友好 |
| 本地/工作站部署 | Step 3.7 Flash | 128GB 统一内存 Mac Studio/MacBook Pro、NVIDIA DGX Station 等可运行 |

## 部署与生态

- **托管**：StepFun 开放平台（platform.stepfun.ai 全球 / platform.stepfun.com 中国）、OpenRouter、NVIDIA NIM
- **Step 5 渠道**：阶跃开放平台、阿里云百炼（北京）、腾讯云 TokenHub、OpenRouter、Qoder、TRAE、Step Code、WorkBuddy 等 [来源: IT之家，2026-12-01]
- **推理框架**：vLLM、SGLang、Hugging Face Transformers、llama.cpp
- **训练/定制**：NVIDIA NeMo 生态（AutoModel、Megatron Core、Megatron Bridge）

## 参考资料

- https://www.stepfun.com/step-5 （Step 5 官方发布页，2026-12-01；本次抓取 403，内容经媒体转述）
- https://platform.stepfun.com/docs/zh/guides/models/step-5 （Step 5 官方模型文档：规格/输入输出/功能配置，2026-12-03 核实）
- https://help.aliyun.com/zh/model-studio/step-5 （百炼模型页，stepfun/step-5，北京节点，2026-12-03 核实）
- https://www.ithome.com/1/034/836.htm （IT之家发布报道：AA 指数、Token 与成本降幅、渠道，2026-12-01）
- https://www.stepfun.com/news/step-5-preview （前代 Step 5 Preview 官方发布页，2026-09-20，仅作版本演进溯源）
- https://huggingface.co/stepfun-ai/Step-5-Preview （前代 HF 开放权重仓库，2026-10-15 上线，StepFun Model License 1.0）
- https://help.aliyun.com/zh/model-studio/step-5-preview （前代百炼模型页，stepfun/step-5-preview，仍可调用）
- https://platform.stepfun.ai/docs/en/guides/models/step-3.7-flash （官方文档：参数/上下文/定价/reasoning effort）
- https://static.stepfun.com/blog/step-3.7-flash/ （官方博客：benchmark/Advisor Mode/生态）
- https://github.com/stepfun-ai/Step-3.7-Flash （开源仓库）

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-03 | 口径修订（全库 TB 4.1 规则）：Step 5 对比表 TB 行恢复为厂商自报 TB 4.1 原标签（不再归入 4.0）；Step 3.7 Flash 未公布口径同步 |
| 2026-12-03 | 旗舰切换：Step 5 Preview → Step 5（2026-12-01 正式发布，模型 ID step-5，延续 Preview 架构，1M/64K，推理强度扩为五档，新增 Responses API）；定价与 Preview 持平（¥7/¥20/¥0.70）；百炼北京节点收录；新增 Step 5 vs Preview benchmark 表与开放式研究能力限制；Preview 小节按 preview 规范降为历史注释（开源协议补为 StepFun Model License 1.0）；Step 5 自报 TB 按全库口径归 TB 4.0；正式版参数量与权重开放状态待验证 |
| 2026-11-20 | 口径修订（全库 TB 4.0 规则）：3.7 Flash 与 GPT 5.5 的 TB 2.1 对比行改为 4.0 口径（均无记录，标未公布），核心限制表同步 |
| 2026-11-03 | 校验修复+补研（knowledge-verification-2026-11-03）：新增 Step 5 Preview 小节并切为当前旗舰（2026-09-20，600B/27B、1M；定价 ¥7/¥20 见正文；HF 开放权重、百炼收录）；3.7 Flash 降为效率型；Step 4 路线图标记已兑现；标题与文件名泛化为 Step 系列；规格定价以 StepFun 官方文档站一手核实 |
| 2026-07-27 | 创建：基于 inbox/ai-knowledge-by-qoder-ai-native-agent-20260727.md 提炼，收录 Step 3.7 Flash 详情与版本代际 |
