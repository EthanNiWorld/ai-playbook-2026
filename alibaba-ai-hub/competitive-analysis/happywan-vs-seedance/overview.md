# HappyWan vs Seedance 2.6 竞争分析

> 最后更新: 2026-12-23
> 对比维度: 规格（时长 / 参考输入 / 分辨率 / 帧率）/ 720P·1080P 场景成本（5 秒文生/图声 vs 5s 输入编辑出 5s）/ 场景选型
> 状态: Published
> 对比口径: 我方为 HappyWan（`happywan`，2026-12-07 新加坡节点上线）；竞品为字节跳动 Seedance 2.6 旗舰版 `doubao-seedance-2-6-261215`（2026-12-16 发布，API 已公开上线）。规格以双方官方 API 文档为准；成本对比严格执行「同节点对比」：主口径为**北京 vs 北京（CNY）**，因 Seedance 2.6 无新加坡节点（BytePlus ModelArk `ap-southeast-1` 实为马来西亚柔佛 Johor），新加坡严格同节点对比不成立；海外 USD 价格仅作非严格同节点参考并显式标注节点

<!-- SUMMARY_START -->
**核心差异**: HappyWan 以「45 秒单次直出 + 70 路参考输入（50 图 + 10 视频 + 10 音频）」形成规格代差；Seedance 2.6 为 30 秒 / 50 路（30 图 + 10 视频 + 10 音频），升级集中在效果面（高动态表现、画面美感、指令遵循、编辑与延长）而非规格扩容。
**我方优势**: 单次时长 45 秒 vs 30 秒；参考输入 70 vs 50；北京同节点成本全面更低（CNY 列表价：无视频输入 5s 在 720P 省约 64%、1080P 省约 68%；5s 输入编辑出 5s 分别省约 40%、46%）；需要更快生成可选极速版 `happywan-prime`（速度快 1～2 倍，效果不变）
<!-- SUMMARY_END -->

## 定位对比

| 维度 | HappyWan | Seedance 2.6 |
|------|----------|--------------|
| 一句话定位 | 阿里云 All-in-One 视频生成模型：45 秒长时长 + 70 路多模态参考 | 字节跳动 Seed 旗舰视频模型：30 秒长叙事 + 50 路全模态参考 |
| 厂商 | 阿里云 | 字节跳动 Seed（火山方舟） |
| 档位划分 | `happywan`；另有极速版 `happywan-prime`（见下方注记） | 旗舰版 Seedance 2.6 + Flash 版（2.6-Flash） |
| 发布时间 | 2026-12-07（新加坡节点上线，QwenCloud 模型目录 `LatestOnlineAt`） | 2026-12-16 火山引擎 FORCE 大会发布（快照 261215） |
| 目标客群 | 短剧 / 广告 / 电商 / 影视预演等需要长镜、多主体一致的客户 | 同类视频创作客户，AI 短剧与漫剧头部客户基础强 |

> 📌 `happywan-prime` 是 HappyWan 的极速版：生成速度快 1～2 倍，其他效果不变（规格与能力同 `happywan`，另提供 4K / 4K HDR 输出档）。

## 核心规格对比

