# HappyShrimp（快乐虾米）音乐生成

> 最后更新: 2026-12-25
> 所属厂商: 阿里云（QwenCloud / 百炼 Model Studio）
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 阿里云音乐生成模型线（接替 fun-music），同一异步接口覆盖文生音乐、参考生音乐与音乐编辑，输出带逐句时间戳的完整歌曲或纯音乐
**当前主推**:
- 唯一在售型号：`happyshrimp-2.0`——自定义歌词演唱、多参考组合翻唱与局部编辑，10 秒～10 分钟

**适用**: 中英文歌曲创作、短视频与影视配乐、翻唱与音色定制、既有歌曲的改词 / 改旋律 / 插入段落
**不适用**: 需要新加坡节点或公共 `dashscope.aliyuncs.com` 端点接入的场景（仅北京业务空间专属域名，见「API 使用边界」）
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 优先选用场景 |
|------|------|--------------|
| `happyshrimp-2.0` 🚩 | 音乐生成（当前唯一在售型号） | 自定义歌词歌曲、纯音乐配乐、参考音频翻唱与多参考组合、原曲局部编辑 |

## 模型演进与迭代方向

**演进主线**: 从「提示词 → 整首」的素材生成，走向「可按词演唱 + 多参考分工 + 局部可改」的音乐生产工具（研判，依据下列三代事实）

| 模型 / 版本 | 发布时间 | 关键技术变更（相对前代） | 能力与成本影响 | 迭代方向 / 产品意图 |
|-------------|----------|--------------------------|----------------|---------------------|
| fun-music-v1 | 2026-05-06 百炼上线 | 端到端歌词 → 歌曲，男 / 女声 | 按输出秒数计费；歌词常被二次创作，严格按词演唱能力弱 | 官方定价页标注「即将下线」 |
| HappyShrimp 1.0 | 2026-08-17（媒体口径） | 自然语言端到端整曲生成，PC 网页端同步上线 | 只能改 prompt 重生成整首，无局部编辑、不复刻原歌手音色（媒体口径） | 官方：降低创作门槛、理解自然语言情绪与叙事 |
| happyshrimp-2.0 | 2026-12 官方文档在售（确切发布日 [⚠️ 待补充]） | 文生 / 参考生 / 音乐编辑同接口；1～3 条参考音频分工；10 分钟长时序；逐句时间戳 | 自定义歌词不改写；按首计费且与时长无关 | 面向可编辑、可定制的音乐生产 |

## 当前型号规格

| 模型 | Model ID | 输入模态 → 输出模态 | 最大输出 | 知识截止 | 推理控制 |
|------|----------|---------------------|----------|----------|----------|
| HappyShrimp 2.0 | `happyshrimp-2.0` | 文本（prompt / lyrics / title）+ 1～3 条参考音频（MP3 / WAV）→ 音频（MP3 + WAV）、歌名、歌词与逐句时间戳 | 10 分钟（最短 10 秒） | 不适用（生成模型，官方无知识截止口径） | 无思考 / 温度类参数；以 prompt、lyrics、ref_audios 与 `enable_aigc_watermark` 控制 |

## 核心能力

| 能力 | 适用型号 | 说明 |
|------|----------|------|
| 文生音乐 | happyshrimp-2.0 | 只传 prompt 由模型作词并演唱；传 `lyrics` 按词演唱，用 `[Verse]` / `[Chorus]` 标记段落；不传歌词并在 prompt 写明无人声即纯音乐，可指定各段时长 |
| 参考生音乐 | happyshrimp-2.0 | `ref_audios` 1～3 条，prompt 用「音频1 / 音频2 / 音频3」分别指定旋律、音色、曲风、节奏角色；支持翻唱、哼唱成歌、小样扩写、跨语言重填词 |
| 音乐编辑 | happyshrimp-2.0 | 传原曲 +「修改位置 + 修改内容 + 保留内容」：改单字词、改指定乐句旋律走向、插入前奏 / 间奏或在指定时段叠加乐器；官方建议一次只改一处并复听前后两句 |
| 双人分段对唱 | happyshrimp-2.0 | `lyrics` 中用 `<S1>` / `<S2>` 标注两位歌手演唱行、合唱行同时标注，配两段音色差异明显的样本 |
| 结构化输出 | happyshrimp-2.0 | 返回 `title`、`lyrics`、`timed_lyrics`（起止毫秒 + `confidence` + `estimated`）；纯音乐不返回歌词与时间戳字段 |

## API 使用边界

