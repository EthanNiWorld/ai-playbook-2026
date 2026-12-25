# Qwen4-Max / Qwen3.8-27B vs Hy4 竞争分析

> 最后更新: 2026-12-25
> 对比维度: 旗舰与开源双档布局 / Agentic Coding / 视觉与 Computer Use / 上下文 / 定价与部署
> 状态: Published

<!-- SUMMARY_START -->
**核心差异**: Qwen4-Max（2026-11-16 GA，取代 Qwen3.8-Max）以 Next 架构、1M 上下文、文本+图像+视频输入与任务级降本承担旗舰档，Qwen3.8-27B（开源版本）以 27B Dense 原生视觉语言、可关闭思考和较低部署门槛承接 GUI/视觉与私有化场景；Hy4 正式版同样进入 1M + 视觉 + Computer Use 阶段，并强化办公、金融和专业软件操作；Hy4（11-20）/ Hy4 flash（11-18）/ Hy4.1 flash（12-24）权重均已开放（Tencent Hy License，含 MaaS 商业条款，非 Apache 2.0）。
**我方优势**: Qwen4-Max 单价较上代降 25%（SG $1.5/$4.5）、AA 单任务成本 $3.27（较上代 -67%）、缓存命中 $0.075（= 输入价 5%）、非思考 128K / 思考+回答 256K 输出预算与 Max 档首次视频输入；27B 的 Apache 2.0 开放权重（对比 Hy4 系 Tencent Hy License 附加条款）、OSWorld-Verified 84.3、三个百炼端点实测及 `enable_thinking=False`；旗舰 API 与开源 Dense 小模型的双档组合。Qwen4-Max 当前代公开数据已覆盖 TB 4.1、DeepSWE、Work360 与 AA，但未公布 TB 2.1 / SWE-Pro，3.8-Max 旧分不继承。
<!-- SUMMARY_END -->

## 定位与规格对比

| 维度 | Qwen4-Max | Qwen3.8-27B（开源版本） | Hy4（正式版） |
|------|-------------|--------------------------|---------------|
| 厂商 | 阿里云 | 阿里云 | 腾讯混元 |
| 一句话定位 | 新一代旗舰（2026-11-16 GA）：代码工程、专业办公与长程 Agent | 开源 Dense 视觉语言，GUI/视觉与编程办公性价比档 | 1M 生产力旗舰，视觉理解 + Computer Use |
| 架构 | 2.4T MoE / 71B 激活 + 328B N-gram Embedding（Next 架构） | 27B Dense | 770B / 49B（官方 README 确认）；78 层、256 路由专家 + 1 共享专家（top-8） |
| 上下文 | **1M** | 262K | **1M**（最大输入 960K） |
| 最大输出 | 非思考 **128K**；思考+回答总预算 **256K** | 未公开 | 64K |
| 输入模态 | 文本 + 图像 + **视频**（Max 档首次；视频待独立验证） | 原生视觉语言，面向 GUI/视觉场景 | 文本 + 图像（首次支持视觉理解） |
| Agent 侧重点 | 代码工程、多工具协作、专业办公、复杂推理 | GUI/视觉 Agent、编程与办公端到端任务 | CLI + GUI 双通道 Computer Use，Blender/CAD 专项训练 |
| 思考模式 | 默认开启思考，effort low / high（默认）/ xhigh | 混合思考可关闭，三个百炼端点实测一致 | 默认 `high` 深度思考 |
| 权重与部署 | 百炼 API；**本体闭源**，Qwen4 代暂无 Max 级开源版（私有化旗舰短期仅 Qwen3.8-2.4T-A95B 可选） | **开放权重（Apache 2.0）+ 百炼 API**，27B 适合单机/小集群 | **权重已于 11-20 开放**（Hy4 / Hy4-FP8 / Hy4-base，Tencent Hy License，770B 需大集群）；轻量档 Hy4.1 flash（12-24 开源，220B，INT4 8 卡可跑） |
| 典型优势场景 | 重度编码、大型仓库、长文档、复杂办公、视频理解 | GUI/视觉、私有化、成本敏感、需关闭思考 | 办公协作、金融研究、专业软件操作、腾讯产品生态 |

> **代际口径**：Qwen4-Max 于 2026-11-16 GA 并取代 Qwen3.8-Max（API 仍可调用，仅建议存量项目使用）；Hy4 正式版发布于 2026-11-04，已不是 Hy3 的 256K 纯文本形态；Qwen3.7-Plus 已退出主推，GUI/视觉场景由 Qwen3.8-27B 承接，通用多模态由 Qwen4-Max 承接。

