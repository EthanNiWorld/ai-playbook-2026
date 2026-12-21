# HappyWan vs Seedance 2.6 竞争分析

> 最后更新: 2026-12-21
> 对比维度: 规格（时长 / 参考输入 / 分辨率 / 帧率）/ 1080P 定价 / 场景选型
> 状态: Published
> 对比口径: 我方为 HappyWan（`happywan`，2026-12-07 新加坡节点上线）；竞品为字节跳动 Seedance 2.6 旗舰版 `doubao-seedance-2-6-261215`（2026-12-16 发布，API 已公开上线）。规格以双方官方 API 文档为准（2026-12-21 核实）；定价主口径为阿里云国际站新加坡 USD，竞品定价取火山方舟中国站人民币列表价，另列北京 CNY 作同币种参考

<!-- SUMMARY_START -->
**核心差异**: HappyWan 以「45 秒单次直出 + 70 路参考输入（50 图 + 10 视频 + 10 音频）」形成规格代差；Seedance 2.6 为 30 秒 / 50 路（30 图 + 10 视频 + 10 音频），升级集中在效果面（高动态表现、画面美感、指令遵循、编辑与延长）而非规格扩容。
**我方优势**: 单次时长 45 秒 vs 30 秒；参考输入 70 vs 50；同币种（北京 CNY）1080P 单位成本更低（HappyWan ¥1.2/秒 vs Seedance 2.6 约 ¥3.74/秒）；需要更快生成可选极速版 `happywan-prime`（速度快 1～2 倍，效果不变）
**适用读者**: SA / 售前 / 产品经理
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

## 定价对比（1080P 基准）

> 视频模型按秒 / 按 token 计费，不涉及文本模型的缓存输入价。我方主口径为阿里云国际站新加坡节点 USD 列表价；竞品为火山方舟中国站人民币列表价；不同币种不直接计算价差，另用北京 CNY / 火山方舟 CNY 做同币种参考。

| 模型 | 定价口径 | 1080P 输入单价 | 1080P 输出单价 | 典型测算（1080P） |
|------|----------|:---:|:---:|------------------|
| **HappyWan** | 新加坡 USD（主口径） | **$0.20/s** | **$0.20/s** | 5 秒 $1.00；45 秒 $9.00（无输入视频） |
| **HappyWan** | 北京 CNY（参考） | **¥1.2/s** | **¥1.2/s** | 5 秒 ¥6.00；45 秒 ¥54.00（无输入视频） |
| **Seedance 2.6**（旗舰） | 火山方舟中国站 CNY（token 单价 77 元/M 不含视频，46 元/M 含视频） | 输出与输入 token 同单价，含视频输入按时长计入 token | 折算 **约 ¥3.74/秒** | 16:9 5 秒约 ¥18.71/条（不含视频输入）；含视频输入 ¥20.12–78.25/条（输入 2–30 秒） |
| **Seedance 2.6-Flash** | 火山方舟中国站 CNY（25 元/M 不含视频，15 元/M 含视频） | 同左口径 | 折算 **约 ¥1.22/秒** | 16:9 5 秒约 ¥6.08/条；720P 约 ¥0.60/秒（API 即将开放） |

> 📌 极速版 `happywan-prime`（HappyWan 的极速版，生成速度快 1～2 倍、其他效果不变）：1080P 新加坡输入 $0.168/s、输出 $0.28/s；北京 CNY 输入 ¥1.08/s、输出 ¥1.8/s（另有 4K / 4K HDR 档，价格见[产品文档](../../maas/happywan.md)）。

**同币种对比结论（北京 CNY vs 火山方舟 CNY）**：

- 1080P HappyWan ¥1.2/秒 vs Seedance 2.6 约 ¥3.74/秒（约为其 1/3）；含参考视频输入时 Seedance 成本进一步上浮（5 秒输出 + 30 秒输入最高 ¥78.25/条），HappyWan 输入视频按同分辨率输入单价（¥1.2/秒）另计。
- Seedance 2.6-Flash 1080P 折算约 ¥1.22/秒，是竞品在 1080P 首次下探至 ¥1 量级；API 尚未开放，上线后需实测稳定性。
- 45 秒长度对比：HappyWan 可单次 45 秒（标准档 1080P 新加坡 $9.00）；Seedance 2.6 单次上限 30 秒，45 秒需分段或延长拼接，拼接成本与一致性风险上升。

