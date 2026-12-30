# 短剧批量生产流水线 Demo（北京节点）

面向短剧制作业务的端到端演示项目。**2026-12-09 起默认走「整场一镜」流程**：剧本分镜 → 海报/角色锚定图 → 质量验收 → happywan-prime 一次生成整场成片（多参考图 + 场景级多镜头叙事 prompt + 原生台词音频，最长 45s）→ IMS 字幕擦除/剪辑合成 → 字幕烧录，全部异步任务统一纳管批量轮询。`SDP_ONESHOT=0` 退回逐镜头 legacy 流程（逐镜头首帧 + 双 take 挑优 + 生成式编辑 + 口型链路 + 克隆音色）。

**节点**：阿里云百炼 北京（cn-beijing），workspace 专属端点（`{WorkspaceId}.cn-beijing.maas.aliyuncs.com`）。

## 模型与接口可用性（2026-12-08 实测）

| 模型 | 用途 | 接口 | 北京节点状态 |
|------|------|------|------|
| qwen4-max | 剧本/分镜结构化生成 + 多模态质量验收 | OpenAI 兼容 `/compatible-mode/v1/chat/completions` | ✅ 可用 |
| qwen-image-3.5（2026-12-30 起默认） | 海报/剧照文生图 | **同步** `/api/v1/services/aigc/multimodal-generation/generation` | ✅ 可用（2026-12-30 实测：文生图、参考图生图（data URI）、海报 1536*2688 与剧照 1728*2368 两种尺寸均出图；限流降级候选 qwen-image-3.0） |
| happywan-prime（默认） | **整场一镜**（多参考图 + 原生台词音频）/ 图生视频（首帧驱动）/ 口型语音带入 / 生成式编辑 | 异步 `/api/v1/services/aigc/video-generation/video-synthesis` | ✅ 实测出片（HappyWan All-in-One「优速版」，2026-12-07 上线，最长 45s；首帧用 `input.media` type=first_frame，整场一镜用 type=reference_image（≤50 张）+ `audio=true` + `return_last_frame=true`，编辑/参考额外传 `reference_task_type`，详见关键技术要点 11、12） |
| wan3.0-video-prime / wan3.0-video | 降级候选（上一代 All-in-One） | 同上 | ✅ 实测出片（wan3.0-video-prime 480P/5s 约 45-90s 完成） |
| wan2.7-i2v / wan2.7-t2v | 降级候选 | 同上 | ✅ 均可提交 |
| wan2.7-videoedit | 生成式编辑的末级降级候选 | 同上，但输入用 `input.media` 数组（type=video 老格式） | ✅ 实测出片（720P，141 秒） |
| IMS VideoDetext（algo-video-detext-new） | 字幕擦除 | `SubmitIProductionJob` / `QueryIProductionJob` | Mock（SDK：`alibabacloud_ice20201109`，真实模式需开通 IMS） |
| IMS MediaProducing | 剧集剪辑合成 | `SubmitMediaProducingJob` / `GetMediaProducingJob` | Mock（同上） |

> 注：配额申请中 wan3.0-video 申请地域为新加坡（ap-southeast-1），本 demo 在北京节点验证同样可调用，两地可用性结论可供答复客户参考。

### 实测数据（run_001_20261120_113905 + 对照实验）

- 剧本分镜：qwen4-max 生成「王者归来」分镜 JSON，结构完整（含海报/剧照/视频/编辑四套 prompt）
- 质量验收：qwen4-max 多模态对剧照打分 4/10，准确指出 7 处与分镜的叙事偏差（缺协议书/酒杯等）——验收能力真实可用
- 图生视频（wan3.0-video 系）：首帧必须用 `input.media` + `type: "first_frame"`；错误传 wan2.7 式 `input.images` 会被**静默忽略**退化成纯 T2V（判据：竖版剧照输出 16:9 横版）
- duration 参数：正常生效（dur=10 → 10s，dur=5 → 5s，dur=-1 智能时长 → 9s）；曾两次偶发输出 2s（正确参数下复测不重现，服务端偶发，遇 2s 输出重提任务即可）
- **⚠️ 平台时段性故障（2026-11-20 19:00-20:30 实测，九次对照实验定位）**：wan3.0-video-prime / wan3.0-video 的 `duration=5/7` 档位曾稳定输出 2s（同参数上午正常，属服务端当日变更；与首帧图/prompt 内容/模型代际无关，dur=8/10 全程正常；智能时长 -1 也会被带偏成 2s）。处置：pipeline 提交侧已把 <8s 的 duration 规整为 8（[pipeline.py](pipeline.py) 第 4 步），并在成片下载后 ffprobe 校验时长偏差打警告；平台修复后可放开
- **时长决策（双层）**：分镜阶段 qwen4-max 按剧情动作量推荐每场 `video_duration`（反应特写 2-3s / 完整动作 5-8s / 多人物长镜头 8-12s，实测两场给出 8s/10s）；推荐缺失时传 `duration: -1` 交由服务端智能时长模式（模型按 prompt/内容自动推荐）
- 生成式编辑：wan2.7-videoedit 720P 编辑 141s 完成
- prime vs 标准版：prime 为官方「高速版，能力对齐标准版，端到端速度显著提升」（非高画质档），480P/5s 出片 45s、480P/10s 出片 61s；价格略高（国际站列表价 480P $0.068/s vs $0.05/s）
- 状态查询压测：**单线程串行可持续 ~16 QPS、零限流**（瓶颈是单请求 RTT ~60ms，非配额）；客户 500 QPS 需多线程并发 + 工单扩配，且需确认三类查询接口（百炼 tasks / IMS QueryIProductionJob / GetMediaProducingJob）是否共池
- **Web 界面 E2E 实测**（run_006_20261120_155110，纯 SSE 驱动）：分镜→海报/剧照→多模态验收→wan3.0-video-prime 图生视频→wan2.7-videoedit 编辑成片全部完成，图片/视频/报告均以 asset 事件流式推送到页面；视频生成本次排队较久（约 28 分钟才 SUCCEEDED，出片 6.6MB 长时长片段），建议产线场景按 20-12s 时长与排队波动预留等待窗口

