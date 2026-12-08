# 万相 (Wan)

> 最后更新: 2026-12-08
> 所属厂商: 阿里云
> 产品类别: MaaS

**定位**: 阿里云通义实验室多模态生成模型（视频为主，图像线已移交 Qwen-Image），开源（Apache 2.0）+ 百炼商业 API 双轨
**当前主推**: Wan3.0-Video（新一代旗舰，All-in-One，2026-08-06 上线，30 fps）+ Wan2.7 视频系列（Wan2.7-T2V / Wan2.7-I2V / Wan2.7-R2V / Wan2.7-VideoEdit），Wan2.6 仍可用；本系列已进入退役流程，后续视频线由 Wan + HappyHorse 团队合并后的 [HappyWan](happywan.md) 替代（45 秒 / 默认 24 fps / 70 参考输入）
**适用**: AI视频生成、图像创作、营销素材、短视频制作、角色一致性内容
**不适用**: 高精度工业设计、实时视频流处理

## 当前主推模型

| 模型 | 定位 | 新增能力 | 特点 |
|------|------|------|------|
| 🚩 **Wan3.0-Video** | 新一代旗舰（All-in-One） | 统一文生视频/图生视频（首帧/首尾帧）/参考生视频，最长 30 秒 | 2026-08-06 上线；国际站（新加坡）480P $0.05 / 720P $0.10 / 1080P $0.20（列表价）；输入+输出视频均按秒计费；另有 wan3.0-video-prime：官方定位为「高速版，能力对齐标准版，端到端速度显著提升」（非高画质档），价格 480P $0.068 / 720P $0.14 / 1080P $0.28 [来源: help.aliyun.com wan3.0 API 参考，2026-11-20 核实] |
| **Wan2.7-T2V** | 文生视频 | 2-15秒时长，首尾帧控制 | 影视级画质，DiT 架构 |
| **Wan2.7-I2V** | 图生视频 | 9宫格多图输入，首尾帧控制 | 角色/场景一致性大幅提升 |
| **Wan2.7-R2V** | 参考生视频 | 主体+声音参考 | 角色外观+声音一致性 [来源: wavespeed.ai] |
| **Wan2.7-VideoEdit** | 指令编辑 | 自然语言指令修改视频 | 背景替换、光照调整、服装变更 [来源: help.aliyun.com] |

> 📌 **换代关系**：HappyWan / happywan-prime（2026-12-07 新加坡上线）为 Wan 与 HappyHorse 两个团队合并后的新一代视频线，**替代本系列**而非并行：单次最长 45 秒、默认 24 fps、最多 70 路参考输入，时长与参考约束场景优选，详见 [happywan.md](happywan.md)。本系列保留 30 fps 原生输出口径，供既有管线迁移期作过渡对照。

> 📌 **历史模型（已归档）**：Wan*-Image 图像生成线（含 wan2.7-image-pro / wan2.7-image）后续统一由 Qwen-Image 系列（当前 qwen-image-2.1-pro / qwen-image-2.1-turbo，2026-10 上新）代替，图像生成需求请直接选用 Qwen-Image，Wan*-Image 不再推荐新项目使用 [来源: 百炼上新页，2026-10-19 核实]

> Wan2.6 系列（2026.01）仍可通过百炼调用，适合已搭建稳定管线的团队。
>
> 📌 **快照更新**：2026-07-01 上线 `wan2.7-t2v-2026-06-12` / `wan2.7-r2v-2026-06-12`（演绎能力升级快照）；官方口径 R2V 支持最大 5 个图/视频混合参考 + 音频音色参考 [来源: help.aliyun.com 上新页]
>
> 📌 **新一代上线**：wan3.0-video 已于 2026-08-06 上线百炼（All-in-One：统一文生视频/图生视频（首帧/首尾帧）/参考生视频，最长可生成 30 秒视频）；定价与计费规则见上方主推表（差异点：**输入+输出视频均按秒计费**，Wan2.7 仅输出计费）[来源: help.aliyun.com 上新页 2026-08-14 + 国际站定价页 2026-09-02 核实]

### Wan2.7 核心升级点 vs Wan2.6

| 升级项 | Wan2.6 | Wan2.7 |
|--------|--------|--------|
| 视频时长 | 最长约10秒 | 2-15秒 [来源: help.aliyun.com] |
| I2V 输入 | 单图首帧 | 9宫格多图 + 首尾帧双图 [来源: wavespeed.ai] |
| 角色控制 | R2V 角色扮演 | 主体+声音双参考 [来源: wavespeed.ai] |
| 视频编辑 | 不支持 | 自然语言指令编辑 [来源: help.aliyun.com] |
| 架构 | Diffusion MoE（继承自2.2） | DiT Full Attention（延续2.6），无架构大改 [来源: wavespeed.ai] |
| 开源 | Apache 2.0（Wan2.1/2.2权重） | Apache 2.0，权重在 GitHub/HuggingFace [来源: pinggy.io May 2026] |
| 定价参考 | 按量付费 | 新加坡节点：wan2.7-t2v/i2v 720P $0.10/秒、1080P $0.15/秒 [来源: alibabacloud.com 官方定价页，2026-07-30 核实] |

