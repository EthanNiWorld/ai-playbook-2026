# Kimi K 系列模型

> 最后更新: 2026-12-22
> 所属厂商: 月之暗面（Moonshot AI）
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 开源 Agent 模型系列，聚焦长程编码、端到端知识工作与多 Agent 协作
**当前主推**: Kimi K3.2 Flash（首个 Flash 高量执行档，产品端已发布，API 与权重未来数周开放）/ Kimi K3.1 Pro（后训练旗舰，权重已按期开放）/ Kimi K3（旗舰，2.8T / 1M 上下文，权重已开放）/ Kimi K2.7-Code（编码专精）/ Kimi K2.6（长程 Agent）
**适用**: AI 编码助手、Agent 应用、多 Agent 系统、自动化工作流、超长上下文知识工作
**不适用**: 需要当前即通过 API 或开放权重接入 K3.2 Flash 的项目（两者均未来数周开放）；K3 始终 max 思考，轻量任务需单独评估成本；K2.x 上下文仍为 256K
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 | 推出时间 |
|------|------|--------|------|----------|
| **Kimi K3.2 Flash** | 高量执行 / 高性价比档 | 1M | 首个 Flash 模型，原生图像/视频输入；产品端已发布，API 与权重未来数周开放 | 2026-12-22 |
| 🚩 **Kimi K3.1 Pro** | 当前旗舰（K3 后训练版） | 1M | 沿用 K3 架构（2.8T MoE），长程编码/知识工作强化；$2/$10（低于 K3）；思考 low/high/max；权重 2026-11-04 前按期开放（官方/百炼口径 3T 级 open-weight） | 2026-10-24 |
| **Kimi K3** | 旗舰（权重已开放） | 1M | 2.8T MoE（896 专家/激活 16）、KDA 线性注意力、原生多模态、始终 max 思考 | 2026-07-17 |
| **Kimi K2.7-Code** | 编码专精 | 256K | 基于 K2.6 的编码专精模型，推理 token 减少 30%，长程软件工程优化 | 2026-06-12 |
| **Kimi K2.6** | 长程 Agent | 256K | 原生多模态、13 小时长周期编码、Agent Swarm（300 子 Agent），价位低于 K3 | 2026-04-20 |

> 📌 **产品分层**：K3.2 Flash 守高量文档处理、Browser use 与并行执行，**不取代 K3.1 Pro**；K3.1 Pro 为当前旗舰并负责更难任务与 orchestration；K3 为高端旗舰（始终 max 思考、权重已开放、可自部署评估）；K2.7-Code 守 IDE 快速编码循环；K2.6 守低价长程 Agent。各型号按场景分流。
> 📌 **历史模型**：Kimi K2.5（2026-01-27）仍可调用，但已被 K2.6 取代，不建议新项目选用。Kimi K2（2025-07-11）已于 2026-05-25 正式下线。

## 模型演进

### Kimi K3.2 Flash（2026-12-22，首个 Flash 执行层）