| 维度 | HappyWan `happywan` | Seedance 2.6 `doubao-seedance-2-6-261215` | 判断依据 |
|------|:---:|:---:|----------|
| 单次时长 | **2–45 秒**（`duration: -1` 智能时长） | 4–30 秒（`-1` 智能；编辑任务固定 `-1`，保持输入时长误差约 0.4 秒内） | ✅ 双方官方 API 文档 |
| 参考输入上限 | **70 个：50 图 + 10 视频 + 10 音频**（三类分别计数） | 50 个：30 图 + 10 视频 + 10 音频 | ✅ 双方官方 API 文档 |
| 参考素材时长 / 规格 | 视频与音频各最多 10 段，单段 2–45 秒、各自总时长 ≤45 秒；参考视频 24–60 fps；单图 ≤30MB、单边 240–8000px；提示词 ≤25,000 字符 | 参考视频/音频单段 2–30 秒、各自总时长 ≤30 秒；单图 <30MB、宽高 300–6000px；提示词建议中文 ≤500 字 | ✅ 双方官方 API 文档 |
| 输入模态 → 输出 | 文本 / 图像 / 视频 / 音频 → 有声视频 | 文本 / 图像 / 视频 / 音频 → 有声视频（`generate_audio` 默认 true，双声道） | ✅ 双方官方 API 文档 |
| 任务类型 | 文生 / 首帧 / 首尾帧 / 全模态参考 / 视频编辑 / 视频延长 / 智能时长 | 同左 + 联网搜索工具；**不支持样片（Draft）模式** | ✅ 官方 API 文档 / 能力矩阵 |
| 输出分辨率 | 480P / 720P / 1080P（默认 1080P）；极速版 `happywan-prime` 另有 4K / 4K HDR 档 | 720P / 1080P / 4K（**不支持 480P**）；1080P/4K 为 10bit 位深 + H.265/HEVC | ✅ 官方 API 文档 / 定价表 |
| 输出帧率 | 默认 24 fps，API 参数表无 fps 入参（文档中 24–60 fps 是**参考视频输入**约束） | 按 24 fps 计（API 返回 duration = 实际总帧数 / 24），无 fps 入参 | ✅ 官方 API 文档 |
| 输出格式 | mp4 / mov | mp4 / mov | ✅ 官方 API 文档 |
| 语言支持 | 数十种语言与方言（官方：dozens of languages and dialects） | 11 种：中、英、西、印尼、马来、泰、阿、葡、越、日、韩 | ✅ 官方文档 / 模型页 |
| Flash / 轻量档差异 | — | 2.6-Flash：720P / 1080P（API 即将开放） | ✅ 官方 API 文档 / 定价表 |

> 帧率口径警示：HappyWan 24 fps 为默认输出且无 fps 入参，需要 30 fps 原生输出的管线只能以下游转码/插帧或过渡期用 Wan3.0 对照；Seedance 2.6 同样无 fps 入参。

## 定价对比（同节点口径：北京 vs 北京，720P / 1080P 5 秒成本测算）

> 视频模型按秒 / 按 token 计费，不涉及文本模型的缓存输入价。**成本对比硬性规则：模型节点必须一致（都北京或都新加坡）**，且同币种计算价差。
>
> **双方实际节点分布（决定为何主对比只能是北京 vs 北京）**：
> - **HappyWan**：阿里云百炼**北京**（`cn-beijing`）与**新加坡**（`ap-southeast-1`）节点均有部署。
> - **Seedance 2.6**：火山方舟中国站部署在**北京**（`cn-beijing`）；海外仅上架 BytePlus ModelArk 的 **`ap-southeast-1`（马来西亚柔佛 Johor，非新加坡！）**，都柏林 `eu-west-1` 未上架 2.6（官方 Region availability 页核实）。**Seedance 2.6 没有新加坡节点**。
> - 因此「都新加坡」严格同节点对比无法成立；唯一严格同节点对比为**北京 vs 北京（CNY）**，作为主对比。BytePlus ModelArk 的 USD 价格属**柔佛节点**，只作非严格同节点的海外参考，不与 HappyWan 新加坡混称同节点对比。

### 计费规则与单价

- **HappyWan（按秒计费）**：输入视频与输出视频均按秒计费，单价按输出分辨率定档，无输入视频只收输出费。
- **Seedance 2.6（按 token 计费，官方公式）**：`token 消耗 = (输入视频时长 + 输出视频时长) × 输出宽 × 输出高 × 输出帧率 / 1024`。16:9、24 fps 下每秒 token 数为 **720P 21,600、1080P 48,600**。不含视频输入时全部消耗按「不含视频输入」token 单价计；含视频输入时输入与输出 token 合并按较低的「含视频输入」单价计。

**严格同节点（北京节点 vs 北京节点，CNY 列表价）**：

