# HappyWan

> 最后更新: 2026-12-21
> 所属厂商: 阿里云
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 阿里云 All-in-One 视频生成模型，单次生成最长 45 秒，支持 70 路参考输入（50 图 + 10 视频 + 10 音频）；**Wan 与 HappyHorse 两个团队合并后的新一代视频生成线**，同时承接 Wan 系列与 HappyHorse 两条前代产品（`[来源: 用户口述 2026-12-08，官方未发团队合并公告]`）
**当前主推**:
- 标准档：`happywan`——长时长、多参考、多模态约束的复杂视频生成
- 加速档：`happywan-prime`——能力对齐标准档，官方定位为加速版

**适用**: 45 秒以内长视频一次成片、多主体/多参考素材一致性、视频编辑与续写
**不适用**: 需要 24 fps 以外成片帧率且不接受下游转码对齐的交付（官方参数表暂无输出帧率调节项，见「核心限制」帧率项）
<!-- SUMMARY_END -->

## 当前主推模型

| 模型 | 定位 | 时长能力 | 当前状态 | 上线时间 |
|------|------|----------|----------|----------|
| 🚩 **happywan** | 标准档，All-in-One | 2–45 秒，`duration: -1` 为智能时长 | GA | 2026-12-07（新加坡节点目录） |
| **happywan-prime** | 加速档，能力对齐标准档 | 同上 | GA | 2026-12-07（新加坡节点目录） |

> 📌 **与 Wan / HappyHorse 的关系**：HappyWan 是 Wan 与 HappyHorse 两个团队合并后推出的新一代视频生成线（目录 `GroupModel: HappyWan`，Provider `happywan`），**定位为替代版本而非并行支线**——时长从 Wan3.0 的 30 秒抬到 45 秒，参考输入与音视频联合生成延续 HappyHorse 路线。HappyHorse 已退役、Wan 系列进入退役流程，新项目直接选 HappyWan：HappyHorse 见 [happyhorse_retired.md](happyhorse_retired.md)，Wan 见 [wan-tobe-retired.md](wan-tobe-retired.md)（Wan3.0/2.7 在既有 30 fps 管线迁移期仍可作过渡对照）。`[来源: 用户口述 2026-12-08]`

## 当前型号规格

| 模型 | Model ID | 输入 → 输出 | 时长 | 帧率 / 分辨率 | 可用平台 / 生命周期 |
|------|----------|-------------|------|---------------|---------------------|
| HappyWan | `happywan` | 文本 / 图像 / 视频 / 音频 → 视频 | 2–45 秒 | 默认 24 fps（参数表无输出帧率入参）；480P / 720P / 1080P（默认 1080P） | 新加坡节点（ap-southeast-1）已上架；中国站模型大全已收录 |
| HappyWan Prime | `happywan-prime` | 同上 | 2–45 秒 | 默认 24 fps（参数表无输出帧率入参）；480P / 720P / 1080P / 4K / 4K HDR（默认 1080P） | 同上 |

> 规格来源：官方 API 参考国际站 https://www.alibabacloud.com/help/en/model-studio/happywan-video-generation-api-reference / 中国站 https://help.aliyun.com/zh/model-studio/happywan-video-generation-api-reference （中英双份参数表核对日期 2026-12-08：`parameters` 仅有 reference_task_type / resolution / ratio / duration / audio / return_last_frame / output_format / watermark，**不含 fps**）；在售状态来源：QwenCloud 模型目录 `ListModelSeries`（`modelRegion=ap-southeast-1`，查询日期 2026-12-08，`LatestOnlineAt` 2026-12-07）+ 中国站模型大全 https://help.aliyun.com/zh/model-studio/models

## 核心能力与限制

### 核心能力

| 能力 | 适用型号 | 说明 |
|------|----------|------|
| 文生视频（T2V） | 两档 | 文本描述直接生成视频 |
| 图生视频（I2V） | 两档 | 支持首帧、尾帧、首帧+尾帧三种输入组合 |
| 参考生视频（R2V） | 两档 | 最多 70 路参考输入：50 张图像 + 10 段视频 + 10 段音频 |
| 视频编辑 | 两档 | 按参考输入改写既有视频内容 |
| 视频续写 | 两档 | 在已有视频基础上延长，单次最长 45 秒 |
| 智能时长 | 两档 | `duration: -1` 由模型自行决定成片时长 |

