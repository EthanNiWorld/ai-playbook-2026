# 智谱 GLM 系列模型

> 最后更新: 2026-12-26
> 所属厂商: 智谱 AI（Zhipu AI）
> 产品类别: MaaS
> 状态: Published

**定位**: 智谱自研 GLM 系列大模型，清华 KEG 实验室背景，强调中国本土化、合规部署与 ARC（Agent/Reasoning/Coding）能力体系
**当前主推**: GLM-5.4（2026.11.23 向 GLM Coding Plan 全量开放，系列首个 Loop Transformer 旗舰，改造自 GLM-5 基座、中间 28 层循环 2 遍，旗舰首次原生视觉输入；Z.AI 已可按量调用，**权重已于 12-23 开源**（754B，MXFP8/BF16，GLM-5.4 License））+ GLM-5.3-Flash（2026.08.26 发布并开源，系列首个原生多模态；2026.09.18 推出同模型高速服务档 FlashX，最高 200 t/s）；垂类衍生 GLM-Legal（2026.10.12，基于 GLM-5.3-Flash 的法律 Agent 模型）；原主推 GLM-5.3 / GLM-5.2 已转为存量（见「GLM 系列迭代主线」）
**适用**: 企业合规部署、政企客户、本地化推理、中文编程、长程任务、1M 项目级上下文、泛Coding（视觉 Coding / 3D / CAD / 游戏，GLM-5.4 Coding Plan）、法律专业工作流（合同审查/证据分析/跨境合规）
**不适用**: GLM-5.3／5.2／5.1（存量）不接收图像；图像输入、文本输出改选 GLM-5.4 或 GLM-5.3-Flash。需要 Apache/MIT 类宽松开源协议无附加条款时，不选 GLM-5.4（其协议为 GLM-5.4 License，含 MaaS 安全审查条款），可选 GLM-5.3-Flash（MIT，原生多模态）或存量 GLM-5.3 / GLM-5.2（MIT，纯文本）。

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 | 推出时间 |
|------|------|--------|------|----------|
| 🚩 **GLM-5.4** | 最新旗舰（Loop Transformer / 泛Coding） | 1M | 改造自 GLM-5 基座（总参 754B，含 24 层视觉编码器），中间 28 层循环 2 遍；原生视频/图像/文本/文件输入；Terminal-Bench 4.1 44.24%（官方 4.1 榜）、AA 42；Z.AI 已可按量调用（$1.4/$4.4）；**权重 12-23 已开源**（MXFP8/BF16，GLM-5.4 License） | 2026.11.23 |
| **GLM-5.3-Flash** | 轻量多模态（在售） | 1M | 系列首个原生多模态，320B-A18B，稀疏+线性混合注意力，AA 57，MIT 开源，¥0.8/¥2.8 | 2026.08.26 |

> 📌 **路线图**：官方在 GLM-5.4 博客结尾明示「下一个模型规模显著更大，将承载 Loop 路线学到的一切」；10 月公开演讲口径为下一代参数量万亿以上、预训练数据扩到几个 T，并集成部分 RSI（递归自我改进）能力组件，完整 RSI 指向更后代际 [⚠️ 待验证——官方未给出时间表]

> 📌 **存量模型**：GLM-5.3（2026.08.14，同基座后训练 Scaling，API 在售 / 权重 08-28 已开源）、GLM-5.2（2026.06，Solid 1M 长程任务，MIT 开源）已退出主推表，存量信息见下方「GLM 系列迭代主线」；GLM-5.1（2026.04.07，200K，8 小时级长程任务，SWE-Bench Pro 58.4，MIT 开源，华为昇腾训练）、GLM-5（2026.02.11，128K+，SWE-bench Verified 开源 SOTA）已被 GLM-5.2/5.3 取代，不建议新项目选用；GLM-4 / GLM-4.5 / GLM-4.6 / GLM-4.7 详见下方各小节。

> 📌 **服务档**：GLM-5.3-FlashX（2026.09.18）为同一 GLM-5.3-Flash 模型的高速服务档（扩容推理集群 + 调优推理栈，最高 200 t/s，¥2/¥7），非新模型，详见下方小节。
> 📌 **垂类衍生**：GLM-Legal（2026.10.12）为基于 GLM-5.3-Flash 的法律垂类 Agent 模型（领域中期训练 + 数万法律任务环境 RL），原 Beta 申请制、现定价已公开（2026-11-11），不是通用主推模型，详见下方小节。

### GLM-5.4

- **模型**：GLM-5.4
- **时间**：2026 年 11 月 23 日向 GLM Coding Plan 全量开放（官方研究页列表标注 11-22）[来源: zhipuai.cn/zh/research/164]
- **定位**：「泛Coding」开启者——代码成为完成更广泛任务的基础能力（视频 / 游戏 / 3D 建模 / 机械设计）；智谱**首个 Loop Transformer 旗舰**
- **架构**：**改造自已训好的 GLM-5 基座**（78 层 MoE，744B 总参 / 约 40B 激活，256 选 8 + 1 共享专家），输入端外挂 24 层视觉编码器，总参约 750B；第 27-54 层（28 层）作为循环块**跑 2 遍**，前 26 层为 prelude、后 24 层为 coda；每 token 层计算 78 → 106 次（+36%），权重体积基本不变 [来源: 官方博客 + 第三方技术解读]
- **为什么不从头预训练**：官方明言「权重共享虽提高参数效率，但同等预训练算力下效果仍不如不共享权重的模型」，因此在已完成预训练的基座上继续训练改造，以较小算力换智能上限；改造前在 1B / 4B / 30B / 750B 四个规模逐级验证
- **三项工程改动**：
  1. **门控渐进更新**：直接用每轮输出覆盖隐状态会使激活范数随轮数膨胀、coda 层收到偏离原分布的表示；为每轮设独立的逐 token 门控，按比例将该轮候选变化写回残差流。训练后自然分工：第 1 轮小门值保守写回建立全局上下文，第 2 轮放开门控精炼；难预测 token 首轮写入更多
  2. **KV Cache 全局共享 + 滑窗独立**：第 2 轮复用第 1 轮选出的稀疏 KV，仅为最近窗口保留第 2 轮新 KV；多一轮循环只多一个窗口的 KV 而非一整份全上下文 cache，1M 上下文下部署成本增幅可控
  3. **复用稀疏注意力索引**：第 2 轮直接复用第 1 轮索引器生成的索引，不增加索引器开销，实验显示与每轮重算几乎相当