| 模型 | 节点 / 平台 | 720P 单价 | 1080P 单价 |
|------|------------|-----------|------------|
| **HappyWan** | 阿里云中国站**北京**（`cn-beijing`） | 输入 **¥0.6/s** / 输出 **¥0.6/s** | 输入 **¥1.2/s** / 输出 **¥1.2/s** |
| **Seedance 2.6**（旗舰） | 火山方舟中国站**北京**（`cn-beijing`；token 单价 77 元/M 不含视频、46 元/M 含视频） | 不含视频输出折 **¥1.6632/s**；含视频输入、输出各折 **¥0.9936/s** | 不含视频输出折 **¥3.7422/s**（约 ¥3.74）；含视频输入、输出各折 **¥2.2356/s** |
| **Seedance 2.6-Flash** | 火山方舟中国站**北京**（25 元/M 不含视频、15 元/M 含视频） | 约 **¥0.60/s**（无视频输入输出折算） | 约 **¥1.22/s**（无视频输入输出折算） |

**各自海外节点挂牌单价（分属不同节点，仅供海外参考，不作严格同节点价差结论）**：

| 模型 | 节点 / 平台 | 720P 单价 | 1080P 单价 |
|------|------------|-----------|------------|
| **HappyWan** | 阿里云国际站**新加坡**（`ap-southeast-1` Singapore，USD） | 输入 **$0.10/s** / 输出 **$0.10/s** | 输入 **$0.20/s** / 输出 **$0.20/s** |
| **Seedance 2.6**（旗舰） | BytePlus ModelArk **柔佛**（`ap-southeast-1` Johor，USD；2026-12-22 更新列表价） | 不含视频 $11.70/M tokens（折输出 **$0.25272/s**）；含视频 $7.00/M（输入、输出各折 **$0.1512/s**） | 不含视频 $12.80/M（折输出 **$0.62208/s**）；含视频 $7.70/M（输入、输出各折 **$0.37422/s**） |

> 📌 极速版 `happywan-prime`（HappyWan 的极速版，生成速度快 1～2 倍、其他效果不变）：北京节点 CNY 720P 输入 ¥0.54/s、输出 ¥0.9/s，1080P 输入 ¥1.08/s、输出 ¥1.8/s；新加坡节点 USD 720P 输入 $0.084/s、输出 $0.14/s，1080P 输入 $0.168/s、输出 $0.28/s（另有 4K / 4K HDR 档，价格见[产品文档](../../maas/happywan.md)）。

### 5 秒场景成本测算（16:9、24 fps 列表价）

两个场景：**场景 A 无视频输入**（纯文生 / 图生 / 图声视频，输出 5 秒）与**场景 B 视频编辑**（输入 5 秒视频 + 输出 5 秒视频）。

**主对比 · 严格同节点（北京节点 vs 北京节点，CNY）**：

| 分辨率 | 场景 | HappyWan 北京成本 | Seedance 2.6 北京成本（明细） | Seedance / HappyWan 倍数 | HappyWan 节省 |
|------|------|------------------:|-------------------------------|:---:|:---:|
| 720P | A. 无视频输入出 5s | **¥3.00**（5s × ¥0.6） | **¥8.32**（精确 ¥8.316 = 5s × ¥1.6632） | 2.77× | **63.9%** |
| 720P | B. 5s 输入编辑出 5s | **¥6.00**（输入 ¥3 + 输出 ¥3） | **¥9.94**（精确 ¥9.936 = 输入 5s ¥4.968 + 输出 5s ¥4.968） | 1.66× | **39.6%** |
| 1080P | A. 无视频输入出 5s | **¥6.00**（5s × ¥1.2） | **¥18.71**（精确 ¥18.711 = 5s × ¥3.7422） | 3.12× | **67.9%** |
| 1080P | B. 5s 输入编辑出 5s | **¥12.00**（输入 ¥6 + 输出 ¥6） | **¥22.36**（精确 ¥22.356 = 输入 5s ¥11.178 + 输出 5s ¥11.178） | 1.86× | **46.3%** |

**海外参考（非严格同节点：HappyWan 新加坡 vs Seedance 2.6 BytePlus 柔佛，USD）**：

| 分辨率 | 场景 | HappyWan 新加坡成本 | Seedance 2.6 柔佛成本 | 数值比值（仅参考） |
|------|------|--------------------:|----------------------:|:---:|
| 720P | A. 无视频输入出 5s | $0.50 | $1.2636（5s × $0.25272） | 2.53× |
| 720P | B. 5s 输入编辑出 5s | $1.00（$0.50 入 + $0.50 出） | $1.5120（$0.756 入 + $0.756 出） | 1.51× |
| 1080P | A. 无视频输入出 5s | $1.00 | $3.1104（5s × $0.62208） | 3.11× |
| 1080P | B. 5s 输入编辑出 5s | $2.00（$1.00 入 + $1.00 出） | $3.7422（$1.8711 入 + $1.8711 出） | 1.87× |