- **整场一镜实测（2026-12-09，`scripts/probe_oneshot.py` + 完整流水线 run_005）**：探测脚本用 2 张 qwen-image 参考图 + 场景级多镜头 prompt + 原生音频 + 尾帧回传，两档并行提交全部 SUCCEEDED——720P/16s **200s**、480P/16s **153s**；产物 834×1112（720P 档 3:4）/ 560×752（480P 档 3:4）、24fps、16.04s，`usage` 回显 `SR=720/480`、`ratio=3:4`、`fps=24`、`input_video_duration=0`（**多参考图不额外计费**）；原生台词 ASR 回验 92%，`return_last_frame` 正常返回尾帧 JPEG。抽帧目视确认人物面容/发型/服饰与图1一致、行李箱道具与图2一致，三个镜头（全景→中景→近景开口说话）在单次生成内全部落画。完整流水线 1 场（scene_duration=21s）端到端 **541.8s**：分镜 23.2s / 生图 105.2s（2 张并行）/ 验收 5.1s / 视频轮询 360.0s / 下载质检 9.2s / 字幕与 BGM 38.9s（该次实测仍含 BGM，2026-12-09 起 BGM 已移除）。

## 关键技术要点

1. **qwen-image 与 wan*-image 接口不同**：qwen-image 系列走同步 `multimodal-generation/generation`（`input.messages` 单轮结构、响应直接含图片 URL），不能打到异步 `image-synthesis` 路径（否则报 `InvalidParameter: url error`）。本项目的 [bailian_client.py](bailian_client.py) 已按模型名自动分流。**2026-12-30 起默认 qwen-image-3.5**（生成+编辑一体，单价约为 3.0-pro 1/3）：参考图上限 10 张（3.0 系列 3 张）；`negative_prompt` 仅 Qwen-Image 3.0 系列支持、3.5 不传该参数（本项目图像调用未传）；新增 `consistent_edit`（持续编辑）与 `force_rgba`（透明背景）互斥可选参数，本项目未启用；其余请求结构与 3.0-pro 一致，无需改代码。
2. **任务查询 GET 不能带 `X-DashScope-Async` 头**：否则返回 403 `AccessDenied: current user api does not support asynchronous calls`，且响应里无 `task_status`，极易误判为任务异常。官方示例 GET 仅带 Authorization。
3. **wan3.0-video 系首帧输入用 `input.media` + `type: "first_frame"`**，与老版 wan2.7 的 `input.images` 不兼容；错传会被静默忽略退化成纯 T2V（竖版剧照输出 16:9 横版即是此症状）。`ratio: "adaptive"` 可自适应首帧比例。客户端已按模型代际自动分流。**注意（2026-11-20 晚实测修正）**：当前 workspace 端点的 wan2.7-i2v 已同为 `input.media` 数组格式（传 images 报 `Field required: input.media`），含 first_frame/driving_audio 等 type 元素。
4. **wan2.7-videoedit 输入用 `input.media` 数组**（`{type: video|reference_image, url}`），不是 `video_url`；resolution 仅支持 720P/1080P，且**提交时不校验、执行时才报 InvalidParameter**——必须在提交侧过滤非法档位，否则降级重试链不生效。
5. **qwen4-max 为思考模型**：`max_tokens` 含思考额度；结构化 JSON 生成场景传 `enable_thinking: false`（不兼容时自动去除重试）。
6. **Key 与端点成对**：`sk-ws-` 前缀 workspace Key 必须配 workspace 端点，错配返回 401/403。凭证从仓库根 `.env` 读取（`DASHSCOPE_API_KEY_CN_TEST` + `DASHSCOPE_API_KEY_CN_URL`），禁止硬编码。
7. **异步任务统一管理**：[task_manager.py](task_manager.py) 实现自适应爬坡限速（遇 `Throttling`/BurstRate 全抖动退避），对应客户「任务状态查询 ≥500 QPS」诉求提供 `--pressure` 压测模式，实测当前 workspace 可持续查询 QPS 与限流触发点。
8. **长流水线的网络韧性（Web 界面实测补强）**：①所有 HTTP 调用（提交/查询/下载/LLM）均带全抖动退避重试——长流水线跑几十分钟，任何一次网络抖动都会整条失败；②qwen4-max 多模态验收前将 1728*2368 原图（~5MB）降采样到 ≤1024px JPEG（~220KB），否则 base64 单请求体约 6.4MB，长距链路频繁 write timeout；③任务终态集合必须同时包含百炼的 `SUCCEEDED` 与 IMS 的 `SUCCESS`，漏写会让 IMS 任务永不算完成、轮询被迫跑满 max_wait。
9. **断点续传（checkpoint）**：[pipeline.py](pipeline.py) 每步完成后把关键产物写入 run 目录下的 `checkpoint.json`（分镜、图片 URL、验收结果、已提交的异步任务 task_id，原子写防损坏）。网络中断等异常后传入 `resume_dir` 复用同一 run 目录：已完成的步骤直接跳过、复用已落盘的分镜与图片产物；已提交的异步任务在服务端仍在跑，凭 task_id 重新登记轮询即可，**不重复提交、不重复计费**。恢复时以 checkpoint 内的主题/场数为准。验收：`scripts/test_checkpoint_resume.py`（全程 mock，不调真实模型）。
10. **口型同步镜头的分层路由（多镜头 shot list 架构）**：分镜阶段 qwen4-max 为镜头标记 `needs_lipsync`（仅【正面近景/特写 + 开口说台词】才 true，全片 ≤1-2 个，中远景台词走画外音+字幕）；视频步三层路由：口型镜头 → happywan-prime 语音带入（reference_image + reference_audio，**单 take 省成本**；wan2.7-i2v first_frame + driving_audio 仅作降级），其余 → 首帧驱动图生视频（角色参考时走参考生视频）。口型镜头的 reference_audio 音轨由 qwen-audio-3.1-tts-plus 现场合成，直接用 TTS 响应自带的公网签名 URL 提交（合成后立即用，时效足够）。**两个实测坑**：① 百炼 uploads 两步上传（getPolicy→OSS）返回的 `oss://` 地址 wan 不认（报 `Failed to download oss://…`，且对象私有 403），driving_audio 仅接受公网 HTTP(S)；② 含口型镜头的场景会**跳过 wan2.7-videoedit 生成式编辑**（重绘会破坏逐字口型并丢失台词音轨，直接用场内拼接原片作成片），第 8.5 步配音也对口型场景**跳过二次 TTS 混入**（台词已在视频音轨，只烧字幕），避免双声重叠。
11. **视频三链路默认 happywan-prime（2026-12-08 切换，探测脚本 `scripts/probe_happywan.py`）**：HappyWan 是 All-in-One（2026-12-07 上线，最长 45s），与 wan3.0 同为 `input.media` 格式，客户端用 `is_all_in_one(model)` 统一分流（首帧 first_frame / 口型 reference_image + reference_audio / 编辑 reference_video），差异只有 HappyWan 额外传 `parameters.reference_task_type`（首帧 auto、口型与参考 reference、编辑 edit），编辑仍须 `ratio: adaptive` + `duration: -1`。降级链保留上一代：视频 `wan3.0-video-prime → wan3.0-video → wan2.7-i2v/t2v`，编辑 `wan3.0-video-prime → wan3.0-video → wan2.7-videoedit`，口型 `wan3.0-video-prime → wan3.0-video → wan2.7-i2v`。北京 workspace 节点实测（单次样本）：首帧 480P/8s 60s 出片、口型 480P/8s 91s（ASR 92%，抽帧口型开合交替）、编辑 720P/8s 素材 181s。**三点差异**：① 输出 24fps（wan3.0/wan2.7 为 30fps），与降级链混排时 `-c copy` 拼接会时间戳抖动，场内/全片拼接已改为同时校验分辨率与帧率，不一致走统一画布转码；② 输入视频按秒计费（编辑一条 8s 素材计费 16s：输入 8s + 输出 8s；新加坡列表价 720P 输入 $0.084/s、输出 $0.14/s，wan3.0 系只计输出）；③ `duration=5` 同样命中平台「<8s 档位输出 2s」问题，流水线既有的 <8 规整为 8 继续生效。音频/图像支持 Base64 data URI，reference_video 仅接受公网 URL。注：本轮只跑了探测脚本，未重跑完整流水线。