> 定价来源：[阿里云国际站 Model Studio 定价页（HappyWan 段）](https://www.alibabacloud.com/help/en/model-studio/model-pricing)、[阿里云中国站定价页](https://help.aliyun.com/zh/model-studio/model-pricing)、[QwenCloud HappyWan 模型页](https://www.qwencloud.com/models/happywan?region=ap-southeast-1)、[火山方舟模型定价页（视频生成模型段）](https://www.volcengine.com/docs/82379/1544106)，均为 2026-12-21 直取核实。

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
| 1080P 批量、成本敏感 | **HappyWan** | 北京同币种 1080P：¥1.2/秒；对比 Seedance 2.6 ¥3.74/秒 |
| 高频轻量试错、可等 API 开放 | Seedance 2.6-Flash | 720P 0.60 元/秒、1080P 1.22 元/秒；API 尚未开放，上线后需实测稳定性 |
| 交付管线固定 30 fps | Seedance 2.6 优先核实；HappyWan 需转码 | HappyWan 默认 24 fps 且无 fps 入参；Seedance 2.6 亦无 fps 入参，需实测确认输出帧率 |

## 销售打法建议

- **我方切入点**：
  - 规格代差（✅ 官方文档）：单次 45 秒 vs 30 秒；参考输入 70 路（50 图 + 10 视频 + 10 音频）vs 50 路（30 图 + 10 视频 + 10 音频）。
  - 成本（✅ 官方列表价，同币种）：北京 CNY 1080P，HappyWan ¥1.2/秒（输出）vs Seedance 2.6 约 ¥3.74/秒；45 秒一次成片免拼接；需要更快生成可推极速版 `happywan-prime`（快 1～2 倍、效果不变）。
  - 已上线可立即调用：HappyWan 新加坡/北京可用；Seedance 2.6-Flash 的 API 仍为「即将开放」。
- **对方现实优势与注意事项**：
  - Seedance 2.6 在高动态表现、画面美感、指令遵循上有官方口径提升（官方内部评测，非独立榜单），编辑/延长能力强、短剧客户口碑基础好；客户拿「2.6 更强」来压价时，引导到同素材同提示词实测（含 45 秒场景）。
  - Seedance 2.6-Flash 1080P 1.22 元/秒，已接近 HappyWan 1080P 价格（¥1.2/秒），但能力档位与稳定性未经独立验证、API 未开放；HappyWan 极速版 `happywan-prime` 可主打速度（快 1～2 倍、效果不变）。
  - Seedance 2.6 不支持 480P 与样片（Draft）模式，低成本试片需另寻路径，可指出竞品在此收缩了低成本试片选项。
- **禁用话术**：
  - ❌ 不得说「Seedance 2.6 支持 45 秒 / 70 个参考」——会前传闻，官方规格为 4–30 秒 / 50 个参考（30 图 + 10 视频 + 10 音频）。
  - ❌ 不得把官方内部六项 Elo 盲评（官方内部评测）当作第三方榜单或 SOTA 排名引用；AA 尚未收录 2.6 排名。
  - ❌ HappyWan 官方页「全球首个 45 秒」类绝对化用语对客慎用，统一说「单次最长 45 秒」「最多 70 个全模态参考」。
  - ❌ USD 与 CNY 不得直接计算价差；同币种对比只用北京 CNY vs 火山方舟 CNY。
  - ❌ 不得称 Seedance 2.6 支持 480P 或样片模式（官方标注不支持）。

## 参考资料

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
| 2026-12-21 | 初始创建并同日修订：HappyWan vs Seedance 2.6 对比（按用户要求先后移除 Seedance 2.5 对照对象与「2.6 vs 2.5 差距」小节改为「Seedance 2.6 能力速记」、移除 HappyWan-Prime 单列对比并改为一句话注记：极速版、生成速度快 1～2 倍、其他效果不变）；规格据双方官方 API 文档核实；1080P 定价并列新加坡 USD 主口径与北京/火山方舟 CNY 同币种对比，补充 Seedance 2.6 / 2.6-Flash 官方 token 单价与折算元/秒；纠正会前「45 秒 / 70 参考」传闻 |
