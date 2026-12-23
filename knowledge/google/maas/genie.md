# Genie 世界模型系列

> 最后更新: 2026-12-23
> 所属厂商: Google（Google DeepMind）
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: Google DeepMind 实时交互世界模型系列；当前代 Genie 4 在 Gemini API（Live Interactions API，`v1beta`）以流式方式逐帧生成可由键盘与会话中文本实时操控的 720p 世界，并同步输出原生立体声音频
**当前主推**:
- 专用（当前唯一开放 API 的代际）🚩：`genie-4`——第一人称可漫游世界生成、键盘行走/视角控制与会中文本事件干预，附带环境音、音效与交互对话

**适用**: 交互式体验原型、空间概念可视化、游戏与世界观早期概念验证、机器人与具身 Agent 模拟环境研究
**不适用**: 固定时长离线视频成片与剪辑（改用 Gemini Omni 离线视频模型）；需要持久 3D 网格、精确几何尺寸或超长连续模拟的场景；需要 function calling / `system_instruction` / 语音输入的对话式 Agent
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 优先选用场景 |
|------|------|--------------|
| `genie-4` 🚩 | 专用（当前唯一开放公开 API 的 Genie 代际） | 键盘实时操控漫游 + 会话中自然语言改变天气/光线/物体/事件、带原生同步立体声音频的交互演示与模拟环境原型 |

> 📌 **历史模型**：Genie 1 / 2 / 3 均为未开放公开 API 的研究代际（官方仅提供研究展示与受限体验），无公开 API Model ID，不列入主推表；演进脉络见下节。

## 模型演进与迭代方向

**演进主线**: 2D 潜在动作世界生成 → 单图可控 3D 环境 → 实时 720p 通用世界模拟 → 融合 Gemini Omni Flash 基座与 Gemini 推理的原生音频交互世界，并首次向开发者开放付费 API（据官方定位归纳）