### 技术架构
- 架构：DiT (Diffusion Transformer)，Full Attention 机制捕捉长程时空依赖 [来源: wavespeed.ai]
- MoE：~27B 总参数 / ~14B 每步激活（继承自 2.2）[来源: pinggy.io May 2026]
- 轻量版：T2V-1.3B 仅需 8.19GB VRAM，消费级 GPU 可跑 [来源: pinggy.io]
- ComfyUI：社区集成已就绪 [来源: alici.ai]

## 核心能力与限制

### 核心能力

| 能力 | 说明 |
|------|------|
| 文生视频 | 文本描述生成影视级视频 |
| 图生视频 | 首帧/参考图驱动视频生成 |
| 角色扮演 | 国内首个支持角色扮演的视频模型 |
| 音画同步 | 视频+音效同步生成 |

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 视频时长 | 2-15 秒 | Wan2.7-T2V；Wan2.6 约 10 秒 |
| 分辨率 | 最高1080P | 与输入图片相关 |
| 图片大小 | ≤ 20MB | Wan2.6系列 |

## 适用场景

### ✅ 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 短视频创作 | Wan2.7-T2V | 文字直接生成视频，2-15 秒灵活控制 |
| 营销素材（图像） | Qwen-Image 系列 | 图像生成统一由 Qwen-Image 承接（当前 qwen-image-2.1-pro / 2.1-turbo）[来源: 百炼上新页，2026-10-19] |
| 产品展示 | Wan2.7-I2V | 9 宫格多图输入 + 首尾帧控制，角色一致性大幅提升 |
| 创意角色 | Wan2.7-R2V | 主体+声音双参考，角色外观+声音一致性 |

## 接入方式

| 方式 | 说明 | 适用场景 |
|------|------|----------|
| 百炼 API | DashScope API，按秒计费 | 生产集成 |
| 开源权重 | GitHub/HuggingFace 下载，Apache 2.0 | 本地部署、微调、ComfyUI |
| 万相平台 | wanx.biz.aliyun.com 可视化创作 | 非技术用户 |

## 竞品对比

| 维度 | Wan 2.7 | HappyHorse 1.1（同属阿里，已退役） |
|------|---------|---------------------------|
| 团队 | 阿里云通义实验室 | 阿里淘天 ATH（前快手 Kling 团队） |
| 架构 | DiT MoE ~27B | 15B 单流 Transformer + 8步蒸馏 |
| 音频 | 需外部模型 | 音视频联合单次生成 |
| AA 盲测（T2V 2026-11-03 核实 v2.1；I2V 2026-11-11 核实 v2.1（带音频+无音频榜），Elo 跨版本不可比） | Wan 3.0 T2V 带音频榜 #1（1174）/ 无音频榜降至 #5（1132，新前五为 HeyGen Video 1 / MiniMax H3 Max / FLUX 3 Max / Utopai X / Wan 3.0）；I2V 带音频榜 #11（1108，v2.1，较 v1.1 #4 下滑因换 prompt 集+新对手；榜首 Seedance 2.5 #1/1161、MiniMax H3 768p #4/1133 开源第一）/ 无音频榜榜首 Utopai X（1155），Wan 3.0 未进前五（具体排名待复核）；Wan2.7-260612 T2V 带音频榜 #16（1037） | 已退役（2026-11-11）数据冻结，以下为退役前口径：曾双冠；1.1 T2V 带音频榜 #14（1050）、I2V #9（1061，v1.1）；1.0 T2V 带音频榜 #17（1034） |
| 开源 | ✅ 权重已发布 | ❌ coming soon |
| 百炼商用 | ✅ 新加坡 720P $0.10/s、1080P $0.15/s | ✅ 1.1 720P $0.14/s、1080P $0.18/s（列表价） |
| LoRA 微调 | ✅ 百炼官方指南 | 宣称支持，权重未出不可实操 |

## 参考资料