> 来源：[Moonshot 官方技术博客](https://www.kimi.ai/en/blog/kimi-k3-2-flash)、[Kimi API 定价与开放状态](https://platform.kimi.com/docs/pricing/chat)。

- **Model ID / 状态**：`kimi-k3.2-flash`；Kimi Work、Kimi Code、Kimi.ai、iOS / Android / HarmonyOS app 已滚动开放，可能需 12 小时；**API 与开放权重均为未来数周计划，当前尚未开放**。
- **规格**：1M（K3 系列文档为 1,048,576）上下文；最大输出 `[⚠️ 待补充]`；知识截止 `[⚠️ 待补充]`。官方只称 smaller model，总参、激活参数与架构细节均未公布。
- **模态**：原生文本、图像和视频输入 → 文本输出；视频理解不能误写成视频生成。
- **推理控制**：官方提到 Low / High / Max，日常建议 Low 或 High，Max 用于最难任务。
- **未来 API 标准价**：输入 $0.30 / 输出 $1.20 / 缓存读取 $0.006（每 1M tokens）；5min 缓存写入 $0.30、1h 缓存写入 $0.60。该价格为官方已公布的未来 API 标准价，不代表当前已可调用。
- **能力定位**：面向高量文档处理、信息抽取、分类、实时助手和 Browser use；在 coding 中由 K3.1 Pro 负责规划、拆解与审查，多个 Flash 并行探索、实现、测试和验证。多模态场景覆盖科研/投研资料处理、视觉化、视频素材理解、分镜与 motion graphics 辅助。
- **技术亮点**：首个 Kimi Flash 是产品线首次，属 📋 跟进对齐而非行业首创；小模型保留 1M 上下文与原生多模态为 🔧 组合创新；Pro 编排 + Flash 执行是 Kimi 家族新分工，行业已有同构模式。
- **芯片适配**：已针对华为昇腾 950DT、平头哥真武 M890 等芯片适配优化，官方称可提高 token 生成效率且不损失模型质量；kernel、量化、吞吐与硬件 benchmark 未公开，不作进一步推断。
- **成本归因**：小模型与多芯片推理工程是官方明确的降本方向，但具体架构机制未公开；标准价是否包含补贴或低于实际服务成本没有官方证据。
- **已知局限**：①过度解释，需指定输出长度/格式；②Max 档过度思考，日常推荐 Low / High；③偶尔探索任务范围外文件或目录，生产使用需 prompt / AGENTS.md 边界，以及沙箱、目录权限和批准控制。

### Kimi K3.1 Pro（2026 年 10 月，当前旗舰）

- **发布**：2026-10-24（官网研究索引口径；10-23 UTC 网页 / Kimi Work / Kimi Code / API 已开放）；官方 API ID `kimi-k3.1-pro`，高速版 `kimi-k3.1-pro-highspeed`；百炼另有 `kimi-k3.1-pro-prime`（2026-11-19 上架北京 + 新加坡，官方描述为 K3.1-Pro 的 Prime 模式版本，模型能力与使用限制同原版，面向对输出速度敏感的场景）[来源: 百炼模型上架与更新页，2026-12-04 查询]
- **与 K3 关系**：K3 后训练版本——主要增加强化学习算力，改进长上下文推理、沙箱、任务调度与环境质量检查；**官方未公布架构变化**，沿用 K3 规格（2.8T 总参 / 104B 激活 MoE；AA 登记同为 2.8T）[来源: kimi.com/en/blog/kimi-k3-1-pro + datalearner 汇总]
  - ⚠️ **参数量双口径**：官方博客与百炼上新页宣传口径为 **"3T-class / 3T-parameter"**（与 K3 当年"3 万亿级"宣传同款），精确值沿用 K3 架构 **2.8T**；对外引用按场景选口径，勿混用
- **上下文 / 输出**：1M（1,048,576）；max_completion_tokens 默认 131,072、最大可设 1,048,576（受总上下文预算限制）
- **多模态**：文本 + 图片 + 视频输入 → 文本输出；3D 成果通过生成并执行 Blender / CAD / 游戏引擎代码完成，非原生 3D 模态
- **思考**：始终开启，推理强度 low / high / max（默认 max）；支持工具调用与结构化输出
- **定价**（官方，datalearner 转述）：标准版 $2 输入 / $10 输出（¥13/¥68）；缓存读取 $0.20（¥1.30）；缓存写入 5 分钟 $2（¥13）/ 1 小时 $4（¥26）；高速版 $4/$20（¥26/¥136），官方称同等智能、速度约 2–3×，缓存读取同价。人民币与美元为两区域实际标价而非汇率换算
- **百炼缓存用量透出**（compatible-mode 非流式实测，北京 workspace 端点，2026-11-30）：命中量在 `usage.prompt_tokens_details.cached_tokens` 与响应头 `x-dashscope-usage-cached-tokens` / `x-msh-usage-cached-tokens` 两处可见。不传参数走隐式缓存，前缀 ≥2048 token、间隔 ≥10s 才命中（实测约 2471 token 输入命中 2048）。传 `prompt_cache_options: {"mode":"implicit","ttl":"5m"}` 后额外返回写入量（`cache_write_tokens`、`cache_creation_input_tokens`、`cache_creation.ephemeral_5m_input_tokens`，同前缀重放命中 2460）；`ttl` 改 `1h` 则计入 `ephemeral_1h_input_tokens` 并重新写入。注意：带/不带 `prompt_cache_options` 是两套独立缓存、互不共享；`mode: explicit` 被静默接受但无写入字段，行为同不传。2026-11-13 实测时写入字段与 `x-msh-*` 头均未透出，属近期网关变更。缓存写入在百炼侧的计费口径未核实，以官方定价页为准 [来源: 本库实测脚本 test_kimi_k3_cache_stream_protocol.py]
- **开放权重**：官方承诺 2026-11-04 前发布完整权重，已按期兑现。**HF 仓库 `moonshotai/Kimi-K3.1-Pro` 2026-11-02~11-05 上线**，Safetensors 格式含 8-bit 量化版本；许可证为 **Kimi K3.1 Pro License**（MIT-style，非 K3 的 Modified MIT）；模型卡描述 "open-weight, natively multimodal agentic model, 3T-class"。**Artificial Analysis 当前仍标 Proprietary，确认为收录滞后**（2026-11-23 多源交叉验证）
- **评测**：官方与 AA 独立双口径数据（TB 4.1、HLE、GDPval 等）统一收录于下方「Benchmark 对比」节，此处不重复

### Kimi K3（2026 年 7 月，旗舰）

- **架构**：2.8T MoE，896 专家 / 每 token 激活 16（稀疏度 1.8%），Stable LatentMoE 框架 [来源: platform.kimi.com]
- **注意力创新**：KDA（Kimi Delta Attention）混合线性注意力 + Attention Residuals（AttnRes）[来源: platform.kimi.com]
  - KDA：将长上下文历史压缩为紧凑记忆状态，新 token 只关注 Delta 变化；百万 token 场景解码提速 6.3 倍
  - AttnRes：注意力跨层残差连接，训练效率 +25%，额外成本 <2%
  - 整体扩展效率 vs K2 提升约 2.5 倍
- **上下文**：1M（1,048,576 tokens）
- **多模态**：Moonshot 官方托管 API 支持 文本 + 图像 + 视频（视频经 files API 上传，`video_url` + `ms://<file-id>`，官方 Quickstart 有完整示例）；**开源权重（HF checkpoint）官方口径 Modality 仅 Text + Image，不支持视频输入**（GitHub README Model Summary 表格明示；vLLM day-0 多模态预处理亦为 image-only；2026-09-07 代码级验证：HF 仓库 `kimi_k3_processor.py` 仅识别 `image_url`/`image`，非 image 类型直接 raise ValueError，`media_utils.py` 的 `MediaInput=ImageInput` 无视频解码依赖，`encoding_k3.py` 无 video 逻辑）。官方 API 视觉输入仅支持 base64 / `ms://` 文件 ID（不支持公网图片 URL）
- **开源权重视频"残留痕迹"**：`preprocessor_config.json` 保留完整视频参数（`sample_fps=8.0`、`in_patch_limit_video`、`temporal_merge_kernel_size`、`timestamp_mode`，对应内部 `MoonViTMediaProcessorConfig` 完整版）但开源代码不读取；`config.json` vision tower 预留 4 帧时序位置编码（`init_pos_emb_time=4`、`merge_type=sd2_tpool` 时序池化、pos_embed 借鉴 InternVideo）——架构留了口子但官方 processor 未提供视频路径
- **思考与采样**：推理控制和固定采样值见 [API 使用边界](#api-使用边界)。
- **输出**：max_completion_tokens 默认 131,072，最大 1,048,576
- **量化**：MXFP4 权重 + MXFP8 激活（SFT 阶段起量化感知训练）
- **开源**：全球首个 2.8T 级开源模型（官方宣传口径称"3 万亿级别"，精确值为 2.8T），权重 2026-07-27 前发布，Modified MIT
- **部署**：官方建议 64 加速器超级节点，个人/小团队本地不可跑
- **API**：模型 ID `kimi-k3`；`https://api.moonshot.cn/v1`（国内）/ `https://api.moonshot.ai/v1`（国际）
- **定价**：缓存命中 $0.30 / 输入 $3.00 / 输出 $15.00（每 M tokens）；Mooncake 分离式推理架构下编程任务缓存命中率 >90%
- **联网搜索**：既有记录为工具更新中；依赖内置搜索的存量流程须先核对当前可用性。

### Kimi K2.7-Code（2026 年 6 月，编码专精）

- **架构**：开源 MoE，1T 总参 / 32B 激活参数（基于 K2.6 架构）[来源: totalum.app / OpenRouter]
- **上下文**：256K tokens
- **定位**：以编码为中心的智能体模型，专为长程软件工程任务优化 [来源: help.aliyun.com]
- **核心改进**（vs K2.6）：
  - 推理 token 用量减少约 30%（效率显著提升）[来源: MarkTechPost]
  - Kimi Code Bench v2 得分 +21.8% [来源: MarkTechPost / Instagram]
  - SWE-bench Verified 60.4%（开源模型最高）[来源: OpenRouter]
  - 擅长跨多文件重构、功能实现、长会话调试等复杂工作流 [来源: help.aliyun.com]
- **变体**：
  - `kimi/kimi-k2.7-code`（2026-06-15 百炼上线）：**仅支持思考模式**（不支持非思考模式，关闭思考会报错），temperature 固定 1.0
  - `kimi/kimi-k2.7-code-highspeed`（2026-06-18 百炼上线）：功能完全一致，速度提升 5-6 倍，输出约 180 Token/s [来源: help.aliyun.com / platform.kimi.com]
- **开源**：HuggingFace（moonshotai/Kimi-K2.7-Code），open-weight
- **场景差异 vs K2.6**：K2.7-Code 专注编码 Agent，**支持多模态视觉**（图片 + 视频理解，格式支持 png/jpeg/webp/gif/mp4 等）；K2.6 仍为通用旗舰（含视觉 + Agent Swarm）。两者均支持视觉，但 K2.7-Code 仅支持思考模式 [来源: platform.kimi.com]

### Kimi K2.6（2026 年 4 月，长程 Agent）

- **架构**：原生多模态 MoE（延续 K2.5 架构）
- **上下文**：256K tokens
- **核心突破**：
  - **长周期编码**：支持连续编码长达 13 小时，4,000+ 工具调用
  - **Agent Swarm 升级**：从 K2.5 的 100 子 Agent / 1,500 步扩展到 300 子 Agent / 4,000 协调步骤
  - **编码驱动设计（Coding-Driven Design）**：从单提示生成完整前端界面
  - **主动 Agent（Proactive Agents）**：支持 24/7 持续运行的自主 Agent
  - **Claw Groups**（研究预览）：异构多 Agent + 人类协作的新架构
  - **Skills 系统**：将 PDF/幻灯片/文档转化为可复用技能
- **缓存折扣**：命中缓存按输入价格的 16.9% 计费

### Kimi K2.5（2026 年 1 月）

- **架构升级**：原生多模态 MoE（文本 + 视觉）
- **参数**：1T 总参 / 32B 激活（同 K2）
- **视觉编码器**：MoonViT
- **上下文**：256K tokens（K2 的 2 倍）
- **继续预训练**：约 15T 混合视觉与文本 tokens
- **新能力**：
  - Agent Swarm（研究预览）：最多 100 个子 Agent 并发协作
  - 原生图像/视频理解
  - 思考模式（enable_thinking）
- **API 定价**：输入 $0.60/M tokens（缓存命中 $0.10/M），输出 $3.00/M tokens
- **开源**：HuggingFace，Modified MIT License

### Kimi K2（2025 年 7 月）

- **架构**：MoE（Mixture-of-Experts）
- **总参数**：1T（万亿）
- **激活参数**：32B（每 token）
- **层数**：61 层（含 1 层 Dense）
- **专家数**：384 个，每 token 路由至 8 个 + 1 个共享专家
- **注意力**：MLA（Multi-head Latent Attention），Hidden Dim 7168，64 头
- **MoE Hidden Dim**：每专家 2048
- **激活函数**：SwiGLU
- **词表**：160K
- **上下文**：128K tokens
- **训练数据**：15.5T tokens
- **优化器**：Muon（首次在超大规模 MoE 成功应用）
- **变体**：K2-Base（基础模型）、K2-Instruct（指令微调模型）
- **开源**：HuggingFace，Modified MIT License
- **状态**：已于 2026-05-25 下线

## Benchmark 对比

### Kimi K3.2 Flash（2026-12-22 发布）

| Benchmark | K3.2 Flash | 同稿对照 | 来源与边界 |
|---|---:|---|---|
| Artificial Analysis Intelligence Index | **43** | K3.1 Pro **43**、MiniMax M4（max）**43**；DeepSeek V4.1 Flash 1214（max）**38** | AA 2026-12-22 官方文章搜索摘要；页面直连超时，不与旧版指数混排 |

> AA 暂无可 benchmark 的公开 API provider，未取得公开 API 的速度或每任务成本实测。综合指数同分不推翻官方“K3.1 Pro 在更难任务更强”的定位：综合指数、峰值难度与具体工程轨迹属于不同口径。官方性能图另有竞对对照，但正文未提供可抽取数值表，本库不转写未核实图中数字。

### Kimi K3.1 Pro（2026-10-24 发布）

| Benchmark | Kimi K3.1 Pro | 对比参照 | 来源 |
|-----------|---------------|----------|------|
| Terminal-Bench 4.1（Claude Code; max） | **59.70%**（官方 tbench 4.1 榜，2026-12-02 快照）；厂商自报 **65.7%**（TB 4.0） | Claude Opus 5.5 65.76%、Claude Fable 5.2 65.76%、GPT-6.2 Astra 62.12%（官方 4.1 榜）；Kimi 官方比较图口径为 Opus 5.5 66.4% / Astra 58.2%（TB 4.0 自报） | 官方榜单 + 官方发布材料 |
| HLE Full（w/ tools; max） | **70.0%** | — | 官方发布材料 |
| OSWorld V2.1（max） | 79.6% | — | 官方发布材料 |
| GDPval-AA v2.1（Elo） | **1846**（95% 区间 1820–1872） | AA 自测值与官方图一致 | Artificial Analysis |
| Intelligence Index v4.3.2 / v5.0 | 55.1（#4/215）/ 46（22/76） | — | Artificial Analysis |
| Kimi Hallu Bench Hard（w/ tools） | **8.3%** | K3 为 23.4%（刻意选择题集，非日常错误率） | 官方发布材料 |
| 输出速度（AA 实测） | 约 80.7 tok/s | — | Artificial Analysis |

> 官方另报：SWE-Marathon v1.1 51.7、Kimi Code Bench 3.0 Long-horizon 61.2（K3 为 55.95）、BenchCAD 92.7%/72.8%（带/不带工具）、OfficeQA Pro v2 64.4、Frontier Finance 58.6、Chartography 90.2%、ZeroBench Main 63.0%（pass@5）。均厂商评估口径，不与独立复测混比。

### Kimi K3（2026-07-17 发布）

| Benchmark | Kimi K3 | 对比参照 | 来源 |
|-----------|---------|----------|------|
| Terminal-Bench 4.1（官方榜单） | **23.03%**（Claude Code·max）；Vals 独立 harness 17.17% | Claude Opus 4.8 23.64%、Qwen3.8-Max 26.97%；K2.6 未公布（4.1 无记录） | 官方 tbench 榜单 + Vals AI |
| GDPval-AA v2（Elo，独立评测） | **1668**，全球第 3 | Claude Fable 5 1750、GPT-5.6 Sol (max) 1743；Claude Sonnet 5 (max) 1607；K2.6 为 1191 | Artificial Analysis |
| Intelligence Index（综合） | 57，第 3 | 与 Opus 4.8 / GPT-5.5 同档，落后 GPT-5.6 一档 | Artificial Analysis |
| Frontend Code Arena（Elo） | **1679，#1** | Claude Fable 5 1631；K2.6 由第 18 名跃升 17 位 | arena.ai |
| FrontierSWE（方案规划型） | 81.2 | Claude Fable 5 86.6 / GPT-5.6 Sol 71.3 | 官方技术博客 |
| DeepSWE（精准执行型） | 67.3 | mini-SWE-agent harness | 官方技术博客 |

> K3 代际跃升最大维度：GDPval +477 Elo（vs K2.6）。Terminal-Bench 按全库 2026-12-03 规则只用 TB 4.1（K3 官方 4.1 榜 23.03%），旧 TB 2.1 时期的 +19.1pt 与 88.3/85.0 两个口径均不再引用；K2.6 无 4.1 数据，跨代 TB 差值需同基准复测。SWE-bench Verified / LiveCodeBench / Tau2 / AIME 官方称“开源领先”，具体分数待 2026-07-27 技术报告 [⚠️ 待补充]。

### Kimi K2.6 vs 主流模型

| Benchmark | Kimi K2.6 | GPT-5.4 (xhigh) | Claude Opus 4.6 (max) | Gemini 3.1 Pro (high) | Kimi K2.5 |
|-----------|-----------|------------------|----------------------|----------------------|-----------|
| **Agent** |  |  |  |  |  |
| HLE-Full w/ tools | **54.0** | 52.1 | 53.0 | 51.4 | 50.2 |
| BrowseComp (swarm) | **86.3** | — | — | — | 78.4 |
| DeepSearchQA (f1) | **92.5** | 78.6 | 91.3 | 81.9 | 89.0 |
| Toolathlon | 50.0 | **54.6** | 47.2 | 48.8 | 27.8 |
| OSWorld-Verified | 73.1 | **75.0** | 72.7 | — | 63.3 |
| **编码** |  |  |  |  |  |
| Terminal-Bench 4.1 | 未公布 | 未公布 | 未公布 | 2.73%（Gemini 3.1 Pro，官方 4.1 榜） | 未公布 |
| SWE-Bench Pro | **58.6** | 57.7 | 53.4 | 54.2 | 50.7 |
| SWE-Bench Verified | 80.2 | — | 80.8 | **80.6** | 76.8 |
| **推理** |  |  |  |  |  |
| AIME 2026 | 96.4 | **99.2** | 96.7 | 98.3 | 95.8 |
| GPQA-Diamond | 90.5 | 92.8 | 91.3 | **94.3** | 87.6 |
| **视觉** |  |  |  |  |  |
| MathVision w/ python | 93.2 | **96.1** | 84.6 | 95.7 | 85.0 |
| V* w/ python | **96.9** | 98.4 | 86.4 | 96.9 | 86.9 |

> K2.6 在 Agent、编码（尤其 SWE-Bench Pro）和 DeepSearchQA 上达到开源 SOTA，与 GPT-5.4、Claude Opus 4.6、Gemini 3.1 Pro 等闭源旗舰模型处于同一梯队。

## 核心能力与使用边界

### 核心能力

| 能力 | 说明 |
|------|------|
| 超长上下文 | K3 / K3.2 Flash 支持 1M tokens（1,048,576）；K2.x 为 256K |
| 长周期编码 | 13 小时连续编码，1,000+ 工具调用，跨语言（Rust/Go/Zig/Python） |
| Agent Swarm | 300 子 Agent 并发协作，4,000 协调步骤；K3.2 Flash 另支持 K3.1 Pro 编排下的并行执行分工 |
| 原生多模态 | 文本 + 图像 + 视频理解；K3.2 Flash 产品端原生支持图像/视频输入；⚠️ K3 开源权重官方口径仅 Text + Image，视频输入仅官方托管 API 可用 |
| 思考模式 | K2.6 可开关（enable_thinking）；K2.7-Code 仅支持思考；K3.2 Flash 官方列 Low / High / Max，日常推荐 Low / High |
| Tool Calling | 原生工具调用，支持 MCP 协议 |
| 编码驱动设计 | 从提示生成完整前端 + 全栈应用 |

### API 使用边界

- **Kimi 官方 API，思考开启时**：`tool_choice` 传指定函数的对象形式会返回 400；如只要求调用任意工具，可用 `"required"`，它不指定函数。K3／K3.1 Pro 始终思考，不能靠关闭思考绕开。见[官方工具选择说明](https://platform.kimi.com/docs/guide/use-tool-choice)。
- **K3 官方 API**：`reasoning_effort` 仅 `max`，`temperature=1.0`、`top_p=0.95` 固定；视觉输入格式和托管／自部署模态差异见上方 K3 专章。

K3.2 Flash 的文件访问、输出长度与思考档注意事项是当前产品端观察，保留在型号专章，不作为未开放 API 的调用约束。

## 推理部署

Kimi K2 系列模型权重开源（block-fp8 格式），推荐推理引擎：

- **vLLM** — 主流开源推理引擎
- **SGLang** — 高效推理框架
- **KTransformers** — MoE 优化推理
- **TensorRT-LLM** — NVIDIA 推理加速

> 模型文件大小约 595GB，需要多卡 GPU 集群部署。

## 关键技术论文

| 论文 | 时间 | 核心贡献 |
|------|------|----------|
| Kimi K2: Open Agentic Intelligence | 2025-07 | MoE 1T 架构、Muon 优化器、Agent 能力优化 |
| Agent Swarm | 2026-02 | 多 Agent 并发协作架构 |
| WorldVQA | 2026-02 | 视觉质量评估 |

## Changelog

| 日期 | 变更内容 |
|------|---------|
| 2026-12-22 | 合并：新增 K3.2 Flash 高量执行档与产品分层，保留 K3.1 Pro 旗舰地位；同步规格、未来 API 定价、可用性、独立评测与三项官方局限；AA 页面直连超时，数值来自其官方文章搜索摘要 |
| 2026-12-04 | 校验修复：补录百炼 `kimi-k3.1-pro-prime` 上架（北京 + 新加坡，2026-11-19，Prime 模式版）；口径修订（全库 TB 4.1 规则）：K3.1 Pro / K3 改引官方 4.1 榜（自报值并列标注），K2.6 等无记录者同步；实测补充：K3.1 Pro 百炼 compatible-mode 缓存用量透出——写入字段与 `x-msh-*` 响应头已开始返回，清除 11-13“写入字段不透出”口径，带/不带 `prompt_cache_options` 为两套独立缓存，`mode: explicit` 静默接受未生效，计费口径待核实 [来源: test_kimi_k3_cache_stream_protocol.py] |
| 2026-11-23 | 校验修复（knowledge-verification-2026-11-23）：K3.1 Pro 权重开放状态解除 [⚠️ 待确认]——HF 仓库 2026-11-02~11-05 上线，Kimi K3.1 Pro License（MIT-style），多源交叉确认 |
| 2026-11-20 | 口径修订（全库 TB 4.0 规则）：K3.1 Pro TB 补官方榜单值（自报值并列保留）；K3 改引 TB 4.0并删除 TB 2.1 双口径行；K2.6 等无 4.0 数据者标未公布 |
| 2026-11-13 | 补充 Kimi 官方 API 约束：指定函数 tool_choice 与思考开启不兼容（返回 400），K3 系列始终思考故官方 API 不可用该形态，强制调用用 `"required"` [来源: platform.kimi.com/docs/guide/use-tool-choice] |
<details>
<summary>历史记录（2026-11-08 及更早）</summary>

| 日期 | 变更内容 |
|------|---------|
| 2026-11-08 | 校验修复（knowledge-verification-2026-11-08）：K3.1 Pro 权重状态由「承诺 11-04 前发布、尚未发布」改为已按期开放（百炼上新页 11-05 条目描述为 open-weight）；参数量补双口径（官方 3T 级 vs 精确 2.8T）；AA 仍标 Proprietary 注记为收录滞后，HF 发布日/许可证标待确认；同周校验修复+补研（knowledge-verification-2026-11-03）：新增 Kimi K3.1 Pro 并切为当前旗舰（2026-10-24，K3 后训练版；定价 $2/$10；官方/AA 双口径评测见正文；权重承诺 11-04 前发布、截至 11-03 未发布，AA 暂标闭源），解除 109 天未更新状态 |
| 2026-09-07 | 调研补充：区分 K3 官方托管 API 与开源权重的模态边界——开源权重（HF checkpoint）官方口径 Modality 仅 Text + Image、不支持视频输入（GitHub README Model Summary 表格 + vLLM day-0 "multimodal preprocessing (image-only)" + HF 仓库 py 源码级验证三重佐证），视频输入仅官方 API 可用（files API 上传 + `video_url` `ms://` 示例）；preprocessor_config.json 残留视频参数（sample_fps=8.0 等）+ vision tower 预留 4 帧时序 pos emb（init_pos_emb_time=4/sd2_tpool）确认架构留有视频口子但 processor 未开放；与百炼实测 k3 视频 400 结论一致 |
| 2026-09-01 | 路径修复：`api-sample` 目录已重命名为 `maas-solution-and-api-sample`，更新实测脚本引用路径 |
| 2026-08-24 | 实测补全：K3 百炼 MaaS 端点多模态实测（北京 workspace×2 + 新加坡节点三端点交叉验证）——k3 图片 base64/URL 均可用、视频不支持（400 报错）；同端点 kimi-k2.6 / kimi-k2.7-code 视频正常，确认系 k3 专属限制；补全 K3/K2.6 百炼接入信息；新增测试脚本 test_kimi_k3_multimodal.py |
| 2026-07-17 | 合并：inbox K3 调研素材 — 新增 Kimi K3 章节（2.8T/1M/KDA/AttnRes），主推更新为 K3，新增 K3 Benchmark 表（AA 独立评测与官方口径分列），K2.6 定位调整为长程 Agent，K2.7-Code 调整为编码专精 |
| 2026-06-29 | 修正：K2.7-Code 支持多模态视觉（图片+视频），明确仅支持思考模式（不支持关闭）；模型演进调整为时间倒序（K2.7-Code → K2.6 → K2.5 → K2）[来源: platform.kimi.com] |
| 2026-06-22 | 合并：百炼上新架与外部报道 — 新增 Kimi K2.7-Code 编码旗舰（2026-06-12 发布，百炼 06-15 上架），含 Benchmark、架构、Highspeed 变体 |
| 2026-06-07 | 新建：覆盖 K2/K2.5/K2.6 全系列模型知识 |

</details>

## 参考资料

- [Kimi K3.2 Flash 官方技术博客](https://www.kimi.ai/en/blog/kimi-k3-2-flash)（2026-12-22）
- [Kimi API 定价与 K3.2 Flash 开放状态](https://platform.kimi.com/docs/pricing/chat)
- [AA — Kimi K3.2 Flash 分析](https://artificialanalysis.ai/articles/kimi-k3-2-flash) · [模型页](https://artificialanalysis.ai/models/kimi-k3-2-flash)
- [Kimi K3.1 Pro 官方发布博客](https://www.kimi.com/en/blog/kimi-k3-1-pro)（2026-10-24，规格/官方评测/权重承诺）
- [DataLearner — Kimi K3.1 Pro 价格与评测汇总](https://www.datalearner.com/ai-models/pretrained-models/kimi-k3-1)（API 定价/AA 独立评测，2026-11-03 核实）
- [Kimi K3 Quickstart（官方文档）](https://platform.kimi.com/docs/guide/kimi-k3-quickstart)
- [Kimi K3 技术博客](https://www.kimi.com/blog/kimi-k3)
- [Kimi K2.6 技术博客](https://www.kimi.com/blog/kimi-k2-6)
- [GitHub: moonshotai/kimi-k2](https://github.com/moonshotai/kimi-k2)
- [Kimi API 平台模型列表](https://platform.kimi.ai/docs/models)
- [Kimi K2.7 Code 快速开始（官方文档）](https://platform.kimi.com/docs/guide/kimi-k2-7-code-quickstart)
- [阿里云百炼 Kimi 文档](https://help.aliyun.com/zh/model-studio/kimi-api-by-moonshot-ai)
- [ModelScope: Kimi-K2.6](https://www.modelscope.cn/models/moonshotai/Kimi-K2.6)
