# DeepSeek V 系列模型

> 最后更新: 2026-12-18
> 所属厂商: DeepSeek（深度求索）
> 产品类别: MaaS
> 状态: Published

**定位**: DeepSeek 通用旗舰模型系列，MoE 架构创新驱动，强调极致性价比与开源 SOTA
**当前主推**: V4.1 Flash-1214（2026.12.14，API ID `deepseek-flash` 不变；并行工具调用 + CUA 强化；英伟达 GPU 与昇腾 950DT 联合训练）/ V4-Pro GA（0813 快照，官方确认 9-14 后继续提供、计费不变）——1M 上下文 + 384K 最大输出 + 峰谷分时定价
**适用**: 通用推理、Agentic Coding、长上下文、高并发企业场景
**不适用**: 超低延迟实时对话、需要严格中文合规的场景（需确认）

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 | 推出时间 |
|------|------|--------|------|----------|
| **DeepSeek-V4.1-Flash-1214** | 🚩 当前主力快照（接任 1017） | 100 万 tokens，最大输出 384K | API ID `deepseek-flash` 不变；**英伟达 GPU 与昇腾 950DT 联合训练**；并行工具调用压缩端到端耗时；CUA 后台代办（需 Harness 0.3.0-rc2）；TB 4.1 自报 61.1（1017 为 39.2）；AA Index 41（v5.0.2）；同价、并发额度 2500 | **2026.12.14** |
| **DeepSeek-V4-Pro**（GA） | 全能旗舰（上代） | 100 万 tokens，最大输出 384K | 1.6T MoE（49B 激活）；Terminal-Bench 4.1 **6.67%**（官方 4.1 榜，0813 提交）/ 14.14%（Vals）；HLE w/ tools 60.0；原生 Responses API（Codex 适配）；官方定价页脚注确认 2026-09-14 后继续提供 API 服务、计费方式不变（被路由下线的是 deepseek-v4-flash / -vision-exp 旧名，非 V4-Pro）[来源: api-docs.deepseek.com/quick_start/pricing，2026-09-17 核实] | Preview 2026.04.24 / **GA 2026.08.13** |

> 📌 **Flash 线快照迭代**：V4.1-Flash-1017（2026.10.17）已被 **1214**（2026.12.14）接任；`deepseek-flash` 现由 1214 承接，旧名 `deepseek-v4-flash` / `deepseek-v4-flash-vision-exp` 仍被接受但对应模型已退役、请求按 Flash 价计费。1017 快照能否单独 pin 调用，官方公告未说明 [⚠️ 待补充]。两代规格（1M / 384K / 并发 2500）与定价完全一致，差异集中在后训练与 CUA 能力；1017 专章保留作历史参考。
> 📌 **历史模型**：**V4-Flash 正式版（0731 快照，284B MoE / 13B 激活）**——官方侧已于 2026-09-10 下线，模型名 deepseek-v4-flash 暂时路由到 V4.1 Flash 并按 Flash 价格计费（百炼侧 0731 快照暂保留）；关键基准 DeepSWE 54.4 / Cybergym 76.7 / NL2Repo 54.2（TB 旧版 2.1 分数已按全库规则停用；4.0 无官方记录，Vals 为 18.69%），均低于 V4-Pro-GA；DeepSeek-V3.2（2025.12，V3 最终版）、V3（2024.12）、V2（2024.05）、V1（2024.01）已被 V4 系列取代，不建议新项目选用。

### DeepSeek-V4.1-Flash

- **模型**：deepseek-v4.1-flash（百炼平台）/ deepseek-flash（DeepSeek 官方 API）
- **时间**：2026-09-10 发布，新定价当日 12:00 生效 [来源: api-docs.deepseek.com/zh-cn/news/news260910]
- **架构**：全新 **Causal-Encoder-Decoder（CED）非对称 MoE**，552B 总参，**输入激活 8B / 输出激活 16B**，成本显著低于已知同尺寸模型。架构本质（解读）：把 prefill/decode 分离从部署层下沉到模型结构层——海量输入走低激活路径、生成走高激活路径
- **上下文**：100 万 tokens，最大输出 384K
- **多模态**：**原生视觉理解**，单模型直接吃图（百炼实测图像输入可用；官方文档 FAQ"DeepSeek 仅支持文本输入"已过时）
- **场景**：Agentic Coding、日常推理、高并发低成本、图像理解、长上下文
- **特点**：
  1. **能力越级**：官方声明在性能、费用、速度、总用时全面超越 V4 Pro（benchmark 分数官方以图片发布，未提取到具体数字）
  2. **KV Cache 压缩**：HBM 需求降至上一代 1/4、SSD 降至 1/8；相对初代累计压缩 437 倍——兑换为并发额度 2500（V4 Pro 为 500）与缓存命中价 ¥0.02/M（V4 Pro ¥0.15 的 1/7.5）
  3. **定价下调**：闲时输入 miss ¥1/M、输出 ¥4/M（较 0731 旧价折算约降 17%-60%，详见定价章节）
  4. **reasoning_effort**：low / high / max，默认 high（thinking 默认开启）；OpenAI 风格映射：minimal→low、medium/xhigh→high、ultra→max [来源: 百炼 DeepSeek 文档]
  5. **旧模型路由**：deepseek-v4-flash / deepseek-v4-flash-vision-exp 旧名暂时路由到 V4.1 Flash 并按 Flash 价格计费
  6. **百炼节点**：北京 / 新加坡 / US-Virginia 等多节点（Responses API 仅北京+新加坡）；实测 US legacy 域名 dashscope-us.aliyuncs.com 可用，返回 served=deepseek-v4.1-flash [来源: 本地实测 2026-09-17]