12. **整场一镜（one-shot per scene，2026-12-09 起默认）**：每个场景只调一次 happywan-prime 整场出片，替代 legacy 的「逐镜头首帧生图 → 双 take 图生视频 → LLM 抽帧挑优 → 场内拼接 → 生成式编辑」五段串行。核心用法：`input.media` 传多张 `reference_image`（≤50 张，prompt 中用「图1/图2」指代）+ `parameters.ratio` 显式指定（不用 adaptive，保证各场景同规格、全片拼接零转码）+ `audio=true`（台词写进 prompt，模型原生生成语音并与口型同步）+ `return_last_frame=true`（尾帧仅用于首尾一致性核对与存档——官方明确 first_frame/last_frame 与 reference_* **互斥**，默认不做跨场景自动接续；需接续时开启下文的「场间接续模式」）。分镜 schema 新增 `scene_prompt`（场景级多镜头叙事，用「镜头1：…；镜头2：…」分段、台词用中文引号写入并注明语气）与 `scene_duration`（8-45）。后期默认不二次 TTS 也不烧字幕（原生音轨已有台词，`final_cut.mp4` 即完整成片）；字幕版需显式要求（`--dubbed` / `SDP_DUBBED=1` / Web 端勾选）。**BGM 已于 2026-12-09 移除**（当时调用的是 fun-music-v1；该模型官方已标注「即将下线」，音乐生成线现由 HappyShrimp 2.0 接替——若日后要恢复垫乐，应改用 `happyshrimp-2.0`：仅支持北京业务空间专属域名、不支持公共 dashscope 端点，按首计费且与时长无关，接入边界与实测见 [HappyShrimp 文档](../../alibaba-ai-hub/maas/happyshrimp.md)）。**两个实测坑**：① qwen4-max 偶发在 JSON 字符串值内输出未转义的英文双引号（尤其 scene_prompt 引用台词时），报 `Expecting ',' delimiter`——prompt 已改用中文引号并加约束，另加一层「回传原文 + 报错让模型自修复」重试；② 原生台词回验的真值是 scene_prompt 里的**全部**台词（分镜会把不同镜头的话分别写进去），只拿单句 `dialogue` 比对会得假低分（实测 72%，而 ASR 实际两句都说了），且比对前须去标点（ASR 标点与原文常不一致，实测 84.8% 卡在 85% 阈值下，归一化后 91.8%）。**多参考图的人物约束**：提示词末尾的人物一致约束按参考图数量生成——单张参考图时为「与图1保持一致」；图库模式传入多张图时不存在唯一的「图1」，写死该句会把其余角色也拉向图1的长相，故改为「每个人物与其对应的参考图（图1至图N）保持一致，不同人物之间不得混淆」。**按场景挑选参考图（`ref_seqs`）**：分镜场景可写 `ref_seqs`（图号列表，如 `[1, 2, 4]`），整场一镜时该场景只传这几张参考图，用于避开会带偏画面的图（如浅滩照片会把江面画成浅水）；该场景提示词里的「图N」按本场实际传入的顺序重新编号，图号越界或提示词引用了未传入的图会在调用模型前报错。参考图默认原样上传（不缩放不重编码，`SDP_REF_COMPRESS=1` 才缩到最长边 1024px）；若参考图本身是全身照且分辨率不高，人脸像素仍可能不足，近景面容会各场不一致，可另裁一张头部近照一并传入。**场间接续模式（`SDP_ONESHOT_CHAIN=1`）**：上一场的尾帧作下一场的 `first_frame`，场次改为逐场串行（下一场要等上一场出片并取回尾帧后才能提交，不再并行，总耗时约为各场之和）。代价是 first_frame 与 reference_* 互斥，接续的场景**不传人物参考图**，人物长相只靠首帧画面延续，首帧里看不清的人容易走样。因此非首场须在分镜里另写 `chain_prompt`（不引用图号，缺失或含图号会在调用模型前报错），首场仍走参考图模式；某场没取到尾帧时，下一场自动退回参考图模式并用 `scene_prompt`。**不推荐用于真人短剧**：2026-12-10 实测（5 场、480P），衔接处前后画面确实一致，但人物一致性明显差于参考图模式——首帧里的人脸只有几十像素，后续各场没有照片可对照，长相逐场走样；且逐场串行总耗时约 16 分钟（参考图模式五场并行约 6 分半）。只适合人物辨识度要求低、更看重画面无缝衔接的素材。
13. **整场一镜的能力损失与回退（`SDP_ONESHOT=0`）**：one-shot 下语音由模型原生生成、音色不可控，故 **克隆音色（`--voice`）与多角色音色路由（`--voice-map`）失效**；无首帧可重绘，故 **`--char-ref` 换人重制不支持**（图库模式会打印告警并忽略）；`scripts/fork_video_rerun.py` / `rework_lipsync_scene.py` / `qa_continuity.py` 依赖 legacy 的逐镜头 `video_tasks` 结构（shot_id / take / edit_tasks），one-shot run 上不适用。需要镜头级精确控制、口型链路或克隆音色时切回 legacy。**提速口径**：one-shot 省掉的是串行环节与任务数（双 take→单 take、取消 181s/条的生成式编辑、图库模式跳过 4 分钟生图），720P + 多参考 + 原生音频下相对 legacy 约 1.5-2 倍；服务端单次出片时长是硬下限（实测 720P/16s 200s、720P/21s 360s），10 倍提速需降到 480P 短时长才有可能。

