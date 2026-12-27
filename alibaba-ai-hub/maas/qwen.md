# 通义千问 (Qwen)

> 最后更新: 2026-12-27
> 所属厂商: 阿里云
> 产品类别: MaaS

**定位**: 阿里云自研大语言模型系列，覆盖文本/代码/多模态，开源+商业双轨并行
**当前主推**: Qwen4-Max 🚩（旗舰，文本+图像+视频，2026-11-16 GA）/ Qwen4-35B-A3B（开源 MoE 档，1M 上下文，2026-12-04 北京与新加坡上架）/ Qwen3.8-27B（开源 Dense 视觉语言，GUI/视觉场景）/ Qwen3.8-Flash（新架构轻量快速，2026-08-26）
**适用**: 企业级AI应用开发、智能对话、代码生成、多模态理解、长时间自主 Agent

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 |
|------|------|--------|------|
| **Qwen4-Max** 🚩 | 旗舰（文本+图像+视频） | **1M tokens** | 2.4T MoE / 71B 激活 + 328B N-gram Embedding；Next 架构旗舰首发；取代 Qwen3.8-Max（2026-11-16 GA）；任务级成本较上代降约 60%，详见下方小节 |
| **Qwen4-35B-A3B** | 开源 MoE 档（Qwen4-Open-Source 组） | **1M tokens**（输入 991,808 / 输出 131,072 / 思考预算 262,144） | 2026-12-04 北京与新加坡上架；文本+图像+视频输入，支持缓存 / FC / 结构化输出 / 联网搜索；AA Intelligence Index 24（2026-12-25 快照，xhigh）；Qwen4 代首款小尺寸上架，详见下方小节 |
| **Qwen3.8-27B** | 开源 Dense 视觉语言（GUI/视觉场景） | **262K tokens** | 27B Dense 原生视觉语言模型（2026-08-17 上线）；编程+办公端到端；百炼 CN 专属/国际站 BJ/SG 三端点可用，**混合思考可关闭**（实测）；销售指南 0930 起以本款替代 Qwen3.7-Plus |
| **Qwen3.8-Flash** | 轻量快速（新架构） | **1M tokens** | 下一代（Next）架构首发载体：125B MoE / 6B 激活 + 51B N-gram Embedding，原生图/视频输入，训练成本仅上代 Plus 的 1/9；取代 Qwen3.7-Flash [来源: qwen.ai 官方博客 + qianwenai.com，2026-08-26] |

> 存量型号见下方折叠记录。

### Qwen4-Max（2026-11-16 GA，当前旗舰）

- **模型**：Qwen4-Max（Model ID: `qwen4-max`），Qwen4 系列首款模型，**取代 Qwen3.8-Max**（官方定位"新一代旗舰"；AA 已将 3.8-Max 标记 deprecated 并建议改用 Qwen4 Max）
- **时间**：**2026-11-16 GA**，中国内地与新加坡百炼端点可用
- **尺寸**：主干 **2.4T MoE，每 token 激活 71B**，另配 **328B N-gram Embedding**（第二层查表，不进每 token 矩阵乘预算）[来源: qwen.ai 官方博客，经 IT之家/凤凰/网易多源转述交叉确认]
- **输入模态**：文本 + 图像 + **视频**，输出文本；视频为 Max 档新增，AA 目前仅覆盖文本与图像评测
- **思考**：默认开启（`enable_thinking=true`）；`reasoning_effort` low / **high（默认）** / xhigh（minimal→low、medium→high、max→xhigh）；`preserve_thinking` 默认开启；`thinking_budget` 默认 131072。⚠️ 默认 effort 由 3.8 系 xhigh 降为 high，对比测试须对齐档位
- **工具与协议**：FC（含并行）/ 联网搜索 / 前缀补全 / JSON Object+Schema / 思维链摘要与加密 / 显式（TTL 5m/1h）+隐式缓存；OpenAI Chat Completions + Responses / Anthropic Messages / DashScope 四协议
- **开源**：**本体闭源**；小尺寸开源由 **Qwen4-35B-A3B** 承接。3.8 代曾有 Max 级开源版 a95b，但 Qwen4 旗舰目前无私有化开源选项
- **定价**：见下方「定价（API）」章节
- **场景**：办公生产力、创意创作、软件开发、科学研究；官方案例覆盖 Blender 3D 建模、Unity/Unreal 游戏开发、汽车产线规划与零件加工编程（单工件编程人工投入约 475 分钟→24 分钟）、金融投研、法律尽调、危重症临床辅助
- **技术报告 / 知识截止 / 专家数与路由细节 / Muon 是否沿用**：未公开 [⚠️ 待补充]