## 公开 Benchmark 数据

> **不可直接横向排名**：双方公开数据的 harness、推理档位、工具配置和裁判模型并不统一，Hy4 还采用多项内部任务集。即使 Benchmark 名称和版本相同，也应以同环境客户 PoC 为最终依据。

| Benchmark | Qwen4-Max | Qwen3.8-27B（开源版本） | Hy4（正式版） | 口径说明 |
|-----------|-------------|--------------------------|---------------|----------|
| Work360（官方自建） | **52.69** | — | — | Qwen 官方；自建基准须与 AA 独立数据并陈，3.8-Max 为 47.74 |
| AA Intelligence Index v5.0.1 | **43** | — | — | 2026-11-16 查询；3.8-Max 同口径 34（deprecated）；独立第三方口径 |
| Terminal-Bench 4.1（官方 4.1 榜） | **45.15**（mini-swe-agent·xhigh；官方博客自报 TB 4.0 48.5，Vals 48.48） | — | **37.88**（Claude Code·max；腾讯自报 TB 4.0 44.4） | 同为 4.1、harness 不同；跨模型对比优先引用官方 4.1 榜并注明 harness，厂商自报值不与榜单值并列比大小 |
| DeepSWE | **75.7（版本未标注）** | — | 74.9（DeepSWE 1.1） | Qwen 未标 DeepSWE 版本，不能与 Hy4 的 1.1 数据直接比较 |
| OSWorld-Verified | — | **84.3** | — | Qwen 官方 GUI Agent 能力口径 |
| OSWorld 2.1 | — | — | **78.9** | 腾讯正式版口径；与 OSWorld-Verified 不可直比 |
| MMMU-Pro | — | — | **78.6** | 腾讯正式版视觉理解口径 |
| SWE-Marathon 1.1 | — | — | **43.8** | 腾讯正式版长程开发口径 |
| APEX-Agents 1.1（pass@1） | — | — | **75.2** | 腾讯正式版工作型 Agent 口径 |

> ⚠️ **旧分不继承**：3.8-Max 发布期分数（SWE-bench Pro 67.7、PaperBench 93.0、GPQA Diamond 92.6、DeepSWE 1.1 56.6）与旧 TB 2.1 时期的 86.6 为旧代际口径，**不得作为 Qwen4-Max 能力证据**；3.8-Max 的 TB 分数按全库规则（2026-12-03 改 TB 4.1）已改引官方 4.1 榜 26.97%（与 4.0 榜同值），旧 86.6 不再引用。Qwen4-Max 跨模型对比取官方 4.1 榜 45.15%（mini-swe-agent·xhigh），官方博客自报 TB 4.0 48.5 仅作单产品口径；其 DeepSWE 75.7 未标版本，不与 Hy4 的 DeepSWE 1.1 直接比较，采购验证仍应以同任务 PoC 复测为准。

## 定价对比

> 以下均为每百万 tokens 刊例价。不同币种、区域和平台不可直接混算；实际采购应按目标节点、缓存命中率、思考长度与输出量核算总账单。

| 模型 | 节点 / 口径 | 输入 | 输出 | 缓存命中 |
|------|-------------|------|------|----------|
| Qwen4-Max | 百炼新加坡 | **$1.5** | **$4.5** | **$0.075**（= 输入价 5%） |
| Qwen4-Max | 百炼北京（国际站 USD） | $1.413 | $4.24 | $0.071 |
| Qwen3.8-27B（开源版本） | 百炼新加坡 | **$0.5** | $3 | 支持缓存折扣，单价未公开 |
| Qwen3.8-27B（开源版本） | 百炼北京 | $0.424 | $1.696 | 支持缓存折扣，单价未公开 |
| Hy4 | 腾讯云国内刊例 | ¥6 | ¥18 | ¥0.3 |
| Hy4 | 官方英文稿海外刊例 | ≈$0.90 | ≈$2.70 | ≈$0.045 |