- **Loop 消融（30B 同参数量，官方唯一公开定量证据）**：总训练算力 +约 10%、200K 长文本 SFT、开启 thinking——AIME25 19.17 → 30.42、GPQA Diamond 47.58 → 56.26、AA-LCR 40.33 → 47.67、MMLU-Pro 71.65 → 75.05、IFBench 50.20 → 53.47；思维链平均缩短 10%-14%。两点发现：推理链越长 Loop 收益越大；部分推理从 token 流转移到循环深度中。**口径限制**：固定的是参数量而非算力，不能据此回答「同等算力下谁更划算」
- **官方承认的开放问题**：如何实现自适应计算（不同难度 token 分配不同计算量）；循环轮数与模型规模继续增加后收益如何变化。模型易进入「雷霆大思考」模式（官方称这种长时间思考可持续提升效果）
- **模态**：原生多模态输入——**视频、图像、文本、文件**（官方模型文档 2026-12-02 API 上线口径）；输出仅文本。此前视觉仅在 GLM-5.3-Flash
- **上下文**：1M；最大输出 128K（官方模型文档口径，解除待确认）
- **速度**：非高峰最高 200 token/s，高峰 70-80 token/s（官方口径；靠 KV 按距离拆分、索引复用与算子融合压缩循环开销）
- **可用性**：GLM Coding Plan 全量开放（V2 / V3 / 团队版额度提升至 1.5 倍）；同步上线 ZCode、Trae、WorkBuddy、Qoder 等编码平台；**API 2026-12-02 上线**（支持 OpenAI Chat Completion / Response 与 Anthropic Message 协议，默认保留式思考 `thinking.clear_thinking=false`）；**Z.AI 已可按量调用**；**权重 2026-12-23 开源**（ModelScope 仓库创建于 12-22）
- **定价**：**$1.4 输入 / $0.26 缓存命中 / $4.4 输出**（每 1M tokens，Z.AI 定价页 Latest Models 首行，2026-12-25 复核；与 GLM-5.3 同价；开源后价格未变）
- **基准**：官方未发布完整基准表（开源 README 仅技术概览与部署说明，无 benchmark 表）；Terminal-Bench 4.1 **44.24%**（官方 tbench 4.1 榜，Claude Code·max harness，榜内第 31；benchlm 镜像 2026-12-06 快照）；AA Intelligence Index **37**（2026-12-25 快照，max；旧 v5.0.1 口径 42，2026-12-08 live，跨版本不可比）；社区评测为 UGC 口径，不作独立评测采信
- **独创性分级**：Loop Transformer 本身为 📋 跟进对齐（学术 2018 Universal Transformer 起源，2025 年 Huginn / Ouro 规模化，2026-11 Inkling 2 Mini 同期工程化）；GLM-5.4 的 🔧 组合创新三点：①首次在数百 B 已训基座上改造而非从头预训练；②在 1M 稀疏注意力基座上做 KV「远共享 + 近重算」；③Loop 与视觉编码器同时落地。未发现 🌟 首创级技术点
- **论文溯源**（详见 [Loop Transformer 与隐式推理](../ai-general-notes/loop-transformer-latent-reasoning.md)）：原创研究为 Universal Transformer（Dehghani et al.，ICLR 2019）、Huginn（Geiping et al., arXiv:2502.05171，v1 2025-02-07）、Ouro / LoopLM（Zhu et al., arXiv:2510.25741，v1 2025-10-29）；GLM-5.4 为工程实现
- **短板**：开源协议不再是 MIT（GLM-5.4 License，见下）；官方未发布完整基准表；每 token 延迟随循环轮数线性上升；loop 收益集中在推理型任务，知识型提升有限；Loop 固定 2 轮、不做早退
- **开源与许可（2026-12-23）**：
  - **权重**：Hugging Face `zai-org/GLM-5.4` / ModelScope `ZhipuAI/GLM-5.4`（**MXFP8**，仓库约 780 GB，config `quant_method=mxfp8`、`weight_block_size=[1,32]`）与 `ZhipuAI/GLM-5.4-BF16`（BF16，约 1.5 TB，媒体口径）；总参 **754B**（IT之家口径；官方博客口径“750B 规模”）
  - **配置口径**（仓库 `config.json`）：`GlmLoopForConditionalGeneration` / `model_type=glm_loop`；78 层、hidden 6144、256 路由专家 top-8 + 1 共享、首 3 层 dense；vocab 154880；max_position 1,048,576；`loop_prelude_layers=26` / `loop_layers=28` / `loop_cycles=2` / `loop_coda_layers=24`；`loop_swa_window=128`、`index_topk=2048`；视觉编码器 24 层、hidden 1024、448 px、patch 14。与发布期第三方解读的层布局一致，正式确认视频/图像 token id
  - **许可证**：**GLM-5.4 License**（Z.AI 自定义，非 MIT）：允许使用/复制/修改/分发/再许可/销售与微调部署，需保留版权声明；附加条款——若被许可方或关联方运营 MaaS 业务且任意连续 12 个月累计总收入超过 **10 亿美元**，商业使用前需通过 Z.AI 安全审查（与 5.3/5.2/5.1 的 MIT 不同，是本系列首次引入的附加条件）
  - **部署框架**：SGLang、vLLM、TokenSpeed、Transformers（`glm_loop`）
  - **口径提醒**：智谱研究页（research/164）仍保留发布时“计划以负责任的方式开源”的措辞，未另发开源博客；集采与自部署以仓库 LICENSE 与 model card 为准

#### GLM 系列迭代主线（2026-02 → 2026-11）

| 代际 | 基座 | 变化类型 | 核心杠杆 |
|------|------|----------|----------|
| GLM-5（2026.02） | 新基座 744B MoE | 预训练 + 架构 | ARC 体系；集成 DeepSeek Sparse Attention |
| GLM-5.1 → 5.2 → 5.3（2026.04 → 08） | 同基座 | 纯后训练 Scaling | 对齐 → 长程 RL → 任务环境规模化 + 自动环境合成 |
| GLM-5.3-Flash / FlashX（2026.08 → 09） | 新基座 320B-A18B | 新架构 + 服务档 | 混合注意力压推理成本；速度做成 SKU |
| GLM-Legal（2026.10） | Flash 底座 | 垂类中期训练 + RL | 小底座 + 领域任务环境 |
| GLM-5.4（2026.11） | GLM-5 基座 + 改造 | **前向结构变化** | Loop 深度 Scaling；旗舰原生视觉 |

三条主线：**A 基座复用 × 后训练 Scaling**（5 → 5.3 四代不换基座）；**B 成本结构 × 速度分层**（Flash 系）；**C 深度 Scaling**（5.4，参数量不扩张、用循环深度换智能上限）。官方口径：「不是在扩展深度与扩展模型大小之间二选一，而是两者并进」。

存量型号存档（2026-12-25 自主推表迁移；非主推型号不再维护定价与 benchmark 小节）：

| 存量型号 | 定位 | 推出时间 | 备注 |
|------|------|------|------|
| **GLM-5.3** | API 在售旗舰（同基座后训练 Scaling） | 2026.08.14 | 与 GLM-5.2 同基座（~743B MoE）；始终思考模式（low/high/max）；API 08-19 上线、权重 08-28 已开源 |
| **GLM-5.2** | 长程任务旗舰（存量） | 2026.06 | Solid 1M 无损上下文；MIT 开源 |

### GLM-5.3