14. **成片评测闭环（eval-based-loop，2026-12-09 新增）**：生视频的检测标准与文本问答完全不同（人物一致性 / 真实度（不像 AI）/ 流畅性 / 叙事符合度 / 口型同步），故参考 `Alibaba_presale_agent/eval-based-loop` 的**思维模式**另建一套（不搬代码）：代码层管确定性硬门（画幅 / 像素档位 / 24fps / 时长越界 / 音轨缺失或全静音 / 黑场 / 台词 ASR 回验），VLM（默认 `qwen4-max`，可配）只管语义五维，且**硬门优先于评审结论**、**评审没给出可用结果（`raw_ok=false`）只能判 warn 不能算 pass**。**不把未标定的度量当硬门**：2026-12-09 标定 `qwen3-vl-embedding`（参考图 vs 成片抽帧余弦），同一人均值 0.232 / 不同人 0.213 / 无人场景 0.257，三组重叠（间隔 -0.2465），向量被场景语义主导而非人物身份 → 只能作信息项，人物一致性交给看图对照的 VLM（标定脚本 `scripts/probe_identity_calib.py`）。详见下文「成片评测闭环」。

## 目录结构

```
short_drama_pipeline/
├── config.py           # 凭证/端点/模型候选（含降级链）
├── llm_client.py       # qwen4-max：分镜生成 + 多模态质量验收
├── bailian_client.py   # 百炼异步任务客户端（图像/视频/编辑，限流退避+模型降级）
├── ims_client.py       # IMS 字幕擦除 + 剪辑合成（Mock/真实 SDK 双模式）
├── task_manager.py     # 批量任务轮询 + 自适应限速 + QPS 压测
├── pipeline.py         # 流水线编排
├── run_demo.py         # CLI 入口
├── server.py           # Web 服务（FastAPI + SSE，前端风格对齐 Alibaba_presale_agent）
├── static/
│   ├── index.html      # 页面（暖白底 + 品牌橙，与 presale_agent 同一视觉口径）
│   ├── style.css
│   └── app.js          # 原生 JS，SSE 消费 /api/run 流式事件
├── scripts/
│   ├── probe_models.py # 模型可用性探测（供售前答复口径使用）
│   ├── probe_happywan.py # happywan-prime 三链路（首帧/口型/编辑）实测探测
│   ├── probe_oneshot.py # 整场一镜参数探测（多参考/原生音频/尾帧/档位耗时）
│   ├── probe_video_judge.py # 视频评审可行性探测（video_url/多图/混合/多模态向量）
│   ├── probe_identity_calib.py # 人物一致性向量区分度标定（结论：不可作硬门）
│   ├── make_dubbed_final.py # 独立补制配音（pipeline 运行时 import）
│   ├── qa_dubbing.py / qa_continuity.py # 台词质检 / 成片连贯性检查
│   ├── rework_lipsync_scene.py # 单镜头重造（换图/换台词/换声音/换动作）
│   ├── fork_video_rerun.py # 指定 run 的视频链重跑
│   ├── test_checkpoint_resume.py / smoke_manual_gate.py # 续跑与打磨门禁回归
│   ├── test_datauri_first_frame.py / test_voice_clone.py # data URI 首帧 / 克隆音色探测
│   └── smoke_ui_sse.sh # SSE 事件流冒烟
├── eval-based-loop/    # 成片评测闭环（build 评测集 / run 评测 + 基线对比）
│   ├── judge_video.py  # 代码层硬指标 + VLM 五维评审 + verdict_of
│   ├── eval_harness.py # build / run、断点续跑、基线对比、报告
│   ├── test_eval_video.py # 离线回归（断网、不调付费 API）
│   └── data/           # 评测集/断点/基线/报告（git 忽略）
└── output/             # 运行产物（git 忽略，全部文件不进仓库）
    ├── runs/           # 正式流水线产出 run_NNN_YYYYMMDD_HHMMSS/；中间产物在各自 work/ 子目录
    ├── probes/         # 探测脚本产出 <用途>_<时间戳>/（每次运行独立目录，不再互相覆盖）
    ├── logs/           # 服务与手工重定向日志
    └── uploads/        # 用户上传（客户图 / 角色参考图 / 音色样本）
```

