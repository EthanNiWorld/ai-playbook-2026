# MiniMax M 系列模型

> 最后更新: 2026-12-18
> 所属厂商: MiniMax（稀宇科技）
> 产品类别: MaaS
> 状态: Published

**定位**: MiniMax 自研文本/推理大模型系列，从 abab 架构演进至 M 系列（MoE 架构），强调开源、长上下文与 Agent 能力
**当前主推**: M4（2026.12.03 旗舰，2.74T/66B 激活，1M，$0.80/$3.10）/ M3.1-Flash（Agentic 高效档，1M，百炼 ¥1/¥4）
**适用**: Agentic Coding、长上下文任务、专业办公、软件工程、ML 工程
**不适用**: 超低延迟实时对话、纯中文日常闲聊

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 | 推出时间 |
|------|------|--------|------|----------|
| **MiniMax-M4** | 🚩 旗舰 | 1M tokens | MoE 2.74T 总参 / 66B 激活、原生多模态、MSA2 + MFlashKV、五档 effort（默认 max）、全长度统一价 | 2026.12.03 API（权重待开放） |
| **MiniMax-M3.1-Flash** | Agentic 高效档 | 1M tokens | 文本/图片/视频输入、五档思考深度（始终开启）、约 170 tok/s、百炼 ¥1/¥4 | 2026.09.27 Preview / 10.21 百炼 API |

> 📌 **历史模型**：MiniMax-M3（2026.06 旗舰，已被 M4 接替旗舰位）、MiniMax-M2.7（2026.03 次旗舰）、MiniMax-M2（2025.11，Agent/代码专项）和 MiniMax-M1（2025.08，开源标杆）仍可调用，但不建议新项目选用。M4 与 M3.1-Flash 为旗舰/高效双档并行，Flash 档不被 M4 取代。
> 📌 **路线图**：原"M3 Pro（参数量接近 3T）"路线图项（2026-08-26 电话会口径）对应的下一代旗舰已于 2026-12-03 以 **M4** 名义发布（2.74T，规格吻合；命名对应关系为推断 [⚠️ 版本关系待确认]）；**视频线 H3.1 仍为路线图**，未发布不列入主推表。H3.1 详见 [公司分析](general_intro.md)

### MiniMax-M4

- **模型**：MiniMax-M4（OpenRouter ID `minimax/minimax-m4`）
- **时间**：2026-12-03 API 上线；**权重未开放**，官方称完成内部及第三方安全评测后"未来几周内"开放，许可证未公布
- **架构**：MoE，总参 2.74T / 单 token 激活 66B（激活率 ~2.4%）；68 个注意力层全部使用 MSA2
- **多模态**：文本 / 图片 / 视频输入 → 文本输出（原生多模态）
- **上下文**：1M tokens，全长度统一价（无 M3 式 512K 分档）；最大输出 [⚠️ 待补充]；知识截止 [⚠️ 待补充]
- **思考**：始终开启、不可关闭（关闭请求 API 报错）；五档 effort：low / medium / high / xhigh / max，**默认 max**（技术报告转述，待原文核实）
- **低精度**：训练后期起路由专家 FP4、注意力与共享专家 FP8，推理同格式 serving（技术报告转述，待原文核实）
- **定价（官方标准列表价）**：海外 API 输入 $0.80 / 输出 $3.10 / 缓存读取 $0.05；国内 API 输入 ¥5 / 输出 ¥20 / 缓存读取 ¥0.3（每百万 tokens）；缓存创建/存储费未公布
- **可用平台**：MiniMax API（api.minimax.io / api.minimaxi.com）、OpenRouter（同价）、M Plan 订阅（$22–200/月四档均含 M4，免费档不含）、MiniMax Code

#### 技术亮点

1. **MSA2**（MiniMax Sparse Attention 2）：共享 KV 的 MQA + 细粒度块稀疏 + 压缩多头索引 + 提前两层索引预测；较上版单 token KV 容量降 4 倍，Prefill 吞吐 4.48x / Decode 8x。为 M3 的 MSA（见 [MSA 论文解读](msa-sparse-attention.md)）代际演进
2. **MFlashKV**：KV Cache 主体放 SSD，仅热块与索引留 HBM；lookahead 将索引计算与 SSD 加载完全掩盖在前一层计算中，无额外开销——大幅降低 Decoding 的 HBM 占用；机制拆解、实测与开源范围见 [MFlashKV](mflashkv.md)（arXiv:2612.09588，2026-12-07 开源 I/O 引擎）
3. **国产芯片部署**：支持华为 950DT 与平头哥真武 M890 超节点；100 TPS 输出下 950DT 部署 M4 吞吐为 GB300 部署 Kimi-K3.1 的 3 倍（950DT HBM 容量/算力分别为 GB300 的 50%/13%；Kimi 对照数据官方援引 SemiAnalysis）
4. **RL 体系**：沿用 CISPO 算法，28 个领域专家模型分别训练后**以 MOPD 合并**为统一模型（机制见下方 MOPD 小节）；百万沙盒、多芯片混部、超长程任务容错。**算力口径**：论文 arXiv:2612.11484 记 **mid-training 占预训练算力 20% / RL 占 21%**（[⚠️ 口径修正] 原文「RL 相当于预训练的 20%」疑为 mid-training 口径误记）；官方博客另称计划把 RL 算力提升至 50%（路线图，未兑现）
5. **RSI（递归自我改进）**：M4 早期版本参与自身后训练（RL 数据构造、RFT、Infra 优化、训练监控），占研发总算力约 15%；Posttrain Bench v1.2 得分 38.2（与 M3 时代 PostTrainBench 0.37 版本不同，不可直接对比）
6. **网安能力分级发布**：公开版主动弱化部分网安能力，面向合规安全研究机构单独提供 Cyber 版本；官方披露模型已能破解多个无公开破解方法的同行评审密码方案、发现生产级开源代码未知高危漏洞、组合漏洞逃逸沙箱