- **模型**：GLM-5.3
- **时间**：2026 年 8 月 14 日 [来源: zhipuai.cn/zh/research/162]
- **架构**：总参数 ~743B MoE，与 GLM-5.2 共享同一基座（GLM-5/5.1/5.2/5.3 四代同基座）
- **上下文**：1M tokens，最大输出 128K
- **思考模式**：始终启用思考（不支持禁用），支持 low / high / max 三级
- **可用性**：API 已于 2026-08-19 上线；Coding Plan 已全量上线 GLM-5.3
- **开源**：已于 2026-08-28 开放权重（发布两周后兑现承诺），解除待验证
- **核心理念**："基座模型没变，但通过极致的后训练 Scaling 大大提高了模型的智能上界" [来源: docs.bigmodel.cn]
- **生产推理栈**：SGLang 基座自研引擎 + EPD 分离 + DeepEP（EP 通信）+ [Mooncake Transfer](../ai-general-notes/inference-serving-stack/Mooncake.md)（KV cache 跨节点传输）+ 10 万张国产芯片。2026-09 智谱 RSI 长文披露工程细节：DeepEP v2.1 的 intranode_dispatch/intranode_combine 两处 C++ 调用未显式释放 GIL，阻塞同进程内 Mooncake Transfer 的 Python 线程，KV Transfer 与后续计算的 overlap 被压缩；释放 GIL 后 Prefill+KV Transfer 吞吐大幅提升（10 万卡集群端到端 3 倍优化的一部分）。SGLang 基座与 EPD 分离的官方口径详见 GLM-5.3-Flash 小节 [来源: InfoQ 2026-09-18 智谱 RSI 长文]

#### 后训练 Scaling 技术路线

- **任务环境规模化**：从编程题扩展到接近真实专家工作的完整流程（如 ML infra 优化任务：模型独立发现瓶颈→实施优化→验证结果）
- **自动化环境合成流水线**：研究 Agent 从真实工作收集模式 → 转化为长程任务环境 → 评审 Agent 验证可解性 → 验证器自动生成 RL 奖励信号
- **SAO + 上下文压缩**：延续 GLM-5.2 引入的策略，使能力增益在长程任务中持续体现
- **IndexShare + Slime 框架**：支撑同一基座上的高效 RL 推进

> **Why 同基座路线值得关注**：GLM-5/5.1/5.2/5.3 四代共享同一基座、每次升级仅改后训练——5.2→5.3 单代终端任务能力出现大幅跃升，大于多数厂商跨代提升，证明后训练 Scaling 远未见顶。

### GLM-5.3-Flash

- **模型**：GLM-5.3-Flash
- **时间**：2026 年 8 月 26 日，发布并同步开源 [来源: 科创板日报 cls.cn/detail/2465814]
- **定位**：GLM-5 系列首个**原生多模态**模型（输入：文本/图像/视频/文件；输出：仅文本）[来源: docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash]
- **"原生多模态"定义**：①单模型端到端处理多模态输入，无需外挂视觉编码器或独立 VLM 产品线（GLM-5.3/5.2 看图需走 GLM-5V-Turbo/GLM-4.6V 独立产品线，官方 API 文档将 Flash 归入 vlm 目录）；②预训练阶段即混入 30T token 多模态语料从头训练，非文本基座后补视觉对齐（LLaVA 式）；③视觉能力内生于 Agent 循环——官方称模型可"自主判断何时需要'观察'，并利用视觉反馈指导下一步行动"（Visual Coding / BUA/CUA）。注意输出仅文本，即"原生多模态理解 + 文本输出"
- **与 GLM-5.3/5.2 的关系**：**并非同基座轻量版**——同基座的是 5.3/5.2（GLM-5/5.1/5.2/5.3 四代 ~743B 纯文本基座，仅改后训练）；Flash 是全新架构（320B-A18B、45 层 vs 92 层、稀疏+线性混合注意力），从多模态语料从头预训练，官方对标参数量级是 GLM-4.5（355B vs. 320B）而非 5.3 的缩水版。Ox-Alpha 盲测期分词器与 GLM-5.3 指纹一致仅说明同源分词器，不代表同基座 [来源: zhipuai.cn/zh/research/163]
- **架构**：总参数 320B、激活 18B（MoE，激活比 5.6%）、45 层（较 GLM-5.3 的 92 层近减半）；30T token 多模态语料预训练 [来源: zhipuai.cn/zh/research/163]
- **上下文**：1M / 最大输出 128K；thinking 仅支持 enabled（不可关闭）
- **注意力机制**：官方称**首个采用稀疏注意力与线性注意力混合架构的开源前沿模型**；较 GLM-5.3 注意力计算量降 3.01 倍、KV 缓存降 4.44 倍（按每 Head 每层归一化口径）；引入 IndexPool（索引器缓存向量加权池化，降低 1M 上下文下索引器时延/内存）与 mHC（流形约束超连接，提升 Scaling 能力）。官方自认短板：KV 缓存仍略高于 Kimi-K3 与 DeepSeek-V4-Flash [来源: 官方博客]
- **能力**：AA Intelligence Index **57**（同规模开源模型中位 29）；官方称与 Claude Opus 4.8 持平、高于上一代 GLM-5.2 与 DeepSeek V4 Pro；Z.ai Code Bench 编程与 Opus 4.8 相当为官方自报口径，独立锚点应看 AA 分数 [来源: artificialanalysis.ai + 科创板日报]
- **定价**：每百万 token 输入 ¥0.8 / 输出 ¥2.8 / 缓存命中 ¥0.23（bigmodel 列表价，定价页无“限时折扣”标签，2026-11-11 核实，以 bigmodel ¥ 价为口径）；官方宣称"GLM-5.3 的 1/10、Opus 4.8 的 1/40"（1/40 为官方混合口径营销数，按 AA 收录国际价 $0.15/$0.50 对 Opus $5/$25 逐项计算为输入 ~33 倍、输出 ~50 倍差）[来源: 科创板日报 + AA + 官方博客]
- **开源**：MIT 许可证，Hugging Face zai-org/GLM-5.3-Flash 与 -BF16 双仓库（HF 页面未直接核验，MIT 以 AA + 官方博客双源佐证）
- **营销打法**：发布前以匿名模型 **Ox-Alpha**（8/20 上线 OpenRouter，首日登顶创单日纪录、终结 DeepSeek 在 OpenCode 56 天霸榜、单日 62T tokens）在 OpenCode/OpenRouter 盲测；独立研究员经分词器指纹分析（25 组提示词与 GLM-5.3 计数完全一致、11 项探针全匹配）提前指向智谱，后被官方证实 [来源: 科创板日报]
- **算力与推理**：测试期与上线后流量由 **10 万张国产芯片**承载（自研高带宽互联；科创板日报援引相关人士称或为华为/海光/摩尔线程，未获官方确认）；SGLang 基座自研推理引擎 + EPD 分离 + W8A8/INT8/FP8/BF16 混合量化 + ReplaySSM + Layer Split，端到端较基线提升 3 倍，官方称单 token 成本已达主流 NVIDIA GPU 相当水平 [来源: 官方博客 + 科创板日报]
- **生态**：接入 ZCode、GLM Coding Plan（额度较 GLM-5.3 翻 3 倍）；AA 收录 15 家 API 供应商转售 [来源: 官方文档 + AA]
- **短板（官方自认 + AA 实测）**：输出速度 41.7 t/s（同类中位 65，"Flash"指低成本而非快——混合注意力优化的是服务端显存/长上下文成本，解码速度另受国产芯片带宽制约）；TTFT 1.66s 尚可；冗长（AA 全程生成 150M tokens vs 中位 110M，部分抵消单价优势）；thinking 不可关闭（简单任务无法省思考开销）；AA Cost 维度仅 2/4 档（"reasonably priced"，卖点在单位智能价格而非绝对低价）[来源: AA]
- **成本三层归因（Why 定价能做到这么低）**：
  1. **架构层**：18B 激活 + 45 层 + 混合注意力（线性注意力管局部依赖、稀疏索引器管全局召回）直接攻击推理成本两大头（注意力 FLOPs 与 KV 缓存搬运）；本质是用训练算力换推理成本（30T 语料从头训练由规模化服务量摊销）；多模态原生单模型省掉 LLM+VLM 双栈服务成本
  2. **基础设施层**：国产芯片 + 软硬协同（以算力换带宽、以通信换显存应对国产芯片内存带宽瓶颈），绕开 NVIDIA 供货溢价
  3. **商业层**：MIT 开源使 API 定价受自部署套利约束、更贴近真实成本线而非纯补贴；Coding Plan 绑定 + 开源生态锁定转化习惯份额。详见 [开源权重下的 API 定价下限](../ai-general-notes/open-weights-api-pricing-floor.md)