- **⚠️ 分词器差异**：相同 prompt 输入 token 计数 49（V4.1）vs 102（0731），疑似新分词器，存量成本核算口径需注意 [来源: 本地实测 2026-09-17]
- **技术报告**：https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/main/DeepSeek_V41_Tech_Report.pdf（CED 架构细节以报告原文为准）

#### V4.1-Flash-1017（1017 快照）

- **时间**：2026-10-17，官网/App/API 三端同步切换 [来源: api-docs.deepseek.com/zh-cn/news/news261017]
- **定性口径**：Hugging Face 模型卡首句自称 **“a minor update to DeepSeek-V4.1-Flash, delivering substantial improvements”**（小更新 + 大幅提升）；**中英文发布公告均未使用 minor update**，只写「新版本」「帕累托改进」。口径张力本身是信号：用日期后缀管理预期，同时给出换模型级涨幅
- **架构**：**完全继承**，仅后训练重做——config.json 与 V4.1-Flash 逐项一致（40 层、384 路由专家、max_position 1048576、48 个权重分片），总参 552B / Prefill 8B / Decode 16B；规格 1M 上下文 / 384K 输出 / 输入文本+图像输出文本 / MIT 开源
- **核心新能力**：`reasoning_effort` **连续可调 1~100**（API 三档映射 low=50 / high=75 默认 / max=100，思考默认开启）；官方实测 60~80 档可拿接近 max 的大部分精度、花不到一半 token 预算；冲到 100 会让 Agent 轨迹拉长 1.6~1.8 倍仅换边际提升
- **Benchmark（官方，vs 上一版 V4.1-Flash）**：Terminal-Bench 4.0 **31.2 → 42.3（+11.1）**、DeepSWE v1.1 **74.2 → 77.0**、ProgramBench **20.3 → 29.1（+8.8）**、Apex Bench v1.1 **64.6 → 72.1**、Automation-Bench v1.0.6 **54.8 → 60.5**、HLE（无工具）**36.8 → 42.6**（文本子集 44.0）、Agents' Last Exam **31.8 → 35.4**、NL2Repo-Bench **65.4 → 68.2**
- **横向（官方表）**：TB 4.0 42.3 超 GPT-5.6 Sol（39.9）、DeepSWE 77.0 超 Opus 5（74.0）；但 **HLE 42.6 落后 Opus 5（56.3）共 13.7 分**，ProgramBench 29.1 vs 37.0 落后 7.9 分——Agent 类反超、硬知识仍是短板
- **训练方法（技术报告 5.1.1）**：基于自反馈的 RL（RL with self-feedback）；把任务形式化为 `(problem, environment, verification)`，用「难度 + 正确性」作奖励迭代训练模型**自己造任务**（正反馈飞轮）；两条环境生产线：通用 Agent（内部+外部交互数据 → 复刻 SaaS mock 工具 → 系统化复现失败案例）与 Coding Agent（star 阈值仓库 → 可容器化/可自动验证筛选 → fail-to-pass + pass-to-pass → 多 Agent 搭环境/质检/修复 → 清除答案痕迹 → 质检明确检查可作弊风险 hackability）
- **增量解锁**：从「补全代码」到「交付完整项目」——游戏开发（网页赛车、Godot 复刻传送门 2）、3D 建模（故宫、Valley of Ages）；核心是长程自我验证闭环（先建、再看、再修）跑通
- **成本关键事实**：**API 单价一分未降**（与 0910 一致），帕累托改进全部来自「每任务消耗更少」——输出更短 + 任务时间更短 + effort 可停在 60~80 档。这与降价促销有本质区别，不存在补贴退出后回调风险
- **新增 API**：独立 Search / Fetch API 各 **5 元（$0.75）/千次**；自 **2026-11-18 12:00** 起，模型调用触发的服务端搜索/网页读取不再单独计费，而是作为模型 token 上下文计费；自研搜索引擎索引千亿网页、日均数亿请求、过滤 SEO 作弊/GEO 操纵/低质 AIGC
- **应用 API（2026-11-13）**：DeepSeek App 开放 web search、file input、URL reading、voice interaction、safety 等完整应用 API
- **Harness 依赖（关键风险）**：官方要求 **DeepSeek Harness 0.2.1-rc.1 及以上**才拿到完整收益；官方 77.0 由 mini-swe-v2 取得，换 `[CC]` 仅 **69.8（-7.2）**，跨 6 框架家族 8 种配置 DeepSWE 波动 65.5~74.2
- **第三方口径**：AA Intelligence Index **39**（同类中位 19）[⚠️ 口径待统一：全库 AA 座次权威源 [benchmark-coding-agentic.md](../ai-general-notes/benchmark-coding-agentic.md) 记 1017 为 **32**（v5.0.1，2026-12-08 live），本行 39 未记录 AA 版本与查询日期，两者不可混用]；AA 每任务成本 $0.27、输出 176 t/s、**250M tokens/套（中位 130M，判 very verbose）**；LMArena Elo 1475 ± 6，**第 38 名**；OpenRouter $0.15 输入 / $0.60 输出、1.21s TTFT / 152 tps
- **⚠️ 网传参数校正**：二手文章流传的「763B 总参数」与官方发布稿、HF 模型卡、百炼模型页三方冲突，正确口径为 **552B backbone**