- [万相2.7 T2V API](https://help.aliyun.com/zh/model-studio/text-to-video-api-reference)
- [万相2.7 I2V API](https://help.aliyun.com/zh/model-studio/image-to-video-general-api-reference)
- [万相2.7 R2V API](https://help.aliyun.com/zh/model-studio/wan-video-to-video-api-reference)
- [万相2.7 视频编辑 API](https://help.aliyun.com/zh/model-studio/wan-video-editing-api-reference)
- [Wan 2.7 功能分析](https://wavespeed.ai/blog/posts/wan-2-7-features-api-upgrade/)
- [Wan 2.7 定价参考](https://evolink.ai/zh/blog/wan-api-pricing-guide)
- [万相官网](https://wanx.biz.aliyun.com/wan)
- [Wan GitHub](https://github.com/Wan-Video)

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-08 | 校验修复：新增并行模型线 HappyWan 承接标注（独立模型组、非本系列换代，详见 happywan.md）；📌「新一代上线」段定价收敛至主推表（去重）；头部补 HappyWan 出口 |
| 2026-12-08 | 定位修正（用户口述）：HappyWan 由「并行独立模型线」改判为「Wan + HappyHorse 团队合并后的新一代、替代版本」，本文件进入退役流程（wan.md → wan-tobe-retired.md） |
| 2026-11-20 | 补充：wan3.0-video-prime 官方定位为「高速版，能力对齐标准版，端到端速度显著提升」（北京节点实测 480P/5s 出片约 45-90s），标注非高画质档 [来源: help.aliyun.com wan3.0 API 参考] |
| 2026-11-20 | 校验修复：清理限时促销/免费额度等营销性信息，定价保留官方标准列表价口径 |
| 2026-11-11 | 补研核实（knowledge-verification-2026-11-11 B 组）：I2V 无音频榜榜首与 Wan 3.0 未进前五状态（AA v2.1，具体排名仍待复核） |
| 2026-11-11 | 校验修复（knowledge-verification-2026-11-11）：I2V 榜刷新 v2.1 带音频口径（Wan 3.0 排名下滑因换 prompt 集，标查询日期，无音频榜待复核）；HappyHorse 已退役（用户今日确认），竞品表加退役标记、数据冻结为退役前口径不再刷新；Changelog 折叠最早 2 条 |
| 2026-11-03 | 校验修复（knowledge-verification-2026-11-03）：AA T2V 榜更新——Wan 3.0 带音频 #1 不变、无音频降 #5（1132）；Wan2.7-260612 降 #16；HappyHorse 1.1 降 #14 / 1.0 #17；I2V 未复核保留 10-19 口径 |
| 2026-10-19 | 校验修复（knowledge-verification-2026-10-19）：AA 行更新为 T2V v2.1 新口径（榜单已换 prompt 集，Elo 跨版本不可比）——Wan 3.0 T2V 带音频榜升 #1（1174）/ 无音频榜 #1（1135），I2V 带音频 #4（1127）/ 无音频 #3（1362）；Wan2.7-260612 降 #13（1039）；HappyHorse-1.1 T2V #11 / I2V #9；qwen-image-3.0-pro 口径修正为 qwen-image-2.1-pro / 2.1-turbo（上新页 2026-10 核实，解除待验证） |
| 2026-09-20 | 移除 wan3.0-video 行「免费额度 30 秒」信息（用户规范：材料不再考虑免费额度） |
| 2026-09-17 | 校验修复（knowledge-verification-2026-09-17）：竞品表 HappyHorse 移除"限时 6 折"（折扣已结束）；AA 行重写——Wan 3.0 T2V 无音频榜 #1（Elo 1336）/ 带音频榜 #2（1229）、I2V 无音频榜 #2（1361），解除"#1/#2 待复核"；Wan2.7-260612 带音频榜降至 #7（1149）；HappyHorse-1.1 带音频榜 #8（1147） |
| 2026-08-14 | 校验修复：补记 wan3.0-video 上线（2026-08-06，All-in-One，最长 30 秒）；AA 盲测更新——Wan2.7-260612 参赛 T2V（With Audio）榜 #4（Elo 1159）反超 HappyHorse-1.1（#5），竞品表同步 |
| 2026-08-04 | 合并：用户口述 — Wan*-Image 图像生成线归档，统一由 Qwen-Image 系列（qwen-image-3.0-pro）代替；移出主推表与能力/场景表，定位描述同步收敛为视频为主 |
| 2026-07-30 | 校验修复：定价切换为国际站新加坡节点官方口径（wan2.7-t2v/i2v 720P $0.10/秒）替换第三方 evolink 价；竞品表 HappyHorse 更新为 1.1 新加坡定价（$0.14/$0.18 限时 6 折）；补记 2026-07-01 新快照与 R2V 官方参考口径 |
| 2026-07-20 | 校验修复：竞品表 HappyHorse 1.0 → 1.1（1.1 系列 2026-06-22 上架，已为当前主推） |
| 2026-06-09 | 修正：核心限制表视频时长与 Wan2.7 一致（2-15 秒）；适用场景表从 Wan2.6 更新为 Wan2.7 系列 |

<details>
<summary>历史早期记录（2026-04 ~ 2026-05 建档阶段）</summary>

| 日期 | 变更内容 |
|------|----------|
| 2026-05-31 | 更新至 Wan2.7：新增首尾帧控制、9宫格I2V、指令编辑、主体+声音参考等功能；补充技术架构（DiT/MoE）、竞品对比（vs HappyHorse）、定价参考、官方API文档链接 |
| 2026-04-20 | 按_maas_template重构，Wan2.6-Video/Image拆分 |

</details>