**架构与技术亮点（独创性分级）**：Next 架构（Qwen3.8-Flash-Next 首发验证，官方预告"Qwen4 雏形"兑现）首次上旗舰尺度，**无可确认的 🌟 首创点**：

| 亮点 | 分级 | 依据 |
|------|------|------|
| GDN + QSA 混合注意力（每 4 层 3 层 Gated DeltaNet + 1 层 QSA 块级稀疏全局注意力） | 🔧 组合创新 | GDN 学术原创：Songlin Yang / Jan Kautz / Ali Hatamizadeh（MIT+NVIDIA），ICLR 2025，arXiv:2412.06464；块级稀疏注意力先行者 DeepSeek NSA/MoBA、MiniMax MSA。vs 3.8-Max a95b 全局层为标准 Gated Attention，**全局层升级 QSA 是代际内真正架构 delta** |
| N-gram Embedding 51B（Flash）→ 328B（Max） | 🔧 组合创新 | 官方自认受 Gemma 3n PLE / DeepSeek Engram 启发（非首创，概念谱系见 [Engram 与 N-gram 条件记忆](../../knowledge/ai-general-notes/engram-conditional-memory.md)）；新颖点在尺度——"容量与计算解耦"路线目前公开最大规模实践，补世界知识/感知容量不增激活算力 |
| Gated Residual 4 分支残差 | ⚙️ 工程优化 | Hyper-Connection（字节论文路线）+ GatedNorm 融合，3.8-Flash 已首发，本次沿用 |
| 激活 95B（a95b）→ 71B，总参维持 2.4T | ⚙️ 工程优化 | 激活占比约 3%，单 token 算力约 -25% |
| Token 效率：同性能 Work360 xhigh/high 消耗 -24%/-35%，TB 4.0 -48%/-49% | ⚙️ 工程优化 | 官方只给结果，机制未公开 [⚠️ 待查证] |
| Live Delivery 机制 + 开源 Qwen-Live-Delivery-Plugin | 🔧 组合创新（待查证） | "先交付可用首版、按反馈逐版扩展"内化为模型能力并配官方插件；迭代交付非新概念，是否模型能力而非 Harness 编排待官方博客全文确认 |
| Work360 自建评测（26 一级 / 182 二级 / 721 三级专业方向） | ⚙️ 工程优化 | 评测基建；自建 benchmark 利益相关，须与 AA 独立数据并陈 |
| Max 档原生视频输入 | 📋 跟进对齐 | Gemini 先行，自家 3.8-Flash 已有；对 Max 档补齐 |

**Benchmark（口径隔离）**：

| 口径 | Qwen4-Max | Qwen3.8-Max | 说明 |
|------|-----------|-------------|------|
| Terminal-Bench 4.1（官方 4.1 榜） | **45.15**（mini-swe-agent·xhigh；官方博客自报 TB 4.0 48.5，Vals 48.48） | **26.97**（Claude Code·max） | 同榜对照见 [Benchmark 文档](../../knowledge/ai-general-notes/benchmark-coding-agentic.md)（2026-12-08 快照；各自 harness 不同，不与厂商自报值并列）；xhigh/high 档 token 消耗 -48%/-49%（每次尝试 289K→151K）；3.8-Max 的 Vals 独立 harness 34.34% 为旁证 |
| FrontierCode 2.0（Cognition） | **26%** | — | 持平 Kimi K3.1 Pro，低于腾讯 Hy4 31% |
| ProgramBench（黑盒软件复刻） | **31.5** | — | Opus 5.5 为 65.0，属于公开短板项 |
| Agents' Last Exam v1.1 | **46.7** | — | 较上代 +18.8，官方对比组最佳 |
| DeepSWE | **75.7** | — | 官方称第一；未标注 DeepSWE 版本，不与上代 DeepSWE 1.1 直接比较 |
| CodeArena WebDev 盲测 | **1750，全球 #6 / 国产 #1** | — | 较上代 +74，第三方盲测 |
| Agent Arena（1.47 万真实会话） | **全球 #14 / 国产 #1** | 全球 #39 | Bash 可靠性仅第 29 |
| HLE-Diamond | **45** | — | 较上代 +21；AA-Omniscience +18 / AutomationBench-AA +17 |
| Work360（官方自建） | **52.69** | 47.74 | [来源: 官方博客，IT之家/凤凰转述] |
| AA Intelligence Index | **39**（2026-12-25 快照） | 34（v5.0.1，2026-11-16，deprecated；新快照未收录） | ⚠️ 跨快照不可比；旧同口径为 v5.0.1 43 vs 34，不与新快照相减 |
| AA 单任务成本 | **$3.27** | $10.02 | -67% |
| AA 全指数输出 tokens | 127M | 150M | -15%，但仍高于同类中位 78.6M（verbose 偏高） |