## 两种使用方式

### Web 界面（推荐）

```bash
.venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 7861
# 浏览器打开 http://127.0.0.1:7861
```

- 输入短剧主题/场景数 → 点「开始生产」，SSE 实时推送运行日志，海报/剧照/视频 边生成边出现。场景数默认「AI 自动」：qwen4-max 分镜时按主题剧情复杂度自行决定场次（1-4，单一日常小事 1-2 场、有起承转合的完整小故事 2-3 场、复仇逆袭强剧情 3-4 场），实测「都市逆袭短剧」自动决策 3 场；也可手动指定 1-3 场
- **客户图库模式（图像来源 = 我的图库）**：适合已有素材库的客户（艺员照/场景图等）——上传图后 qwen4-max 多模态「看图写分镜」（图先决：剧情围绕客户图写，每张图必成为一个镜头首帧，seq 与图一一对应，台词/运镜不得与画面矛盾），图像步跳过 AI 生图（客户图直接作首帧，海报由图 1 兼任，角色一致性由真实图天然保证）；视频步将客户图降采样转 base64 data URI 直传（实测 wan3.0-video-prime 接受，探测脚本 `scripts/test_datauri_first_frame.py`），音轨上传的 oss:// 通道则不可用。图先归档进 run 目录，断点续跑正常复用。上限 12 张，支持 jpg/png/webp/bmp。**注意**：客户图比例各异时（4:3/16:9/竖版混排），视频 ratio:adaptive 会跟随原图比例，各段分辨率不一致——拼接已统一为「内接缩放+居中 pad 到 1080×1440 画布」（不裁切不变形），xfade 转场同样先统一画布。
- **克隆音色（custom_voice）**：客户本人的声音贯穿全片——qwen-audio-3.1-tts-plus 音色复刻（voice-enrollment：`create_voice` 的 audio 支持 base64 data URI，本地 m4a 无需公网 URL，样本要求 10-60s 清晰人声，创建免费）→ 返回的 voice_id 由 `--voice` / RunRequest.custom_voice 传入 → 旁白配音与口型镜头 driving_audio 全部用克隆声音合成（实测部署仅 6s，探测脚本 `scripts/test_voice_clone.py`）。实战验证 run_010/run_011：4 张客户图 + 克隆声音，自动编排为 4 场，正面镜头自动走口型同步。
- **多角色音色路由（voice_map）**：短剧多人出镜时每个角色用自己的声音——分镜阶段 LLM 为每场标注 `speaker`（开口角色名），生产时传 `--voice-map '{"于总": "voice-id-a", "马老师": "voice-id-b"}'`（或 RunRequest.custom_voice 传 dict），口型驱动与旁白配音按 speaker 路由到对应克隆音色，无匹配场景回退默认音色并告警。实战验证 run_011 场景4（马老师抱拳祝贺「老于啊，这别墅气派！恭喜恭喜！」用 zhouxingchi.mp3 克隆音色）。单镜头重造工具：`scripts/rework_lipsync_scene.py`（换图/换台词/换声音/换动作重造指定口型镜头）。
- **⚠️ 克隆音色的情绪指令必须走 `input.instruction` 参数**（官方指令控制通道，复刻/设计音色均支持）：方括号标签 `[开心地说]` 只对系统音色生效，克隆音色会把标签整段当台词朗读（run_010 实测事故："俏皮重庆妹儿语气点评"被念进成片，ASR 相似度 56%）。情绪内容由分镜阶段 LLM 为每场生成 `voice_mood` 字段（贴合人物身份与剧情，替代机械轮换）。
- **自动质检（第 8.6 步）**：配音完成后用 qwen-audio-3.1-asr-flash（同步多模态 HTTP，音频 base64 data URI）识别每段配音，与分镜台词做字符级相似度比对，低于 85% 告警"疑似指令被朗读/幻觉/漏读"；口型场景（台词已烧进视频音轨）跳过旁白比对。独立脚本：`scripts/qa_dubbing.py`（台词质检）、`scripts/qa_continuity.py`（成片连贯性：段数/时长/分辨率归一/静音检测，纯本地 ffprobe 零费用）。
- **打磨模式（默认开启）**：剧本分镜 → 海报剧照 → 质量验收 → 图生视频四个步骤后暂停，界面弹确认卡（预览产物）等你人工确认：
  - ✅ 确认继续 · 🔁 重新生成本步（图生视频已计费，不提供重做） · ⛔ 终止（保留进度，可续跑）
  - 分镜确认点可直接在页面编辑分镜 JSON（改剧名/台词/时长建议），确认后按新分镜走后续生成
  - 已确认过的步骤记入 checkpoint（confirmed_gates），刷新页面/断网后续跑不再重复弹卡，直接停在下一个未确认的步骤
  - 勾掉「打磨模式」复选框则恢复全自动一次跑到底；关闭页面/断网时确认点自动视为终止，不锁死后续生产
