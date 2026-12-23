# HappyOyster

> 最后更新: 2026-12-23
> 所属厂商: 阿里云
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 阿里 ATH（Alibaba Token Hub）研发、阿里云百炼提供推理服务的实时交互开放式世界模型；通过 Open API 预制/管理世界、客户端 SDK 经 RTC 实时进房交互，体验结束后可导出回放 MP4，区别于 HappyWan 等离线异步成片的视频生成模型。当前百炼主推 Adventure 1.5，Directing 与 Acting 为独立部署与接口的体验模式。
**当前主推**:
- 🚩 世界探索（Adventure）：`happyoyster-1.5-adventure`——横屏首帧 + prompt 创建可复用世界，支持移动/视角/预设动作与自由文本实时控制，适合可玩世界、互动展示与虚拟导游

**适用**: 互动游戏原型/可玩世界、互动展览与教育模拟、品牌互动营销、虚拟导游/文旅
**不适用**: 无交互价值的确定性离线批量成片（改用 HappyWan 等离线视频线）；需要暂停、回溯或剧情分支重拍（Adventure 不支持，改用 Directing 模式，见[三种体验模式分工](#三种体验模式分工adventure--directing--acting)）
<!-- SUMMARY_END -->

> 来源与口径说明：规格、API 边界与原价来自 2026-12-23 官方文档、百炼上架记录与 QwenCloud 模型页；实测现象来自用户提供的 2026-12-23 新加坡 Workspace 测试记录（已脱敏）；工程推断、经济推断与算术对应推断均逐处显式标注。模型参数规模与网络架构未公开。

## 当前主推模型

| 模型 | 定位 | 优先选用场景 |
|------|------|--------------|
| 🚩 `happyoyster-1.5-adventure` | Adventure 世界探索当前推荐档（在售主力） | 需要第一/第三人称自由移动、转向、预设动作，并在探索途中用自然语言改变天气、光线、氛围、角色行为或剧情事件的实时互动场景 |

> 📌 **历史型号**：`happyoyster-1.0-adventure` 仍在售、未退役，但仅支持 480p、固定 60/90/120 秒时长且不支持自由文本指令，不建议新项目选用（差异见[模型演进与迭代方向](#模型演进与迭代方向)与[历史型号](#历史型号)）。
>
> 📌 **同系列其他模式**：Directing（实时导演）与 Acting（角色演绎）独立部署、独立接口。本次素材仅收录其模式级能力与边界，未收录其百炼在售 Model ID 与型号级规格，暂不列入型号主推表 `[⚠️ 待补充：Directing / Acting 百炼在售 Model ID 与规格]`，模式选型见[三种体验模式分工](#三种体验模式分工adventure--directing--acting)。

## 模型演进与迭代方向

**演进主线**: 从基于首帧与文本的实时漫游探索（早期 beta 名 Wandering → Adventure 1.0），升级到“运动/视角/动作控制 + 自由文本语义干预 + 更长会话与更高分辨率”的世界探索（Adventure 1.5），并向 Directing（叙事导演）与 Acting（角色陪伴）分模式产品化。

| 模型 / 版本 | 发布时间 | 关键技术变更（相对前代） | 能力与成本影响 | 迭代方向 / 产品意图 |
|-------------|----------|--------------------------|----------------|---------------------|
| Adventure 1.0（`happyoyster-1.0-adventure`） | 2026-09-17（百炼上架） | 基于多模态文本/图像输入生成世界，支持实时交互、位移和镜头控制；预设动作键为 `SPACE/J/K/L`，`status` 接口动态返回场景动作池 | 仅 480p；体验时长仅 60/90/120 秒；不支持自由文本指令 | 官方：确立 Adventure 世界探索形态（beta 期称 Wandering） |
| Adventure 1.5（`happyoyster-1.5-adventure`） | 2026-12-15（产品发布）/ 2026-12-22（百炼上架） | 分辨率增加 720p；预设动作改为 11 个语义枚举；新增 HTTP `instruct` 与 SDK `sendInstruct` 自由文本指令；进房协议由 `wanderV2` 变为 `wanderV3`；创建返回新增 `model`，进房返回新增 `model`/`resolution`/`width`/`height`；时长上限延至 10 分钟 | 从仅改变运动/视角扩展到改变环境与叙事状态；480p 单价不变（同价增能并新增 720p 档，单价见[定价概览](#定价概览)） | 官方：让视频从单向观看走向实时沉浸式互动；长程多轮一致性仍属官方承认的开放问题 |

> 上架补充：Adventure 1.5 在百炼的北京、新加坡（部署范围 International）、美国弗吉尼亚（部署范围 Global）三地域于 2026-12-22 同日上架；QwenCloud 模型广场标记 NEW 在售。

## 当前型号规格

| 模型 | Model ID | 输入模态 → 输出模态 | 最大输出 | 知识截止 | 推理控制 |
|------|----------|---------------------|----------|----------|----------|
| HappyOyster 1.5 Adventure | `happyoyster-1.5-adventure` | Text + Image → Video（RTC 实时视频流 + 结束后 MP4 产物） | 非 token 输出模型：单局体验上限 `maxExperienceTimeSec` 60–600 秒（进房指定）；输出档位 480p / 720p | 未公布 | 无 LLM thinking 开关；控制面为 `sendCommand` 预设操控 + 自由文本指令 |

| 规格项 | `happyoyster-1.5-adventure` 核实口径 |
|--------|-------------------------------------|
| 世界 prompt | 必填，中英文，≤2000 字符（按 Unicode 码点计数），超限/空白返回 `400000` |
| 首帧 `firstFrameImage` | **必填**，`url` 与 `base64` 二选一互斥；JPG/JPEG/PNG/WebP；**横屏且宽/高 1.5–2.0**；大小**严格小于 30 MB**；base64 解码后总像素 ≤ 4096×4096 |
| 视角 `perspective` | **创建 World 必填**：`first_person` / `third_person`（缺失返回 `400000`） |
| 分辨率与画幅 | `resolution` 在**创建 World 时指定** `480p` / `720p`（未传默认 480p），锁定到该 World；输出画幅跟随首帧比例，分辨率是档位而非固定像素宽（实测 16:9 首帧 720p 输出 1296×720） |
| 体验时长 | 进房 `enter-travel` 传 `maxExperienceTimeSec`：60–600 的任意 JSON 整数（含端点，默认 60），到点服务端自动结束；是**上限而非最低计费时长** |
| 官方宣传帧率 | 上架宣传材料标注最高 720p、24 fps；模型信息页无 fps 入参，输出帧率不可自定义 |
| 能力开关 | 实时交互：支持；衍生世界创建：支持（`refWorldId`）；时间线控制（Timeline Control）：**不支持**；模型缓存 Cache：**不支持**（能力表 `Cache: Unsupported`） |
| 平台与控制台限制 | 百炼控制台「模型体验」（Model Experience）：不支持；Function Calling / Web Search / Batches / Fine-tuning：不支持；LLM 式上下文/最大输入输出 token 字段官方均为 `—` |
| 音频口径边界 | Adventure 1.5 官方 API 模型卡输入模态仅列 Text、Image、输出仅列 Video。媒体宣传中的“语音交互/音画同步”对应官网产品或 Acting 模式能力，不可直接写成 Adventure 1.5 API 已确认语音入参 |

## 核心能力

| 能力 | 适用型号 | 说明 |
|------|----------|------|
| 世界预制、复用与凭证签发 | Adventure 1.5 / 1.0 | 服务端主 Key 创建 World 并轮询至 `ready`，用 `get-travel-credential` 换一次性 ticket（固定 1800 秒，实时换实时下发、不落长期库）；换 ticket 本身**不创建 Travel**，实际进房通过 `enter-travel` 完成 |
| 实时移动、视角与预设动作 | Adventure 1.5（1.0 动作集不同） | 客户端 SDK `sendCommand` 经 **RTC DataChannel** 发送 `{translation, rotation, interaction}`，方向/视角/动作无服务端 HTTP Open API。1.5 动作枚举（11 个，区分大小写）：`ATTACK`、`JUMP`、`SPRINT`、`STAND_UP`、`CLAP`、`SIT_DOWN`、`PICK_UP`、`WAVE`、`THUMBS_UP`、`LIGHTS_ON`、`HONK` |
| 自由文本指令 | **仅 Adventure 1.5** | HTTP `POST .../travels/instruct` 或 SDK `sendInstruct` 改变天气、光线、场景氛围、角色行为或剧情事件；异步解析并应用到后续生成轮次，结果通过查询 Travel 状态的 `userInstructions` 获取。1.0 不支持自由文本指令 |
| 衍生世界创建 | Adventure 1.5 / 1.0 | 创建 World 时传 `refWorldId`（加密 World ID）；仅限**同主账号、同模型版本**的 Adventure World，跨版本/跨模式/跨主账号返回 `403001` |
| 录制回放与四路产物 | Adventure 1.5 / 1.0 | Travel 正常结束进入 `completed` 后异步合成。四路产物：`original`（录制原片；原片 URL 不可用会导致产物接口返回 `404000`）、`withWatermark`（仅水印）、`withInstruction`（**探索交互贴图版，不是文本指令字幕版**）、`withInstructionAndWatermark`（探索交互贴图 + 水印，官方推荐对外交付）；产物侧另提供 `durationSec` 与已结算体验计费时长 `billingDurationSec` |

### 三种体验模式分工（Adventure / Directing / Acting）

三种模式独立部署、接口相互独立；World 与 Travel 严格归属创建时的模型与模式。

| 维度 | Adventure 世界探索（1.5 / 1.0） | Directing 实时导演 | Acting 角色演绎 |
|------|-------------------------------|-------------------|-----------------|
| 典型输入 | Prompt + 横屏首帧（必填） | Prompt 或结构化剧本 `scriptlist` + 横屏首帧（simple 子模式可选首帧、scriptlist 必填；可选参考图锁定角色/道具） | Prompt + 首帧（必填） |
| 画幅规则 | 跟随首帧（横屏 1.5–2.0） | 跟随首帧；`aspectRatio` 入参会被忽略 | 默认竖屏 9:16，可显式传 `16:9`；首帧宽高比须匹配目标画幅，否则 `400000` |
| 交互方式 | 方向/视角/动作 `sendCommand`；1.5 另支持自由文本 | 文本指令 / `sendInstruct` / 服务端 `update-script` 更新剧本（`scriptlist` 与 `update-script` 仅服务端接入） | 语音或文本交流 + `sendInstruct`；官方指南称角色长相、服饰、嗓音、性格约 3 分钟保持不变；不支持 `sendCommand` |
| 时间线控制 | **不支持暂停/恢复/回溯**（SDK 调用返回 `103003`，无 `paused` 状态） | **支持暂停、恢复、回溯与分支创作** | 支持暂停/恢复，**不支持回溯** |
| 优先场景 | 可玩世界/游戏原型、虚拟导游、教育模拟、互动展示 | 互动短剧、影视预演、多分支剧情、内容平台二创 | 竖屏陪伴、虚拟人视频通话、角色对戏 |

> 注：当前百炼上架可查的模式型号信息以 Adventure 1.5 / 1.0 为准；Directing 与 Acting 的百炼在售 Model ID 与价格未在本次素材中收录 `[⚠️ 待补充]`。模型 ID 选择、URL 版本与三模式接口不可混用。

## API 使用边界

以下适用于阿里云百炼 Open API 与官方客户端 SDK（Android / iOS / Web），不外推到 HappyOyster 官网产品：

| 适用型号／接口 | 触发条件 | 实际行为 | 接入建议 |
|----------------|----------|----------|----------|
| Adventure 全接口：URL 版本绑定 | 请求地址与 World/Travel 创建时的模型版本不一致（1.5 路径为 `/api/v2/apps/happyoyster-1.5-adventure/openapi/v1/...`，1.0 为 `happyoyster-1.0-adventure`） | World 侧跨版本/跨账号/已删除返回 `403001`；Travel 侧跨版本/跨账号返回 `404000`（跨模型/跨版本不泄露资源是否存在）。`enter-travel` 误传 `model` / `resolution` 会被忽略 | 服务端持久化 `encryptedWorldId` 时同时记录其创建版本，所有后续轮询、换票、进房、`status`/`instruct`/`end`/`artifacts` 都走同一版本路径。把 1.0 场景放到 1.5 时不能用 `refWorldId`，须用 1.5 地址带原始 `prompt`、`perspective`、`firstFrameImage` 重新创建 World |
| 创建 World：图片与参数校验 | 首帧非横屏、宽高比不在 1.5–2.0、大小未严格小于 30 MB、URL 非公网可达或路径含扩展名时非 jpg/jpeg/png/webp；文本/图片违规 | 参数/格式问题触发校验失败（如 `400000`）；文本/内容安全拦截 `403004`；图片版权/IP 校验失败 `403005`。URL 模式异步创建可能先返回 `generating`，随后因图片校验失败转 `failed` | 上传前本地裁好横屏比例与体积；`url` 与 `base64` 二选一且互斥；创建后轮询构建状态直至 `ready` 或 `failed` 才继续换票，不能只看创建请求返回了 `encryptedWorldId` |
| `enter-travel`：时长参数与分辨率锁定 | `maxExperienceTimeSec` 传字符串/小数或超 60–600 范围；进房误传 `resolution` | 非整数 `400003`、超范围 `400004`；`resolution` 继承 World 创建档位，进房不接收该参数（误传被忽略） | `maxExperienceTimeSec` 传 JSON 整数（1.5 默认 60），把它当会话硬上限而非最低计费时长；换分辨率需重新创建对应 World |
| Adventure 时间线控制 | 调用暂停/恢复/回溯 HTTP 路径或 SDK `pause()` / rewind | Adventure 无 `paused` 状态：pause/resume/rewind HTTP 路径不可用；SDK 对 Adventure 调 pause 返回 `103003`（1.5/1.0 均不支持 pause/resume/rewind）。客户端本地播放器 `PAUSED` 不等于服务端 Travel 暂停 | 不为 Adventure 设计暂停恢复状态机；需要暂停/回溯改用 Directing。客户端本地暂停播放期间服务端仍可能生成计费 |
| 1.0 → 1.5 操控指令迁移 | 沿用 1.0 动作键或按 1.0 动作池渲染 UI | 1.0 动作为 `SPACE/J/K/L` 且 `status` 返回 `characterActions` / `environmentActions` 场景动作池；**1.5 这两个字段固定返回 `[]`**，动作改为 11 个语义键（无 `CROUCH` 下蹲项） | 客户端按 `enter-travel.data.model` 分支：1.5 由宿主 App 固定提供 11 动作按钮与文本输入框，隐藏 1.0 动作池轮询 UI；进房版本按返回 `version`（1.5 固定 `wanderV3`）走对应 SDK 协议 |
| `sendCommand`（SDK 专属） | 期望用服务端 HTTP 调移动/转向；或跨端混用键值 | 移动/视角/动作只能由客户端 SDK 经 RTC DataChannel 发送，参数按端区分大小写。Web 移动为 `Front`/`Back`/`Left`/`Right`（斜向 `Front_Left` 等），视角为 `Mouse_Up`/`Mouse_Down`/`Mouse_Left`/`Mouse_Right`，动作传 1.5 语义键（如 `WAVE`） | 按目标平台查[Adventure 控制指令](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-control-commands)表，严格匹配大小写；合并成 `{translation, rotation, interaction}` 一次调用，按住期间按帧发送，松开某方向设 `None` 并补发一次；以 `enter-travel` 返回的 `version`（1.5 为 `wanderV3`）对应协议处理 |
| 自由文本 `instruct` 受理与状态语义 | 把 `accepted=true` 或 `EXECUTED` 当成画面已改变；高频重复提交相同文本 | `accepted=true` 仅表示 HTTP 同步受理；服务端异步解析并经排队、推理轮次调度应用，存在同文本去重与冷却合并机制。`userInstructions` 中 `EXECUTED` 的精确定义是“**已确认发布到推理会话并写入预期生效时间区间；实际画面变化在对应时间段呈现**”，也可能出现“服务端判定无需改动场景而跳过”的 `DEPRECATED` | 以查询 Travel 状态返回的 `userInstructions` 为准，并观察生效时间区间；不要高频重发相同文本；输入文本/内容安全未过审返回 `403004` |
| `instruct` 生效时间字段 | 把 `relativeStartTimeMs` 当处理耗时或效果持续时长 | `relativeStartTimeMs` / `relativeEndTimeMs` 是**预计生效的起始/结束毫秒（相对本局时间轴）**，在“确认发布且已取得轮次和媒体步长后”写入 | 不要直接拿相对时间轴位置当“提交到画面的墙钟响应延迟”；对照导出 MP4 画面时，注意本局时间轴与 MP4 封装时间轴零点可能存在偏移（实测排查见[型号深度笔记](#型号深度笔记)） |
| 鉴权与响应解包 | 用临时 Key（`st-`）调资产类接口；只检查 HTTP 状态码 | World 创建、换 ticket 等资产管理只准主 API Key（`sk-`），查产物类接口亦限主 Key；`instruct`、`status`、`end`、`enter-travel` 主 Key 或临时 Key（`st-`）均可。公网百炼网关 HTTP 200 时业务响应可能包在 `output` 外层（`{request_id, output:{code,message,data}}`），也可能直接在顶层 `{code,message,data}` | 先解包 `output`（若有）再检查业务 `code == 0`，不能只看 HTTP 200；SDK 会自动解包。主 Key 只放服务端，前端用临时 Key + ticket |
| 推流、播放与计费状态 | 无客户端拉流观看；误解 `noStreamAutoEndTimeoutSec`；错误使用无流结束参数 | `rtcStatus`（服务端推流，如 `STREAMING`）与 `clientStreamStatus`（客户端拉流播放状态）相互独立，**无观众拉流只要服务端推流就继续生成并按时长计费**。`noStreamAutoEndTimeoutSec`（默认 30 秒）判定的是“服务端 `rtcStatus` 是否进入推流态”，不是“有没有观众入会观看”。正常调 `end`（不带 `failCode`）进入 `completed` 并保留产物；传 `failCode=TRAVEL_NO_STREAM_AUTO_END` 会进入 `failed` 且**不生成回放产物** | 超时未进入推流时由调用方主动 `end` 并传 `failCode=TRAVEL_NO_STREAM_AUTO_END`；纯 HTTP 裸调脚本必须 `try/finally` 兜底调正常 `end`（不带 `failCode`）以止损并保住回放；SDK 正常退出流程一般会结束 Travel，仍需处理随后到达的终态。业务上区分 `failed` 与 `completed` 提示 |
| 查询 Travel 产物 `404000` 与合成轮询 | 把 `404000` 一律当“还在生成”重试；忽略部分变体失败 | `404000` 同时对应：Travel 进行中（`init/pending/running`）、Travel `failed` 终态（message 带 `errorCode`，不会再产片）、ID 不存在/跨版本/跨账号、原片 URL 不可用。`composeStatus`（`processing/partial/ready`）只聚合 3 个合成变体，不含 `original`；单项 `status` 为 `ready`/`processing`/`unavailable` | 收到 `404000` 先查 `/travels/status` 看 `status` 与 `errorCode`；`failed` 直接报错展示原因。HTTP 200 时按受控间隔轮询到 `composeStatus=ready` 或 `partial`，对 `unavailable` 告警而非无限重试 |
| 并发、限流与容量 | 超 RPM 或会话并发配额；容量/资源暂不可用 | RPM：北京 18000，新加坡 6000，弗吉尼亚 6000。并发与容量相关错误码包括 `429001`（规格并发满）、`429002`（容量不足）、`429003`（账号并发上限）、`429004`（Adventure 1.5 会话并发达账号上限），以及容量/资源类 `403008`、`500001` | 官方公开页未给默认并发会话配额数值 `[⚠️ 待补充：默认并发会话配额]`，上线前在控制台核实/报备。对上述限流与容量错误重试采用指数退避 + 抖动（full jitter），不要固定间隔重试。QwenCloud 页面显示的 TPM=10,000,000 属通用展示字段，世界模型应按会话并发与输出秒数管理 |
| 内容合规与运行期 `errorCode` | 用英文 `errorMessage` 文案做匹配；忽略运行期画面审核中止 | `403004` 为输入文本/内容安全拦截（创建 World 与 `instruct` 阶段均可能触发），`403005` 为图片版权/IP 校验失败；运行期画面审核中止错误码为 `CONTENT_VIDEO_MODERATION_REJECTED`（Travel 进入 `failed`）；无流超时结束错误码为 `TRAVEL_NO_STREAM_AUTO_END` | 按 `errorCode` 分支，不要匹配英文 `errorMessage` 文案；`failed` 是终态不会补出片，素材需提前过审 |
| Web SDK 会话与 Engine | 指望 SDK 从 ticket 推断模型；忽略 token 过期与能力开关 | `HappyOysterEngine` 固定绑定 `APIHost + model`，**初始化 `model` 必须显式填写**（SDK 不解析 mode 或 ticket 推断模型）；`createTravel()` 返回 Travel 对象，`travel.start()` 后才进房启动；`updateToken(token)` 更新临时 Key；SDK 内部拉取 Feature Gate（远程关停或强制升级），拉取失败时 **fail-open** | 切模型/换服务地址前结束当前 Travel 再建新 Engine；调 `sendCommand` / `sendInstruct` / `pause` 前先 `travel.can('...')`；用同一服务目标与版本签发 ticket |

### 最小接入链路与对账

- **标准链路**：服务端主 Key 以 `async=true` 创建 World → 按建议每 3–5 秒轮询构建状态至 `ready` → 主 Key 调 `get-travel-credential` 换 ticket → 客户端携带临时 Key + ticket 通过 Web/Android/iOS SDK 创建并启动 Travel、拉 RTC 流 → `sendCommand` 操控 +（仅 1.5）文本指令 → 主动或到时自动结束 → 服务端主 Key 轮询 `artifacts` 取回放。
- **公网端点形式（新加坡示例，主 Key 路径）**：`POST https://<workspace-id>.ap-southeast-1.maas.aliyuncs.com/api/v2/apps/happyoyster-1.5-adventure/openapi/v1/worlds`，Header `Authorization: Bearer $DASHSCOPE_API_KEY`。北京地域标识 `cn-beijing`、弗吉尼亚 `us-east-1`，按对应地域官方 API 参考拼接 host。
- **成本护栏**：每次进房设较小 `maxExperienceTimeSec`（如 60/120）作硬上限；前端页面隐藏/关闭与无用户输入空闲定时器触发正常 `end`（不带 `failCode`），避免“无观众空跑计费”。
- **对账与日志**：百炼控制台“模型用量”模块**暂不支持世界模型统计**，需通过账单对账；自建审计日志记录脱敏后的 `encryptedWorldId`、`encryptedTravelId`、版本、分辨率、`maxExperienceTimeSec`、起止时间、`durationSec` 与产物 `billingDurationSec`，不要记录 ticket、临时 API Key 或 RTC token 明文。

## 定价概览

> 计费口径：世界创建按次、世界体验按输出视频时长（秒）× 对应分辨率单价；请求失败不产生费用。**缓存输入（命中）价格不适用**：官方英文模型能力表明确 `Cache: Unsupported`，且按次/按秒计费而非 token 计费（不是缓存价未公布）。仅收录官方标准列表价（原价），不含任何限时活动。

| 模型 | 计费项 | 新加坡 USD（主口径） | 弗吉尼亚 USD（国际站 Global） | 北京 CNY（参考） | 缓存输入（命中） | 备注 |
|------|--------|---------------------|------------------------------|-----------------|------------------|------|
| `happyoyster-1.5-adventure` | 世界创建 | $0.0077 / 次 | $0.007067 / 次 | ¥0.05 / 次 | 不适用（Cache 不支持） | 中国站新加坡人民币原价为 ¥0.056146 / 次 |
| `happyoyster-1.5-adventure` | 世界体验 480P | $0.0308 / 秒 | $0.028267 / 秒 | ¥0.20 / 秒 | 不适用（Cache 不支持） | 中国站新加坡人民币原价为 ¥0.224586 / 秒 |
| `happyoyster-1.5-adventure` | 世界体验 720P | $0.0462 / 秒 | $0.042400 / 秒 | ¥0.30 / 秒 | 不适用（Cache 不支持） | 中国站新加坡人民币原价为 ¥0.336878 / 秒 |

> 定价来源：[阿里云国际站英文模型页](https://www.alibabacloud.com/help/en/model-studio/happyoyster-1-5-adventure) / [中国站模型页](https://help.aliyun.com/zh/model-studio/happyoyster-1-5-adventure) / [QwenCloud 模型页](https://www.qwencloud.com/models/happyoyster-1.5-adventure?region=ap-southeast-1)，核实日期：2026-12-23。

- **地域价格关系**：弗吉尼亚国际站 USD 单价比新加坡低约 8.96%（如 720P $0.0424 对 $0.0462），属于地域与部署范围（Global vs International）定价差异而非汇率折算；中国站弗吉尼亚人民币价与北京相同（¥0.05 / ¥0.20 / ¥0.30）。
- **前端展示勘误**：QwenCloud 模型页创建项单位显示 `Per voice` 为文案错误，国际站英文定价页官方单位为 `Times`（每次）。
- **1.0 Adventure 价格已知部分**：`happyoyster-1.0-adventure` 仅支持 480p 体验且单价同为 $0.0308/秒（中国站新加坡人民币原价 ¥0.224586/秒，1.0 页创建人民币原价为 0.056146398 元）；1.0 其余 USD 创建价未在本次素材中完整列出 `[⚠️ 待补充]`。1.5 相对 1.0 在 480p 上没有降价。
- **成本测算示例（新加坡 USD，按官方公式推算）**：
  - 新建 World + 22 秒 720p：`$0.0077 + 22 × $0.0462 = $1.0241`（按中国站新加坡人民币精确原价为 `0.056146 + 22 × 0.336878 = ¥7.4675`）。
  - 复用已有 World 跑满 60 秒：480p `$1.848`、720p `$2.772`（新建再加 `$0.0077`）；480p 单价是 720p 的 **2/3**（即节省 1/3，而非降到 1/3）。
  - 复用 World 跑满 600 秒：480p `$18.48`、720p `$27.72`。
- **竞品价格快照（截至 2026-12-23）**：Google Genie 4 在 Gemini API 的计费为 240 视频输出 token/帧 × 24 fps = 5,760 tokens/秒，视频（含同步音频）输出单价 $17.50/1M tokens，折合约 **$0.10/秒**（720p24fps）——已由官方 `genie-4-live-world` SKILL.md 与两家转述官方定价页信源交叉核实，权威规格/定价/接入边界详见 [Genie 世界模型定价概览](../../knowledge/google/maas/genie.md#定价概览)（`ai.google.dev` 正文直连超时，正式报价前仍建议复核官方定价页）。对比时须注意 Genie 4 明确含原生同步音频且单会话上限 120 秒、不支持会话恢复，而 HappyOyster Adventure 1.5 API 模型卡未列音频输出。与离线视频线 HappyWan 的比价请直接见 [happywan.md 定价概览](happywan.md#定价概览)，本文不重复维护其单价。


## 适用场景

### 适用

| 场景 | 推荐模型 / 模式 | 说明 |
|------|-----------------|------|
| 可玩世界、互动游戏原型 | `happyoyster-1.5-adventure` | 移动/视角/动作 + 自由文本改变路线或环境，世界可预制复用；使用 Web/Android/iOS SDK 接入 `sendCommand` |
| 互动展览、教育模拟、品牌互动体验 | `happyoyster-1.5-adventure` | 横屏首帧搭建特定场景，观众进房互动；验证期用 480p 并配置空闲自动正常结束控制时长成本 |
| 虚拟导游、文旅场景漫游 | `happyoyster-1.5-adventure` | 首帧图 + 场景描述构建可进入空间；长程折返一致性较 1.0 增强，但仍需实测验证多轮记忆 |
| 互动短剧、影视预演、剧情分支重拍 | Directing 模式 | 需要暂停、回溯、分支和剧本列表控制，Adventure 不支持（见[三种体验模式分工](#三种体验模式分工adventure--directing--acting)）；百炼 Model ID `[⚠️ 待补充]` |
| 竖屏陪伴、角色视频对话 | Acting 模式 | 需要语音对话与表情/动作回应、角色外观锁定（可选 16:9）；百炼 Model ID `[⚠️ 待补充]` |

### 不适用

| 场景 | 涉及型号 / 模式 | 原因 / 替代选择 |
|------|----------------|-----------------|
| 确定性时长离线批量成片、无交互线性短片 | `happyoyster-1.5-adventure` | 实时世界按秒持续生成且需主动管理会话生命周期，无交互时无法发挥核心能力；改用离线异步成片的 [HappyWan](happywan.md) |
| 需要暂停、回溯、多分支重拍 | `happyoyster-1.5-adventure` | Adventure 无 `paused` 状态（见「API 使用边界」时间线控制行）；改用 Directing 模式 |
| 需要在百炼控制台「模型体验」直接开箱试玩 | `happyoyster-1.5-adventure` | 官方模型能力表 `Model Experience: Unsupported`；须走 Open API + SDK 集成或前往 HappyOyster 官网产品体验 |

## 关键评测

> 官方未公布世界模型标准 Benchmark 分数，亦无收录的独立第三方跑分榜单，不以传统 LLM/视频生成榜分数类推。

### 厂商自报性能口径（非标准 Benchmark）

| 指标 | 厂商自报口径 | 口径限制 | 来源类型 | 查询日期 |
|------|--------------|----------|----------|----------|
| 文本指令响应 | “画面最快约 1 秒开始响应”（百炼上架宣传稿）；官方英文博客表述为 “within seconds” | 最佳情况宣传口径而非服务等级承诺；与 API 返回的相对生效时间戳不是同一时钟 | 官方 | 2026-12-23 |
| 长程持续画质 | “720p 连续生成 3 分钟以上”，官方英文博客称持续时长较上代提升 50%，并提到改善画面闪烁与纹理漂移 | 厂商自报持续能力，不等于 600 秒 API 会话上限内全程保证同等画质与空间一致性；官方亦承认长程生成与多轮交互存在开放问题 | 官方 | 2026-12-23 |

### 独立第三方评测

未公布。本素材在模型页、QwenCloud 与官方发布博客均未找到公开 Benchmark 分数或独立第三方评测结果。TechNode 等媒体报道亦引用行业观点指出计算成本、长程一致性、空间精度与复杂物理交互仍是世界模型规模化障碍（媒体转述，非跑分结果）。

## 型号深度笔记

### 技术亮点与独创性判断

- 来源：Alizila / 阿里云官方发布博客、百炼官方发布材料、DeepMind Genie 3 官方博客、Google 官方 Genie 4 Gemini API 公告、腾讯混元 Hy-Nomas GitHub README。
- 独创性分级（不直接把厂商宣传当首创结论）：

| 技术点 | 分级判断 | 依据与边界 |
|--------|----------|------------|
| 生成中实时自由文本指令 | 📋 跟进对齐 + 🔧 产品化组合创新 | Genie 3（2025-08-05）官方已提出 *promptable world events*；Genie 4（2026-10-27 发布、2026-11-19 上线 Gemini API）官方公告支持键盘操控 + live text prompts 改变天气/光线/物体/事件；Hy-Nomas（2026-10-21 起开源权重与代码，Apache 2.0，arXiv:2610.36729）支持多轮自由文本 + 相机控制。HappyOyster 的差异在于企业级 Open API 生命周期、三端 RTC SDK、World 复用/衍生与按秒计费封装。官方“全球首个主动式实时交互开放式世界模型”属发布口号，“主动式”在 API 文档中无区别于文本事件驱动的独立可验收定义，不按首创事实引用 |
| 3D 增强时空记忆、抗闪烁/纹理漂移、720p 长程画质 | ⚙️ 工程优化（机制细节待查证） | 面向镜头折返与主体再入画的一致性；未公开参数量、网络结构或 3D 表征方式，不可臆断为显式 3D 重建（如 NeRF/3DGS）。Hy-Nomas 公开采用分块自回归 + lifelong KV cache（及滑窗历史/CPU offload）可作同类技术路线参照，但不能反推 HappyOyster 内部实现 |
| 11 语义动作 + 三参数合并 `sendCommand` | 🔧 组合创新 / ⚙️ 工程扩展 | 移动、视角与交互动作合并输入；相对 1.0 扩展动作集并语义化 |
| REST 管生命周期 + RTC 传视频与 DataChannel 操控 | 🔧 组合创新（系统架构层） | 高频媒体操控与低频管理/语义控制分流，属成熟的实时系统工程集成 |

### 能力为什么更强与成本归因

- **能力因果链**：1.0 指令只作用于“观察者与角色的运动”；1.5 文本指令作用于环境状态与叙事事件，使同一 World 在不同会话/中途产生不同走向（增量解锁）。但 Adventure 分支不可回溯重拍，场景分支一旦推进只能向前。3D 增强时空记忆与抗漂移是支撑更长探索的存量优化，不等于物理引擎级的精确仿真。
- **成本归因**：
  - **相对 1.0**：属于同价增能（480p 单价未降）与新增 720p 档，无官方架构降本披露（单价见[定价概览](#定价概览)）。
  - **相对外部竞品的价格差**：架构效率与定价策略两种可能并存，原因未公开。模型参数量与网络结构未公开，也无官方成本拆解依据，不能把较低秒价直接归因于某项架构突破。
  - **两段定价结构的经济学解读（经济推断）**：世界创建费极低（只相当于约 0.17 秒的 720p 流费用），鼓励预制复用世界；主要成本与收入来自持续自回归推理与推流的秒数。因此复用 World 的主要收益是场景一致和免重建等待，**成本杠杆主要在秒数、分辨率和空闲结束**。720p 像素约为 480p 的 2.25 倍但秒价仅 1.5 倍，提示单价中包含每会话固定算力预留成分（非官方成本拆解）。

### 双通道与状态设计的底层权衡

- **为什么方向/视角走 RTC DataChannel 而非 HTTP**：连续移动要求按住期间按帧发送，HTTPS 的建连/TLS 开销、队头阻塞与网关 QPS 成本不适合高频闭环；RTC DataChannel 与视频流同栈低延迟传输。文本指令是低频语义事件，需内容审核、去重冷却、排队解析与生成轮次调度，适合异步 HTTP + 状态轮询。**推论**：HTTP 文本指令不要求先接 Web SDK 才生效；Web SDK 不可替代之处在 `sendCommand` 实时操控与实时画面渲染。
- **为什么 Adventure 不支持回溯（工程推断，非官方架构声明）**：持续探索是分支不断增长的状态展开，回溯后保持世界一致需要冻结/恢复隐状态或确定性重放全部交互输入，多分支成本随分支膨胀；Directing 把回溯限定在剧本叙事尺度内设计，Adventure 则把预算放在连续探索实时性上，故去掉 `paused`。

### 2026-12-23 新加坡实测复盘（用户提供的测试记录，已脱敏）

- **跑通记录（新加坡 Workspace，720p）**：本地 4:3 首帧裁成 16:9 后创建 World，约 8 秒 `ready`（生成世界名 `Coral Kingdom`）；换取 ticket 有效 1800 秒；`enter-travel` 返回 `wanderV3` 与 RTC 配置（约 3 秒进入 `STREAMING`）；1.5 文本指令 `accepted=true`，最终 `userInstructions.status=EXECUTED`，生效区间 `5344–5678ms`；22 秒正常结束为 `completed`，四路产物全部 `ready`，分辨率 1296×720、时长 22 秒。本次花费按中国站新加坡人民币原价计算约 ¥7.47（与[定价概览](#定价概览)公式一致）。
- **实测确认的工程事实**：提前 `end` 按实际约 22 秒出片而非按 `maxExperienceTimeSec` 最低 60 秒强收；无客户端拉流也会推流计费；4:3 原图因比例不符被拒需先裁横屏；结束后产物合成有约 20 秒延迟才全部就绪。
- **未闭环现象：状态 `EXECUTED` 但抽样帧天空仍蓝**（抽样点 1/5/6/8/9/17/20s）：
  1. **时间戳语义澄清**：`5344–5678ms` 是相对本局时间轴的**预计生效区间**，`EXECUTED` 只代表发布到推理会话并写入窗口，不是像素级验收。区间宽 `334ms` 与 24fps 下约 8 帧（333.3ms）高度吻合——结合官方“轮次和媒体步长”措辞，推断它是**生效所在的生成轮次/媒体块窗口**，效果通常由此开始延续，而非 334ms 后失效（8 帧对应为算术推断）。该相对时间戳也不能直接拿来验证“最快约 1 秒”墙钟延迟。
  2. **三个候选原因（未定论，标 `[⚠️ 待验证]`）**：① 导出 MP4 时间轴零点与本局相对时间轴零点存在偏移（前导缓冲/裁帧未对齐）；② 首帧及创建 prompt 的晴天强条件锚定，加上“让天空变成傍晚”这类全局光照指令本身视觉迁移较柔和；③ 稀疏整数秒/关键帧抽帧漏掉过渡（虽 6/8/9s 理论上应在持续效果内，仍需连续帧确认是否回弹）。
  3. **低成本的下一步验证**：先用现有 HTTP 链路，记录指令提交墙钟时刻后，对导出 MP4 用 `ffmpeg` 按 `fps=5`（0.2s 步长）连续抽取 3–12s 帧序列并比较天空色温/RGB 曲线；再用同一 World 对照发强视觉事件指令（如下雨、晚霞飞鸟）区分“光照指令弱显著”与“时间轴错位”。若要验证空间记忆、物理碰撞与方向/动作，则必须接 Web SDK 调 `sendCommand`——不移动镜头就无从检验空间记忆。

## 历史型号

<details>
<summary>happyoyster-1.0-adventure（仍可调用，已被 1.5 迭代，不建议新项目选用）</summary>

- **上架时间**：2026-09-17 上架百炼（北京/新加坡/弗吉尼亚），官方定位“实时交互、可探索互动的开放式世界模型”。
- **与 1.5 的关键差异**：
  - 分辨率仅 480p（1.5 可选 480p/720p，创建未指定时默认 480p）。
  - 时长仅 `60 / 90 / 120` 秒（1.5 支持 60–600 任意整数）。
  - 不支持自由文本指令（自由文本 `instruct` 仅 1.5 支持）。
  - 首帧大小限制更严（严格小于 6 MB；1.5 为严格小于 30 MB）。
  - 操控协议版本 `wanderV2`（1.5 为 `wanderV3`）；动作键为 `SPACE/J/K/L`（1.5 改为 11 个语义键）。
  - 动作发现机制不同：1.0 的 `/travels/status` 动态返回 `characterActions` 与 `environmentActions`（如 `ride_horse`、`enter_exit_car`、`open_close_door` 等场景可用动作）供客户端渲染按钮；1.5 这两个字段固定返回 `[]`。
- **迁移边界**：World 绑定版本不可切换；`refWorldId` 不能跨版本引用 1.0 World。把 1.0 场景迁到 1.5 需在 1.5 URL 用原始 `prompt`、`perspective`、`firstFrameImage` 重建，并把 UI 改为固定 11 动作 + 文本输入（见[API 使用边界](#api-使用边界)）。
- 定价已知 480p 秒价与 1.5 480p 相同（见[定价概览](#定价概览)），不重复列完整价表。

</details>

## 参考资料

- [happyoyster-1.5-adventure 国际站英文模型页](https://www.alibabacloud.com/help/en/model-studio/happyoyster-1-5-adventure) · [中国站模型页](https://help.aliyun.com/zh/model-studio/happyoyster-1-5-adventure) · [1.0 Adventure 中国站模型页](https://help.aliyun.com/zh/model-studio/happyoyster-1-0-adventure)
- [QwenCloud 模型广场 happyoyster-1.5-adventure](https://www.qwencloud.com/models/happyoyster-1.5-adventure?region=ap-southeast-1)
- [百炼模型上架与更新（中国站）](https://help.aliyun.com/zh/model-studio/newly-released-models) · [国际站](https://www.alibabacloud.com/help/en/model-studio/newly-released-models)
- [HappyOyster 概述](https://help.aliyun.com/zh/model-studio/happyoyster-overview) · [HappyOyster 使用指南](https://help.aliyun.com/zh/model-studio/happyoyster-guide) · [HappyOyster 错误码](https://help.aliyun.com/zh/model-studio/happyoyster-error-code)
- Adventure Open API：[总览](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-openapi-reference) · [创建 World](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-create-world-api-reference) · [获取体验凭证](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-get-travel-credential-api-reference) · [进入房间](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-enter-travel-api-reference) · [查询 Travel 状态](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-query-travel-status-api-reference) · [发送自由文本指令](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-instruct-travel-api-reference) · [Adventure 控制指令](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-control-commands) · [结束 Travel](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-end-travel-api-reference) · [查询 Travel 产物](https://help.aliyun.com/zh/model-studio/happyoyster-adventure-query-travel-artifacts-api-reference)
- [Web SDK API 参考](https://help.aliyun.com/zh/model-studio/happyoyster-web-sdk-api-reference)
- [百炼官方发布宣传转载（阿里云开发者社区）](https://developer.aliyun.com/article/1804086) · [Alizila / Alibaba Cloud 官方博客：HappyOyster 1.5 与 Qwen-Audio-3.1-Live](https://www.alibabacloud.com/blog/alibaba-unveils-happyoyster-1-5-world-model-and-qwen-audio-3-1-live-voice-model_603892) · [HappyOyster 首发官方博客](https://www.alibabacloud.com/blog/alibaba-launches-happyoyster-a-world-model-product-for-real-time-immersive-creation-and-interaction_603048) · [HappyOyster 1.0 升级官方博客](https://www.alibabacloud.com/blog/alibaba-upgrades-happyoyster-1-0-with-enhanced-interactivity-for-content-creation_603270)
- 竞品与技术参照：[TechNode 报道](https://technode.com/2026/12/16/alibabas-latest-ai-release-adds-to-the-global-race-for-world-models/) · [YSK 对官方发布帖的交叉核验](https://ysk.hk/en/news/2417/alibaba-official-launches-happyoyster-1-5-real-time-world-model-720p-for-over-three-minutes-text-instructions-respond-in-as-little-as-one-second-3d-enhanced-spatiotemporal-memory) · [DeepMind Genie 3 官方博客](https://deepmind.google/blog/genie-3-a-new-frontier-for-world-models/) · [Google 官方 Genie 4 Gemini API 公告](https://blog.google/innovation-and-ai/technology/developers-tools/genie-4-in-gemini-api/) · [Gemini API Genie 4 文档](https://ai.google.dev/gemini-api/docs/genie) · [腾讯 Hy-Nomas GitHub](https://github.com/Tencent-Hunyuan/Hy-Nomas)
- 同仓库视频线对照：[HappyWan](happywan.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-23 | 新建：承接 inbox 调研素材建立 HappyOyster 产品线文档，收录 Adventure 1.5 主推规格、三模式分工、Open API / Web SDK 使用边界与新加坡 USD 主口径定价，补充 1.0 历史型号迁移差异、竞品坐标与新加坡实测未闭环项诊断；同日联动将 Genie 4 竞品快照 `[⚠️ 待核实]` 更新为官方 SKILL.md 交叉核实口径并链接新建 Genie 主文档 |