- **Max vs Hy4**：按各自海外刊例，Hy4（≈$0.90/≈$2.70）仍约为 Qwen4-Max SG（$1.5/$4.5）的 6 折，但差距较 3.8 代（Hy4 约为 3.8-Max $2/$6 的一半）已收窄；Qwen4-Max 单价较上代降 25%、AA 单任务成本 $3.27（较上代 $10.02 降 67%）、缓存命中仅 $0.075，成本对比应转向任务总账单与缓存命中率，而非刊例单价。Qwen4-Max 北京参考价为 ¥10/¥30、缓存命中 ¥0.5。
- **27B vs Hy4**：按各自海外刊例，27B 输入价更低、输出价略高；两者节点与平台不同，且思考 token 消耗可能改变总成本，不能仅凭单价宣布胜负。
- **私有化成本**：27B 可按开放权重路线评估自建推理；**Qwen4-Max 本体闭源**，私有化旗舰短期仅 Qwen3.8-2.4T-A95B 可选；Hy4 正式版权重已于 2026-11-20 以 Tencent Hy License 开放（不是 preview 的 Apache 2.0）——运营 MaaS 且任意连续 12 个月全球总收入超 5,000 万美元，或产品单月月活超 1 亿，需先取得腾讯书面授权；纯内部使用不适用。

## 场景化推荐

| 客户场景 | 推荐 | 原因 |
|----------|------|------|
| 企业级 Agentic Coding、复杂推理、专业办公 | **Qwen4-Max** | 新一代旗舰，1M 上下文、非思考 128K / 思考+回答 256K 输出预算、图/视频输入；当前代公开数据见 TB 4.1、DeepSWE、Work360 与 AA，建议同任务 PoC 验证 |
| 大型代码仓库、超长文档、长程多工具任务 | **Qwen4-Max / Hy4** | 两者均为 1M；按代码、办公或腾讯生态需求做同任务 PoC，不再宣称 Qwen 独占长上下文 |
| GUI/视觉 Agent + 私有化部署 | **Qwen3.8-27B（开源版本）** | 27B Dense 原生视觉语言、开放权重，OSWorld-Verified 84.3 |
| 需要关闭思考、控制时延与 token 成本 | **Qwen3.8-27B（开源版本）** | `enable_thinking=False` 三个百炼端点实测生效 |
| Blender / CAD 等专业软件操作 | **Hy4** | Computer Use 针对专业软件专项训练，是当前最明确的差异化场景 |
| 办公协作、金融研究、腾讯产品生态 | **Hy4** | WorkBuddy、金融众测与 CodeBuddy / 元宝 / ima 等生态协同更直接 |
| 必须自部署 Hy4 正式版 | **可满足但需评估门槛与协议** | 权重 11-20 已开放（Hy4 / Hy4-FP8 / Hy4-base，770B 需多卡集群）；协议为 Tencent Hy License（非 Apache 2.0，MaaS 商业条款）；轻量自部署可改评 Hy4.1 flash（220B INT4）/ Qwen3.8-27B |
| 通用图像理解与图表/文档任务 | **Max / 27B / Hy4 同任务实测** | 三者均具备视觉能力，但模态边界、专项 benchmark 与成本不同，不宜只看厂商单项分数 |
| 视频理解 | **Qwen4-Max** | Max 档首次官方确认视频输入（待独立验证）；Hy4 正式版为文本 + 图像，无视频输入口径 |

## SA 销售打法建议

### 我方优势切入点

1. **双档产品组合**：Qwen4-Max 覆盖旗舰代码工程与专业办公，27B 覆盖开源视觉、GUI 与私有化；Hy4（11-20）与 Hy4 flash（11-18）/ Hy4.1 flash（12-24）已开放权重，自部署路径已补齐——我方差异化转为 **Apache 2.0 宽松许可（27B）+ 27B 单机部署门槛 + 可关闭思考**，Hy4 系权重为 Tencent Hy License 且 770B/220B 门槛高。
2. **Qwen4-Max 的代际降本与规格证据**：单价较上代 -25%（SG $1.5/$4.5）、AA 单任务成本 $3.27（-67%）、缓存命中 $0.075（= 输入价 5%）、非思考 128K / 思考+回答 256K 输出预算、Max 档首次视频输入，适合围绕重度编码、长输出与多模态任务做价值验证；Work360 52.69 为自建口径须与 AA 并陈，TB 4.1 / DeepSWE 新数据须对齐版本和 harness，TB 2.1 / SWE-Pro 未公布，不引用 3.8-Max 旧分。
3. **27B 的生产可控性**：27B Dense、开放权重、三个百炼端点可调用，`enable_thinking=False` 实测有效，便于在时延、成本和部署方式之间做工程权衡。
4. **视觉不是单点能力**：Qwen4-Max 承担通用旗舰多模态并补齐视频输入（多模态 Agent 不再需 Flash/27B 分流视频流量），27B 承接 GUI/视觉专项，避免用单一旗舰价格覆盖所有视觉流量。