- **地域与端点**：仅华北 2（北京）；**仅支持业务空间专属域名** `https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com`，官方明确**不支持 `dashscope.aliyuncs.com`**；千问平台（QwenCloud）侧对应域名为 `cn-beijing.maas.qianwenaiapi.com`。调用前需在控制台开通模型，未开通返回 403 `AccessDenied.Unpurchased`。
- **调用方式**：仅异步。创建任务 `POST /api/v1/services/aigc/music-generation/music-synthesis` 必须带 `X-DashScope-Async: enable`（缺头报「current user api does not support synchronous calls」），再 `GET /api/v1/tasks/{task_id}` 轮询；状态机 PENDING → RUNNING → SUCCEEDED / FAILED / CANCELED / UNKNOWN。**重复创建会重复计费**，中断后续查同一 task_id。
- **输入限制**：prompt / lyrics 各 ≤5000 字符（title ≤50）；`ref_audios` 1～3 条 MP3 / WAV（**不支持 M4A**），单条 10 秒～10 分钟、320 KB～25 MB、16～48 kHz；只接受公网 URL 或完整 Base64 data URI，不接受本地路径与裸 Base64；片段用 `start_ms` / `end_ms`（须成对），`tags` 标素材类型。
- **输出与链接**：MP3 默认 192 kbps、WAV 16-bit PCM，44.1 kHz 双声道；`audio_url` 与 `raw_audio_url` **均仅 24 小时有效**，须及时转存永久存储。
- **水印**：默认在结尾加可听水印「当前内容由AI生成」，`parameters.enable_aigc_watermark=false` 可关闭。
- **内容审核**：任务可能转为 FAILED 且 `code=DataInspectionFailed`（"Input data may contain inappropriate content."），属**任务级失败而非 HTTP 错误**。实测同一歌词与 prompt「带水印成功、关水印被拦一次」，不能据此断言关水印必然触发更严审核（审核存在波动），也不应反复重试去碰放行；接入时须把该错误码纳入失败分支。
- **时长精度**：prompt 可指定总时长与各段起止时间，官方注明实际时长与转场点可能略有偏差；实际时长读 `usage.output_audio_duration`（**不作为计费量**），`usage.ref_audio_count` 用于区分计费档位。

## 定价概览

音乐生成按首计费，不适用文本 token 的缓存输入价维度。

| 模型 | 计费方式 | 输出单价 | 缓存读取 | 备注 |
|------|----------|----------|----------|------|
| happyshrimp-2.0 | 输入免费，按首计费，**与时长无关** | 文生（未传参考音频）**¥0.2 / 首**；参考生（传参考音频）**¥0.4 / 首** | 不适用 | 参考音频 1 条与 3 条同价；同一首 MP3 + WAV 只计 1 首；无免费额度；仅北京，**新加坡节点未上架** |

