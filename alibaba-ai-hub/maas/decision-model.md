# 百炼决策模型（decision-model）

> 最后更新: 2026-12-03
> 所属厂商: 阿里云
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 面向高频业务判断的结构化决策模型——一次前向并行返回分类（choice）/是非判断（noul）/评分（score）及概率分布与置信度，**不生成文本**，延迟与成本与输出长度无关
**当前主推**: decision-model（正式版，2026-11-25 北京/新加坡上架，2026-11-26 其余四个国际站地域上架）
**适用**: 工单分流、内容审核、智能体路由、质检评分、Agent 编排的"判断原语"（Router / Guardrail / Reviewer 节点）
**不适用**: 需要校准概率的量化决策、需要生成解释/理由、多跳推理、存量标准端点系统（决策模型仅提供 workspace 专属域名端点）
<!-- SUMMARY_END -->

> ⚠️ 预览版 decision-model-preview 将于 **2026-12-14 下线**，调用方须在此前切换到 decision-model（[下线通知](https://www.aliyun.com/notice/118907)，2026-11-27 发布）。正式版已于 2026-12-01 本地复测（北京 workspace），结果见「本地实测」一节。

## 当前主推模型

| 模型 | 定位 | 上下文 | 特点 | 推出时间 |
|------|------|--------|------|----------|
| **decision-model** 🚩 | 结构化决策（非生成） | 268,288 tokens | System One 协议；文本 + 图像输入；choice/noul/score 一次前向并行返回；输入 $0.042/百万 token | 2026-11-25（北京、新加坡）· 2026-11-26（弗吉尼亚、法兰克福、东京、香港） |

### decision-model（正式版）

> 来源：[官方模型信息（国际站）](https://www.alibabacloud.com/help/en/model-studio/decision-model-stable)、[决策模型 API 参考](https://help.aliyun.com/zh/model-studio/decision-model-api)、[模型上架与更新](https://help.aliyun.com/zh/model-studio/newly-released-models)（2026-12-01 查询）

- **模型 ID**：`decision-model`（正式版）
- **协议**：System One（`POST /compatible-mode/v1/systemone`），**不兼容 chat/completions**
- **能力**：一次前向并行返回 choice（分类）/ noul（是非判断）/ score（评分）及概率分布与置信度；不生成文本，延迟与成本与输出长度无关（官方口径）
- **输入模态**：文本、图像。图像通过 `image`（单图）/ `images`（多图）参数传入，`url` 为公网可访问 URL 或 Base64 Data URL；每个问题最多 4 张图、每个请求最多 16 张图
- **上下文**：268,288 tokens（预览版为 65,536）
- **问题数**：上限 16（官方口径：延迟随问题数近线性增长）；choice 选项 1–255 项；score 等级 2–255 级（建议 3–7 级）
- **限流**：RPM 5,000 / TPM 5,000,000（六个地域相同；预览版为 1,200 / 2,000,000）
- **不支持**：Function Calling / 结构化输出 / 联网搜索 / 上下文缓存 / 批量推理 / 模型调优 / 前缀续写
- **SDK 约束**：图像输入需 HTTP 直调——DashScope Python SDK 2.0.1 的 `client.decision.create` 尚无 `images` 参数；DashScope Python SDK 需 2.0.1 及以上、Java SDK 需 2.23.3 及以上
- **SLA**：是否纳入模型推理服务等级协议未核实，对外承诺前以官方 SLA 文档为准

#### 端点

- 官方仅提供 workspace 专属域名：`{WorkspaceId}.{region}.maas.aliyuncs.com/compatible-mode/v1/systemone`
- 地域与 region：华北2（北京）`cn-beijing`、新加坡 `ap-southeast-1`、美国（弗吉尼亚）`us-east-1`、德国（法兰克福）`eu-central-1`、日本（东京）`ap-northeast-1`、中国香港 `cn-hongkong`
- **集成约束**：通用 LLM 走标准端点，决策模型只提供 workspace 域名——集成时需单独配置端点，存量标准端点系统无法直接接入

#### 与预览版对比

| 项目 | decision-model-preview | decision-model |
|------|------------------------|----------------|
| 上下文 | 65,536 tokens | 268,288 tokens |
| 输入模态 | 文本 | 文本 + 图像 |
| 可用地域 | 北京、新加坡 | 北京、新加坡、弗吉尼亚、法兰克福、东京、香港 |
| 限流 | 1,200 RPM / 2,000,000 TPM | 5,000 RPM / 5,000,000 TPM |
| 问题数 | 不设上限（建议 ≤16） | 上限 16 |
| 价格 | 限时免费，标准价未公布 | $0.042/百万输入 token |
| 状态 | 2026-12-14 下线 | 在售 |

#### 第三方评测（非官方口径）

> 来源：[HiRoute 实测报告](https://hiroute.ai/zh/news/bailian-stable-decision/)（2026-11-27，北京地域 workspace，合成工程路由检查点，86 条有确定标签的记录，按工作流家族宏平均）

| 决策模型 | 直接选组 | 三个问题 |
|----------|---------|---------|
| 百炼正式版 decision-model | 75.00%（63/86） | **96.15%（82/86）** |
| 百炼预览版 decision-model-preview | 50.00%（45/86） | 79.81%（68/86） |
| OpenAI Decisions（gpt-6-luna） | 48.08%（43/86） | 89.42%（76/86） |
| Jev 1.14 | 69.23%（60/86） | 96.15%（82/86） |

- 正式版较预览版提升 16.34 个百分点，在该组记录上超过 OpenAI Decisions，与 Jev 1.14 持平；但在研究的数学依赖状态面板上正式版与 Jev 仍有差距
- 该报告自述局限：合成检查点非生产流量、每个条件仅一次观测、对照模型为一个月前的历史应答未重跑、仅实测北京一个 workspace、268,288 边界未测到头（长输入探测至 80,080 tokens 正常返回）
- 对售前的含义：正式版本地复测（见下）显示"other 吸走明确分类"已消失，但主观维度概率 one-hot 退化仍在；仍建议以客户自有标注数据实测

## 核心能力与限制

### 核心能力

| 能力 | 说明 |
|------|------|
| **一次前向多问题并行** | 同一 state 下所有 questions 并行独立评估，一次输出全部概率分布（延迟随问题数近线性增长，官方口径） |
| **类型化输出** | choice / noul / score + probabilities + confidence，免 prompt 工程与 JSON 解析 |
| **低延迟** | 正式版实测服务端延迟 P50 144ms / P95 157ms（×20，北京 workspace）；单次用例 83–265ms |
| **文本 + 图像输入** | 正式版新增，可对截图等图像内容做结构化判断（每请求最多 16 张图） |
| **动态标签** | 标签在请求时定义（criteria 字段），零样本即改即生效，标签变更无需重训 |
| **生产级限流** | RPM 5,000 / TPM 5,000,000 |

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 输出 | 不生成任何文本 | |
| 端点 | 仅 workspace 专属域名 | 与通用 LLM 端点约束相反，需单独配置 |
| 问题数 | 上限 16（官方） | 实测 17 个问题仍返回 200，服务端未强制拦截；对外仍按 16 设计 |
| 图像输入 | 仅 HTTP 直调 | DashScope Python SDK 2.0.1 尚无 `images` 参数 |
| 概率校准 | 正式版复测主观维度仍 one-hot 退化 | probabilities 不能自假为可靠后验分布，阈值策略前需按维度实测校准 |
| 误用保护 | 无（正式版复测确认） | 生成任务传入不报错，集成层需自行把关 |

## 定价概览

| 模型 | 输入价格 | 输出价格 | 备注 |
|------|---------|---------|------|
| decision-model | $0.042 / 百万 token（国际站新加坡节点） | —（不生成输出） | 北京、弗吉尼亚、法兰克福、东京、香港同为 $0.042；北京节点人民币价约 ¥0.30/百万 token（第三方转述，待官方页核实） |

> 定价来源：[官方模型信息（国际站）](https://www.alibabacloud.com/help/en/model-studio/decision-model-stable)，核实日期 2026-12-01；该页仅展示原价，限时优惠以控制台为准。

## 适用场景

> 以下场景于 2026-12-01 用正式版复测通过（北京 workspace）。

### ✅ 适用（正式版实测验证）

| 场景 | 类型 | 说明 |
|------|------|------|
| 工单分流 / 智能体路由 | choice | 一次前向同时出"派单团队+是否升级+严重度"，实测 choice 0.993 / noul 0.998，服务端 144ms——直接驱动工单系统/Agent 编排器 |
| 内容审核 / 风控规则并行 | noul | 一条评论 5 条规则一次前向 155ms，P(yes) 可直接当风险分用 |
| 质检评分 / 满意度量表 | score | 概率加权期望输出非整数（实测 2.87 / 2.40），适合细粒度排序与趋势监控 |
| Agent 编排"判断原语" | choice/noul/score | Router / Guardrail / Reviewer 节点、缓存前置过滤、结果校验 |
| 截图类内容判断 | choice/noul/score | 正式版新增，实测官方示例图识别 choice=dog conf=0.997（服务端 265ms） |

### ❌ 不适用

| 场景 | 原因 |
|------|------|
| 需要校准概率的量化决策 | 见「核心限制」概率校准项 |
| 需要生成解释/理由 | 见「核心限制」输出项 |
| 多跳推理 | 见「机制拆解」：不进 decode 循环，无推理链 |
| 存量标准端点系统 | 见「核心限制」端点项 |

## 本地实测（decision-model 正式版，2026-12-01）

> 实测脚本：[test_decision_model.py](maas-solution-and-api-sample/test_decision_model.py)（北京 workspace，8 组用例；模型 ID 可经环境变量 `DECISION_MODEL` 切回预览版做对照）。延迟取接口返回的 `latency_ms`（服务端口径）；对照组 qwen3.7-plus 为客户端端到端口径，两者不同口径，倍数仅供参考。

### 端点

- workspace 专属域名 `{WorkspaceId}.{region}.maas.aliyuncs.com/compatible-mode/v1/systemone` ✅ 北京可用
- 标准 DashScope 端点：正式版未复测（预览版 2026-10-09 实测 404）；官方文档仍只提供 workspace 域名
- **与通用 LLM 调用约束正好相反**：通用 LLM 必须走标准端点（workspace 域名不支持），决策模型只支持 workspace 域名——集成时需单独配置端点，存量标准端点系统无法直接接入

### 延迟（北京 workspace）

| 模型 | 延迟 | 说明 |
|------|------|------|
| decision-model ×20（三问题） | **P50=144ms / P95=157ms / min=140ms / max=157ms** | 稳定；较预览版（51/68ms）约慢 2.8× |
| qwen3.7-plus（enable_thinking=False，同端点三问题 JSON 输出）×5 | 客户端 P50=1160ms | 服务端对客户端混合口径约 8×；决策模型客户端端到端实测 250–380ms，同口径约 3–4× |

- 单次用例服务端延迟随 state 长度与问题数变化：5 问 155ms、16 问 233ms、图像输入 265ms
- input_tokens 实测 117–1,408（16 问）；小请求成本低
- 第三方报告（HiRoute，2026-11-27）对正式版的客户端观测延迟中位数为 318–369ms（输入更长、网络条件不同，不可与上表直接比较）

### 用例结果

| 用例 | 类型 | 结果 |
|------|------|------|
| 工单分流（带 other 兜底） | choice+noul+score | department=billing 0.993 / other 0.001；escalate 0.998；severity 2.02 |
| 同工单去掉 other | choice | billing 0.998 |
| 内容审核 5 条规则 | noul | toxic 0.99 / refund 0.09 / legal_risk 0.97 / off_topic 0.001 / spam 0.001 |
| 智能体路由（嵌套 state） | choice+noul | billing_agent 0.999；is_angry 0.99 |
| 客服质检 | score | resolution 2.87 / empathy 2.40 |
| 模糊输入 | choice+noul | neutral 0.997；will_buy 0.04；price_objection 1.0 |
| 图像输入（官方示例图） | choice | dog 0.998，服务端 265ms |

### 行为特征（较预览版的变化）

1. **「other 兜底选项吸走明确分类」已消失**：同一工单（官方示例案例），预览版加 other 后 other=0.79 / billing=0.20；正式版为 billing=0.993 / other=0.001（无 other 时 billing=0.998）——官方建议的"补 other 兜底"可放心使用
2. **主观维度概率 one-hot 退化仍在**：正负证据并存的句子（"不便宜但质量好"）正式版仍返回 positive=1.0 / negative=0.0、conf=0.999（预览版同样）；而规则边界清晰的维度（部门分类 0.993/0.006）分布平滑——**probabilities 字段不能自假为可靠后验分布，做阈值策略前需按维度实测校准**
3. **误用不报错仍在**：把生成任务（"写诗"）当 noul 问题传入，返回 200 + P(yes)=0.99 无意义结果——服务端无"此请求不适合"保护，集成层需自行把关
4. **问题数上限未强制拦截**：官方文档写上限 16，实测 17 个问题仍返回 200
- 错误输入同预览版：非法 type 返回 400（QUESTION_INVALID）、空 state 返回 400（STATE_INVALID），报错信息清晰；嵌套结构化 state（对象/数组/多轮对话）支持良好

### 预览版历史实测（2026-10-09）

- 延迟 ×20：P50=51ms / P95=68ms / min=40ms / max=68ms；对照 qwen3.7-plus 客户端 P50=1261ms（关 thinking）/ ≈10.6s（开 thinking）
- 当时记录的"约 25× 延迟差"是服务端口径对客户端口径的混合比较，偏乐观；正式版已改为分口径表述
- input_tokens 实测 55–268

## 架构溯源：System One 协议来自 TypeSafe，非百炼自创

> 来源：TypeSafe 官方发布博客、[tonybai 拆解](https://tonybai.com/2026/09/20/jev-typesafe-system-one-model-intro/)、[LiteLLM 文档](https://docs.litellm.ai/docs/decisions)（百炼官方文档明示协议名 "TypeSafe System One" 并推荐 typesafe-sdk）

- 硅谷 AI 实验室 **TypeSafe AI** 于 2026-09-20 发布首个 "System One 模型" **Jev**（创始人 Diogo Almeida，前 OpenAI，ChatGPT 指令对齐技术奠基人之一），开创"**非自回归决策模型**"新类别：不生成文本、同一 state 下所有 questions 并行独立评估、一次前向输出全部概率分布；训练方法为 **RLCD**（面向校准决策的强化学习，优化目标 = 概率与真实结果匹配），区别于 LLM 的 RLHF/RLVR；Jev 定价输入 $0.042/M token、输出免费、70-500ms
- **时间线**：TypeSafe Jev（09-20，开创）→ 百炼 decision-model-preview（09-24，接入 System One 协议 + TypeSafe SDK 生态）→ [OpenAI Decisions API（09-29/30 DevDay，GPT-6 Luna，limited preview）](../../knowledge/openai/gpt-6-series.md)→ **百炼 decision-model 正式版（11-25）**——三大玩家 10 天内完成品类卡位；LiteLLM 已同时支持 /v1/systemone 与 /v1/decisions
- **是否基于 LLM 改的**：不是"chat LLM + 配置"，而是新模型类别（共享 tokenizer/transformer 底层特征：token 计量、输入上限、TPM 限流；但去掉自回归解码循环，输出为类型化概率而非文本，训练目标为校准）。百炼未披露底座是否与 Qwen 同源及参数规模；与 TypeSafe 的合作/授权关系亦未披露，仅确认协议与 SDK 接入
- **与三种易混方案的本质差异**：① response_format 结构化输出：仍走 chat 协议 + 自回归生成，只保证格式合法，不改变延迟/成本结构；② BERT 类微调分类器：固定线性分类头，标签变更需重训；System One 标签在请求时动态定义，零样本即改即生效；③ 小模型+prompt+JSON 解析：延迟/稳定性/概率校准均不可比（实测决策模型服务端约 144ms，对照 chat 端到端 1160ms）
- **生态已跟进**：LangChain TypeSafeClassifier / ModelRouterMiddleware / AutoModeMiddleware（工具风险拦截）、Vercel AI SDK experimental_evaluate——多供应商路径存在，客户无强 lock-in 顾虑

## 机制拆解（logit trick，三层结构）

> 来源：[dev.to 逆向分析](https://dev.to/programmerraja/how-jev-works-the-logit-trick-behind-typesafes-system-one-model-4lpd)（开源复现 simple-jev/mini-jev/von）+ [LangChain 官方博客](https://www.langchain.com/blog/building-a-harness-with-jev)；TypeSafe 无论文无架构图，机制层由开源复现验证，训练层仍黑箱

- **第 1 层 LLM 底座**：开源复现证明可以用 frozen 开源 LLM（Gemma/Qwen）直接搭建同等接口，**权重可以完全不动**——不是必须改架构或换头
- **第 2 层推理工程（接口与速度的全部来源，无需训练）**：① 选项重命名为单 token 标签（A/B/C…）；② 构造半截 assistant 回复 `{"answer": "`，让下一 token 位置正好落在答案上；③ **只跑 prefill 不进 decode 循环，读该位置 logits**（这就是 usage.output_tokens=0 的真正含义——不是架构改了，是服务端从不进解码）；④ 只对允许的标签子集做 softmax；⑤ 多问题共享相同长前缀 → **KV cache 复用 + 分支尾批处理**（实测"每加一问只 +3ms"的真正来源）；⑥ noul 不是 true/false 两 token，而是 0.1-0.9 九个数字 token 加权平均再重标度（避免二元选择导致的过度自信）；⑦ score = 等级索引概率加权期望（非整数输出的来源）；⑧ prompt 全冻结（换行变了 logits 就变，锁定才能保证概率可重复）
- **第 3 层 RLCD 校准后训练（TypeSafe 真正的护城河，完全未公开）**：开源版的 confidence 只是"softmax 落在赢家的比例"，**不是校准概率**（选项集变了每个数都会变）；TypeSafe 声称 Jev 校准（说 80% 就是对 80%），归功 RLCD，但无论文/无 reward function/无训练代码，arXiv 搜不到——"调用方式几周就被一个 Python 文件复现；训练方式才是秘密"
- **术语修正**："砍掉自回归解码循环、把生成头换成决策输出"表述过强——更准确是**不进 decode 循环（调用方式改变）**，LM head 大概率原封不动（标签 logits 就是从词表 logits 里读的），softmax 在服务端对子集做
- **对百炼版的推断（行为证据，非官方披露）**：预览版与正式版本地复测均出现主观维度概率 one-hot 退化（probs=1.0/0.0），若 RLCD 校准训练充分则不应如此——百炼版可能主要靠第 1+2 层（推理工程）；但正式版在第三方评测中准确率大幅提升（79.81% → 96.15%），说明判别能力有实质改进，公开信息无法区分其来自后训练还是其他手段
- **售前选型启示**：该品类接口无壁垒（开源一个文件可复现），壁垒在校准；客户选型应拿自有标注数据验证 confidence 可靠性，而非相信接口数字

## 竞品对照

| 玩家 | 产品 | 时间 | 状态 |
|------|------|------|------|
| TypeSafe AI | Jev（首个 System One 模型，RLCD） | 2026-09-20 | GA（输入 $0.042/M，输出免费，70-500ms） |
| 阿里云百炼 | decision-model-preview → decision-model | 2026-09-24 → 2026-11-25 | **正式版在售**：输入 $0.042/M，六个地域；预览版 2026-12-14 下线 |
| OpenAI | Decisions API（基于 GPT-6 Luna） | 2026-09-29/30 DevDay | limited preview，未公布定价 |

两大厂商同一周内各自产品化"LLM 判别器"形态，是行业共识信号：**高频结构化决策正从 chat API 的附属用法升级为独立产品形态**。

## 参考资料

- [官方模型信息 — decision-model（国际站）](https://www.alibabacloud.com/help/en/model-studio/decision-model-stable)（能力/上下文/价格/限流）
- [官方 API 参考 — 决策模型 System One API](https://help.aliyun.com/zh/model-studio/decision-model-api)（协议/参数/图像输入/代码示例）
- [模型上架与更新](https://help.aliyun.com/zh/model-studio/newly-released-models)（decision-model 各地域上架日期）
- [产品变更 — decision-model-preview 模型下线通知](https://www.aliyun.com/notice/118907)（2026-12-14 下线）
- [HiRoute — 百炼推出正式版决策模型实测报告](https://hiroute.ai/zh/news/bailian-stable-decision/)（第三方，2026-11-27）
- 预览版历史信源：[官方预览版模型页](https://help.aliyun.com/zh/model-studio/decision-model-preview)、[第一财经 — 百炼决策模型预览版上线](https://www.yicai.com/news/103378100.html)（2026-09-24）
- [InfoQ — OpenAI DevDay 2026](https://www.infoq.com/news/2026/10/openai-devday-2026/)、[HF Blog — What is Decisions API](https://huggingface.co/blog/sora-2/what-is-decisions-api-openais-fast-decision-layer)
- [tonybai — TypeSafe Jev / System One 拆解](https://tonybai.com/2026/09/20/jev-typesafe-system-one-model-intro/)
- [dev.to — logit trick 逆向分析](https://dev.to/programmerraja/how-jev-works-the-logit-trick-behind-typesafes-system-one-model-4lpd)
- [LangChain — Building a Harness with Jev](https://www.langchain.com/blog/building-a-harness-with-jev)
- [LiteLLM — Decisions 双端点支持](https://docs.litellm.ai/docs/decisions)
- 实测脚本：[test_decision_model.py](maas-solution-and-api-sample/test_decision_model.py)（2026-12-01 正式版复测 + 2026-10-09 预览版，北京 workspace 端点，8 组用例）

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-03 | 结构清理：按模板分工调整「核心限制」与「不适用」——限制表只留事实，不适用表原因改为指向权威章节、不复述具体值；未新增外部事实 |
| 2026-12-01 | 正式版本地复测（北京 workspace）：P50 144ms / P95 157ms（预览版 51/68ms）；「other 吸走分类」已消失（billing 0.993 / other 0.001），主观维度 one-hot 与误用不报错仍在；17 个问题未被拦截；图像输入可用；测试脚本模型 ID 切为 decision-model 并新增 Case 8；原"25× 延迟差"改为分口径表述 |
| 2026-12-01 | 正式版换代：主推切换为 decision-model（2026-11-25 北京/新加坡上架、11-26 其余四地域）；新增文本+图像输入、268,288 上下文、RPM 5,000/TPM 5,000,000、问题数上限 16、$0.042/M 输入定价；新增与预览版对比表、HiRoute 第三方评测；预览版 2026-12-14 下线提示；原预览版实测（端点/性能/三坑）归入历史记录节并标注正式版未复测 |
| 2026-11-24 | 校验修复：按标准列表价口径清理「限时免费」表述，标准价格未公布处保留待补充标记 |
| 2026-11-03 | 校验修复（knowledge-verification-2026-11-03）：营销口径收敛——「限时免费」为当前官方事实，仅在定价表与风险说明保留；删除 SUMMARY、主推表、限流行、架构时间线、竞品表及 index.md 中的宣传式重复，改为客观能力描述 |
| 2026-10-09 | 新建文档，提炼自 inbox 素材（含 2026-10-09 实测）：基本信息与限流（限时免费/1200 RPM/200 万 TPM）、端点实测（仅 workspace 域名、标准端点 404）、性能实测（P50 51ms ≈ qwen3.7-plus 1/25）、三个行为坑（other 吸分类/主观维度 one-hot/误用不报错）、架构溯源（TypeSafe System One + RLCD + 三方时间线）、logit trick 三层机制拆解、竞品对照 |