> ⚠️ **口径警告**：① AA 指数逐版本重校准且更换构成项：Qwen4-Max 在 2026-12-25 快照为 **39**，v5.0.1（2026-11-16）为 43，3.8-Max 为 v5.0.1 = 34（旧 v5=45 已过期），**跨版本不得相减或解读为能力倒退**；② Qwen4-Max 未公布 TB 2.1 / SWE-Pro 官方分数，与 3.8-Max 的 TB 2.1 时期分数本就不可比；跨代对比统一用 TB 4.1 官方榜单（Qwen4-Max 45.15%、3.8-Max 26.97%；官方博客自报 TB 4.0 48.5 为单产品口径）；DeepSWE 未标版本时也不与旧版直接比较；③ Work360 为自建基准，引用时须与 AA 独立数据并陈。

**能力增强因果链**：
- **存量变强**：Token 效率 → 同 262K 思考预算装下更长任务链，长程 Agent 截断/降智概率下降（AA 佐证：输出 -15% 且分数更高）；QSA+GDN → 1M 上下文从"标称"向"用得起"迁移（Flash 档 QSA kernel 最高 7.6×/4.9× 加速，Max 档幅度未公开）；328B N-gram 查表 → 世界知识与感知容量（官方宣传语"更强的世界知识与感知能力"）
- **增量解锁**：专业工具长程操作（交付物是专业软件工件而非文本）；Live Delivery 交付范式降低长任务"全有或全无"风险；Max 档视频理解使多模态 Agent 不再需 Flash/27B 分流

**成本归因（任务级成本降约 60%）**：
- **架构内禀降本（真实、可持续）**：激活 95B→71B + GDN/QSA 长序列注意力开销下降 + 328B 容量走查表不走算力 + token 效率 -24%~-49%。官方 Work360 单任务均价 **¥26.58→¥11.16（-58%）**；AA 独立口径 **$10.02→$3.27/task（-67%）**——两独立来源同指"约 6 成"（媒体标题"超 60%"与正文 58% 为口径差异，建议引用"约 60%，官方 58%/AA 67%"）
- **定价策略降本（让利，可能回调）**：列表价 -25%、**缓存命中价 -70%（降至输入价 5%，单价见定价章节）**——agentic 流量天然高前缀复用，缓存地板价是定向补贴 Agent 场景、锁定百炼流量的定价信号（与 3.8-Flash"90% 缓存命中 1M prefill 吞吐 8.6×"叙事一脉相承）。降本有坚实架构基础非纯补贴；价格若回调，架构红利仍在