#### V4.1-Flash-1214（1214 快照，当前生效）

> 来源：[DeepSeek 官方英文公告](https://api-docs.deepseek.com/news/news261214/)、[官方中文公告](https://api-docs.deepseek.com/zh-cn/news/news261214/)、[官方定价页](https://api-docs.deepseek.com/quick_start/pricing)、[AA 模型页](https://artificialanalysis.ai/models/deepseek-v4-1-flash)；2026-12-18 合并入库

- **时间**：2026-12-14，官网 / App / API 三端同步切换（文档路径 `news261214`）
- **官方标题**：英文「DeepSeek-V4.1-Flash-1214: More Autonomy, Less Effort」；中文「DeepSeek V4.1 Flash 进阶更新：自主执行，一步到位」
- **API ID**：**`deepseek-flash` 调用方式不变**；旧名 `deepseek-v4-flash` / `deepseek-v4-flash-vision-exp` 仍被接受，但对应模型已退役，请求由 1214 承接并按 Flash 价计费
- **规格**：1M 上下文 / 最大输出 384K；文本 + 图像输入、文本输出；thinking / non-thinking 双模式（默认 thinking）；Json Output / Tool Calls / Responses API / Anthropic API 均支持，Chat Prefix Completion（Beta）、FIM Completion（Beta，仅 non-thinking）；并发上限 2500
- **开源**：Hugging Face `deepseek-ai/DeepSeek-V4.1-Flash-1214` + ModelScope 同名仓库
- **训练算力**：官方中文页明示「通过**英伟达 GPU 和昇腾 950DT 联合训练**」——国产算力从推理侧适配走向训练侧参与（昇腾规格见 [昇腾系列](../huawei/ascend-series.md)）

**官方自报 benchmark（对比 1017 版）**：

| Benchmark | 1214 | 1017（前代） |
|---|:---:|:---:|
| Terminal-Bench 4.1 | **61.1** | 39.2 |
| Terminal-Bench Science 0.1 | **46.5** | 11.3 |
| SWE-sweep | **13.1** | 4.9 |
| OSWorld V2.1（offline subset） | **83.3** | 74.9 |

> ⚠️ **口径提示**：上表为 DeepSeek 自报值，须与官方 tbench 4.1 榜单值并列标注、不比大小（[全库 TB 口径规则](../ai-general-notes/benchmark-coding-agentic.md)）。**官方 benchmark 表为图片格式，本次未能程序化读取**，数值经三处第三方转述交叉确认，建议回读官方图或 HF 模型卡原文复核。
> ⚠️ **OSWorld V2.1 题数未确认**：已核实信源仅标注 "offline subset"（不含联网能力），具体题数标 [⚠️ 待补充]。

**技术亮点与独创性分级（本次无可验证 🌟 首创）**：

1. ⚙️ **工程优化｜并行工具调用压缩端到端墙钟时间**：官方原文「dramatically reduces end-to-end task time through parallel tool calls at comparable output lengths」。**收益落在墙钟时间而非 token 数**——总输出长度基本不变，说明是把串行工具往返改为并发，而非“想得更短”。官方以 DeepSWE v1.1（coding）与 Terminal-Bench 4.1（长程）上的「性能—墙钟时间帕累托前沿优化」为证据
2. 📋 **跟进对齐｜CUA（Computer Use Agent）强化**：官方称经一定 Agent 框架 + 对应权限 + 明确指令，模型可后台使用电脑、读取屏幕信息并完成一系列操作。Computer Use 为行业既有方向，不升 🌟；工程价值在生态适配广度——**DeepSeek Harness（需升级至 0.3.0-rc2）**、Codex、Claude Code、OpenCode 均支持调用，适配 **DSH CUA / Trycua / Codex CUA** 三类后端
3. 🔧 **组合创新｜英伟达 GPU + 昇腾 950DT 联合训练**（见上方「训练算力」）
4. 🔧 **组合创新｜面向 RSI 的自训练能力与两个内部评测集**：官方称强化了“模型自我训练所需的能力”，并构造 **Internal-RSI-Infra-Bench**（分布式并行与通信、RL 基础设施、Agent Harness 开发、容错存储、大规模集群故障诊断）与 **Internal-Ascend-Kernel-Bench**（在昇腾 950DT 上编写复杂算子）。⚠️ **两个评测集均为内部集、分数不可外部复核**，按“未公开”口径处理，不得当第三方 benchmark 引用
5. ⚙️ **能力增强｜许愿式编程 / 视频动态场景 3D 建模还原**：以较少指令与素材参照即可对复杂视频动态场景建模还原；官方示例含 three.js + 自定义 GLSL shader 的“金属鹈鹕骑钻石自行车”、机械手解魔方视频片段复刻

**官方自述（原样保留）**：「整体性能已媲美参数规模为其数倍的其他开源模型，但仍与海外顶尖模型存在差距」——**官方自己承认与闭源前沿仍有差距**。

**第三方独立评测（Artificial Analysis，2026-12-16 口径）**：

- **AA Intelligence Index 41（max）**，>150B 参数开源权重模型中排第 2（同档中位 25）
- **极啰嗦**：每 Intelligence Index 任务生成 **208k output token**，远高于同类中位 **82k**；input 43M token/任务
- **慢于平均**：每任务 15.1 分钟（同档中位 13.2 分钟）；首答 token 26.25s；输出速度 229 tok/s
- **成本**：每 Intelligence Index 任务 **$0.86**；AA 引用单价为 DeepSeek 忙时价（$0.30 输入 / $1.20 输出），cache 折扣 98%
- **AA-PersonalityBench**：与 10 月版同构——高 Conviction、高 Organization、低 Warmth
- **[⚠️ 待核实] AA 独立 TB 4.1**：数值为 **53%**（低于官方自报 61.1%，harness 不同）；该值位于 AA 模型页图表中、文本抽取未取到，入库前须回 AA 模型页确认
- ⚠️ **版本口径**：41 为 **v5.0.2** 口径，与全库 AA 座次表的 **v5.0.1（2026-12-08 live）** 跨版本不可比，**不得与 1017 的 32 直接相减得出“+9”**；提升方向成立，幅度不可跨版本引用

**成本测算警示**：**单价低 ≠ 任务总账低**。AA 实测输出 token 为同类中位约 2.5×、每任务耗时高于中位，按「输出 token 量 × 输出单价 + 耗时」测算，低单价可能被 token 膨胀抵消（与 [MiniMax M4](../minimax/minimax-series.md) 「默认 max effort、输出 token 膨胀」的警示同构）。定价与 1017 完全一致、无降价（见定价章节）。

**与 1017 的关系**：规格（1M / 384K / 并发 2500）与定价两代完全一致，差异集中在后训练与 CUA 能力；`deepseek-flash` ID 与定价均未变，属同型号点更新。

### DeepSeek-V4-Pro

- **模型**：deepseek-v4-pro（API 调用名不变，自动指向最新版；当前 GA 快照 0813）
- **时间**：Preview 2026-04-24；**GA 正式版（0813 快照）2026-08-13** [来源: api-docs.deepseek.com/news/news260813]
- **尺寸**：1.6T MoE（49B 激活参数），GA 与 Preview 架构相同
- **上下文**：100 万 tokens；GA 版最大输出 **384K**（Preview 版 128K → 大幅提升）
- **App/Web**：GA 版"专家模式"可用
- **场景**：全能旗舰、Agentic Coding、重度推理、生产环境 Agent 任务
- **特点**：
  1. **开源 SOTA**：Agentic Coding 超越 Sonnet 4.5，接近 Opus 4.6（Preview 版口径）
  2. **原生 Responses API**（GA 新增）：支持 OpenAI Responses API 格式，专为 Codex 适配，一键配置脚本
  3. **三级 reasoning_effort**：low / high / max（V4-Pro 与 V4-Flash 均支持）
  4. **Agent 能力大幅增强**：GA 版生产环境 Agent 任务显著提升
  5. **华为芯片合作**：国产化推理部署选项
  6. **百炼平台调用**：US 节点，必须通过 dashscope-us.aliyuncs.com 调用

**GA 版 Benchmark** [来源: api-docs.deepseek.com/updates/ 2026-08-13]：

| 基准 | V4-Pro-Preview | V4-Pro-GA (0813) | 提升 |
|------|---------------|------------------|------|
| HLE (w/o tools) | — | **42.7** | — |
| HLE (w/ tools) | 48.2 | **60.0** | +11.8 |
| Terminal-Bench 4.1 | — | **6.67%** （官方 4.1 榜）/ 14.14%（Vals） | — |
| NL2Repo | — | **61.5** | — |
| Cybergym | — | **83.3** | — |
| DeepSWE | — | **62.7** | — |
| Toolathlon-Verified | — | **74.1** | — |
| Agents' Last Exam | — | **25.7** | — |
| AutomationBench (Public) | — | **31.8** | — |
| DSBench-FullStack | — | **71.1** | 内部基准 |
| DSBench-Hard | — | **67.2** | 内部基准 |

### DeepSeek-V3.2

- **模型**：deepseek-v3.2
- **时间**：2025 年 12 月 1 日
- **尺寸**：671B MoE（37B 激活参数）
- **上下文**：128K+ tokens
- **场景**：通用推理、开源部署
- **特点**：V3 系列最终版，训练成本 557 万美元，开源 SOTA
- **⚠️ 注意**：V3.2 已于 2026.07.24 完全下线；百炼侧 deepseek-v3 / r1 全系列将于 2026-10-10 下架 [来源: 百炼 DeepSeek 文档]

### DeepSeek-V3

- **模型**：deepseek-v3
- **时间**：2024 年 12 月
- **尺寸**：671B MoE（37B 激活参数）
- **上下文**：128K+ tokens
- **场景**：通用推理、开源 SOTA
- **特点**：训练成本仅 557 万美元，对标 GPT-4o/Claude 3.5

### DeepSeek-V2

- **模型**：deepseek-v2
- **时间**：2024 年 5 月
- **尺寸**：236B MoE（21B 激活参数）
- **上下文**：128K+ tokens
- **场景**：通用推理
- **特点**：首次引入 MLA + DeepSeekMoE 架构，引发国产大模型“价格战”，被称为“价格屠夫”

### DeepSeek-V1

- **模型**：deepseek-v1
- **时间**：2024 年 1 月
- **尺寸**：67B
- **上下文**：128K+ tokens
- **场景**：首代开源通用模型
- **特点**：DeepSeek 首代开源模型

## 核心能力与限制

### 核心能力

| 能力 | 说明 |
|------|------|
| **开源 SOTA** | V4 全系列达开源最高水平 |
| **Agent 能力（GA）** | V4-Pro GA Terminal-Bench 4.1 6.67%（官方 4.1 榜；Vals 14.14%）、Cybergym 83.3、Toolathlon-Verified 74.1；旧 TB 2.1 时期的“Agent 能力第一梯队”叙事已不再适用 |
| **长上下文** | V4 支持 100 万 tokens，GA 版最大输出 384K |
| **极致性价比** | V3 训练成本仅 557 万美元，对标 5 亿美元级模型；V4 峰谷定价非峰再减半 |
| **思考模式** | 支持 reasoning_effort 三级控制（low / high / max） |
| **Codex 生态兼容** | GA 版原生 Responses API（OpenAI 格式） |
| **架构创新** | V4.1 Flash：CED 非对称 MoE（输入 8B / 输出 16B 激活，PD 分离下沉到结构层）；V4 及以前：MLA + DeepSeekMoE |
| **原生多模态** | V4.1 Flash 原生视觉理解（V4-Flash 需独立 Vision Exp 版） |
| **V4.1 Flash 能力越级** | 官方声明全面超越 V4 Pro（性能/费用/速度/总用时；benchmark 分数官方以图片发布） |
| **同架构后训练增效（1017）** | 1017 快照架构完全继承、仅后训练重做：Terminal-Bench 4.0 +11.1、ProgramBench +8.8，同时输出更短、任务更快——后训练 Scaling 的又一实证 |
| **并行工具调用（1214）** | 总输出长度相近时以并发工具调用压缩端到端墙钟时间（详见 1214 小节） |
| **CUA 后台代办（1214）** | 经 Agent 框架 + 权限 + 明确指令，后台读屏并操作电脑；需 DeepSeek Harness 0.3.0-rc2 及以上 |
| **国产算力参与训练（1214）** | 英伟达 GPU 与昇腾 950DT 联合训练；配套 Internal-Ascend-Kernel-Bench 内部评测集（未公开） |

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 地域限制 | V4.1 Flash 百炼多节点可用（北京/新加坡/US 等） | Responses API 仅北京+新加坡；V3.2 可通过新加坡（INTL）节点调用 |
| thinking mode 隐性成本 | V4.1 Flash / V4-Flash 默认开启 | V4-Flash 开启后 TPM 实际吞吐下降 50-80% |
| 国内访问 | 需翻墙 | 国内无法直接访问 DeepSeek 官方 API |
| V3.2 已下线 | 2026.07.24 已执行 | deepseek-chat 路由已切至 Flash 系列（经 deepseek-v4-flash 旧名路由，现由 V4.1 Flash 承接） |

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| Agentic Coding（重度） | V4.1 Flash-1214 | TB 4.1 自报 61.1（1017 为 39.2）/ SWE-sweep 13.1；⚠️ 需对应 Harness 版本才拿到峰值（1214 要求 0.3.0-rc2，1017 为 0.2.1-rc.1） |
| CUA 后台代办（购物 / 求职 / 设计 / 办公） | V4.1 Flash-1214 | 需 Agent 框架 + 权限 + 明确指令；适配 DSH CUA / Trycua / Codex CUA 三类后端 |
| 日常推理 / 高并发 | V4.1 Flash | 闲时输出 ¥4/M，并发额度 2500 |
| 图像理解 | V4.1 Flash | 原生视觉，无需独立 Vision 版（百炼实测可用） |
| 批量任务调度 | V4.1 Flash / V4-Pro | 空闲时段（北京时间工作日 9-12 / 14-18 以外）价格减半 |
| 开源部署 / 研究 | V3.2 / V3 | MIT 许可，完全开源 |
| 长上下文任务 | V4.1 Flash / V4-Pro | 100 万 tokens 支持 |
| 企业高并发 | V4.1 Flash | 百炼多节点（北京/新加坡/US）调用 |

### ❌ 不适用

| 场景 | 原因 |
|------|------|
| 超低延迟实时对话 | thinking mode 增加延迟 |
| 国内直接访问 | 需通过百炼平台绕道 |
| V3.2 持续使用 | 已于 2026.07.24 下线 |
| V4-Flash（0731）新项目 | 官方侧已下线，选 V4.1 Flash |

## 定价（API，峰谷分时模式）

> **V4.1 Flash 新价 2026-09-10 12:00 生效** [来源: api-docs.deepseek.com/zh-cn/quick_start/pricing]。**峰时段 = 北京时间周一至周五 9:00-12:00、14:00-18:00（即 UTC 01:00-04:00 / 06:00-10:00，**不含中国法定节假日**），其余为空闲时段；空闲价 = 峰时价的一半**——鼓励将批量任务调度到空闲时段。
>
> 📌 **计价币种双口径**：官方定价页中文版以人民币（CNY）计价、英文版以美元（USD）计价，两者按约 6.67 汇率一致（¥0.02 / ¥1.0 / ¥4.0 ↔ $0.003 / $0.15 / $0.60）。下文表格保留 CNY 主口径，USD 见下方英文页口径。
>
> 📌 **1017 / 1214 快照价格均未变**：2026-10-17（1017）与 2026-12-14（1214）两次版本更新均不改定价，API 标识 `deepseek-flash` 不变；旧名 `deepseek-v4-flash` 自 2026-09-10 起即路由至最新快照，非 1017 新增。
>
> 📌 **服务端搜索计费变更（2026-11-18 12:00）**：模型调用触发的 Search/Fetch 不再单独按次计费，而是计入模型 token 上下文；独立 Search/Fetch API 仍为 $0.75/千次。

### DeepSeek-V4.1-Flash（当前生效，CNY / 百万 tokens）

| 类别 | 空闲时段 | 高峰时段 |
|------|---------|---------|
| 输入（缓存命中） | ¥0.02 | ¥0.04 |
| 输入（缓存未命中） | ¥1.0 | ¥2.0 |
| 输出 | ¥4.0 | ¥8.0 |

> 并发限制 2500（V4 Pro 为 500）。较 0731 旧价（USD 折算，≈7.2 汇率：输入 miss ≈¥1.6、输出 ≈¥4.8、cache hit ≈¥0.05）约下降 17%-60%。

> **DeepSeek 官方英文定价页 USD 口径**（2026-12-18 核实，模型版本 1214）：缓存命中 **$0.003（闲）/ $0.006（忙）**；输入（未命中）**$0.15 / $0.30**；输出 **$0.60 / $1.20**；并发 2500。缓存命中价相对输入价折扣 98%，长 prompt / 高复用场景成本差异可达数十倍。

> **百炼国际站（新加坡）USD 口径**（2026-09-17 核实 [来源: alibabacloud.com 国际站定价页]）：deepseek-v4.1-flash 闲时 $0.15/$0.6、峰时 $0.3/$1.2；deepseek-v4-pro（稳定别名）$2.4/$4.8 平价；deepseek-v4-pro-0813 快照闲时 $0.66/$1.98、峰时 $1.32/$3.96（与 DeepSeek 官方 API 峰谷价一致）；均标 context caching discount。

### DeepSeek-V4-Pro（在售，官方 API USD / 百万 tokens）

> V4-Pro 官方定价页脚注确认 2026-09-14 后继续提供 API 服务、计费方式不变（2026-09-17 核实）。V4-Flash 0731 已于 2026-09-10 下线，不再列价；本节上方「较 0731 旧价」的对比仅为历史降幅参考。

| 类别 | 空闲（非峰） | 高峰 |
|------|-------------|------|
| 输入（cache hit） | $0.022 | $0.044 |
| 输入（cache miss） | $0.66 | $1.32 |
| 输出 | $1.98 | $3.96 |

## 关键技术论文

| 论文 | 核心观点 | 影响 |
|------|----------|------|
| DeepSeek-V2 Paper | MLA + DeepSeekMoE 架构创新 | 引发国产大模型"价格战" |
| DeepSeek-V3 Paper | 557 万美元训练成本对标 5 亿级模型 | 颠覆"暴力堆算力"范式 |

## 参考资料

- [DeepSeek V4.1 Flash-1017 发布公告（中文）](https://api-docs.deepseek.com/zh-cn/news/news261017)（2026-10-17：帕累托改进、自反馈 RL、Search/Fetch 5 元/千次、Harness 0.2.1-rc.1、开源权重）
- [DeepSeek-V4.1-Flash-1017 发布公告（英文）](https://api-docs.deepseek.com/news/news261017)（tagline“Wish-Driven Programming Made Real”、独立 Search/Fetch API $0.75/1,000 calls；模型触发计费规则见定价章节）
- [Hugging Face - DeepSeek-V4.1-Flash-1017](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017)（模型卡 minor update 口径、MIT）
- [IT之家 - DeepSeek V4.1 Flash-1017 新版本发布](https://www.ithome.com/1/014/328.htm)（2026-10-17，完整 benchmark 列表）
- [DeepSeek API 更新日志](https://api-docs.deepseek.com/updates/)（V4-Pro GA 0813 / V4-Flash 0731 发布与 benchmark 来源）
- [DeepSeek V4.1 Flash 发布公告](https://api-docs.deepseek.com/zh-cn/news/news260910/)（2026-09-10：CED 架构、KV Cache 压缩、旧模型路由、定价调整）
- [DeepSeek V4.1 Flash 技术报告](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/main/DeepSeek_V41_Tech_Report.pdf)（CED 架构细节）
- [百炼 DeepSeek 文档](https://www.alibabacloud.com/help/en/model-studio/deepseek-api)（V4.1 Flash 上架节点、Responses API 区域、reasoning_effort 映射、v3/r1 系列 2026-10-10 下架）
- [DeepSeek V4-Pro GA 发布公告](https://api-docs.deepseek.com/news/news260813)
- [DeepSeek API 定价页](https://api-docs.deepseek.com/quick_start/pricing)（2026-08-16 峰谷定价生效；2026-12-18 复核：模型版本 1214、忙闲时段不含中国法定节假日、缓存命中价、并发 2500、旧模型名退役说明）
- [DeepSeek-V4.1-Flash-1214 发布公告（英文）](https://api-docs.deepseek.com/news/news261214/)（2026-12-14，"More Autonomy, Less Effort"；并行工具调用口径）
- [DeepSeek-V4.1-Flash-1214 发布公告（中文）](https://api-docs.deepseek.com/zh-cn/news/news261214/)（2026-12-14；含英伟达 GPU 与昇腾 950DT 联合训练、CUA 框架与后端适配清单、RSI 内部评测集定义）
- [Hugging Face - DeepSeek-V4.1-Flash-1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) · [ModelScope 同名仓库](https://modelscope.cn/models/deepseek-ai/DeepSeek-V4.1-Flash-1214)（开源权重）
- [Artificial Analysis 模型页 — DeepSeek V4.1 Flash](https://artificialanalysis.ai/models/deepseek-v4-1-flash)（2026-12-16 口径；AA Index 41（v5.0.2）、208k output token/任务、15.1 min/任务、$0.86/任务、cache 折扣 98%）
- [DeepSeek API 文档](https://www.alibabacloud.com/help/en/model-studio/deepseek-api)
- [DeepSeek 官网](https://www.deepseek.com)
- [百炼国际站 DeepSeek 授权](https://modelstudio.console.alibabacloud.com/ap-southeast-1?tab=doc#/doc/?type=model&url=2840915)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-18 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261218.md - 新增 V4.1-Flash-1214 快照小节并接任主推（12-14；API ID 与定价未变；并行工具调用、CUA 强化、英伟达 GPU 与昇腾 950DT 联合训练、两个内部 RSI 评测集）；主推表/核心能力/适用场景/定价章/参考资料同步；忙时段补“不含中国法定节假日”、补官方英文页 USD 口径；1017 的 AA Index 39 与全库权威源 32 的冲突标为口径待统一；1214 的 AA 41（v5.0.2）标注跨版本不可比、不得与 1017 直接相减 |
| 2026-12-04 | 精简：删除型号小节冗余「公司」字段（厂商专档头部已标明）；同周口径修订（全库 TB 4.1 规则）：V4-Pro GA 改引官方 4.1 榜，V4.1-Flash-1017 补官方 4.1 榜值（自报值保留并标注） |
| 2026-11-24 | 校验修复：同步 2026-11-18 服务端 Search/Fetch 计费变更（模型触发计入 token 上下文，独立 API 仍按次计费）；补记 2026-11-13 App 侧完整应用 API |
| 2026-11-20 | 口径修订（全库 TB 4.0 规则）：V4-Pro GA 改引官方榜单 4.0（Vals 并列）；V4-Flash 0731 旧版 TB 分数停用；能力表派生结论同步 |
| 2026-10-19 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261019.md - V4.1-Flash 小节新增 1017 快照（2026-10-17：架构完全继承仅后训练重做，TB 4.0 31.2→42.3 / DeepSWE 74.2→77.0，reasoning_effort 连续 1~100，自反馈 RL + 两条环境生产线，Search/Fetch 开放，MIT；价格表未变）；主推表/头部/核心能力表/适用场景表/定价章/参考资料同步；校正网传「763B」为官方 552B；标注 Harness 版本门槛与跨框架波动 |
| 2026-10-19 | 历史模型瘦身：删除单独的 V4-Flash 小节（已下线模型的 5 条特点 + 9 行 benchmark 表），关键基准值（TB 2.1 82.7 / DeepSWE 54.4 / Cybergym 76.7 / NL2Repo 54.2）下沉到头部「历史模型」标注一行 |
| 2026-09-17 | 校验修复（knowledge-verification-2026-09-17）：解除 V4-Pro"下线计划待核实"——官方定价页脚注明确 2026-09-14 后继续提供 API 服务、计费方式不变；被路由下线的是 deepseek-v4-flash / deepseek-v4-flash-vision-exp 旧名（非 V4-Pro）；主推表、定价章节标注同步；补百炼国际站（新加坡）USD 口径（v4.1-flash 闲时 $0.15/$0.6、v4-pro 平价 $2.4/$4.8、v4-pro-0813 闲时 $0.66/$1.98） |
| 2026-08-17 | 合并：inbox 四模型调研 - V4-Pro GA（0813：最大输出 384K、TB 2.1 87.9、HLE w/ tools 60.0、原生 Responses API、完整 benchmark 表）；V4-Flash 正式版（0731：仅重后训练、超越 V4-Pro-Preview 全部基准、benchmark 表）；新增峰谷分时定价章节（2026-08-16 生效）；V3.2 下线时态更新；核心能力/适用场景表同步 |
| 2026-06-29 | 模型演进时间倒序修正：V3.2（2025.12）移至 V3 前面，与知识库其他模型系列文档保持一致 |
| 2026-06-04 | 主推模型表精简：仅保留 V4-Pro + V4-Flash 为主推，V3.2/V3/V2/V1 移入历史模型标注 |
| 2026-05-28 | 新建文档，首次提炼 V 系列模型系列信息 |