### GLM-5.3-FlashX

- **模型**：GLM-5.3-FlashX（官方模型代码 `glm-5.3-flashx`，与 `glm-5.3-flash` 同页共存）
- **时间**：2026 年 9 月 18 日发布，API 同步全面开放 [来源: docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash + stcn.com/article/detail/4190668.html]
- **定位**：**不是新模型**，而是同一 GLM-5.3-Flash（320B-A18B、45 层、稀疏+线性混合注意力、1M 上下文、原生多模态全部不变）跑在**扩容后推理集群 + 进一步调优的推理栈**上的高速服务档；第三方复核（MyClaw）称其为 "speed-oriented twin... not a separate flagship"。官方原话："为满足快速增长的需求，我们持续加大 Infra 投入与推理优化。现推出 GLM-5.3-FlashX，推理速度达 200 tokens/s"；证券时报（引官方）：10 万张国产芯片推理集群"上线即被用户用满"，此次"再次扩大算力规模"
- **速度口径**：官方最高 200 tokens/s、较 Flash 提升 5 倍；独立锚点为 AA 实测 Flash 输出 41.7 t/s（200/41.7≈4.8，与官方口径自洽）。注意 200 为"最高可达"峰值 vs AA 均值口径，第三方用户实测 Flash 速度散布 40~100 t/s，真实体感提升更可能 2~4 倍
- **为什么能快（机制）**：①Flash 架构本身"为快而生"（18B 激活、45 层、混合注意力，单 token 计算量在对比基线中最低），AA 仅 41.7 t/s 的瓶颈在服务端不在模型端——官方自认国产芯片"主要瓶颈在于内存容量与带宽"，"Flash"指低成本而非快；②decode 是 memory-bandwidth-bound 负载，集群扩容使单卡 batch 可下调、每请求分到更多带宽份额，是"买速度"最直接的物理路径；③推理栈底座已含 SGLang 基座自研引擎 + 生产级 EPD 分离（Encode/Prefill/Decode 三池独立扩缩容，扩容可精准砸在 decode 池）+ 混合量化 + ReplaySSM + Layer Split。**反推**：定价 2.5 倍 < 速度 5 倍——若纯靠砍 batch 换速度，单 token 成本会同比例上升、5 倍速度需约 5 倍硬件才打平；售价仅涨 2.5 倍仍维持盈利叙事，说明叠加了真实服务端效率优化（官方未披露明细，属合理推断）
- **定价**：输入 ¥2 / 输出 ¥7 / 缓存命中 ¥0.57，恰为 Flash（¥0.8/¥2.8/¥0.23）的 2.5 倍 [来源: docs.bigmodel.cn/cn/guide/start/pricing]
- **经济账**：同等任务耗时 ÷5、token 花费 ×2.5——延迟敏感场景（Coding Agent / 交互产品）等待时间本身是人力成本，总拥有成本可能反降；批处理场景继续用 Flash。行业参照：DeepSeek-V4-Flash 靠共训投机草稿模型 DSpark 达 122.7 t/s，是"便宜且快"的另一技术路线；智谱 MTP 层具备投机解码选项（GLM-5.2 曾披露接受长度 +20%），FlashX 是否叠加未披露
- **为什么分档而不直接提速 Flash（Why）**：低价档（¥0.8/¥2.8）的经济学依赖超大 batch 摊薄带宽成本，统一提速即毁掉 Flash 成本结构；用户支付意愿分层（Agent 交互对延迟极敏感 vs 批处理只看单价），分档让需求各自出清；供给紧张（10 万卡上线即被用满）下 FlashX 本质是"多付 2.5 倍买 5 倍速度"的用户自选择排序
- **行业信号（证券时报定性，第三方视角）**：标志国产大模型竞争逻辑从"拼模型能力上限"切换到"同等智能水平下拼推理效率与用户体验"——8/26 Flash 做的是"单位智能价格"，9/18 FlashX 做的是"单位智能×时间价格"，速度从配置参数变成商品 SKU。前提条件：模型架构留有巨大速度余量 + EPD 分离式 serving 让"加卡换速度"可精细化操作
- **不确定性**：AA 尚未收录 FlashX 独立实测（发布仅 3 天时）；serving 栈具体改动（batch 策略/投机解码/量化档位）官方未披露；芯片供应商（华为/海光/摩尔线程）仍无官方确认，媒体"华为算力协同"说属推测

### GLM-Legal