**迁移注意**：输出预算、思考回传和 Model ID 见 [API 使用边界](#api-使用边界)。

### Qwen4-35B-A3B（开源档首款，2026-12-04 上架）

- **模型**：Qwen4-35B-A3B（Model ID: `qwen4-35b-a3b`），百炼模型目录中归入 **Qwen4-Open-Source** 组，为 Qwen4 代首款小尺寸上架型号
- **时间**：**2026-12-04** 北京与新加坡同步上架
- **模态与能力**：输入文本 + 图像 + 视频，输出文本；支持前缀/显式缓存、FC、结构化输出、联网搜索
- **定位**：系列低成本开源档，适合成本优先的批量与 Agent 附属任务，不建议作为复杂推理主力
- **权重与许可证**：发布渠道、许可证与商用门槛 `[⚠️ 待补充]`；Qwen4-Open-Source 分组与 API 在售不能替代权重及许可证核实
- **定价**：见下方「定价（API）」章节

<details>
<summary>存量代际详情（Qwen3.8-Max / A95B 开源版，已被 Qwen4 取代）</summary>

### Qwen3.8-Max（上代旗舰，存量，已被 Qwen4-Max 取代）

> 📌 2026-11-16 被 Qwen4-Max 取代，API 仍可调用（含 `qwen3.8-max-0902` 快照，同价），仅建议存量项目使用；新项目旗舰场景选 Qwen4-Max。

- **规格**：2.4T MoE（Qwen 首款万亿级参数模型）；文本+图像输入（2026-08-03 实测确认，视频未确认——视频需求改选 Qwen4-Max）；思考/非思考双模式；RPM 15,000 / TPM 2M
- **上线**：2026-07-19 预览、2026-08-03 正式版；权重版为 a95b（见下节）。
- **迭代意义**：首次万亿参数 + 首次 Max 级开源；其 GDN 混合注意力 / MTP 设计直接演进为 3.8-Flash-Next 与 Qwen4 的 Next 架构

### Qwen3.8-2.4T-A95B 开源版（存量，2026-08-12 上线）

- **定位**：Qwen3.8-Max 的开源权重版（HF: Qwen/Qwen3.8-2.4T-A95B），**Qwen 首款 Max 级开源模型**；许可证 HF "other"（非标准 Apache/MIT，商用前需确认）
- **架构要点**：2.4T 总参 / 95B 激活，92 层；512 experts（每 token 10 routed + 1 shared，激活约 2.1%）；GDN : Gated Attention = 3:1 混合注意力 + MTP 多步训练——**Next 架构的直接前身**；213 个 safetensors 分片须全量加载 VRAM，自部署门槛极高（vLLM / SGLang / TokenSpeed）[来源: mindstudio.ai 解析 + NVIDIA NeMo 模型页]
- **与 API 版（3.8-Max）差异**：无视觉输入、无内置工具
- **思考模式**：托管版仅支持开启思考，`/no_think` 无效；`reasoning_effort` 有效且与 `thinking_budget` 互斥，自部署行为不同。[实测记录](maas-solution-and-api-sample/test_qwen38_a95b_thinking_switch_results_20260827.md)
- **迭代意义**：Max 级开源被视为生态策略转向——开源建壁垒，API 版以视觉/内置工具增值；至 Qwen4 代旗舰回归闭源，**私有化旗舰短期仅此一款可选**

</details>

### Qwen3.8-27B 开源 Dense 版（当前主推，2026-08-17 上线）

- **定位**：27B Dense 原生视觉语言模型，面向文本/视觉模态下的编程与办公端到端任务；百炼 CN 专属、国际站北京与新加坡端点可用
- **思考模式**：默认开启；`enable_thinking=False` 或 `reasoning_effort=none` 可关闭，`thinking_budget` 与 `reasoning_effort` 互斥；`/no_think` 不作为可靠关闭方式。[实测记录](maas-solution-and-api-sample/test_qwen38_27b_thinking_switch_results_20260827.md)

### Qwen3.8-Flash / Qwen3.8-Flash-Next（2026-08-26 发布）

- **模型**：Qwen3.8-Flash（API 生产版，`qwen3.8-flash`）/ Qwen3.8-Flash-Next（开源架构预览权重）——官方区分两个交付形态：Flash-Next 为架构预览 + 开放权重，Flash 为基于 Flash-Next 的生产 API（默认 1M 上下文 + 内置工具）
- **时间**：2026 年 8 月 26 日晚发布并同步开源 [来源: qwen.ai/blog?id=qwen3.8-flash-next（全文经官方知乎镜像核验）+ 新京报]
- **定位**：轻量快速档主力，取代 Qwen3.7-Flash；多模态 MoE，**下一代（Next）新架构首发载体**——官方原文"Next 新架构将是全新一代 Qwen4 系列模型的雏形……先让社区对其进行检验"（延续 Qwen3-Next → 3.5/3.8 的打法）；首发上线"千问办公"
- **尺寸**：主模型 **125B MoE，每 token 激活 6B**（激活占比约 4.8%）；另配 **51B N-gram Embedding**（确定性查表、不进每 token 矩阵乘预算、可卸载 Host Memory 异步 prefetch 与计算重叠，仅前部一层）；MTP 多步训练提升 speculative decoding 接受率（MTP 参数量官方博客未公布 [⚠️ 待补充]）
- **模态**：输入文本/图像/视频，输出文本
- **架构四件套** [来源: 官方博客]：
  1. **GDN + QSA 混合注意力**：每 4 层 3 层 Gated DeltaNet（历史压缩进固定大小循环状态），1 层全局注意力用 Qwen Sparse Attention（轻量 indexer 先聚合 micro-block 再按块筛选，逐层独立压缩，契合混合架构）；QSA kernel 1M 上下文 prefill 最高 7.6× / decode 4.9× 加速；**90% prefix cache 命中场景 1M prefill 吞吐 = Qwen3.7-Plus 的 8.6×**（官方自报，对应 agentic 高缓存复用流量形状）
  2. **Gated Residual**：残差流扩为 4 分支 + 逐元素动态门控（Hyper-Connection + GatedNorm 融合，省略 branch mixing），残差状态支持 FP8 存储
  3. **N-gram Embedding**：受 Gemma 3n PLE / DeepSeek Engram 启发，以查表方式低成本扩展模型容量
  4. **Muon 优化器**：2D 线性映射参数用 Muon（融合矩阵先拆分再正交化），Embedding/Router/GR 低秩用 AdamW；重拟合 Scaling Law；取消 batch warmup（实验证明不必要，省 18.8% optimizer steps）
- **训练成本**：约为 Qwen3.7-Plus 的 **1/9**（≈ -89%，官方原文"训练开销仅约为前者的 1/9"）[来源: 官方博客]
- **接口与平台**：OpenAI + Anthropic 双协议兼容；支持思考模式、前缀补全、结构化输出与微调；Responses API 提供代码解释、搜索等内置工具 [来源: qianwenai.com]
- **开源**：Qwen3.8-Flash-Next 权重上架 Hugging Face / ModelScope，许可证 **Qwen Community License 1.0**（非 Apache；商用免费，100M MAU / $20M 营收门槛需另行授权）[来源: HF LICENSE]
- **生态**：HF 趋势榜发布当日登顶；FlagOS 首日适配 8 款 AI 芯片（新增 8 个高性能融合算子）；NVIDIA 官方博客发布 GB300 NVL72 agentic coding 实验（标题口径 "176B" = 125B 主模型 + 51B N-gram Embedding 总足迹，非激活口径）；消费级 4090 可跑（依赖卸载）；官方部署 recipe：transformers serve / vLLM / SGLang / TokenSpeed（4 路张量并行、262K）
- **边界与注意**：① "超越 Opus 4.6" 为 SWE-bench Pro 等 agent 编码分项，非全面领先（新京报同文亦有"性能与 Qwen3.7-Plus 接近"表述）；② OSWorld 2.0 binary 仅 19.4，GUI 执行类场景勿过度承诺；③ "6B 激活"≠部署小——125B 权重 + 51B n-gram 表 + 视觉组件均占内存，全精度 agentic 实验用 GB300 NVL72 整柜；④ 开源权重为架构预览，Qwen4 正式版结构可能微调
- **定价**：见下方「定价（API）」章节


## 系列迭代思路与方向

> 3.7 → 3.8 → Qwen4 的演进主线，供选型与趋势判断；各代规格与实测详见上方专章。

| 维度 | 迭代轨迹 | 方向判断 |
|------|----------|----------|
| 架构 | 3.8-Max/a95b 首用 GDN 混合注意力 → 3.8-Flash-Next 补齐 QSA + Gated Residual + N-gram Embedding + Muon（Next 架构四件套）→ Qwen4-Max 旗舰尺度兑现 | "开源预览先行、旗舰随后"打法延续（Qwen3-Next → 3.5/3.8 → Flash-Next → Qwen4）；容量与计算解耦（N-gram 查表）是核心降本路线 |
| 效率与成本 | 激活 95B→71B（总参维持 2.4T）、token 效率提升、Flash 训练成本仅 3.7-Plus 的 1/9 | 任务级降本有架构内禀基础非纯补贴；缓存地板价（Qwen4-Max 命中价=输入价 5%）定向补贴 agentic 高前缀复用流量、锁定百炼生态 |
| 档位分工 | 3.7 代 Max/Plus/Flash 三档 → 3.8 代 Plus 退出主推、由开源 27B Dense 承接 GUI/视觉 → Qwen4 代 Max 补齐视频、通用多模态不再分流 | Plus 档被"开源 Dense + 轻量 MoE"夹击取代；旗舰向全模态 + 长程 Agent 收敛 |
| 开源策略 | 3.8 代首次 Max 级开源（a95b）→ Qwen4 本体闭源、小尺寸由 Qwen4-35B-A3B 承接（2026-12-04） | 开源建生态壁垒、API 以全模态/内置工具/1M 上下文增值；私有化旗舰短期仅 a95b，关键销售差异 |
| 能力范式 | 文本/代码 → 多模态理解 → 长程自主 Agent + Live Delivery 迭代交付 | 交付物从文本转向专业软件工件；旧项目迁移须回归[输出预算](#api-使用边界) |

## 核心能力与使用边界

### 核心能力

| 能力 | 说明 |
|------|------|
| **深度推理（Max）** | Qwen4-Max 思考默认开启（effort low/high/xhigh）；AA 与定量 Benchmark 统一见模型小节 |
| **Agentic Coding** | 面向工程级项目理解、长程自主开发与多工具协作；Qwen4-Max 新增 Live Delivery 迭代交付；定量数据见 Qwen4-Max Benchmark |
| 长文档与代码仓库 | 现役 Qwen4-Max 与 3.8-Flash 支持长输入；端点预算与思考语义按型号核对 |
| **多模态智能体** | Qwen3.8-27B 承接 GUI/视觉场景，Qwen4-Max 承接通用多模态（文本+图像+视频）；Qwen3.8-Flash 支持文本、图像与视频输入 |
| **数学与复杂推理** | 当前主推 Qwen4-Max |
| **多语言** | 覆盖 55 种语言，支持多语言创作与翻译 |
| **开源生态** | Qwen3.8-2.4T-A95B、Qwen3.8-27B 与 Qwen3.8-Flash-Next 覆盖旗舰、Dense 视觉与轻量架构预览；Qwen4-35B-A3B 为 Qwen4 代开源档首款上架型号；Qwen4-Max 本体闭源 |

### API 使用边界

**Qwen4-Max（百炼，沿用官方规格及迁移实测记录）**：

- **输出预算**：`max_tokens` 与 `max_completion_tokens` 等价，限制思考与回答的合计 token 数；沿用旧版仅为回答预留的上限可能提前截断输出。
- **多轮思考**：`preserve_thinking` 默认开启；历史 assistant 消息须完整回传 `reasoning_content`，或按所用协议回传思维链密文。
- **Model ID**：使用 `qwen4-max`；`qwen4.0-max` 返回 404。
- **联网搜索**：原生 DashScope 须走 `multimodal-generation`；`thinking_budget` 与 `reasoning_effort` 互斥，`search_info` 需显式启用来源返回。

存量型号的输入模态和思考开关差异见上方折叠记录。账户与模型的限流额度以百炼控制台为准，限流机制见[百炼总览](overview.md#限流机制核心限制)。

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 长程 Agent / 复杂推理 / 重度编码 / 专业办公 | **4-Max** | 当前旗舰，优先用于专业工件与长程 Agent；3.8-Max 已被接替 |
| GUI/视觉 Agent / 视觉编码 / 编程办公性价比 | **3.8-27B** | 原生视觉、可关闭思考；承接原 3.7-Plus 的 GUI/视觉场景 |
| IPC / 审校 / 大批量打标等成本敏感场景 | **3.8-Flash** | 低延迟、低成本的新架构轻量档 |
| 高并发轻量调用 | **3.8-Flash** | 高并发轻量负载；账户限流以控制台为准，缓存价见定价表 |
| 极低成本批量/附属任务 | **Qwen4-35B-A3B** | 低成本开源档，适合批量与 Agent 附属任务，不承担复杂推理主力 |

## 定价（API）

> 定价标准：阿里云国际站新加坡节点 USD 列表价，2026-11-20 核实；本表仅列当前主推。北京价格仅作参考，账单以控制台为准。

| 模型 | 输入（$/1M tokens） | 输出（$/1M tokens） | 缓存读取（缓存输入 Cache Input） | 备注 |
|------|---------------------|---------------------|--------------------|------|
| **Qwen4-Max** | $1.5 | $4.5 | $0.075 | 北京 $1.413/$4.24；中国站参考 ¥10/¥30、缓存读取 ¥0.5；北京 Batch File $0.707/$2.12（中国站 ¥5/¥15）[来源: alibabacloud.com 定价页 + qianwenai.com，2026-11-20] |
| **Qwen4-35B-A3B**（开源档） | $0.06 | `[⚠️ 待补充]` | `[⚠️ 待补充]` | 输出与缓存读取价待官方补充 |
| **qwen3.8-27b**（开源 Dense 版） | $0.5 | $3 | 未公布 | 支持缓存；北京 $0.424/$1.696 |
| **Qwen3.8-Flash** | $0.15 | $0.47 | `[⚠️ 待补充：新加坡读取价未核实]` | 国内参考：¥0.8/¥2.7、缓存读取 ¥0.1、Batch ¥0.4/¥1.35 [来源: alibabacloud.com 新加坡定价页 + qianwenai.com，2026-09-02] |

> 跨厂商成本比较应统一输入长度、缓存命中、峰谷与汇率口径，并以实际任务用量测算；不沿用发布时的竞品价格快照。

## 参考资料

- [Qwen4-Max 官方模型文档](https://help.aliyun.com/zh/model-studio/qwen4-max)
- [Qwen4-Max 官方博客](https://qwen.ai/blog?id=qwen4-max)
- [Qwen4-Max 千问AI平台模型页](https://www.qianwenai.com/models/qwen4-max)
- [AA：Qwen4 Max](https://artificialanalysis.ai/models/qwen4-max) / [AA：Qwen3.8 Max (0902)](https://artificialanalysis.ai/models/qwen3-8-max)
- [Gated Delta Networks 论文（ICLR 2025）](https://arxiv.org/abs/2412.06464)
- [Qwen3.8 官方博客](https://qwen.ai/blog?id=qwen3.8)
- [Qwen3.8-Flash-Next 官方博客](https://qwen.ai/blog?id=qwen3.8-flash-next)
- [阿里云国际站模型定价](https://www.alibabacloud.com/help/en/model-studio/model-pricing)
- [百炼模型定价](https://help.aliyun.com/zh/model-studio/model-pricing)
- [百炼模型上下架与更新](https://help.aliyun.com/zh/model-studio/newly-released-models)
- [Computer Use AI 全球排名](https://benchlm.ai/best/computer-use)
- [Agentic LLM 参考](https://artificialanalysis.ai/models?intelligence=coding-index)
- [通义千问官网](https://tongyi.aliyun.com)
- [百炼平台](https://bailian.console.aliyun.com)
- [Qwen GitHub](https://github.com/QwenLM)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-27 | 月度归并：集中记录 Qwen4-Max 后的型号换代、接入边界与 Qwen4-35B-A3B 上架状态；统一 TB / AA 口径，清理重复规格、旧基准、平台接入汇总与摘要冗余；3.8-Max 新 AA 快照未收录，保留旧口径且不可跨版相减 |
| 2026-11-20 | 月度归并：新增 Qwen4-Max 并切换主推，补公开基准、Batch、多模态与联网搜索实测；Qwen3.8-Max 转存量、Qwen3.7-Plus 退出主推；压缩历史型号并统一 TB 口径，接入口径矛盾保留待核实 |
| 2026-09-17 | 月度归并：新增 3.8-Max 快照与 Flash / Flash-Next 专章，更新主推、定价和场景，补国际价与缓存口径；清理营销残留、压缩 3.7 历史内容并修复脚本路径与断链 |
| 2026-08-27 | 月度归并：新增 A95B 与 27B 专章，实测思考模式及预算参数边界；3.8-Max 正式版转主推并补多模态与国际定价，清理 3.6 残留 |
| 2026-07-30 | 月度归并：新增 3.8-Max Preview 与 3.7-Flash，更新国际价、Flash 状态及 TB / AA 口径；移除过期促销日期并折叠早期日志 |
| 2026-06-14 | 月度归并：补 3.7-Max 视觉能力与 Plus / Max 选型分析，同步 HTML 选型页和基准口径；主推表移除已取代的 3.6 型号 |
| 2026-05-31 | 月度归并：新增 3.7-Max 并接替 3.6-Max，补基准、定价、竞品与场景信息 |
| 2026-04-24 | 月度归并：合并 qwen3.6 文档并按 MaaS 模板重构 |