#### MOPD（多教师在线策略蒸馏）机制

> 来源：论文 *MiniMax-M4: Scaling Model Intelligence Under Compute Constraints*（[arXiv:2612.11484](https://arxiv.org/abs/2612.11484)，v1 2026-12-07）§6.2–§6.4；配套工程博客 [Hugging Face forge-v2](https://huggingface.co/blog/MiniMaxAI/forge-v2) 与 [GitHub 技术报告仓库](https://github.com/MiniMax-AI/MiniMax-M4) **本机抓取超时未直取**，仅经搜索摘要与论文交叉。2026-12-18 合并入库。

> ⚠️ **原创性归属（须显著标注）**：**MOPD = multi-teacher on-policy distillation（多教师在线策略蒸馏），本身不是 MiniMax 的原创方法**——论文自引 (Ma et al., 2026) 为主，另引 Agarwal et al. 2024、DeepSeek-AI 2025b、LLM-Core Xiaomi 2026。MiniMax 的原创贡献在于**在 3T 级模型上把 28 个领域专家合并为单一模型、且做到「匹配或略超单个专家上限」的训练配方与算法/工程实现**。

**三支柱后训练架构（论文 §6）**：数据 / 算法 / 基建紧耦合——① **MSynth**（自动化 RL 任务合成）② **两阶段训练范式**（领域专家 RL + MOPD 合并）③ **Forge**（高效率、鲁棒的 RL 基础设施）。

**训练流程**：

- **预训练**：大规模多模态语料，**从零（from scratch）应用稀疏注意力，序列长度 24K**
- **Mid-training 三阶段**：前两阶段把上下文窗口依次扩到 **192K** 再到 **1M**，同时大规模引入精选 agentic 轨迹以平滑衔接预训练与后训练分布；第三阶段在轨迹主导的混合数据上做 **SFT**，为策略做冷启动
- **后训练 scale-out-then-scale-in**：先在多个集群上**并行训练 28 个领域专家 RL 模型**，再用 MOPD 合并为单一模型
- **稳定性**：全程**无 loss spike**，各阶段能力持续提升，**RL 阶段提升最显著且未见饱和**（论文以虚线箭头与阴影带投影「继续加大 RL 算力仍有收益」）

**28 个领域专家构成（§6.2 / Table 1）**：**28 条专家训练赛道、横跨 7+ 领域**，每条赛道都从**共享的 SFT 冷启动 checkpoint 独立训练**（因此新增领域或专项子任务可直接横向扩展）。主力为 Coding、Terminal Use and Agent；专项为 Computer Use、Design and Artifacts、Cybersecurity；科学与专业为 Science、Finance，以及法律、咨询、电路工程等其他专项。

**MOPD 基础配方（§6.3.1）**：

- 学生模型 **on-policy 采样轨迹**；对来自领域 \(d\) 的样本，由**对应领域专家 \(E_d\) 在完全相同的上下文**（含 prompt、此前模型输出、工具返回、环境观测）下**对同一批采样 token 打分**
- 以 **expert–student log-probability gap** 作为**稠密的 token 级信号**
- 目标函数：**最小化负 CISPO 目标**，把任务优势项替换为**裁剪后的蒸馏优势**；**单边上限**只限制过大的重要性权重，不设下裁剪界
- **关键效率洞察**：① **避免 expert rollout**（否则每个专家都要独立运营一套环境集群）② **避免物化/传输词表级专家分布** ③ **冻结的专家通过 batched prefill 对已完成的学生轨迹打分**——使专家能在学生自己走过的状态上改进学生，并在 token / 领域 / reasoning-effort 三个粒度上提供可度量的收敛信号

**稳定性：Muon 动量系数（§6.3.3，本论文最具原创性的算法发现）**：

- MOPD 面对的是**异步学生 rollout 产生的移动分布**（不同于固定离线数据集上的 SFT）；on-policy RL 更新选择性极强，许多参数矩阵与奇异方向几乎不含任务信号
- **发现**：Muon 默认动量系数 **β = 0.95 会造成严重的早期过冲并收敛到更差的平台**；**降到 β = 0.80 后快速恢复并达到显著更小的稳态 gap**；**继续降到 0.50 无额外收益**
- **机理**：β=0.95 过度压制各向同性采样方差，使归一化更新中沿中性方向的弱持续偏置凸显并被 Newton–Schulz 放大为相干参数漂移；较小动量虽增大瞬时方向噪声，但降低相邻归一化更新间的时间相关性，从而加大步间抵消、减小累积随机游走位移
- **定量验证**：β 由 0.95 降至 0.80，**预测**的 100 步纯噪声位移比为 **0.466×**，**实测**跨全部 **64 个 router 层**为 **0.464×**——预测与实测高度吻合

**分阶段视野扩展（§6.3.4，训练效率）**：在 DeepSWE v1.1、ProgramBench、AutomationBench 三个代表性 benchmark 上对比：

| 方案 | 效果 | 算力 |
|---|---|---|
| 分阶段扩展·首轮 prefix 阶段 | 已弥合到专家差距的**约 80% 或更多** | 仅需全长训练的**约 10%–15% GPU 小时** |
| 分阶段扩展·后续各轮 | 补齐尾部行为，**接近或略超领域专家上限** | **全长预算的 40% 以内** |
| 一开始就全长训练 | 提升慢得多，**在 DeepSWE v1.1 与 ProgramBench 上始终低于专家上限** | 消耗**分阶段方案的 2.5× 以上** |

> 结论：**分阶段视野扩展以不到 40% 的算力达到或略超专家上限，而全长训练花 2.5× 以上算力仍不达标**——这是 MOPD 在 3T 级模型上可行的关键工程前提。

**Forge 基建侧与 MOPD 相关的工程（§6.4）**：

1. **多专家时分复用**：单次 MOPD 实验可能**同时运行 40+ 个垂直领域专家模型**为学生轨迹打分；因各领域请求量高度倾斜，为每个专家独占实例会让大量加速器闲置，**只有跨专家共享同一实例池并时分复用才能打满单实例算力**
2. **Delta-Based Expert Hot-Switching（基于增量的专家热切换）**：领域专家均由**共享基座模型**微调而来、权重差异小；做法为**预计算权重 delta → 压缩 → 存入分布式池**，切换专家时实例经 **RDMA** 拉取压缩 delta 并**直接在加速器上解压**。实测**压缩后的权重 delta 仅占完整 checkpoint 的 1%–10%**，使存储池能常驻更多专家。配套调度：正常模式为逐实例 max-queue 调度 + 从 Checkpoint Service 并行分片加载；阻塞模式为抢占式切换到卡住队首轨迹的专家（Windowed FIFO / head-of-window）
3. **Checkpoint Service**：统一了**分层存储管理**（tiered shared filesystem / DRAM / 加速器 HBM）与**通用权重格式转换**到单一平面——trainer→rollout 权重同步、Prefill-Decode 实例热切换、MOPD 中的专家权重时分复用都依赖它

> 📌 **算力口径区分**：本文「RL rollout/评测占研发算力 30–40%」为官方博客口径（分母为研发总算力）；论文「RL 占预训练算力 21%」分母为预训练算力，两者不可互相换算。
> ⚠️ **权重状态未变**：本次调研**未获取 M4 权重发布状态的新信息**，本文「M4 权重待开放」的标注维持不变。

#### Benchmark（技术报告 Table 2，max effort；官方自报，部分取自 Vals AI）

| Benchmark | M4 | Kimi K3.1 Pro | DeepSeek V4.1 Flash | GLM-5.3 | Claude Fable 5.2 | Claude Opus 5.5 |
|-----------|-----|---------------|---------------------|---------|------------------|-----------------|
| FrontierCode-AA 2.0 | 33.0 | 25.5 | 28.2 | 21.6 | 48.8 | 46.9 |
| Terminal Bench 4.1 | 56.6 | 68.2 | 32.3 | 40.9 | 61.6 | 59.1 |
| SWE-Marathon v1.2 | 44.0 | 39.2 | 29.2 | 32.9 | 73.3 | 72.5 |
| Vibe Code Bench v1.1.1 | 76.4 | 71.5 | 74.6 | 66.3 | 83.5 | 78.5 |
| OSWorld v2.1 | 80.0 | 79.6 | 69.3 | — | — | — |
| Vals Index v2.2 | 61.7 | 60.9 | 59.7 | 58.4 | 70.1 | 68.7 |
| Finance Agent v2 | 66.7 | 61.5 | 62.9 | 65.0 | 69.5 | 67.9 |

- 官方对比表 30 项中 27 项领先所对比开源模型；独立评测：Vals Index 61.65%（45 模型中第 15、开源第 1，比 M3.1-Flash 高 9.9 分）、Agent Arena 1194 分（开源第一）
- **官方自认与前沿闭源模型在 coding 上仍有差距**：SWE-Marathon 44.0 vs Fable 5.2 73.3（差距最大项）；Terminal Bench 4.1 落后 Kimi K3.1 Pro（68.2）

#### 能力与成本归因

- **因果链**：HBM 容量约束 → MSA2 + MFlashKV 降低单 token KV 与 HBM 依赖 → 国产芯片高吞吐 → RL rollout/评测（占研发算力 30–40%）成本大降 → RL 规模化（28 领域）→ 专业知识与长程任务能力提升
- **长程工程代表案例**：24h 从空目录纯 Rust 写 12 万行代码构建桌面浏览器（含 3.2 万行 JS 引擎、零第三方依赖、Acid3 100/100、4000+ 轮工具调用）；"Code to Everything"——UE5 完整游戏、零件级 CAD（2800 实体机器狗）、纯代码渲染短片、百万级高斯泼溅网页
- **成本归因**：架构内禀降本为主（~2.4% 激活率、KV 降 4 倍、SSD 替代 HBM 存 KV、FP4 专家权重、国产芯片可用），官方明言"基于架构上的优势"定价；$0.80/$3.10 约为 Claude Opus 5.5（$4/$20）的 1/5
- **成本测算警示**：默认 max effort 不可关思考，官方报告三个 benchmark 上 max 档输出 token 为 low 档的 1.5–5.7 倍——须按 effort 档位 × 输出 token 量的任务总账测算，不能只看单价

#### 部署平台：平头哥真武 M890

M4 官方博客点名的部署平台之一（另一为华为 950DT）：真武 M890（144GB HBM，性能为上代 810E 的 3 倍）与下一代 V900（2027Q1 上市）。真武芯片与灵骏超节点实例规格见 [平头哥真武系列](../../alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md)，与昇腾 950 的横向对比见 [真武 vs 昇腾 950 竞争分析](../../alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)。

> 与 M4 的关联：M4 的 MSA2 + MFlashKV 降低单 token KV 与 HBM 依赖，与 M890 这类 HBM 容量受限芯片的约束匹配——这是官方宣称"充分利用国产芯片"的架构前提（见上节因果链）。

### MiniMax-M3.1-Flash

- **模型**：MiniMax-M3.1-Flash（百炼 ID `MiniMax/MiniMax-M3.1-Flash`）
- **时间**：2026-09-27 Flash Preview 上线 MiniMax Code 平台（IT之家/凤凰网转述）；2026-10-21 百炼 API 上架
- **定位**：面向复杂 Agentic 任务的高性能多模态模型，在复杂任务、软件开发和网络安全等场景中兼顾效果、推理速度与使用成本（百炼官方口径）
- **上下文**：1M tokens
- **多模态**：文本 / 图片 / 视频输入 → 文本输出
- **思考**：深度思考始终开启，五档思考深度；输出约 170 tokens/s
- **能力**：Function Calling、上下文缓存支持
- **定价（百炼北京，原价）**：输入 ¥1 / 输出 ¥4 / 缓存命中 ¥0.1（每百万 tokens）；限流 RPM 200 / TPM 10M；**新加坡节点未上架**（国际站定价页 MiniMax 区仅 M2.5，2026-11-11 核实）
- **使用限制**：不支持 stop 截断（传入不生效）、不支持 parallel_tool_calls 控制、tool_choice 仅支持 auto
- **MiniMax 官方平台价**：统一费率 $0.15 输入 / $0.60 输出 / 缓存命中 $0.015（每百万 tokens）[来源: minimax.io 官方博客摘要，the-decoder / aipricing.guru 2026-11-04 多源一致确证]（原“官方定价页 403 待核实”已解除）

### MiniMax-M3

> 📌 2026-12-03 起旗舰位由 M4 接替，本型号转为历史旗舰（仍可调用）。

- **模型**：MiniMax-M3
- **时间**：2026 年 6 月 1 日 [来源: ai-knowledge-by-qoder-ai-native-agent-20260601.md]
- **架构**：MoE + MSA（MiniMax Sparse Attention） [来源: minimaxi.com/blog/minimax-m3]
- **上下文**：1M tokens [来源: minimaxi.com/blog/minimax-m3]
- **多模态**：原生多模态（图片 + 视频输入 + Computer Use） [来源: minimaxi.com/blog/minimax-m3]
- **开源**：已开源权重，官方定位为"业内首款同时集齐百万上下文、前沿代码能力、原生多模态三合一的开源权重重大模型" [来源: 用户口述 + MiniMax 官方宣传图] ⚠️ 待官方验证
- **场景**：Agentic Coding、长程 Agent 任务、论文复现、CUDA 算子优化、自主训模型
- **特点**：
  1. **MSA 稀疏注意力**：100 万上下文下每 token 计算量仅为上代 1/20，Prefill 加速 9.7x，Decode 加速 15.6x，比 Flash-Sparse-Attention/flash-moba 快 4 倍以上 [来源: minimaxi.com/blog/minimax-m3]；技术原理详见 [MSA 论文解读](msa-sparse-attention.md)（arXiv:2606.13392）
  2. **前沿 Coding/Agent**：SWE-Bench Pro 59.0%（> GPT-5.5, > Gemini 3.1 Pro，低于 Opus 4.8 的 69.2% [来源：ai-native-expert 2026-06-02]）、Terminal-Bench 4.1 7.58%（官方 4.1 榜；发布时 TB 2.1 66.0% 为旧版口径，已停用）、MCP Atlas 74.2%、Claw-Eval 全模型 #1 [来源: minimaxi.com/blog/minimax-m3]
  3. **原生多模态**：OmniDocBench 超过 Gemini 3.1 Pro、SVG-Bench 超过 Opus 4.8 [来源: minimaxi.com/blog/minimax-m3]
  4. **长程自主能力**：自主运行 12h 复现 ICLR 获奖论文（18 次 commit + 23 张图表）、24h CUDA 算子优化（9.4x 加速）、12h 自主训模型（PostTrainBench 0.37） [来源: minimaxi.com/blog/minimax-m3]
  5. **定价（分两档）**：≤512K 输入 ¥4.2/M 输出 ¥16.8/M；512K–1M 输入 ¥8.4/M 输出 ¥33.6/M [来源: finance.sina.com.cn]
  6. **Token Plan**：Plus ¥49/月（6 亿 token）、Max ¥119/月（18 亿）、Ultra ¥469/月（55 亿），约 Claude 订阅 15 倍用量 [来源: minimaxi.com/blog/minimax-m3]
  7. **支持 thinking / non-thinking 两种模式**，共享定价 [来源: minimaxi.com/blog/minimax-m3]

### MiniMax-M2.7

- **模型**：MiniMax-M2.7
- **时间**：2026 年 3 月 18 日
- **尺寸**：MoE，总参 2300 亿 / 激活 100 亿（激活率 ~4.3%）
- **上下文**：100 万 tokens，最大输出 16,384 tokens
- **多模态输入**：文本 + 图片 + 音频
- **场景**：Agentic Coding、长上下文分析、专业办公、软件工程
- **特点**：
  1. **自我进化能力**：模型深度参与自身迭代，自主构建 Agent Harness、更新 Memory、驱动强化学习，100+ 轮自主迭代带来 30% 效果提升
  2. **Benchmark 追平 GPT-5.3-Codex**：SWE-Pro 56.22%、GDPval-AA ELO 1495（开源最高）
  3. **性价比极高**：$1 / $5 per 1M tokens，约为 Claude Opus 4.6 的 1/15

### MiniMax-M2

- **模型**：MiniMax-M2
- **时间**：2025 年下半年（2025.11）
- **尺寸**：MoE [⚠️ 待验证具体参数]
- **上下文**：100K+ tokens
- **场景**：Agent 与代码场景
- **特点**：强化工具调用能力，延续开源策略

### MiniMax-M1

- **模型**：MiniMax-M1
- **时间**：2025 年中
- **尺寸**：MoE [⚠️ 待验证具体参数]
- **上下文**：128K+ tokens
- **场景**：推理、开源部署
- **特点**：全球首个开源、大规模混合注意力（Hybrid Attention）推理模型，登顶 Artificial Analysis 开源榜单

## 核心能力与限制

### 核心能力

| 能力 | 说明 |
|------|------|
| **Agentic Coding（M4）** | 官方对比 30 项中 27 项领先开源阵营；完整数据见 M4 专章 Benchmark 节 |
| **长程自主运行（M4）** | 24h 系统级软件工程（纯 Rust 浏览器）、Code to Everything；案例见 M4 专章 |
| **MOPD 多专家合并（M4）** | 28 个领域专家 RL 后以 multi-teacher on-policy distillation 合并为单模型，接近或略超单个专家上限（机制见 M4 专章 MOPD 小节） |
| **Agentic Coding（M3，历史）** | SWE-Bench Pro 59.0%（> GPT-5.5, > Gemini 3.1 Pro）、Terminal-Bench 4.1 7.58%（官方 4.1 榜） [来源: minimaxi.com/blog/minimax-m3] |
| **Agentic Coding（M2.7）** | SWE-Pro 56.22%，追平 GPT-5.3-Codex；可完成端到端完整项目交付、Bug 定位 |
| **MSA 稀疏注意力（M3）** | 1M 上下文计算量降为上代 1/20，Prefill 9.7x / Decode 15.6x 加速 [来源: minimaxi.com/blog/minimax-m3] |
| **原生多模态（M3）** | 图片 + 视频输入 + Computer Use；OmniDocBench > Gemini 3.1 Pro [来源: minimaxi.com/blog/minimax-m3] |
| **长程自主运行（M3）** | 12h 论文复现、24h CUDA 优化（9.4x 加速）、PostTrainBench 0.37 [来源: minimaxi.com/blog/minimax-m3] |
| **MCP 工具调用（M3）** | MCP Atlas 74.2% [来源: minimaxi.com/blog/minimax-m3] |
| **自我进化** | 模型自主驱动自身训练迭代，100+ 轮迭代效果提升 30% |
| **长上下文** | 100 万 token 上下文，NIAH (1M) 准确率 96.8% |
| **ML 工程** | MLE Bench Lite 66.6% 得牌率，仅次于 Opus-4.6 和 GPT-5.4 |
| **Agent Teams** | 支持原生多智能体协作，稳定的角色身份锚定 |
| **专业办公** | Word/Excel/PPT 复杂编辑、金融年报分析、营收预测建模 |

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 开源版本 | M1/M2/M3 已开源，M2.7 闭源；**M4 权重待开放**（官方称安全评测后"未来几周内"，许可证未公布） | M3 官方确认为开源权重模型 [来源: 用户口述] ⚠️ 待官方验证 |
| 最大输出 | M2.7 为 16,384 tokens；M4 [⚠️ 待补充] | 型号级口径，不得互相套用 |
| 厂商背景 | MiniMax 非阿里云自研产品 | 主力模型经 MiniMax 开放平台调用（M2.5 已上架百炼北京节点，2026-09-02 核实；**M3.1-Flash 已于 2026-10-21 上架百炼**；M3 仍走 MiniMax 平台） |

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 复杂 Agentic 任务 / 网络安全 | M3.1-Flash | 百炼官方推荐场景；五档思考深度、约 170 tok/s、百炼 ¥1/¥4 |
| Agentic Coding（重度） | M4 | 官方对比 27/30 领先开源阵营；与闭源前沿仍有差距（见 M4 专章） |
| 长程自主任务 | M4 | 24h 系统级软件工程、Code to Everything（见 M4 专章） |
| 多模态 Agent（Computer Use） | M4 / M3 | M4 OSWorld v2.1 80.0；M3 原生图片/视频输入 + 桌面操作 |
| 整仓库代码审查 | M4 / M3.1-Flash | 1M token 上下文支持完整代码库分析 |
| 开源部署 / 研究 | M1 | Artificial Analysis 开源榜登顶；M4 权重待开放，开放后可选 |
| 工具调用 / Agent | M2 | 强化函数调用能力 |

### ❌ 不适用

| 场景 | 原因 |
|------|------|
| 超低延迟实时对话 | 非实时优化方向 |
| 纯中文日常闲聊 | 非核心优化场景 |

## 定价

| 模型 | 输入 | 输出 | 上下文分档 |
|------|------|------|------------|
| **MiniMax-M4**（官方平台海外） | $0.80/M tokens | $3.10/M tokens | —（全 1M 统一价；缓存读取 $0.05） |
| **MiniMax-M4**（国内 API） | ¥5/M tokens | ¥20/M tokens | —（缓存读取 ¥0.3） |
| **MiniMax-M3.1-Flash**（百炼北京） | ¥1/M tokens | ¥4/M tokens | —（缓存命中 ¥0.1；RPM 200 / TPM 10M） |
| **MiniMax-M3** | ¥4.2/M tokens | ¥16.8/M tokens | ≤512K |
| **MiniMax-M3** | ¥8.4/M tokens | ¥33.6/M tokens | 512K–1M |
| **MiniMax-M2.7** | $1.00/M tokens | $5.00/M tokens | — |
| Claude Opus 4.8 | $5.00/M tokens | $25.00/M tokens | — |
| GPT-5.5 | $7.50/M tokens | $22.50/M tokens | — |

> M4 缓存创建/存储费未公布；默认 max effort 不可关思考，任务总账须按 effort 档位 × 输出 token 量测算（见 M4 专章「成本测算警示」）。
> M3 按**单次请求的上下文长度**分档计价：请求上下文 ≤512K tokens 按低档价计，512K–1M 按高档价计（约 2 倍），并非两个价格并存。[来源: finance.sina.com.cn]
> M3 支持 thinking / non-thinking 两种模式，共享定价。[来源: minimaxi.com/blog/minimax-m3]
> M3（¥4.2）价格约为 Claude Opus 4.8（$5 ≈ ¥36）的 **约 1/8**，M2.7 时代相对 Opus 4.6 为 1/15。
> M3 国际定价：MiniMax 官方平台 M3-Priority 档 $0.45/$1.80（≤512K），512K–1M 区间 $0.90/$3.60 [来源: api.minimax.chat]；OpenRouter 标准 M3 $0.60/$2.40（2026-06-14 核实）[来源: openrouter.ai/minimax/minimax-m3]。

## 市场表现

> 公司财务、增长倍数与 M2 时代成本曲线统一收录于 [公司分析](general_intro.md)，本节仅保留模型侧市场反馈与生态洞察。

- 用户反馈（M3 时代，2026-06）：速度更快、上下文能力不错，但 Token 消耗更快、变相涨价 [来源: finance.sina.com.cn]——与 M4"默认 max effort、输出 token 膨胀"的成本测算警示同构（见 M4 专章），选型时须按任务总账而非单价测算

> 💡 **洞察**：OpenRouter 调用量排行的本质不是"谁最便宜"，而是"谁在开发者的默认工作流里"。Token 消耗量排行 ≠ 价格排行——驱动 token 量的是"工作流复杂度 × 用户基盘惯性 × 生态绑定"，不是单价。能承载复杂 Agent 管道的模型每次消耗巨大，总量反而更高。

<details>
<summary>历史快照：OpenRouter 排名与 M3 高调用量驱动因素（2026-06-11，已过时口径，仅供生态机制参考）</summary>

| 排名 | 模型 | 周 Token 量 | 增长 |
|------|------|-------------|------|
| #1 | DeepSeek V4 Flash | 4.07T | 41% |
| #2 | Hy3-preview | 3.3T | 12% |
| #3 | **MiniMax M3** | **2.89T** | **>999%** |

[来源: openrouter.ai/rankings, 2026-06-11]

**M3 高调用量的驱动因素**：

1. **"三合一"独占生态位**：1M 上下文 + 前沿编码（SWE-Bench Pro 59.0%）+ 原生多模态 + 开源权重，这个组合在开源模型里无竞品
2. **从 M2.5 继承的"默认前端模型"地位**：开发者的分层路由策略（80% 日常用 MiniMax，20% 深推用 Opus），成本下降 17x [来源: workos.com/blog/minimax-m25-most-popular-model-openrouter]
3. **MSA 稀疏注意力**：1M 上下文计算量仅为上代 1/20，实际推理成本远低于纸面价格
4. **OpenClaw 生态绑定**：M3 在 OpenClaw Agent 框架使用量 #1 [来源: openrouter.ai/collections/openclaw]
5. **Token Plan 消费级定价**：Plus ¥49/月 6 亿 token ≈ Claude 订阅 15 倍用量，包月用户天然多调用

</details>

## 参考资料

- [MiniMax M4 官方博客](https://www.minimaxi.com/blog/m4)（架构/MSA2/MFlashKV/RL/RSI/安全/定价/开源计划，2026-12-04 核实）
- [MiniMax-M4 论文：Scaling Model Intelligence Under Compute Constraints](https://arxiv.org/abs/2612.11484)（arXiv:2612.11484 v1，2026-12-07；MOPD 机制、Muon β 0.95→0.80、分阶段视野扩展、Forge 基建的一手来源，§6.2–§6.4）
- [Hugging Face 工程博客 — Cluster-Scale Agentic RL Systems and Algorithms Behind MiniMax M4](https://huggingface.co/blog/MiniMaxAI/forge-v2)（2026-12-04；⚠️ 本机抓取超时未直取，仅经搜索摘要与论文交叉）
- [平头哥真武系列（真武 M890 / V900）](../../alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md)（M890 部署平台规格权威源） · [真武 vs 昇腾 950 竞争分析](../../alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)
- [MiniMax M4 技术报告仓库](https://github.com/MiniMax-AI/MiniMax-M4)（权重待发布）
- [Atomic Chat：M4 规格/Benchmark/定价逐项核对](https://atomic.chat/blog/guides/minimax-m4)（2026-12-03 署名，技术报告 Table 2 转述）
- [MiniMax-M3.1-Flash 百炼模型页](https://help.aliyun.com/zh/model-studio/minimax-m3-1-flash)（定位/模态/定价/限流/使用限制，2026-11-03 核实）
- [MiniMax M3 官方博客](https://www.minimaxi.com/blog/minimax-m3)
- [MiniMax 投资者材料 PDF](https://ir-upload.realxen.net/iis/0100/uploads/iis/2026/11985588-0.PDF)
- [MiniMax 投资者材料 PDF](https://ir-upload.realxen.net/iis/0100/uploads/iis/2026/12116753-0.PDF)
- [MiniMax 开放平台](https://platform.minimaxi.com)
- Artificial Analysis 开源榜单
- [新浪科技：MiniMax 新模型报道](https://finance.sina.com.cn/tech/roll/2026-06-01/doc-inhzwyqq3940096.shtml)
- [OpenRouter 实时排名](https://openrouter.ai/rankings)
- [M3 OpenRouter 页面](https://openrouter.ai/minimax/minimax-m3)
- [WorkOS: M2.5 霸榜分析（分层路由策略）](https://workos.com/blog/minimax-m25-most-popular-model-openrouter)
- [OpenClaw 使用排名](https://openrouter.ai/collections/openclaw)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-18 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261218.md - 新增 MOPD（多教师在线策略蒸馏）机制小节（全称与引用归属、log-prob gap 信号、batched prefill 打分、Muon β 0.95→0.80 及 0.466×/0.464× 验证、分阶段视野扩展算力数据、Delta 热切换 1%–10%、40+ 专家时分复用、Checkpoint Service）；技术亮点第 4 条算力口径修正为「mid-training 20% / RL 21%（论文口径）」并保留官方博客 50% 路线图；核心能力表与参考资料同步。HF forge-v2 与 GitHub 仓库本机抓取超时未直取，已标注 |
| 2026-12-13 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261213.md - M4 技术亮点第 2 条补 MFlashKV 论文与独立文档交叉引用（机制与实测已另建 [MFlashKV](mflashkv.md) 收敛，本文不展开） |
| 2026-12-04 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261204.md - 新增 M4 专章并升 🚩 主推（12-03 API、权重待开放）；M3/M2.7 移入历史模型；路线图 M3 Pro 项改写为"已以 M4 名义发布"（命名对应为推断待确认）；最大输出限制改型号级口径；素材中「对阿里云售前的含义」节按内容归属红线未入库；同日补研新增 M890 部署平台小节，后按用户要求拆出独立建档 [国产 AI 芯片](../../alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md)，本文收敛为引用；按用户要求移除 M4 百炼上架评估标注（后续竞品模型不再评估百炼上架状态）；删除各型号小节冗余「公司」字段（厂商专档头部已标明）；市场表现节瘦身：公司级重复 bullet 删除（公司档已有）、M3 发布日股价迁移至公司档时间线、OpenRouter 旧快照折叠，保留用户反馈与生态洞察；同周口径修订（全库 TB 4.1 规则）：M3 三处 TB 2.1 发布时分数改引官方 4.1 榜值（上次修订漏改） |
| 2026-11-20 | 校验修复：清理限时促销/免费额度等营销性信息，定价保留官方标准列表价口径 |
| 2026-11-11 | 校验修复（knowledge-verification-2026-11-11）：M3.1-Flash 官方平台价经 minimax.io 博客摘要多源确证，解除“官方 403 待核实”并补缓存价；补“新加坡节点未上架”标注；M3 限时 7 天 5 折活动改历史口径；OpenRouter 临时5折当前状态标观察项；Changelog 折叠最早 1 条 |
| 2026-11-03 | 校验修复+补研（knowledge-verification-2026-11-03）：新增 M3.1-Flash 小节并转为已发布（09-27 Preview / 10-21 百炼 API，规格定价见正文）；M3 Pro / H3.1 保留路线图；厂商背景限制行同步 |
| 2026-09-02 | 校验修复（knowledge-verifier 2026-09-02 报告）：修正"非百炼"限制表述——M2.5 已上架百炼（北京节点）；H3 视频模型与 8 月动态已由同日合并写入 [公司分析](general_intro.md)，本文件不再重复 |
| 2026-09-02 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20260902.md - 新增路线图标注（M3.1 / M3 Pro 接近完成，2026-08-26 电话会口径 ⚠️ 待验证，未发布不列入主推表） |
| 2026-06-15 | M3 MSA 描述补充论文来源 arXiv:2606.13392，新增 [MSA 技术解读](msa-sparse-attention.md) 交叉链接 |
| 2026-06-14 | 新增 M3 国际定价信息：M3-Priority 永久5折价 $0.45/$1.80（MiniMax 官方平台）、OpenRouter 标准 M3 临时5折 $0.30/$1.20 |
| 2026-06-11 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20260611.md - M3 OpenRouter 排名 #3（2.89T/周，>999% 增长）、高调用量 5 大驱动因素、Token 消耗量驱动力洞察 |
| 2026-06-08 | 更新：M3 开源状态从"计划 10 天内开源"修正为"已确认开源权重" [来源: 用户口述 + MiniMax 官方宣传图] |
| 2026-06-04 | 主推模型表精简：仅保留 M3（旗舰）+ M2.7（次旗舰）为主推，M2/M1 移入历史模型标注 |
| 2026-06-01 | 合并：ai-knowledge-by-qoder-ai-native-agent-20260601.md - M3 从"即将"升级为正式发布，新增 M3 详细参数、Benchmark、定价、MSA 稀疏注意力、Token Plan、市场反应 |

<details>
<summary>历史早期记录（2026-05 建档阶段）</summary>

| 日期 | 变更内容 |
|------|----------|
| 2026-05-28 | 新建文档，首次提炼 M 系列模型系列信息 |

</details>