- **模型**：GLM-Legal
- **时间**：2026 年 10 月 12 日官方博客发布，10-13 国内媒体跟进，10-17 Vals AI 放榜后集中曝光 [来源: z.ai/blog/glm-legal（JS 渲染，WebFetch 未获正文，细节经量子位一手实测评述与 OSCHINA 转述交叉验证）]
- **定位**：智谱首个**自有品牌、Agent 形态**的法律垂类模型，基于 GLM-5.3-Flash 做领域中期训练 + 数万法律任务环境 RL，不是从头训练的旗舰
- **历史沿革**：不是智谱首次涉足法律——2023 年已与幂律智能基于 ChatGLM-130B 联合研发千亿参数法律垂类模型 PowerLawGLM，且为幂律智能老股东（参与其近 8000 万元 Pre-B 轮）。准确表述是「首个自有品牌法律垂类模型」，而非「首款法律模型」
- **底座**：GLM-5.3-Flash（320B-A18B、45 层、稀疏+线性混合注意力、1M 上下文、原生多模态、MIT）；GLM-Legal 自身参数量官方未单独公布，按中期训练定义与底座一致
- **训练路径**：①法律语料领域中期训练（注入法律概念、法条、分析方法）→ ②数万法律任务环境 RL（练「读材料→做分析→推进任务→交付成果」）→ ③**模型与 Agent Harness 协同迭代**（改进材料组织、工具连接、反馈流程）
- **基准**（Vals AI 口径，2026-10-17）：Harvey LAB 全通过率 **19.2%**（较自家基座 GLM-5.3-Flash 高 12.5 个百分点；开放权重第一、总榜第六，约 $0.15/任务）；LegalBench 准确率 **86.23%**（开放权重第一）
- **⚠️ 口径不可比**：Artificial Analysis 的 Harvey LAB-AA v1.1（120 私有任务 + 幻觉门控 + Stirrup harness）榜首仅 13.1%，与 Vals 的 19.2% 因数据集版本、harness、评分机制不同而不可直接比较
- **成本/时间**：成绩相近下比 Gemini 4 Argon 慢近 30 分钟，但对方每项测试成本约为其 70 倍（评测账单口径，混合 token 单价与任务效率，不可解读为单价差）
- **能力增量（此前做不到）**：①端到端交付物——给需求 + 客户材料直接产出可审阅的审查意见/修改方案，并与合同现有条款逐条对应（对比演示：终止通知 60→30 天、90 天过渡支持、成果交回范围）；②证据串联——从散落报告/文档/聊天记录中发现「对外 60% vs 内部 41%」的矛盾并回溯更早的风险警告；③跨境合规行动清单——新马印尼上线的隐私合规拆成可执行步骤
- **形态**：此前为 Beta 申请制（律所/法律科技公司/企业法务/独立执业）、无公开 API 价格表；**2026-11-11 核实 bigmodel 定价页已公开列出 `glm-5.3-flashx-legal`（¥2/¥7/缓存 ¥0.57，与 FlashX 同价）**——“无公开价格表”表述已过期，接入是否仍限 Beta 申请以官方为准；计划接入 AutoClaw（智谱 2026-03 上线的通用 AI Agent，本地版 OpenClaw 客户端，别名「澳龙」）。注：AutoClaw 博客 2026-10-02 已发 GLM-Legal 实测文，早于官宣，说明先灰度接触后正式发布
- **独创性**：🔧 组合创新——垂类中期训练 + 任务环境 RL 路线已被 Harvey Tenet（2026-08，Kimi K3 底座）验证；智谱差异在「底座选小而强（320B 而非 743B 旗舰）」+「模型与 harness 联合迭代」。未发现 🌟 首创级技术点
- **短板**：19.2% 全通过率意味着约 80% 任务未全部达标（定位「实习律师」而非合伙人）；比 Gemini 慢近 30 分钟，并购交割/庭审准备等时间敏感场景是硬伤；定价已公开（2026-11-11）但 SLA、规模并发验证仍缺；多法域跨境责任边界未定义
- **Why 用轻量底座做垂类**：法律任务的价值在「交付物是否可用」而非通用知识广度；320B-A18B 的单 token 成本结构使每任务约 $0.15 成为可能，垂类后训练又把专业任务通过率拉到超过自家 743B 通用旗舰——这是「成本结构 × 后训练杠杆」的组合，而非单纯堆规模

### GLM-5.2

- **模型**：glm-5.2
- **时间**：2026 年 6 月（6.13 宣布全面开放，6.16 上线 OpenRouter）
- **架构**：744B 总参数 MoE，256 experts，每 token 激活 8 个（有效计算约 40B），与 GLM-5/5.1 同架构
- **许可证**：MIT（权重完全开放，可商用，HuggingFace: zai-org/GLM-5.2）
- **上下文**：Solid 1M 无损上下文——官方强调非单纯扩窗，花数月扩展 1M Coding Agent 训练环境（大规模实现/自动化研究/性能优化），实测长上下文表现有时超过 Opus
- **场景**：长程任务（Long Horizon Task）、项目级 Coding、大型重构工程、知识工作者长链路任务
- **特点**：
  1. **长程任务路线**：官方 demo 单次长程任务处理 88 万+ tokens 交付多端应用（长程 RL 路线沿袭至 GLM-5.3 / 5.4）
  2. **Infra 协同设计**：IndexShare（每 4 层稀疏注意力复用同一 indexer，1M 下单 token FLOPs 降 2.9 倍）；MTP 层优化使投机解码接受长度最多提升 20%；Day 0 适配华为昇腾/平头哥/摩尔线程/寒武纪等国产算力平台
  3. **effort level（思考档位）**：可在能力/速度/成本间平衡
  4. **RL 训练路线切换**：长程 Agentic RL 阶段从 GRPO 切换回 critic-based PPO（自研 Slime 框架支撑），详见 [RL 算法选型](../ai-general-notes/rl-algorithm-selection-grpo-vs-ppo.md)

### GLM-5.1

- **模型**：glm-5.1
- **时间**：2026 年 4 月 7 日（正式公告），3 月 27 日面向 Coding Plan 用户开放
- **架构**：MoE（Mixture-of-Experts），总参数 744B，256 experts，每 token 激活 8 experts（约 40-44B 激活参数）
- **训练数据**：28.5T tokens
- **训练硬件**：100,000 块华为昇腾 Ascend 910B（完全无 NVIDIA GPU）
- **许可证**：MIT（开源权重，可商用）
- **上下文**：200K tokens，最大输出 128K tokens（约 131,072）
- **模态**：纯文本输入/输出（不支持图像/视频/音频）
- **场景**：Agentic Engineering（工程代理）、长程 Coding Agent、Autonomous Agent
- **特点**：
  1. **8 小时级长程任务**：全球唯一达到 8 小时级持续工作的开源模型，可在单次任务中完成规划、执行、测试、修复、交付完整闭环。技术原理：Progressive Alignment（渐进对齐）纯后训练优化 + 阶梯型策略切换能力（在优化路径碰壁时主动识别瓶颈、切换到结构性不同的方案）。详见 [长程任务](../ai-general-notes/long-horizon-task.md)
  2. **SWE-Bench Pro**：发布时全球第一，超越 GPT-5.4、Claude Opus 4.6 和 Gemini 3.1 Pro（后被 Claude Opus 4.8 超越）
  3. **工程交付能力**：8 小时从零构建 Linux 桌面系统（1200+ 步骤），655 轮迭代将向量数据库 QPS 提升 6.9 倍，KernelBench Level 3 优化 3.6 倍几何平均加速比
  4. **与 GLM-5 关系**：同架构，纯后训练优化（progressive alignment）