### 对方优势场景（需诚实应对）

- Hy4 已具备 **1M 上下文 + 图像理解 + Computer Use**，旧的“256K、纯文本、无 GUI”话术全部失效。
- Hy4 的 DeepSWE、SWE-Marathon、APEX-Agents 等厂商数据突出，办公协作、金融研究和专业软件操作有明确场景化投入。
- 按海外刊例，Hy4 ≈$0.90/≈$2.70 仍低于 Qwen4-Max SG $1.5/$4.5；需要用任务成功率、输出长度、缓存命中率和整体 token 账单证明 Qwen4-Max 的价值（其 AA 单任务成本已较上代降 67%）。
- 腾讯拥有 WorkBuddy、CodeBuddy、元宝、ima、企业微信等分发与数据回流渠道，生态协同是实际竞争力。

### 对方薄弱环节与采购验证点

- **开源已补齐，差异化仍在许可与门槛**：Hy4（11-20）/ Hy4 flash（11-18）/ Hy4.1 flash（12-24）均已开放权重，但均为 **Tencent Hy License**（非 Apache 2.0，含 MaaS 商业授权条款）；Qwen 27B 的 Apache 2.0 宽松许可、27B 低部署门槛与可关闭思考仍是可讲的差异。
- **第三方验证不足**：公开 benchmark 含内部任务集与多种 harness，采购前应使用客户真实任务做 shadow 压测。
- **轻量档已迭代**：Hy4.1 flash 2026-12-24 发布并开源（同价 ¥0.5/¥2，官方称较 Hy4 flash 提速 25%、token 消耗 -30%+，OSWorld 2.1 74.9%），高并发轻任务价格竞争加剧；Hy4 同步获更新（降低过度思考）。
- **输出上限差异**：Hy4 最大输出 64K，Qwen4-Max 非思考 128K、思考+回答总预算 256K；长报告、长代码生成场景应纳入验证。

### 禁用旧口径与推荐话术

- 不再使用“1M vs 256K”“Qwen 多模态 vs 混元纯文本”；也不再使用“Hy4 正式版权重未放出 / 不能自部署”（11-20 已开放，但需改讲 Tencent Hy License 商业条款与 770B 部署门槛，不可沿用“Apache 2.0 可自部署”口径）。
- 不再引用 3.8-Max 的 SWE-Pro 67.7 等发布期分数作为 Qwen4-Max 能力证据（不继承）；不再使用“Hy4 Flash 尚未发布”的过期表述。
- TB 跨代对比只用 TB 4.1 官方榜单：Qwen4-Max 45.15% vs Hy4 37.88%（各自 harness 不同）；不得把 3.8-Max 旧 TB 2.1 时期的 86.6 拿来与任何 TB 4.x 分数并列，也不把 OSWorld-Verified 84.3 与 OSWorld 2.1 78.9 直接比较。

> “Hy4 已经进入 1M、视觉和 Computer Use 阶段，在办公、金融和专业软件操作上值得认真评估。Qwen4-Max 的差异不只是单个旗舰分数，而是新一代旗舰的任务级降本（单价 -25%、AA 单任务成本 -67%、缓存命中仅输入价 5%）加上与 27B 的双档组合：前者承担复杂代码、专业办公与视频理解，后者以开放权重、可关闭思考和 GUI/视觉能力覆盖私有化与成本敏感流量。建议用同一批真实任务，同时比较成功率、时延、token 总账单和部署边界。”

## 底层逻辑

竞争已从 Qwen3.7 vs Hy3 时期的“上下文与模态代差”，转为同代 1M 多模态 Agent 的**任务级成本、模型组合、场景数据、交付形态与生态协同**之争。Qwen4-Max 与 Hy4 在旗舰层直接交锋；Hy4 系已全量开放权重，27B 的开放权重差异化转为 **Apache 2.0 宽松许可 + 低部署门槛 + 可关闭思考**；销售重点应从参数口号与刊例单价转向真实任务 PoC 和总拥有成本。

## 参考资料