### 核心限制

| 限制项 | 适用型号 | 具体值 | 说明 |
|--------|----------|--------|------|
| 单次时长上限 | 两档 | 45 秒 | 超过需分段生成后拼接，注意帧率与时间戳连续性 |
| 参考输入上限 | 两档 | 50 图 + 10 视频 + 10 音频 | 三类分别计数，不共享额度 |
| 帧率 | 两档 | 默认输出 24 fps；官方 API 参数表**无输出帧率调节项**（2026-12-08 中英双份核对） | 参考视频输入要求 [24, 60] fps（支持 VFR，平均帧率须落在区间内）——该区间是**输入约束**，不是输出可调范围。与 Wan3.0 / Wan2.7 的 30 fps 不一致，混剪需转码对齐；用户反馈「应支持调整 fps」，官方文档暂未印证 `[⚠️ 待核实]` |
| 画布分辨率 | 两档 | 默认 1080P；实际输出分辨率随比例档位对齐画布 | 不保证等于标称宽高的整数倍（见「型号深度笔记」） |

## 定价概览

> 视频类模型按秒/按档计费，不与文本 token 单价混排；缓存输入价维度不适用（按秒计费，无文本模型式缓存命中价）。主口径为阿里云国际站新加坡节点 USD 官方列表价（2026-12-21 直取），北京节点 ¥ 为参考标注。

| 模型 | 新加坡（主口径，USD/秒） | 北京（参考，元/秒） |
|------|--------------------------|---------------------|
| happywan | 1080P 输入 $0.20 / 输出 $0.20；720P $0.10；480P $0.05 | 1080P 输入/输出 1.2；720P 0.6；480P 0.3 |
| happywan-prime | 1080P 输入 $0.168 / 输出 $0.28；720P $0.084 / $0.14；480P $0.0408 / $0.068；4K $0.31 / $0.51；4K HDR $0.31 / $0.59 | 1080P 输入 1.08 / 输出 1.8；720P 0.54 / 0.9；4K 1.98 / 3.3；4K HDR 1.98 / 3.8 |