| 模型 / 版本 | 发布时间 | 关键技术变更（相对前代） | 能力与成本影响 | 迭代方向 / 产品意图 |
|-------------|----------|--------------------------|----------------|---------------------|
| Genie 1 | 2024-02-23（论文发布） | 首个从无标注视频无监督学习潜在动作（latent action）的生成式交互环境方法，生成多样化 2D 世界 | 研究原型，未开放公开 API；确立从视频学习动作可控性的路线 | 官方：基础世界模型概念验证 |
| Genie 2 | 2024-12-04 | 从单张提示图（官方示例为 Imagen 3 生成图）生成动作可控 3D 环境，支持键鼠输入，模拟跳跃/游泳、物体交互、角色动画与其他智能体行为 | 官方称可生成最长约一分钟的一致世界；未开放公开 API | 官方：为具身 Agent 提供无限训练与评估环境、交互体验快速原型 |
| Genie 3 | 2025-08-05 | 首个支持实时交互的通用世界模型；文本 prompt 实时导航，720p / 24 fps，官方称一致性可维持数分钟；提出可提示世界事件（promptable world events） | 分辨率、实时交互与一致性较 Genie 2 提升；未开放公开 API | 官方：迈向通用模拟与 AGI 训练环境 |
| Genie 4 | 2026-10-27（发布）<br>2026-11-19（Gemini API 付费档上线） | 基于 Gemini Omni Flash 适配，叠加 Gemini 推理维持世界状态一致性与实时转向；原生同步音频（环境音、音效、音乐、交互对话）；接入 Live Interactions API 流式协议 | 首次向开发者开放付费 API（按视频输出 token 计费，单价见[定价概览](#定价概览)）；会话时长硬顶与最佳一致窗口约束见[API 使用边界](#api-使用边界) | 官方：交互体验原型、空间概念可视化、机器人/AI Agent 模拟训练；消费侧经 Project Genie 分发 |

## 当前型号规格

| 模型 | Model ID | 输入模态 → 输出模态 | 最大输出 | 知识截止 | 推理控制 |
|------|----------|---------------------|----------|----------|----------|
| Genie 4 | `models/genie-4`（亦接受 `genie-4`），`api_version="v1beta"` | 文本 + 参考图像（单张 16:9，可选）+ 实时键盘动作事件（`user_action`）→ 16:9 1280×720（720p）24 fps 视频 + 48 kHz 16-bit 立体声音频 + 文本事件；**不支持音频输入** | 单会话最长 120 秒视频流（按 240 视频 token/帧计）；文本输出 token 上限 `[⚠️ 待补充]` | 未公布 | 无文本 LLM 式 thinking 档位；`system_instruction` 被接口拒绝，世界行为由 `world_setup` 与 `input` 文本驱动 |

## 核心能力

| 能力 | 适用型号 | 说明 |
|------|----------|------|
| 实时逐帧世界生成 | `genie-4` | 非预渲染视频片段，根据连续输入实时预测并流式输出下一帧；WebSocket 下以 `step.delta` 返回 base64 JPEG 帧与 48 kHz PCM16LE 双声道音频块，浏览器 WebRTC 下媒体轨直挂 `<video>`（音频 Opus 轨） |
| 键盘与镜头操控（`user_action`） | `genie-4` | `action` 支持 `key_down` / `key_up` / `key_click`；`input` 支持 `key_w/a/s/d` 与 `arrow_up/down/left/right` 驱动移动和视角；schema 另接受 `key_e`、`space`（官方说明内置行为有限，自定义动作建议映射为文本 `input`） |
| 会话中自由文本改世界（mid-session steering） | `genie-4` | 会话进行中发送 `input` 事件或纯字符串，实时改变天气、光线、危险事件、物体状态及 NPC 台词与行为 |
| 原生同步立体声音频 | `genie-4` | 与世界同步生成 48 kHz 立体声音频，涵盖环境音、音效、角色对话与音乐；音频已并入视频 token 费率计费 |
| 世界初始化（`world_setup`） | `genie-4` | 连接后首个必发客户端事件，支持文本 `world_prompt`、顶层 `reference_image`（16:9 横版推荐）或两者组合 |
| 世界状态一致性推理 | `genie-4` | 官方称由 Gemini 推理维持模拟连贯性（滚动视觉视野而非存储持久 3D 网格）；最佳一致性集中在前 45–90 秒 |

## API 使用边界

> 依据：Google 官方 `google-gemini/gemini-skills` 仓库 `genie-4-live-world/SKILL.md`、官方 Model Card，以及官方文档转述交叉源（见[参考资料](#参考资料)）。平台：Gemini API Live Interactions API（`v1beta`）。

| 适用型号／平台或接口 | 触发条件 | 实际行为 | 接入建议 |
|----------------------|----------|----------|----------|
| `models/genie-4` 接口路径 | 走经典 `generateContent` 或对话式 Live API，或使用早期抢先体验模型 ID | 不通过这两条路径提供服务；早期抢先体验 ID 已由 `models/genie-4` 取代 | 先 `interactions.create(model="models/genie-4")`，再 `interactions.connect(interaction_id, ...)`，固定 `api_version="v1beta"`；SDK 要求 `google-genai >= 3.5.0`（Python ≥3.11）或 `@google/genai >= 3.5.0`（Node.js ≥22） |
| `models/genie-4` 不支持功能 | 请求携带音频输入、function calling / tools、Google Search grounding、structured output（`response_format`）或 `system_instruction` | 官方 SKILL.md 明确列为拒绝（rejected）；Maps grounding、code execution、file search、URL context 据官方文档转述源亦不支持 | 世界控制只走 `user_action` 与文本 `input`；工具编排、参数校验与外部记忆放在客户端/服务端应用层 |
| 会话时长与不可恢复 | 会话跑满 120 秒，或会话已完成 / 取消 / 过期后尝试恢复 | 会话硬顶 120 秒，且不支持恢复（resumption）；结束后无法在原世界继续 | 长体验由应用层在结束后新建 interaction 并重发 `world_setup`；视觉稳定性在 60–90 秒后即开始下降 |
| 世界漂移与物体恒常性 | 运行超过 45–90 秒、多次复杂 prompt 编辑、场景大范围导航，或物体离开视野较久（文档转述口径为 ≥8 秒） | 视觉细节与物体位置/恒常性漂移、离开又转回后背景建筑可能重排；文字、时钟、精确物体计数易失真；无持久 3D 网格 | 单次核心交互控制在 45–90 秒内；不用于精确空间测量、尺寸还原或工程制图 |
| 服务端持续计费（成本陷阱） | 关闭浏览器标签、直接断开 socket、调用 `detach()`，或 Python 退出 `async with` 但未调 `complete()` | 仅分离本地传输连接，服务端生成与视频 token 计费不立即停止 | 退出必调 `await conn.complete()`（JS 为 `session.complete()`）或 `conn.cancel()`，并消费事件至 `interaction.completed`；服务端兜底调 `interactions.cancel` |
| WebRTC 参考图 64 KB 上限 | 通过 WebRTC `session.send` 在 `world_setup` 发送 `reference_image` | WebRTC JSON 走 SCTP DataChannel（上限 65,536 字节），base64 膨胀后超限导致发送失败 | 参考图缩放至 1280×720 或 640×360 并压缩 JPEG 至原始 <42 KB（base64 <56 KB），确保 JSON <65,536 字节；或改用 WebSocket 传输 |
| `world_setup` 字段结构 | 把 `reference_image` 嵌套进 `world_prompt` 内，或给 `world_prompt` / `reference_image` 对象额外加 `"type"` 字段 | 协议结构非法（`reference_image` 必须是与 `world_prompt` 平级的顶层字段） | `world_prompt` 写 `{"text": "..."}`（或纯字符串），`reference_image` 同级写 `{"mime_type": "image/jpeg", "data": "<base64>"}` |
| 地域与网络 RTT 敏感 | 客户端到推理集群往返时延 RTT >150 ms 或 >333 ms | >150 ms 时键盘转向出现可感知滞后；>333 ms 时输出帧率可能跌破 24 fps（800 ms RTT 时趋近 ~10 fps）。付费档在 Gemini API 支持区域均可调用，专用服务集群位于美国、西欧、日本 | 面向北美、西欧/中欧、东亚（日/韩/台等）低 RTT 用户体验最佳；跨洋部署前必须实测用户侧 RTT |
| 内容安全与版权过滤 | 提示词或参考图含可识别真人、公众人物或受版权保护品牌 | 输入可能被拦截，或流式会话被直接终止；所有输出帧均带不可感知 SynthID 数字水印 | 使用原创或已授权参考素材；业务侧处理 `error` 事件与流意外关闭 |
| 流式读取与按键生命周期 | 同一连接并发启动多个 `receive()`、外层套 `while True` 重复订阅，或窗口失焦未释放按键 | 每个连接同一时刻只允许一个活跃 `receive()` 迭代器；`receive()` 本身跨 step 持续输出直至 `completed`/`canceled`/`detach`；按住未释放的键会持续生效 | 每个连接只跑一个后台消费循环；忽略 `KeyboardEvent.repeat`，并在 `window` `blur` 时对全部按住键补发 `key_up` |
| 首帧与操控响应时延 | 从发送 `world_setup` 到首帧、按键生效、文本事件生效 | 官方文档转述口径：首帧约 5–9 秒，原生移动反馈约 0.2–0.5 秒，会话中文本指令生效约 1–2 秒（`ai.google.dev` 本次直连超时，未直读原文） | UI 设计首帧加载过渡态；交互预期按「流式生成世界」而非本地游戏引擎设定 |

## 定价概览

| 模型 | 输入价格 | 输出价格 | 缓存读取（缓存输入 Cache Input） | 备注 |
|------|---------|---------|----------------------------------|------|
| `genie-4` | $1.50 /1M tokens（文本与参考图像） | 文本：$9.00 /1M tokens<br>视频（含同步音频）：$17.50 /1M tokens | 不支持（context caching 不可用） | 视频按 240 token/帧计费，24 fps 即 5,760 token/秒，折合 **≈$0.1008/秒、≈$6.05/分钟**（官方简写 ~$0.10/秒）；满 120 秒会话视频输出约 $12.10。仅付费档计费，不支持 Free tier、Batch API、Flex inference、Priority inference，无折扣档 |

> 定价来源：[Gemini API 官方定价页](https://ai.google.dev/gemini-api/docs/pricing) 与 [Genie 4 模型文档](https://ai.google.dev/gemini-api/docs/models/genie-4)，核实日期：2026-12-23。
> 信源说明：官方定价页与 `ai.google.dev` 正文本次直连超时，上表价格与排除项由官方 `genie-4-live-world` SKILL.md 直接载明的单价，与两家完整转述官方定价页的第三方页面（mihata.jp、Data Studios）三方交叉核对一致；对客正式报价前建议再开官方定价页复核一次。

## 平台接入与生命周期

| 模型 | 平台 / 区域 / 接入路径 | 当前状态及可用条件 | 已确认的弃用 / 退役日期或路由 |
|------|------------------------|--------------------|-------------------------------|
| `genie-4` | Gemini API（Live Interactions API，`v1beta`）；付费档在 Gemini API 支持区域内可调用，专用服务集群位于美国、西欧、日本 | 在售 / 可用（2026-11-19 上线付费档）；需付费档 API Key；不支持 Free tier、Batch / Flex / Priority | 早期抢先体验 world-model ID 已由 `models/genie-4` 取代（官方 SKILL.md 迁移说明） |
| `genie-4` | Google AI Studio（Live playground、交互画布与 starter apps） | 可用（官方提供交互试玩与起始应用；实际调用仍需付费档计费资格） | — |
| Genie 4（消费侧） | Project Genie（`labs.google/projectgenie`） | Model Card 标注通过 Project Genie 分发，2026-11-18 官方文章发布支持会话中提示改世界；具体消费者订阅档位资格 `[⚠️ 待核实]` | — |
| 模型权重 | 开源渠道 / 自托管 | 闭源，未开放模型权重，仅提供官方托管 API 与产品入口 | — |

**限流配额（按计费层级，官方 SKILL.md 口径）**：

| 计费层级 | 并发会话数 | 每日请求数（RPD） |
|----------|------------|-------------------|
| Free tier | 不支持（0） | 不支持 |
| Tier 1 | 2 | 50 |
| Tier 2 | 5 | 250 |
| Tier 3 | 10 | 1,000 |

> 浏览器安全接入规范：禁止把 `GEMINI_API_KEY` 下发到前端；由后端创建 interaction 并通过 `interactions.authTokens.create`（Python 为 `auth_tokens.create`）签发交互级临时令牌（`auth_tokens/...`），前端以该 `auth_token` 作为 `apiKey` 初始化客户端后调用 `connect()`。

## 适用场景

### 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 展会 / 门店 / 线上即席交互漫游体验 | `genie-4` | 将单次体验裁剪在最佳一致窗口内，配合服务端临时令牌与 `complete()` 强制收尾控制成本与时长 |
| 游戏关卡、世界观与空间设计情绪原型 | `genie-4` | 支持文本/参考图起手与会中文本改天气/光线/事件；官方提示指南推荐第一人称步行视角（稳定性优于第三人称与高速载具），音频提示写具体接触拟音（如碎石脚步、水拍岸）而非持续背景音乐或引擎轰鸣 |
| 机器人 / 具身 Agent 模拟环境早期研究 | `genie-4` | 官方博客与 Model Card 明确定位方向之一；适合验证交互与视觉多样性假设，需自行接受无精确几何网格与会话时长限制 |

### 不适用（选填）

| 场景 | 涉及型号 | 原因 / 替代选择 |
|------|----------|-----------------|
| 固定时长、可精确复现的广告/影视成片或多轮视频剪辑、超分放大 | `genie-4` | 逐帧生成且世界状态会漂移、不可精确复现；官方文档推荐改用 Gemini Omni 1.2 Flash 等片段式视频生成模型 |
| 需 function calling、联网 grounding、`system_instruction` 或用户语音输入的 Agent | `genie-4` | 见「API 使用边界」功能拒绝项；改用 Gemini Live 或文本多模态模型承担 Agent 逻辑，将 Genie 4 作为外部世界渲染端 |
| 需连续运行数分钟以上且保持场景几何不变的持久空间（如精确房产导览） | `genie-4` | 受 120 秒硬顶、不可恢复与滚动视野漂移限制（见「API 使用边界」） |

## 型号深度笔记

### Genie 4
- 来源：官方 Model Card（`deepmind.google/models/model-cards/genie-4/`）、blog.google 2026-11-19 发布文、官方 `genie-4-live-world` SKILL.md
- 技术血统与分工：Model Card 明确其「built on top of Gemini Omni Flash and uses Gemini for reasoning and real-time steering」，硬件与软件栈继承 Gemini Omni Flash（Model Card 未单列参数与芯片配置）；整体为原生多模态 transformer，训练数据包含视频、音频、图像与文本。Frontier Safety 评估中官方将其归入 Gemini 3 系列评估框架（援引 Gemini 3.1 Pro 与 3.7 Flash 结果，判定未达到 Tracked / Critical Capability Level）。
- 能力为什么更强：相比 Genie 3，新增原生同步音频与交互对话、会话中实时文本改世界（mid-session prompt steering），官方人评与自动评测结论为在照片真实感（photorealism）、运动流畅度（fluid movement）和实时操控/文本转向响应上「显著提升」。**注意**：官方仅公布定性对比结论，未公布数值型 Benchmark 分数，也未发布技术报告；Model Card 行文保留「preview / early research」表述，而 Gemini API 发布口径为 2026-11-19 付费档上线，接入状态以[平台接入与生命周期](#平台接入与生命周期)为准。
- 成本归因：总成本主要由视频输出秒数驱动（折算秒价与满时长会话费用见[定价概览](#定价概览)），输入文本与提示词开销占比极低；因此账单由「单次会话时长 × 并发会话数 × 是否及时调用 `complete()`」决定，未显式结束的服务端孤儿会话是最大浪费源。底层推理算力成本结构未公开。

## 参考资料

- [Genie 4 官方 Model Card](https://deepmind.google/models/model-cards/genie-4/)（架构血统、训练模态、定性评测结论、已知局限、SynthID 与安全评估）
- [Genie 4 is now available on the Gemini API — blog.google](https://blog.google/innovation-and-ai/technology/developers-tools/genie-4-in-gemini-api/)（2026-11-19，Gemini API 与 AI Studio 上线公告）
- [Google 官方 Gemini Skills：genie-4-live-world/SKILL.md](https://github.com/google-gemini/gemini-skills/blob/main/skills/genie-4-live-world/SKILL.md)（Model ID、协议事件、键位枚举、限流、RTT 阈值、拒绝参数、计费与 `complete()` 语义一手依据）
- [Google 官方 Cookbook](https://github.com/google-gemini/cookbook)（Genie 4 quickstart 索引）
- [Gemini API 官方 Genie 4 文档](https://ai.google.dev/gemini-api/docs/genie) / [模型页](https://ai.google.dev/gemini-api/docs/models/genie-4) / [定价页](https://ai.google.dev/gemini-api/docs/pricing)（本次正文直连超时，以搜索摘要与下方转述源交叉核对）
- [DeepMind Genie 4 发布博客](https://deepmind.google/blog/genie-4-a-new-generation-of-world-simulation/)（2026-10-27 发布）与 [Genie 4 上线博客](https://deepmind.google/blog/genie-4-is-now-available/)（2026-11-18）
- [DeepMind Genie 3 官方博客](https://deepmind.google/blog/genie-3-a-new-frontier-for-world-models/)（2025-08-05）· [Genie 2 官方博客](https://deepmind.google/blog/genie-2-a-large-scale-foundation-world-model/)（2024-12-04）· Genie 1 论文《Genie: Generative Interactive Environments》（2024-02-23）
- 第三方转述交叉源（引用官方定价页/文档）：[mihata.jp 定价与限制拆解](https://mihata.jp/en/column/genie-4-api-pricing) · [Data Studios 定价与会话机制拆解](https://www.datastudios.org/post/google-genie-4-gemini-api-pricing-6-per-minute-17-50-video-tokens)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-23 | 新建：Genie 世界模型系列建档（当前 API 型号 Genie 4）；一手源为官方 Model Card 与官方 GitHub `genie-4-live-world` SKILL.md；`ai.google.dev` 正文直连超时，缓存/推理模式排除项与延迟细节经两家转述官方文档的第三方源交叉核实，待官方页可直访后复核首帧时延与消费侧订阅门槛 |