> 定价来源：[阿里云官方模型定价页 · 音乐生成 HappyShrimp](https://help.aliyun.com/zh/model-studio/model-pricing)，核实日期：2026-12-25

## 适用场景

### 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 歌词已定的中文叙事歌曲 / 主题曲 | happyshrimp-2.0 | 自定义歌词不改写，配 `title` 与曲风 prompt 即可 |
| 短视频、影视与短剧配乐 | happyshrimp-2.0 | 纯音乐 + 分段时间点描述；`timed_lyrics` 可支撑字幕与卡点 |
| 老歌改词、翻唱、音色定制 | happyshrimp-2.0 | 参考生 + 音乐编辑，避免整首重生成；素材须已取得授权 |

### 不适用（选填）

| 场景 | 涉及型号 | 原因 / 替代选择 |
|------|----------|-----------------|
| 只能走新加坡节点或公共 dashscope 端点的既有接入 | happyshrimp-2.0 | 见「API 使用边界」地域与端点条；需改用北京业务空间专属域名与同空间 Key |
| 要求无水印且稳定交付的对外成品 | happyshrimp-2.0 | 关水印可能落入 `DataInspectionFailed` 失败分支，需先小批量验证；否则保留官方默认可听水印 |

## 型号深度笔记（选填）

### happyshrimp-2.0

- 来源：官方调用指南 / API 参考 / Prompt 指南 + 2026-12-25 北京业务空间实测
- **核心亮点与独创性分级**（官方文档仅证明能力存在，未逐项核对竞对官方资料，故不给「行业首创」结论）：
  - 🔧 多参考组合分工：1～3 条音频按序编号，在 prompt 中分别承担旋律 / 音色 / 曲风 / 节奏角色，差异化在「多素材角色分工」而非单条参考
  - 🔧 局部编辑：改词、改旋律、插入段落不必整首重生成
  - 🔧 双人分段对唱：`<S1>` / `<S2>` 标签 + 双音色样本
  - 📋 音色参考与翻唱：跟进对齐，先行者待查证
  - ⚙️ 10 分钟长时序与逐句时间戳：工程可用性增强，直接服务字幕、卡点与编辑定位
- **能力为什么更强**：增量解锁局部编辑、多参考组合、哼唱成歌、双人对唱与长曲；存量变强体现在歌词保真——官方明确「自定义歌词传入后内容不做改写」，把 fun-music-v1「prompt 当素材二次创作」的定位转为可按词演唱的生产工具。
- **成本归因**：计费模式由按秒改为按首且与时长无关，长时序边际成本为 0，歌越长相对越划算；属**定价与产品代际策略**，官方未公布架构或训练侧降本依据，不得写成架构内禀降本。
- **开通后实测（2026-12-25，北京业务空间，文生自定义歌词）**：4 分钟歌曲约 87 秒生成（官方口径「数分钟」）；MP3 / WAV 规格与官方一致；返回歌词与输入逐字一致（仅去空行），29 行无增删改。
- **ASR 回验（qwen-audio-3.1-asr-flash，242 秒成品）**：规范化后 ASR 字数与原歌词完全相等，26/29 行 ≥0.90、平均匹配率 0.966，无漏句 / 加句 / 顺序正确；差异集中在生僻地名（「津巴布韦」被 ASR 作「剑拔弩张」，唯一需人工复听项）、同音近音字（烫→糖、庙钟→秒针）与「00后→零零后」文本规范化。**方法学结论**：唱歌 ASR 可发现整句漏唱 / 加唱 / 改词，但逐字差异不能当作模型唱错的证据——返回歌词一致 ≠ 每字唱准，ASR 回验是必要补充而非终局判定。
- **接入排障顺序（实测五组 Key / 端点组合）**：401 `InvalidApiKey` = 地域或业务空间不匹配 → 403 `Endpoint.AccessDenied` = Key 与该 workspace 域名不配对 → 403 `AccessDenied`（current site）= 中国站 / 国际站不匹配 → 403 `AccessDenied.Unpurchased` = 鉴权已通过、仅模型未开通。不要见 403 就盲目换 Key。
- **实测脚本**：`alibaba-ai-hub/maas/maas-solution-and-api-sample/test_happyshrimp_20_song.py`（创建 + 轮询 + 下载，`--key-env` / `--url-env` 成对选择、`--task-id` 续查、默认关水印）；`test_happyshrimp_20_asr_verify.py`（ASR 回验与逐行模糊匹配）。

## 历史型号（选填）

### fun-music-v1（官方标注「即将下线」）

按输出秒数计费（¥0.002 / 秒），支持提示词或自定义歌词生成中英文歌曲与纯音乐；歌词常被二次创作，严格按词演唱需在 prompt 开头加强指令缓解。官方模型大全「音乐生成」类目已由 happyshrimp-2.0 接替，原文档存档于 `alibaba-ai-hub/retired-archive/fun-music-retired.md`。

### HappyShrimp 1.0

2026-08-17 上线（IT之家报道），自然语言端到端整曲生成，国内及海外 PC 网页端同步开放；据媒体报道不具备局部编辑能力、不复刻原歌手音色，2.0 起由同接口的参考生与音乐编辑能力覆盖。1.0 当前在售状态 [⚠️ 待补充]——官方模型大全与定价页均只列 happyshrimp-2.0。

## 参考资料

- [官方：HappyShrimp 音乐生成调用指南](https://help.aliyun.com/zh/model-studio/happyshrimp-guide)
- [官方：HappyShrimp 音乐生成 API 参考](https://help.aliyun.com/zh/model-studio/happyshrimp-music-generation-api-reference)
- [官方：HappyShrimp 音乐生成 Prompt 指南](https://docs.bailian.console.aliyun.com/zh/model-studio/happyshrimp-music-generation-prompt-guide)
- [官方：模型定价页（音乐生成）](https://help.aliyun.com/zh/model-studio/model-pricing)
- [官方：模型大全（音乐生成类目）](https://help.aliyun.com/zh/model-studio/models)
- [千问平台：HappyShrimp 音乐生成](https://platform.qianwenai.com/docs/developer-guides/speech/happyshrimp-guide)
- [IT之家：HappyShrimp 1.0 上线（2026-08-17）](https://www.ithome.com/0/990/721.htm)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-25 | 新建：HappyShrimp 音乐生成建档——文生 / 参考生 / 音乐编辑三任务与多参考分工、北京业务空间专属端点与异步调用边界、按首计费口径；补 fun-music 退役与 1.0 → 2.0 代际关系、开通后实测与 ASR 回验结论、关水印落入 `DataInspectionFailed` 的对照记录及接入排障顺序 |