> 📌 **定价与对比**：GLM-5.1 已非主推，其分段定价（中国站 0-32K / 32K+、国际站渠道差）与 2026-06 同期旗舰对比（Opus 4.8 / GPT-5.5 / Qwen3.7-Max）已随各模型迭代而过时，不再维护；存量核算请查 [智谱定价页](https://bigmodel.cn/pricing)。

### GLM-5

- **模型**：glm-5
- **时间**：2026 年 2 月 11 日
- **架构**：MoE，总参数 744B，与 GLM-5.1 共用基础架构
- **上下文**：128K+ tokens
- **场景**：Agentic Coding、企业级推理、复杂任务
- **特点**：
  1. **编程开源 SOTA**：发布时 SWE-bench Verified 等榜单达开源 SOTA，比肩 Claude Opus 4.5
  2. **ARC 能力体系**：Agent / Reasoning / Coding 三大能力体系完整
  3. **清华 KEG 血统**：源自清华大学知识工程实验室，学术与技术双重背书
  4. **首次集成 DeepSeek Sparse Attention**：在维持长文本效果无损的同时提升 Token Efficiency

### GLM-4 系列

- **模型**：GLM-4 / GLM-4-Plus / GLM-4-Air / GLM-4-Flash
- **时间**：2024 年
- **上下文**：128K+ tokens
- **场景**：通用推理、企业应用
- **特点**：分层模型矩阵，旗舰/性价比/极速全覆盖

## 核心能力与使用边界

### 核心能力

| 能力 | 说明 |
|------|------|
| **编程 SOTA** | GLM-5.4 Terminal-Bench 4.1 44.24%（官方 4.1 榜）、AA Intelligence Index 37（2026-12-25 快照）；GLM-5.3-Flash AA Intelligence Index 57（同规模开源中位 29） |
| **长程任务** | 迭代主线：GLM-5.1 引入 8 小时级长程任务 → GLM-5.2 长程 RL → GLM-5.3 任务环境规模化 → GLM-5.4 Loop 深度 Scaling |
| **本地化部署** | 2025 年本地化部署收入 5.34 亿元，同比 +102.3%，是核心商业模式 |
| **政企合规** | 央企、政务、金融、能源等高合规要求行业渗透率高 |
| **华为昇腾训练** | 100,000 块 Ascend 910B 训练，完全脱离 NVIDIA 依赖，中国 AI 自主可控里程碑 |
| **开源协议** | 主推 GLM-5.3-Flash 为 MIT；**GLM-5.4 为 GLM-5.4 License**（非 MIT，权重 12-23 已开放 MXFP8/BF16；MaaS 业务连续 12 个月总收入超 10 亿美元需先过 Z.AI 安全审查）；存量 GLM-5.3 / 5.2 / 5.1 为 MIT |
| **中文优化** | 清华大学 KEG 实验室背景，中文理解能力强 |
| **法律垂类（GLM-Legal）** | Harvey LAB 全通过率 19.2%（Vals AI 口径，开放权重第一）、LegalBench 86.23%；输出端到端交付物而非法条问答 |

### API 使用边界

- **输入与输出**：GLM-5.3／5.2／5.1 只接受文本输入，不接受图像、视频或音频。GLM-5.4（API 2026-12-02 上线）原生支持**视频、图像、文本、文件**输入，输出仅文本；GLM-5.3-Flash 为原生多模态输入（文本/图像/视频/文件），输出仅文本。
- **思考控制**：GLM-5.3 始终开启思考，只能切换 `low`／`high`／`max`，不能关闭。GLM-5.4 `thinking.type` 也仅支持 `enabled`（不可关闭），默认保留式思考（`clear_thinking` 默认 `false`）；推荐设置 `reasoning_effort: max`、`temperature: 1`、`top_p: 0.95`
- **自部署硬件门槛**：GLM-5.4 总参 754B——MXFP8 仓库约 780 GB、BF16 约 1.5 TB，需多卡集群；轻量自部署选 GLM-5.3-Flash（320B-A18B，MIT）

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 泛Coding（视觉 Coding / 3D / CAD / 游戏 / 视频） | GLM-5.4 | Loop 深度 Scaling + 原生视频/图像/文件输入；Z.AI $1.4/$4.4；权重 12-23 已开源（MXFP8/BF16） |
| 企业合规部署 | GLM-5.4（开源权重自部署）/ 存量 GLM-5.1、GLM-5 | GLM-5.4 权重 12-23 已开放（GLM-5.4 License，商用留意 MaaS 条款）；存量 GLM-5.1 / GLM-5 为 MIT 且经华为昇腾训练/适配 |
| 政企客户 | GLM-5.4 / 存量 GLM-5.1、GLM-4 全系列 | 高合规要求行业首选 |
| 长程编程任务 | GLM-5.4（Coding Plan）/ GLM-5.3-Flash | Loop 深度 Scaling（泛Coding 旗舰）；长程后训练路线见迭代主线 |
| 项目级 1M 上下文 | GLM-5.4 / GLM-5.3-Flash | 均 1M 上下文，完整工程放进同一条推理链路 |
| 安全攻防 / 漏洞研究 | 存量 GLM-5.3（主推未公布替代） | GLM-5.3 代曾涌现网络安全能力；主推 GLM-5.4 未公布独立安全基准 |
| 中文编程 | GLM-5.4 / GLM-5.3-Flash | 清华 KEG 背景，中文理解与编程为系列强项 |
| 开源 + 商业可用 | GLM-5.3-Flash（MIT）/ GLM-5.4（GLM-5.4 License） | 5.3-Flash 为 MIT；5.4 为 GLM-5.4 License（非 MIT，MaaS 营收超 $10 亿需先过 Z.AI 安全审查），12-23 已开放权重（MXFP8 约 780 GB / BF16 约 1.5 TB） |
| 原生多模态输入 + 极致性价比 | GLM-5.3-Flash | 系列首个原生多模态（输出仅文本），¥0.8/¥2.8，AA 57 |
| 延迟敏感场景（Coding Agent / 交互产品） | GLM-5.3-FlashX | 同模型高速服务档：耗时 ÷5、token 花费 ×2.5，等待时间即人力成本，总拥有成本可能反降；批处理继续用 Flash |
| 法律专业工作流（合同审查/证据分析/跨境合规） | GLM-Legal（定价已公开） | 领域中期训练 + 数万法律任务环境 RL；输出可审阅交付物，非通用模型替代品 |
| 中等推理任务 | GLM-4-Air / Flash | 性价比分层 |

## 关键技术论文

| 论文 | 核心观点 | 影响 |
|------|----------|------|
| GLM 论文系列 | 自研 GLM 架构，中英双语优化 | 奠定国产大模型技术基础 |

## 参考资料

- [智谱 GLM-5.4 官方研究博客](https://www.zhipuai.cn/zh/research/164)（2026-11-23，发布期正文；开源信息未入该页）
- [GLM-5.4 官方模型文档](https://docs.bigmodel.cn/cn/guide/models/glm-5.4)（视频/图像/文本/文件输入、最大输出 128K、推荐参数）
- [智谱模型与产品发布记录](https://docs.bigmodel.cn/cn/update/new-releases)（2026-12-02 GLM-5.4 API 上线）
- [GLM-5.4 ModelScope 模型卡](https://modelscope.cn/models/ZhipuAI/GLM-5.4)（2026-12-23 开源，含 config.json 与 LICENSE）· [GLM-5.4-BF16](https://modelscope.cn/models/ZhipuAI/GLM-5.4-BF16)
- [GLM-5.4 Hugging Face](https://huggingface.co/zai-org/GLM-5.4) · [GLM-5.4 License](https://modelscope.cn/models/ZhipuAI/GLM-5.4/file/view/master/LICENSE)
- [IT之家：智谱开源 GLM-5.4 AI 模型，总参数 754B](https://www.ithome.com/1/046/592.htm)（2026-12-23，开源报道）
- [智谱 GLM-5.3 官方研究博客](https://www.zhipuai.cn/zh/research/162)（2026-08-14）
- [GLM-5.3 官方技术博客](https://z.ai/blog/glm-5.3)
- [GLM-5.3 官方文档](https://docs.bigmodel.cn/cn/guide/models/text/glm-5.3)
- [智谱 AI 官网](https://www.zhipuai.cn)
- [智谱 MaaS 平台](https://open.bigmodel.cn)
- [智谱官方博客 - GLM-5.2 上线并开源](https://www.zhipuai.cn/zh/research/161)
- [GLM-5.2 官方文档](https://docs.bigmodel.cn/cn/guide/models/text/glm-5.2)
- [GLM-5.2 官方技术博客](https://z.ai/blog/glm-5.2)
- [GLM-5.2 ModelScope 模型卡](https://modelscope.cn/models/ZhipuAI/GLM-5.2)
- [GLM-5.1 官方文档](https://docs.bigmodel.cn/cn/guide/models/text/glm-5.1)
- [智谱新品发布公告](https://docs.bigmodel.cn/cn/update/new-releases)
- [GLM-5.1 GitHub](https://github.com/zai-org/GLM-5)
- [GLM-5.1 Hugging Face](https://huggingface.co/zai-org/GLM-5.1)
- [GLM-5.3-Flash 官方研究博客](https://www.zhipuai.cn/zh/research/163)（2026-08-26）
- [GLM-5.3-Flash 官方文档](https://docs.bigmodel.cn/cn/guide/models/vlm/glm-5.3-flash)
- [GLM-5.3-Flash 英文技术博客](https://z.ai/blog/glm-5.3-flash)
- [科创板日报 - GLM-5.3-Flash 报道](https://www.cls.cn/detail/2465814)
- [Artificial Analysis - GLM-5.3-Flash](https://artificialanalysis.ai/models/glm-5-3-flash)
- [证券时报 - GLM-5.3-FlashX 扩算力提速度报道](https://www.stcn.com/article/detail/4190668.html)
- [智谱 API 定价页（FlashX ¥2/¥7/¥0.57）](https://docs.bigmodel.cn/cn/guide/start/pricing)
- [MyClaw - GLM-5.3-FlashX 复核（同模型高速档）](https://myclaw.ai/blog/glm-5-3-flashx)
- [智谱官方博客 - GLM-Legal](https://z.ai/blog/glm-legal)（JS 渲染，需浏览器访问）
- [量子位 - 智谱新模型，懂法方面全球第一了](https://www.qbitai.com/2026/10/503965.html)（2026-10-17，GLM-Legal 一手实测与 PowerLawGLM 沿革）
- [OSCHINA - 智谱发布 GLM-Legal](https://www.oschina.net/news/502993)（2026-10-13）
- [Artificial Analysis - Harvey LAB-AA v1.1 榜单](https://artificialanalysis.ai/evaluations/harvey-lab-aa)（幻觉门控口径，与 Vals 不可比）
- [Z.ai 定价页](https://docs.z.ai/guides/overview/pricing)（2026-11-30 核实无 GLM-5.4 行）
- [Tianyang Liu - Looped Transformer 技术解读（含 GLM-5.4 补记）](https://leoii22.com/blog/2026/looped-transformers/zh/)（第三方，层布局 / 门控 / KV 细节）[⚠️ 待官方文档核对]
- [CellCog - GLM-5.4 Is Out on Z.ai's Coding Plan](https://cellcog.ai/blog/glm-5-4/)（2026-11-23）
- [新浪科技 - 智谱暗示新一代 GLM-5.4/5.5](https://finance.sina.com.cn/tech/roll/2026-10-08/doc-iniuphpf3695088.shtml)（2026-10-08，下一代路线口径）

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-26 | 格式收敛：当前主推摘要移除输入 / 输出 / 缓存价格与价格状态，保留模型定位、可用性和开源信息 |
| 2026-12-25 | 一刀切清理非主推存量：删除 GLM-5.3 基准分数表与「涌现的网络安全能力」节、GLM-5.1 基准分数表，并清掉 5.2/5.1/5/5.3 正文中残留的基准分数与对比；核心能力表、适用场景表、不适用注释改为以 GLM-5.4 / GLM-5.3-Flash 为推荐主推（仅安全攻防标注存量 5.3），移除孤立参考链接；GLM-5.4 AA 指数同步为 2026-12-25 快照（旧 v5.0.1 值保留标注，跨版本不可比） |
| 2026-12-25 | 结构收敛：主推表只保留 GLM-5.4 🚩 + GLM-5.3-Flash，GLM-5.3 / GLM-5.2 移为存量并迁移至「GLM 系列迭代主线」存档表（头部当前主推、存量模型注释同步）；删除非主推 GLM-5.2 的定价占位行与基准分数小节 |
| 2026-12-25 | 合并（开源追平）：GLM-5.4 **权重 12-23 已开源**（zai-org/GLM-5.4，MXFP8 约 780 GB + GLM-5.4-BF16；总参 754B；config 确认 78 层 / 26-28-24×2 循环 / vocab 154880 / mxfp8）；新增「开源与许可」条（**GLM-5.4 License 非 MIT**，MaaS 业务连续 12 个月总收入超 10 亿美元需过 Z.AI 安全审查）与部署框架（SGLang/vLLM/TokenSpeed/Transformers）；模态与最大输出按官方文档口径确认（视频/图像/文本/文件，1M/128K，API 12-02 上线）；清掉「权重待开源/必须自部署不选 5.4/官方无 model card」过期表述；Z.AI 定价 12-25 复核同价 $1.4/$0.26/$4.4；主推表/头部/不适用/能力表/使用边界/场景/参考联动 |
| 2026-12-25 | 口径修正：knowledge 目录仅保留厂商自身信息，移除平台侧上架、定价、限流、模型 ID 与实测类内容 |
| 2026-12-24 | 精简：删除平台接入与生命周期汇总章节，自部署条件保留在摘要和型号专章 |
| 2026-12-08 | 状态翻转：GLM-5.4 从「定价未公布/不可按量交付」改为 Z.AI 已可按量调用 $1.4/$0.26/$4.4（与 GLM-5.3 同价），权重未开放；补 TB 4.1 44.24%（榜内第 31）与 AA 42；短板/限制表/场景表同步 |
| 2026-12-04 | 规范修正：移除平台接入类表述；精简：删除型号小节冗余「公司」字段（厂商专档头部已标明）；校验修复：清除 GLM-5.4「API 待开放」过期表述，权重/定价仍待补充，GLM-Legal 残留的「Beta 申请制」统一为「定价已公开」；口径修订（全库 TB 4.1 规则）：GLM-5.3 改引官方 4.1 榜，派生位置（主推表/能力表/场景表）同步；合并 inbox/ai-knowledge-by-qoder-ai-native-agent-20261130.md——新增 GLM-5.4 小节（2026-11-23 Coding Plan 全量：首个 Loop Transformer 旗舰，改造自 GLM-5 基座、28 层循环 2 遍、门控渐进更新 + KV 远共享近滑窗 + 索引复用；30B 消融；旗舰原生视觉；API / 权重 / 定价 / 基准均待开放）+ GLM 系列迭代主线表（A 后训练 Scaling / B 成本速度分层 / C 深度 Scaling），路线图备注下一代更大规模 + 部分 RSI，主推表 / 头部 / 核心限制 / 适用场景 / 参考资料同步 |
| 2026-11-20 | 口径修订（全库 TB 4.0 规则）：GLM-5.3 改引官方 tbench 榜单 TB 4.0，GLM-5.2 / 5.1 / 5 旧版 TB 分数停用并标「未公布」，派生位置（主推表/能力表/场景表）同步；校验修复：清理限时促销/免费额度等营销性信息，定价保留官方标准列表价口径 |
| 2026-11-11 | 校验修复（knowledge-verification-2026-11-11）：GLM-Legal 公开定价已上架 bigmodel 定价页，原“Beta 无公开价格表”表述更新；Flash 列表价口径澄清；Changelog 折叠最早 1 条 |
| 2026-10-19 | 校验修复（knowledge-verification-2026-10-19）：Changelog 主表折叠最早 4 条至 <details>（保留近 10 条） |
| 2026-10-19 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261019.md - 新增 GLM-Legal 小节（2026-10-12 发布：首个自有品牌法律 Agent 模型，GLM-5.3-Flash 底座 + 领域中期训练 + 数万任务环境 RL + harness 协同；Harvey LAB 19.2% / LegalBench 86.23%，开放权重第一；Beta 申请制、计划接入 AutoClaw；并修正「首款法律模型」为「首个自有品牌」——2023 年已有 PowerLawGLM 合作）；头部主推/适用、主推表垂类标注、核心能力表、适用场景表、参考资料同步 |
| 2026-10-19 | 历史模型瘦身：GLM-5.1 保留能力定义（八小时级长程任务原理、基准表），删除分段定价表与 2026-06 同期旗舰对比表（对比对象 Opus 4.8 / GPT-5.5 / Qwen3.7-Max 均已迭代 1-2 代），改为一句指引 + 智谱定价页链接 |
<details>
<summary>历史记录（2026-10-09 及更早）</summary>

| 日期 | 变更内容 |
|------|-------|
| 2026-10-09 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20260921.md - 新增 GLM-5.3-FlashX 小节（2026-09-18 发布：同一 Flash 模型的高速服务档而非新模型，扩容推理集群 + EPD 分离精准扩 decode 池，官方最高 200 t/s（峰值口径，体感 2~4 倍），¥2/¥7/¥0.57 = Flash 2.5 倍，"速度从配置参数变成商品 SKU"分档逻辑与行业信号）；主推表新增服务档标注；适用场景表新增延迟敏感行；头部当前主推同步 |
| 2026-09-20 | 合并：inbox 2026-09-20 素材 - GLM-5.3 小节新增生产推理栈（SGLang 基座 + EPD 分离 + DeepEP + Mooncake Transfer + 10 万张国产芯片，源自智谱 RSI 长文），交叉链接 inference-serving-stack/Mooncake.md |
| 2026-09-02 | 校验修复（knowledge-verifier 2026-09-02 报告）：解除 GLM-5.3 待验证——API 已于 08-19 上线、权重已于 08-28 开源；主推表 / 头部 / 能力表 / 场景表同步 |
| 2026-09-02 | GLM-5.3-Flash 小节新增"原生多模态"定义澄清（单模型多模态输入/预训练即多模态/视觉内生 Agent 循环；输出仅文本）与"非 5.3/5.2 同基座轻量版"说明（全新架构 320B-A18B，官方对标 GLM-4.5 量级） |
| 2026-09-02 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20260902.md - 新增 GLM-5.3-Flash 小节（2026-08-26 发布并开源：320B-A18B、系列首个原生多模态、稀疏+线性混合注意力、AA 57、¥0.8/¥2.8、MIT、10 万张国产芯片、Ox-Alpha 盲测营销）；主推表加入 Flash 行；头部"不适用"与核心限制/场景表按模型区分修正；交叉链接 [开源权重下的 API 定价下限](../ai-general-notes/open-weights-api-pricing-floor.md) |

</details>

<details>
<summary>历史早期记录（2026-05 ~ 2026-08）</summary>

| 日期 | 变更内容 |
|------|----------|
| 2026-08-17 | 合并：inbox 四模型调研 - 新增 GLM-5.3 小节（2026-08-14 发布：同基座后训练 Scaling、TB 3.0 28.3 开源第一、DeepSWE 66.9、网络安全涌现能力 2,436 漏 洞、后训练技术路线）；主推切换 GLM-5.3 🚩（API 即将上线 / Coding Plan 已全量 /  两周后开放权重待验证），GLM-5.1 移入历史标注；核心能力表新增安全攻防行；适用场景表同步 |
| 2026-07-30 | 合并：inbox 2026-07-30 素材 - 新增 GLM-5.2 小节（1M 上下文、基准 分数、IndexShare/MTP、RL 路线切换），主推切换为 GLM-5.2，修正上下文限制与适用场 景表述，交叉链接 rl-algorithm-selection-grpo-vs-ppo.md |
| 2026-06-15 | GLM-5.1 长程任务特点补充技术原理摘要（Progressive Alignment + 阶梯型策略切换），新增智谱研究文档参考链接，交叉链接 [long-horizon-task.md](../ai-general-notes/long-horizon-task.md) |
| 2026-06-03 | 全面更新 GLM-5.1：修正发布时间为 2026.04.07（正式公告）；补充架构参数（744B MoE, 256 experts）；新增全部基准分数（SWE-Bench Pro/Verified、Terminal-Bench 2.0、NL2Repo、Coding Score、AIME 2026）；新增中国站/国际站定价；新增与 Claude Opus 4.8 / GPT-5.5 / Qwen3.7-Max 对比表；补充华为昇腾训练、MIT 协议、纯文本限制等关键信息；更新适用/不适用场景 |
| 2026-05-28 | 新建文档，首次提炼 GLM 系列模型系列信息 |
| 2026-05-28 | 更新主推模型为 GLM-5.1（2026.03.27），新增 GLM-5.1 详情节（8 小时级长程任务、SWE-Bench Pro 全球第一） |

</details>