- 左侧阶段列表随日志自动点亮，与日志步骤编号一一对应（1 分镜 → 2 图像 → 3 验收 → 4 视频 → 5 IMS 提交 → 6 批量轮询 → 7 成片质检与拼接）
- **断点续跑**：运行失败后（如 qwen4-max 网络重试耗尽）界面自动出现「♻️ 续跑」按钮，从最新未完成 run 的 checkpoint 继续；跑完的 run 不可再续
- **历史执行记录**：页面加载即列出全部 run 目录（时间倒序，含剧名/产物计数/完成状态），点「回看产物」可在画廊中重新查看该次的海报/剧照/视频/报告；未完成的 run（有 checkpoint 且未标记 finished）额外显示「♻️ 续跑」按钮，可从指定 run 断点继续（不重复计费）
- 接口：`GET /api/health`（含可续跑探测）、`GET /api/runs`（历史记录）、`POST /api/run`（SSE，`resume: true` 断点续跑、`manual: true` 打磨模式）、`POST /api/run/confirm`（人工确认：action=continue/redo/abort，分镜可带编辑后的 storyboard JSON）、`GET /files/*`（产物）。状态查询压测已从界面移除，仅保留 CLI：`run_demo.py --pressure`

### CLI

```bash
# 1) 探测各模型在北京节点的可用性
.venv/bin/python scripts/probe_models.py

# 2) 跑完整流水线（1 场景：分镜→海报→剧照→验收→图生视频→生成式编辑→IMS）
.venv/bin/python run_demo.py

# 3) 附加 30 秒任务状态查询压测（验证 500 QPS 申请的当前水位）
.venv/bin/python run_demo.py --pressure 30 --qps 50

# 探测整场一镜参数组合与档位耗时（720P 目标档 + 480P 对照，会产生按量计费）
.venv/bin/python -u scripts/probe_oneshot.py [--reso 720P] [--dur 16] [--long] [--skip-480]

# 退回逐镜头 legacy 流程（镜头级控制 / 口型链路 / 克隆音色）
SDP_ONESHOT=0 .venv/bin/python run_demo.py

# 多场景 / 换题材（场景数默认 AI 自动：0；1-3 人工指定）
.venv/bin/python run_demo.py --theme "古装甜宠复仇" --scenes 2

# 客户图库模式：剧情围绕客户图写、客户图直接作首帧（跳过 AI 生图）
.venv/bin/python run_demo.py --theme "品牌宣传短剧" --custom-images img1.png img2.jpg

# 预置分镜：脚本已写好时跳过 qwen4-max 分镜，直接按该分镜生产（其余步骤与自动分镜一致，
# 打磨模式下仍可在「分镜确认」继续修改）；分镜里的「图N」对应 --custom-images 的传入顺序
.venv/bin/python run_demo.py --storyboard 分镜.json --custom-images 图1.jpg 图2.jpg 图3.jpg --manual

# 打磨模式（CLI 版人工确认）：分镜/图像/验收/视频每步暂停，回车=继续 e=改完分镜后继续 r=重做本步 n=终止
.venv/bin/python run_demo.py --manual

# 断点续跑：从最新未完成 run 的 checkpoint 继续（已完成步骤跳过、已提交任务复用 task_id）
.venv/bin/python run_demo.py --resume

# 断点续传逻辑单测（全程 mock，不调真实模型；含预置分镜与多参考图约束）
.venv/bin/python -u scripts/test_checkpoint_resume.py

# 打磨模式全链路冒烟（真实调用：分镜编辑→图像确认点终止，验证 HITL + 可续跑）
.venv/bin/python scripts/smoke_manual_gate.py

# 成片评测闭环：先 build 评测集（只收 happywan-prime 产出），再 run 评测
.venv/bin/python -u eval-based-loop/eval_harness.py build
.venv/bin/python -u eval-based-loop/eval_harness.py run --save-baseline
.venv/bin/python -u eval-based-loop/eval_harness.py run --resume   # 断点续跑
.venv/bin/python -u eval-based-loop/eval_harness.py run --no-judge # 只跑硬指标，不调评审
.venv/bin/python -u eval-based-loop/test_eval_video.py            # 离线回归（断网）
```