> 估算说明：Seedance 成本按官方 token 公式估算，实际以 API 返回 `usage.completion_tokens` 为准（非 16:9 画幅会改变 token 数）；官方对含视频输入任务设有最低 token 消耗门槛，5s 输入 + 5s 输出合计 10s 计费时长高于常规门槛，表中按公式原值计算。失败任务双方均不收费。

### 与外部速算图（Rates by Resolution）的核对结论

第三方流传的「Rates by Resolution」图（HappyWan / HappyWan Prime / Seedance 2.6 / 2.6 Flash / 2.5）核对结果：**算术公式一致，但有两点口径问题：① 图中双方本身就不是同节点（HappyWan 标 Model Studio Singapore，Seedance 标 BytePlus ModelArk，即柔佛节点）；② 图中 Seedance 2.6 隐含的 token 单价低于 BytePlus 当前列表价**。

- **图中 HappyWan 数字与新加坡节点官方价完全一致**：720P $0.10/s → 5s 无输入 $0.50、5s 输入 + 5s 输出 $1.00；1080P $0.20/s → 5s 无输入 $1.00、5s 输入 + 5s 输出 $2.00（图中 Total 列即 $1.00 / $2.00）。
- **图中 Seedance 2.6 的 Total 列算式无误**：5s input + 5s output = $1.4688（720P，即 5×$0.14688 输入 + 5×$0.14688 输出）与 $3.5964（1080P，即 5×$0.35964 + 5×$0.35964），按图中单价复算分毫不差。注意图中 No reference video 下的 Output ($/s)（$0.24408 / $0.60264）只是**每秒输出单价**，5 秒无输入成本需再乘 5，即 **$1.2204 / $3.0132**（图里未单列该合计）。
- **差异来源是 token 单价版本**：按 16:9 每秒 21,600 / 48,600 tokens 反推，图中隐含 token 单价为 720P $11.30/M（不含视频）、$6.80/M（含视频），1080P $12.40/M、$7.40/M；而 BytePlus 官网 2026-12-22 更新的柔佛节点当前列表价为 $11.70/$7.00 与 $12.80/$7.70。按当前官网价算出的 Seedance 柔佛四条 5s 成本为 **$1.2636 / $1.5120 / $3.1104 / $3.7422**，比图里高约 **3%～4%**。
- **对客引用建议**：该图把「新加坡 HappyWan」和「柔佛 Seedance」放在同一 USD 表里比，不符合严格同节点原则；正式售前对比应引用上面的**北京 vs 北京 CNY 主表**（结论同为 HappyWan 两个场景都显著更便宜）。

**对比结论要点**：

- **北京同节点下两个场景 HappyWan 都更便宜，但优势幅度不同**：无视频输入时 Seedance 输出按高档 token 单价（77 元/M）计费，HappyWan 成本约为其 1/2.8（720P）～1/3（1080P）；含视频输入后 Seedance 整体 token 单价下调至 46 元/M（降约 40%），但**输入视频时长也要计费**，5s 输入 + 5s 输出相当于按低档单价付 10 秒费用，因此编辑场景 HappyWan 的相对优势收窄到省约 40%（720P）～46%（1080P）。
- 45 秒长度对比：HappyWan 可单次 45 秒（北京 1080P ¥54.00 / 新加坡 1080P $9.00）；Seedance 2.6 单次上限 30 秒，45 秒需分段或延长拼接，拼接成本与一致性风险上升。
- Seedance 2.6-Flash 火山方舟北京 1080P 折算约 ¥1.22/秒（火山方舟口径 API 尚未开放，BytePlus 柔佛节点已列出 `dreamina-seedance-2-6-flash-261215` 定价并有 8 折限时活动），上线后需实测稳定性。