- [本地知识库：Qwen 模型系列](../../maas/qwen.md)
- [本地知识库：腾讯混元系列](../../../knowledge/tencent/hunyuan.md)
- [Qwen4-Max 官方博客](https://qwen.ai/blog?id=qwen4-max)
- [Qwen4-Max 官方文档](https://help.aliyun.com/zh/model-studio/qwen4-max)
- [百炼模型上下架与更新](https://help.aliyun.com/zh/model-studio/newly-released-models)
- [百炼模型定价](https://help.aliyun.com/zh/model-studio/model-pricing)
- [Hy4 官方发布页](https://hunyuan.tencent.com/research/hy4)
- [Hy4 官方英文新闻稿](https://www.tencent.com/tencent-launches-hy4-joining-the-ranks-of-the-worlds-leading-open-source-ai-models/)
- [OpenRouter: tencent/hy4](https://openrouter.ai/tencent/hy4)（第三方平台价格与上下文，非正式版权重开放证明）
- [Hy4 官方 README（ModelScope）](https://modelscope.cn/models/Tencent-Hunyuan/Hy4)（权重 11-20 开放、Tencent Hy License、770B/49B 规格）
- [IT之家：腾讯 Hy4 正式开源](https://www.ithome.com/1/029/841.htm)（2026-11-20）
- [Hy4.1 flash 官方 README（ModelScope）](https://modelscope.cn/models/Tencent-Hunyuan/Hy4.1-flash)（2026-12-24 发布并开源，220B/12B）
- [IT之家：腾讯混元发布 Hy4.1 flash](https://www.ithome.com/1/046/799.htm)（2026-12-24，同价 ¥0.5/¥2、OSWorld 2.1 74.9%）

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-25 | 事实纠偏：Hy4（11-20）/ Hy4 flash（11-18）/ Hy4.1 flash（12-24）权重已开放（Tencent Hy License，非 Apache 2.0），新增 11-18/11-20 开源事实与无授权门槛提醒；清除“正式版权重未放出/自部署不可满足/开源仍缺”过期话术，改写 SA 打法与场景表；主推轻量档更新为 Hy4.1 flash（12-24，同价 ¥0.5/¥2，OSWorld 2.1 74.9%） |
| 2026-12-03 | 口径修订（全库 TB 4.1 规则）：TB 行改为官方 4.1 榜，双方厂商自报 TB 4.0 值并列标注；话术与场景推荐同步 |
| 2026-11-20 | 基准升级：Qwen3.8-Max → Qwen4-Max（2026-11-16 GA）；规格/定价/场景/话术派生结论全面重算——SG $1.5/$4.5（较上代 -25%）、缓存 $0.075、AA 单任务成本 $3.27（-67%）、非思考 128K / 思考+回答 256K 输出、Max 档首次视频输入、本体闭源（私有化旗舰短期仅 Qwen3.8-2.4T-A95B）；旧 TB 2.1 86.6 / SWE-Pro 67.7 等 3.8-Max 分数标注不继承，公开证据改为 Work360 52.69（自建）+ AA v5.0.1 43；另修正「Hy4 Flash 未发布」过期表述（11-16 已发布，开源仍缺）；同周口径修订（全库 TB 4.0 规则）：TB 行改用 4.0 双口径（官方博客 / 官方榜单）并补 Hy4 官方榜单值，旧 TB 2.1 分数停用；合并 inbox Qwen4-Max 对比素材——补充当前代 Coding 公开数据与北京参考价，清除“绝对分待补充”过期表述，保留版本与 harness 不可直比边界 |
| 2026-11-10 | 全面对比对象升级：Qwen3.7-Max/Plus vs Hy3 改为 Qwen3.8-Max / Qwen3.8-27B（开源版本）vs Hy4 正式版；重写定位、规格、Benchmark、定价、选型与销售话术，移除 1M vs 256K、多模态 vs 纯文本等过期结论，补充 Hy4 正式版权重未放出及跨 harness 分数不可直比口径 |
| 2026-08-14 | 校验修复：SUMMARY 中 Terminal-Bench 口径统一为 v2.1（74.5% vs 71.7%，原 69.7% 为 v2.0 口径混用） |
| 2026-07-08 | 更新 Hy3 正式版数据（2026-07-06 发布）：Benchmark 全面更新（SWE-Verified 78.0%、TB 2.1 71.7%、HLE 53.2、BrowseComp 84.2% 等）；定价更新为 ¥1/¥4；开源协议更新为 Apache 2.0；销售打法新增"对方优势场景"诚实应对段落 |
| 2026-06-22 | 补充：概览对比表 Max 多模态列加脚注（qwen3.7-max-2026-06-08 快照支持视觉输入） |
| 2026-06-11 | 初始创建：Qwen3.7-Max/Plus vs Hy3-preview 选型对比。来源：inbox/ai-knowledge-by-qoder-ai-native-agent-20260611.md |