> 计费规则：输入视频与输出视频均按秒计费，单价按**输出分辨率**定档；无输入视频只收输出费；失败不收费。定价来源：[阿里云国际站模型定价](https://www.alibabacloud.com/help/en/model-studio/model-pricing) / [中国站模型定价](https://help.aliyun.com/zh/model-studio/model-pricing) / [QwenCloud HappyWan 模型页](https://www.qwencloud.com/models/happywan?region=ap-southeast-1)（2026-12-21 直取）。

## 平台接入与生命周期

| 模型 | 接入路径 | 可用性 | 弃用 / 退役时间 | 迁移注意事项 |
|------|----------|--------|-----------------|--------------|
| happywan / happywan-prime | 百炼 DashScope 异步接口 `/api/v1/services/aigc/video-generation/video-synthesis`（`X-DashScope-Async: enable` + 轮询 `GET /api/v1/tasks/{id}`） | 新加坡节点 GA | — | All-in-One 输入统一走 `input.media` + `type`（如 `first_frame`），沿用 wan2.x 的 `input.img_url` 字段会**静默退化为纯文生视频** |

> 承接关系：HappyWan 为 Wan 与 HappyHorse 团队合并后的新一代视频线，**统一承接两条前代**——`happyhorse`（阿里淘天 ATH，2026-11-11 已退役）不再维护；Wan 系列已进入退役流程（见 [wan-tobe-retired.md](wan-tobe-retired.md)），30 fps 用例在迁移期以其为过渡对照，新项目默认选 HappyWan。

## 适用场景

### 适用

| 场景 | 推荐模型 | 说明 |
|------|----------|------|
| 45 秒以内单镜成片 | happywan | 一次生成，免分段拼接导致的帧率/色调断点 |
| 多参考素材一致性（多主体 + 原声） | happywan | 最多 50 图 + 10 视频 + 10 音频同送 |
| 既有视频改写 / 续写 | happywan | 以参考视频输入驱动编辑与延长 |
| 批量试片、成本敏感 | happywan-prime | 能力对齐标准档，官方定位为加速版 |

### 不适用

| 场景 | 涉及型号 | 原因 / 替代选择 |
|------|----------|-----------------|
| 需要 24 fps 以外的成片帧率 | 两档 | 官方参数表无输出帧率入参（见「核心限制」帧率项），只能下游转码/插帧对齐；过渡期可对照 Wan3.0 的 30 fps 原生输出（已入退役流程） |
| 单镜超过 45 秒 | 两档 | 见「核心限制」单次时长上限；分段生成后拼接，或降低单镜时长要求 |

## 型号深度笔记

### HappyWan / happywan-prime

- 来源：官方 API 参考（2026-12-08）；本仓实测脚本（`alibaba-ai-hub/maas/maas-solution-and-api-sample/real_user_test_happywan_no_audit.py` / `happywan_i2v_dance.py`，2026-12-08）
- 核心亮点：单次 45 秒；70 路参考输入；T2V/I2V/R2V/编辑/续写统一入口
- 能力为什么更强：以「参考输入量」换取主体与声音一致性，比单图首帧方案能承载更多约束；代价是单次生成耗时随时长与参考数上升
- 成本归因：未公开架构细节，无法归因（`[⚠️ 待补充]`）
- 迁移与使用边界：
  - 输入字段语义变更（见「平台接入与生命周期」），从 wan2.x 脚本直接改 Model ID 会静默降级
  - 实测（720P 档）：15 秒文生视频约 5.5–6 分钟出片，产物 1112×834 / 24 fps；8 秒首帧图生视频约 101 秒出片，产物随首帧为 3:4 竖版。**标称 720P 不等于 1280×720**，下游画布尺寸不可硬编码宽高
  - 时长走低档位（< 8 秒）时平台可能输出约 2 秒短片，建议显式指定 ≥ 8 秒
  - 大位移动作（如坐姿人物「起身跳舞」）易变形，提示词宜收敛为小幅动作

## 历史与限制访问模型

<details>
<summary>HappyHorse（已退役，2026-11-11 起数据冻结）</summary>

- 团队：阿里淘天 ATH；架构：15B 单流 Transformer + 8 步蒸馏；音视频联合单次生成
- 退役前口径：AA 盲测 T2V 带音频榜 #14（1050）、I2V #9（1061，v1.1）；1.0 T2V 带音频榜 #17（1034）
- 新项目不推荐选用，详见 [happyhorse_retired.md](happyhorse_retired.md)

</details>

## 参考资料

- [HappyWan 视频生成 API 参考（国际站）](https://www.alibabacloud.com/help/en/model-studio/happywan-video-generation-api-reference)
- [阿里云国际站模型定价（HappyWan 新加坡 USD）](https://www.alibabacloud.com/help/en/model-studio/model-pricing)
- [百炼模型定价（HappyWan 北京 CNY）](https://help.aliyun.com/zh/model-studio/model-pricing)
- [QwenCloud HappyWan 模型页](https://www.qwencloud.com/models/happywan?region=ap-southeast-1)
- [HappyWan vs Seedance 2.6 竞品对比](../competitive-analysis/happywan-vs-seedance/overview.md)
- [中国站模型大全（图像与视频生成区收录 happywan / happywan-prime）](https://help.aliyun.com/zh/model-studio/models)
- [Wan 系列文档（已进入退役流程）](wan-tobe-retired.md)
- [HappyHorse（已退役）](happyhorse_retired.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-21 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20261221.md — 定价回填（原 `[⚠️ 待补充]`）：新加坡 USD / 北京 CNY 全档位官方列表价 + 计费规则；型号规格补分辨率档位（标准 480P/720P/1080P，Prime 另 4K / 4K HDR） |
| 2026-12-08 | 新建：承接校验报告「HappyWan 全库零覆盖」——记录 happywan / happywan-prime 双档规格（45 秒 / 70 参考输入 / 24 fps）与 HappyHorse 退役承接关系，定价未取得官方列表价标待补充；同日修正定位（用户口述）：由「与 Wan 并列的独立模型线、非换代」改为「Wan + HappyHorse 团队合并后的新一代、替代版本」，Wan 系列改注退役流程，帧率项据中英双份 API 参数表复核明确 24 fps 为默认输出且参数表无 fps 入参、[24, 60] 属参考视频输入约束，用户「可调 fps」反馈标待核实 |