## 成片评测闭环（eval-based-loop）

参考 `Alibaba_presale_agent/eval-based-loop` 的**思维模式**（分层判据 / `raw_ok` / 基线对比 / 断点续跑 / 只给方向不改代码），针对生视频重写一套判据。评测对象**只收 `happywan-prime` 产出的原始成片** `scene_*_take*.mp4`（不评测 IMS 字幕擦除与剪辑后的加工产物，也不重新生成）。

**判据分层**

| 层 | 负责 | 项 |
|---|---|---|
| 代码层硬门（判 fail） | 确定性、不依赖模型判断 | 画幅（±3%）、24fps（±0.5）、时长越界（<2s 或 >47s）、音轨缺失、全静音（mean < -55dB）、黑场累计 >0.5s、台词 ASR 相似度 <0.60、文件缺失 |
| 代码层提醒（最多 warn） | 已知瑕疵，不能算 pass | 像素档位偏差 >8%（未验证档位组合只作信息项）、静帧累计 ≥2s、时长短于预期 >1.5s、台词相似度 0.60~0.85、ASR 不可用、参考图缺失 |
| VLM 五维（1-5） | 语义与观感 | `identity` 人物一致性（对照参考图）/ `realism` 真实度（不像 AI）/ `fluency` 流畅性 / `narrative` 叙事符合度 / `dialogue` 口型同步（仅画面） |

最终判定 `verdict_of`：硬门失败 → fail ＞ 评审自判 fail → fail ＞ 评审无可用结果（`raw_ok=false`）→ warn ＞ 评审自判 warn 或任一维度 ≤3 → warn ＞ 代码层有提醒 → warn ＞ pass。评审给 `null` 的维度不计均分也不算弱项，但会进报告的「未验证维度」清单（未验证 ≠ 没问题）。

**评审输入**：参考图（角色锚定图 + 客户图，按 prompt 的「图N」顺序）+ 降采样视频（480 宽 / 8fps / crf30，>6MB 再降一档）+ build 阶段 LLM 提炼的锚点（`must_contain` / `must_avoid` / `focus`）+ 代码层实测元数据（`system_meta` 标签隔离，避免被当成成片内容）。实测 qwen4-max 支持 `video_url`、多图、视频+图混合输入；评审**听不到音轨**，故台词内容由 ASR 硬指标负责，`dialogue` 维度只判口型。

**用法**：`build` 扫 `output/runs/run_*` 生成评测集（`--no-anchor` 跳过 LLM 提炼）；`run` 先串行跑硬指标（单遍 ffmpeg 同时取音量/黑场/静帧 + ASR），再线程池并发跑评审，逐 case 落断点 `data/eval-partial.json`，`--resume` 续跑；`--save-baseline` / `--baseline` 做基线对比（硬门退化一票否决 / judge 退化提示复跑 / 通过率↑或持平且 p95↓ → 改进；只在两边都有的 case 上比，并按现行规则对两侧重算）。报告落 `data/reports/video-eval-<ts>.md` + `.json`，末尾只给候选优化方向，**不自动改流水线代码**。

**开关**：`JUDGE_MODEL`（默认 `qwen4-max`）、`EVAL_JUDGE_CONCURRENCY`（默认 3）、`EVAL_JUDGE_THINKING`（默认 0 关思考）、`SDP_EVAL_VIDEO_MODEL`（默认 `happywan-prime`）、`SDP_EVAL_CACHE`（默认 `/tmp/sdp_eval`）。

**实测（2026-12-09，run_005 单 case）**：硬指标全绿（834×1112 / 24fps / 21.04s / mean -21.1dB / 台词相似度 91.8%），评审 6-8s 出结果、issues 带时间点（如「00:07 拧盖特写手指偏软、关节涂抹感」「00:03-00:06 标签金字呈模糊符号，接近乱码」），五维均有分。首跑曾因参考图相对路径未解析导致 `identity` 恒 `null`、以及评审因听不到音轨把 `dialogue` 打成 `null`，两处都已修（前者加 `resolve()` + `missing_refs` 提醒，后者改判据口径并加「未验证维度」统计）。

## 与客户配额申请的对应关系

| 客户申请项 | demo 对应 |
|------|------|
| qwen4-max：资料整理、检索、图像理解及质量验收 | 分镜 JSON 生成 + 剧照多模态验收（含流式/多模态形态验证） |
| qwen-image-3.5：剧照、海报、Banner | `text2image`（9:16 海报 1536*2688、3:4 剧照 1728*2368） |
| wan3.0-video / prime（现由 happywan-prime 承接）：文生/图生/参考生视频 | 剧照首帧驱动图生视频（480P/720P，2-8s） |
| wan2.7-videoedit：元素替换、运镜及特效复刻（现由 happywan-prime 承接，降级链末级） | 对成片执行 `edit_instruction` 生成式编辑 |
| IMS QueryIProductionJob / GetMediaProducingJob ≥500 QPS | IMS 层接口封装 + TaskManager 统一轮询、`--pressure` 压测 |
| 回调/批量查询 | 当前百炼任务查询为拉模式（`GET /api/v1/tasks/{id}`，task_id 有效 24h）；IMS 支持 StatusURL 回调，真实模式已预留 |