> 定价与地域来源：[阿里云中国站定价页](https://help.aliyun.com/zh/model-studio/model-pricing)、[阿里云国际站 Model Studio 定价页](https://www.alibabacloud.com/help/en/model-studio/model-pricing)、[QwenCloud HappyWan 模型页](https://www.qwencloud.com/models/happywan?region=ap-southeast-1)（2026-12-21 直取核实）；[火山方舟模型定价页（视频生成模型段）](https://www.volcengine.com/docs/82379/1544106)（2026-12-21 直取核实）；[BytePlus ModelArk 定价页](https://docs.byteplus.com/en/docs/modelark/model-pricing)（2026-12-23 浏览器直取，页面 Last updated 2026-12-22 23:48:12）；[BytePlus ModelArk Region availability](https://docs.byteplus.com/en/docs/modelark/region-availability)（2026-12-23 核实 `ap-southeast-1` = Johor 及 2.6 地域范围）。

## Seedance 2.6 能力速记

**官方口径（火山方舟模型发布公告）**：Seedance 2.6「在高动态表现、画面美感和指令遵循方面进一步提升」；发布期以官方内部六项 Elo 盲评（编辑、参考、延长、创意发挥、基础表现、专业质量）作为辅助证据，**属官方内部评测、非独立榜单**；发布会另称 2.6「提前应用部分 Seedance 3.0 能力」（媒体转述）。截至 2026-12-21 未见公开技术报告，也未见 Artificial Analysis 等独立榜单对 2.6 的排名。

**规格边界**：4–30 秒 / 50 参考（30 图 + 10 视频 + 10 音频）/ 11 语言 / 720P–4K，**不支持 480P 与样片（Draft）模式**；2.6-Flash 提供 720P / 1080P（API 即将开放）。

## 场景化推荐

| 客户场景 | 推荐 | 原因 |
|---------|------|------|
| 单镜 30–45 秒叙事、长镜头连贯 | **HappyWan** | Seedance 2.6 上限 30 秒，45 秒需分段拼接；HappyWan 一次直出 |
| 多主体 + 多素材约束（角色图、动作/场景参考视频、音色） | **HappyWan 优先** | 70 路参考（50 图 + 10 视频 + 10 音频）vs 竞品 50 路（30 + 10 + 10） |
| 高动态动作、复杂武打 / 高指令遵循要求 | Seedance 2.6 优先入围实测 | 官方口径主打高动态表现、画面美感与指令遵循（官方内部评测，需同任务复测） |
| 需要 4K 原生输出 | 双方均可 | HappyWan 极速版 `happywan-prime` 有 4K / 4K HDR 计费档；Seedance 2.6 支持 4K 10bit H.265 |
| 想先低价预览再出正式片 | **HappyWan** | Seedance 2.6 不支持样片（Draft）模式；HappyWan 可用 480P 短时长样片验证 |
| 720P / 1080P 批量、成本敏感（含图生、视频编辑） | **HappyWan** | 北京同节点 5s 测算（CNY）：无视频输入 720P ¥3 vs ¥8.32、1080P ¥6 vs ¥18.71；5s 输入编辑出 5s 720P ¥6 vs ¥9.94、1080P ¥12 vs ¥22.36 |
| 高频轻量试错、可等 API 开放 | Seedance 2.6-Flash | 720P 0.60 元/秒、1080P 1.22 元/秒；API 尚未开放，上线后需实测稳定性 |
| 交付管线固定 30 fps | Seedance 2.6 优先核实；HappyWan 需转码 | HappyWan 默认 24 fps 且无 fps 入参；Seedance 2.6 亦无 fps 入参，需实测确认输出帧率 |

## 销售打法建议

- **我方切入点**：
  - 规格代差（✅ 官方文档）：单次 45 秒 vs 30 秒；参考输入 70 路（50 图 + 10 视频 + 10 音频）vs 50 路（30 图 + 10 视频 + 10 音频）。
  - 成本（✅ 官方列表价，严格北京同节点同币种）：北京 CNY 口径下，无视频输入 5s 成本约为竞品的 1/2.8（720P）～1/3（1080P），5s 输入编辑出 5s 也低约 40%～46%；45 秒一次成片免拼接；需要更快生成可推极速版 `happywan-prime`（快 1～2 倍、效果不变）。
  - 已上线可立即调用：HappyWan 新加坡/北京可用；Seedance 2.6-Flash 的 API 仍为「即将开放」。
- **对方现实优势与注意事项**：
  - Seedance 2.6 在高动态表现、画面美感、指令遵循上有官方口径提升（官方内部评测，非独立榜单），编辑/延长能力强、短剧客户口碑基础好；客户拿「2.6 更强」来压价时，引导到同素材同提示词实测（含 45 秒场景）。
  - Seedance 2.6-Flash 1080P 1.22 元/秒，已接近 HappyWan 1080P 价格（¥1.2/秒），但能力档位与稳定性未经独立验证、API 未开放；HappyWan 极速版 `happywan-prime` 可主打速度（快 1～2 倍、效果不变）。
  - Seedance 2.6 不支持 480P 与样片（Draft）模式，低成本试片需另寻路径，可指出竞品在此收缩了低成本试片选项。
- **禁用话术**：
  - ❌ **不得夸大规格**：不得称 Seedance 2.6 支持 45 秒、70 个参考、480P 或样片（Draft）模式（官方上限 30 秒 / 50 参考，不支持 480P 与 Draft）；HappyWan 慎用「全球首个」类绝对化用语，统一说「单次最长 45 秒」「最多 70 个全模态参考」。
  - ❌ **不得拔高评测背书**：官方内部六项 Elo 盲评非第三方独立榜单（AA 尚未收录 2.6 排名），不得当作 SOTA 排名引用。
  - ❌ **不得跨币种、跨节点比价**：USD 与 CNY 不直接算价差，严格同节点成本对比只用**北京 vs 北京（CNY）**；BytePlus `ap-southeast-1` 实为马来西亚柔佛而非新加坡，不得与 HappyWan 新加坡混作同节点对比。

## 参考资料

- [BytePlus ModelArk 模型定价页（柔佛节点 Seedance 2.6 USD token 单价与计费公式）](https://docs.byteplus.com/en/docs/modelark/model-pricing)
- [BytePlus ModelArk Region availability（确认 ap-southeast-1 = Johor 柔佛）](https://docs.byteplus.com/en/docs/modelark/region-availability)
- [阿里云国际站定价页（HappyWan 计费段）](https://www.alibabacloud.com/help/en/model-studio/model-pricing)
- [阿里云中国站定价页（HappyWan 北京 CNY 计费段）](https://help.aliyun.com/zh/model-studio/model-pricing)
- [QwenCloud 模型广场 - HappyWan](https://www.qwencloud.com/models/happywan?region=ap-southeast-1)
- [HappyWan 视频生成 API 参考（国际站）](https://www.alibabacloud.com/help/en/model-studio/happywan-video-generation-api-reference)
- [HappyWan 产品文档](../../maas/happywan.md) / [HappyWan 销售话术](../../maas/sales-tools/happywan-sales-talk-track-20261212.md)
- [火山方舟 - Seedance 2.6 教程与能力矩阵](https://ark.volcengine.com/region:cn-beijing/docs/seedance-2-5-and-2-6)
- [火山方舟 - 创建视频生成任务 API](https://ark.volcengine.com/region:cn-beijing/docs/create-video-generation-task-api)
- [火山方舟 - 模型定价（视频生成模型段）](https://www.volcengine.com/docs/82379/1544106)
- [火山方舟 - 模型发布公告](https://docs.volcengine.com/docs/zh/ark/model-release-announcement.md)
- [界面新闻 - 字节跳动视频生成模型 Seedance 2.6 正式发布（2026-12-16 前后）](https://www.jiemian.com/article/15453301.html)
- [CSDN 专栏 - Seedance 2.6 发布解读（内部六项 Elo 盲评，媒体转述）](https://blog.csdn.net/weixin_58125267/article/details/172567204)
- [Seedance 系列知识库文档](../../../knowledge/bytedance/seedance-series.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-23 | 新建 HappyWan vs Seedance 2.6 对比并修订定价节：规格与价格据双方官方 API/定价文档核实，清除会前「45 秒 / 70 参考」传闻；定价改为 720P/1080P 双场景 5 秒测算，主对比按严格同节点收敛为北京 vs 北京（BytePlus 官方地域页核实其 `ap-southeast-1` 为柔佛而非新加坡，Seedance 无新加坡节点），核对第三方速算图并指出其跨节点与旧价偏差 |