## 环境变量

从仓库根 `.env` 读取（已存在，无需新增）：

- `DASHSCOPE_API_KEY_CN_TEST`：北京节点 workspace 按量 Key
- `DASHSCOPE_API_KEY_CN_URL`：配套 workspace compatible-mode 端点

可选（通过环境变量传入，不写入仓库）：

- `SDP_LLM_MODEL` / `SDP_IMAGE_MODEL` / `SDP_VIDEO_MODEL` / `SDP_VIDEOEDIT_MODEL` / `SDP_LIPSYNC_MODEL`：覆盖默认模型（设为 `wan3.0-video-prime` 可临时切回上一代链路）
- `SDP_IMS_REAL=1` + `IMS_ACCESS_KEY_ID` / `IMS_ACCESS_KEY_SECRET` / `IMS_OUTPUT_OSS`：开启 IMS 真实调用（需开通智能媒体服务、安装 `alibabacloud_ice20201109`）
- `SDP_ONESHOT=0`：关闭整场一镜，退回逐镜头 legacy 流程（默认 1 = 开启）
- `SDP_ONESHOT_RESOLUTION`（默认 720P）/ `SDP_ONESHOT_RATIO`（默认 3:4）/ `SDP_ONESHOT_AUDIO`（默认 1）/ `SDP_ONESHOT_LAST_FRAME`（默认 1）/ `SDP_ONESHOT_TAKES`（默认 1）/ `SDP_POLL_QPS`（默认 15）：整场一镜与轮询参数

## 运行产物

每次运行生成 `output/runs/run_NNN_YYYYMMDD_HHMMSS/`（NNN 为递增序号，按名字排序即时间顺序，一眼可辨是第几次生产；NNN 取现有最大序号 +1（`config.next_run_seq()`），删除旧 run 不会让序号回退或复用已占用的序号）。**run 根目录只放最终产物与元数据，中间产物一律进 `work/` 子目录**（常量见 `config.py`：分区目录 + `WORK_SUBDIR` + 命名常量）：

| 类别 | 文件名 | 说明 |
|---|---|---|
| 元数据 | `storyboard.json` / `checkpoint.json` / `report.json` / `qa_results.json` | checkpoint 完成时标记 finished，之后不再可续跑 |
| 角色参考图 | `charref_uploaded.png` / `charref_generated.png` | 前者是用户上传的真人照片（流水线输入），后者是 AI 生成的角色锚定图（产出）。旧名 `char_ref.png` / `character_ref.png` 几乎同名而语义相反，极易误用，已拆分；读取侧仍兼容旧名 |
| 客户图 | `custom_01..NN.<ext>` / `poster.png` | 图库模式的客户图（checkpoint 按此名引用，不可移位） |
| 镜头首帧 | `scene_{场景}_shot{镜头}_still.png` / `..._still_lead.png` | 前者 AI 文生图，后者客户图 + 参考图重制（换女主角；旧名 `lead_s{sid}_shot{shid}.png`） |
| 场景视频 | `scene_{场景}_take{n}.mp4`（整场一镜）/ `scene_{场景}_shot{镜头}_take{n}.mp4`（legacy 多镜头）/ `..._retake.mp4`（复跑，旧名 `_taker.mp4`） | `_edited.mp4` 为挑优后的场景成片，`_dub.mp4` 为配音版 |
| 全片 | `final_cut.mp4`（第 8 步：各场景成片自动拼接的连贯全片，默认唯一成片）/ `final_dubbed.mp4`（第 8.5 步：整场一镜下为字幕烧录版，**默认不输出**，CLI 加 `--dubbed`、环境变量 `SDP_DUBBED=1` 或 Web 端勾选「额外输出带字幕版」时才生成；烧字幕需重新编码画面，保持原始分辨率与帧率、接近无损编码、兼容性好的色彩格式） | |
| 中间产物（`work/`） | `voice_{场景}.mp3` / `sub_{场景}.png` / `concat*.txt` / `bgm.mp3` / `scene_{场景}_raw.mp4` / `scene_{场景}_lastframe.jpg` / `scene_{场景}_audio.mp3` | checkpoint 只引用 `custom_*`，不引用这些文件，故归子目录不影响断点续跑 |

存量重整脚本：`scripts/rename_run_assets.py`（幂等，`--dry-run` 预览；同步改写 checkpoint / storyboard / golden.json 的引用，并校验改名涉及的引用全部可读）。

配音链路：qwen-audio-3.1-tts-plus（longanlingxin_v3.1 女声 + 情绪指令）台词配音，PIL 生成字幕图 + overlay 烧录（本机 ffmpeg 无 drawtext 滤镜的绕行方案）；不垫 BGM；失败不阻断主流水线，幂等可重跑，也可用 `scripts/make_dubbed_final.py <run目录>` 对任意历史 run 单独补制。生成结果 URL 有效期 24 小时，脚本会及时下载到本地。`output/` 下所有文件已在 .gitignore 中全部忽略。
