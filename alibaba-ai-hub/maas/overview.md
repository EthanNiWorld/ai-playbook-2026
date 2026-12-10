# QwenCloud

> 最后更新: 2026-12-10
> 所属厂商: 阿里云
> 产品类别: MaaS
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 阿里云模型服务平台，统一管理和调用大模型 API（Qwen / DeepSeek / HappyWan / 第三方模型）
**适用**: 需要快速接入多模型、按量计费、免赔额外 GPU 资源的场景
**不适用**: 严格数据主权隔离场景。超高吞吐已不再是硬约束：平台已上线 AutoTPM 模式，支持亿级 TPM
**竞品**: AWS Bedrock / GCP Vertex AI / Azure AI Foundry
**常搭配**: Higress AI 网关（多模型路由与 Fallback）、AI 内容安全围栏（[AI 安全护栏](../ai-guardrails/ai-guardrails.md)，输入输出一站式防护）、PAI（后续调优与部署）
<!-- SUMMARY_END -->

## 产品原理解析

### 一句话定位

QwenCloud（原百炼）是阿里云的 MaaS（Model-as-a-Service）平台，提供多地域统一的模型调用接入能力，兑现为 OpenAI 兼容 API。

### 地域与接入点

| 地域 | 接入点 | 适用范围 |
|------|--------|--------|
| 中国大陆（默认）| `dashscope.aliyuncs.com` | 大陆站 UID，Qwen / DeepSeek-V4.1-Flash / DeepSeek-V4-Pro / HappyWan 系列（原 Wan 系列） |
| 新加坡国际 | `dashscope-intl.aliyuncs.com` | 国际站 UID，Qwen / DeepSeek-V4.1-Flash / DeepSeek-V4-Pro |
| 美国 | `dashscope-us.aliyuncs.com` | 国际站 UID，主要面向 DeepSeek-V4.1-Flash / DeepSeek-V4-Pro 与 qwen-plus-us / qwen-flash-us |

> **DeepSeek 代际提示**：DeepSeek-V3.2 已于 2026-07-24 下线；V4-Flash（0731 快照）官方侧已于 2026-09-10 下线并把旧名路由至 V4.1-Flash。当前选型基线为 V4.1-Flash-1017 / V4-Pro GA（详见 [deepseek-v-series.md](../../knowledge/deepseek/deepseek-v-series.md)）。

> **重要**：大陆站账号体系与国际站独立，同一款物理人在两边注册会产生两个独立 UID。这是多账号扩 TPM 方案可行的前提之一。

### 限流机制（核心限制）

**限流颗粒度：阿里云账号（UID）级别**，覆盖该账号下所有的：
- RAM 用户
- 工作空间
- API Key

同一账号下创建 N 个 API Key 不扩展额度，额度是全局共享的。

**限流维度**：

| 维度 | 说明 | 触发后表现 |
|------|------|---------|
| RPM | 每分钟请求数 | HTTP 429 + "Requests rate limit exceeded" |
| TPM | 每分钟 Token 数（入+出）| HTTP 429 + "Allocated quota exceeded" |
| RPS / TPS | 秒级平滑保护（= RPM/60 / TPM/60）| HTTP 429 + "Request rate increased too quickly" |

**恢复特性**：触发限流后通常 1 分钟内自动恢复，不需人工干预。

### AutoTPM 模式（亿级 TPM）

平台已上线 AutoTPM 模式，支持亿级 TPM。单个 UID 的常规额度不够时，优先评估 AutoTPM 模式，其次再考虑下文的多账号扩 TPM 方案。开通条件、计费方式与各模型的支持范围以官方说明为准。[来源: 用户口述 2026-12-10，官方文档链接待补充]

### 文档限流与实测限流的差异⚠️

QwenCloud 官方文档发布的 RPM/TPM 是「理论上限」，实测会明显打折扣，以 deepseek-v4-flash（0731 快照）思考模式为例（该型号官方侧已下线，但限流机制结论对其他思考模型同样成立）：

| 项 | 文档值 | 实测值 | 差异 |
|----|--------|--------|------|
| RPM（成功）| 15,000 | ~300-500 | 仅为文档值 1/30 |
| RPM（到达服务端，含 429）| - | ~1,500 | - |
| TPM | 1,200,000 | 未接近（RPM 先被限）| - |

**推测原因**：
- 思考模型算力消耗高，服务端对该类模型设了更严的软限制
- 账号默认额度可能远低于控制台「限流提额」页面公示的额度
- 地域、账号等级、突发保护有叠加打折

**生产原则**：生产部署前必须用与生产一致的负载（模型+并发+消息长度）跑一次端到端压测，不要盲信文档额度。

## 多账号扩 TPM 方案

### 适用场景

单个 UID 额度无法满足业务吞吐需求、且官方提额不够或审批号隆占时，可通过注册多个独立阿里云账号，在业务层路由以获得近似 N 倍额度。

### 实测验证（2 UID 跑 deepseek-v4-flash-0731，历史实测 2026-05-22）

**环境**：大陆站 UID + 新加坡国际站 UID，思考模式默认开启，500 总并发。

| 指标 | 单 UID 500 并发 | 2 UID 250×2 并发 | 倍数 |
|------|---------------:|-------------:|----:|
| 60s 窗口 TPM | 217K | **1,840K** | ×8.5 |
| 429 限流 | 1,449 | **0** | 完全消除 |
| 成功请求 | 346 | 3,359 | ×9.7 |
| 平均延迟 | 12.0s | 9.3s | ⬇️ 22% |

**结论**：2 个独立 UID 实测 TPM **突破单 UID 文档额度（1.2M）达到 1.84M+**，且零限流。各账号分摊均衡（13:47% vs 47:53%，几乎对半分）。

### 架构需求

```
业务应用
   │
账号调度层（需业务自建）
   ├─ 账号池（N 个独立 UID 的 API Key）
   ├─ 加权轮询 / 最少负载调度
   ├─ 429 检测 → 账号熔断 60-70s
   ├─ 独立 httpx 连接池 + client 复用
   └─ 降级策略（备用模型 / Batch API）
   │
   ▼
QwenCloud 多个 UID
```

**关键点**：
1. **N 个独立 UID**（大陆站 vs 国际站、或多个大陆站账号）——同账号下多 Key 无效
2. **base_url 与地域匹配**，国际站账号使用错误 base_url 将返回鉴权错误
3. **客户端资源需要优化**：httpx 连接池 max_connections ≥ 600、AsyncOpenAI 复用、ulimit 调高
4. **总并发控制在 N × 单账号甜点**，避免客户端自我 DDoS

### 多账号 vs 其他方案决策框架

| 场景 | 首选方案 | 原因 |
|------|---------|------|
| 偶尔超额 | 控制台 "限流提额" | 运维成本最低 |
| 稳定高并发 | 多账号池化 | 提额存在上限，多账号可线性扩展 |
| 亿级 TPM 吞吐 | AutoTPM 模式 | 平台侧支持亿级 TPM，优先于多账号池化评估 |
| 离线批处理 | Batch API | 不受实时限流，成本更低 |
| 超高吞吐+低延迟 | 自托管 GPU（火山/灵骏）| 多账号运维成本超过自建 |

### 隐形成本

| 项 | 说明 |
|----|------|
| 多份账单 | N 个账号独立计费，需统一充值 & 欠费告警 |
| API Key 轮换 | N 倍密钥轮换运维负担 |
| 非均匀限流 | 某个账号可能因突发流量先被打满 |
| 合规灰色地带 | 官方未明确禁止，但「限流提额」才是官方推荐路径 |

## 适用边界分析

### ✅ 适用场景

| 场景 | 说明 | 典型客户/案例 |
|------|------|--------------|
| 多模型联调 | Qwen + DeepSeek + HappyWan 统一接入 | 企业智能助手 |
| 快速 POC | 免部署、按 token 计费 | 创业公司 MVP |
| 多地域调用 | 大陆/新加坡/美国三点均提供 OpenAI 兼容 API | 出海业务 |

### ❌ 不适用场景

| 场景 | 不适用原因 | 替代方案 |
|------|-----------|----------|
| 超高 RPM 实时场景 | 单 UID 的 RPM 限流上限明显（TPM 维度可先评估 AutoTPM 模式） | AutoTPM 模式 / 多账号池化 + 火山/灵骏 GPU 自托管 |
| 严格数据主权隔离 | 数据可能进入指定地域之外的混合调度 | Global 部署模式 / VPC 内网部署集群 |
| 超低延迟（<200ms）| MaaS 平均延迟 > 1s | 业务侧缓存 + 小模型本地部署 |

### ⚠️ 常见误解

| 误解 | 事实 |
|------|------|
| "创建多个 API Key 就能扩额" | 限流按 UID 计，同账号多 Key 共享额度 |
| "文档写 RPM=15000 我就能跑 15000" | 实测可能只能跑到 1/30，生产前必需压测 |
| "大陆账号和国际站是一个账号" | 两者是独立账号体系，限流互不影响 |
| "提高客户端并发就能提高吞吐" | 存在拥塞拐点，过高并发反而崩塌 |

## 关键配置与最佳实践

### 限流发生后的处理

1. **判别错误类型**：
   - "Requests rate limit exceeded" → RPM 超限，限流调用频率
   - "Allocated quota exceeded" → TPM 超限，压缩输入输出长度
   - "Request rate increased too quickly" → 秒级保护，平滑调用曲线
2. **调用侧退避**：指数退避 + 抖动、请求队列缓冲
3. **备用模型**：qwen-plus 被限 → 自动切 qwen-flash 或其他备用模型（快照版本以 QwenCloud 模型广场为准）
4. **多账号池化**（本页上述方案）

### 选型建议

| 需求 | 推荐模型 | 地域 |
|------|---------|------|
| 中文推理 | qwen4-max / qwen3.8-27b | 任意 |
| 思考推理 | deepseek-v4.1-flash / deepseek-v4-pro | 大陆 / 新加坡 / 美国 |
| 中文生成 | qwen3.8-flash / qwen3.8-27b | 任意 |
| 图像生成 | qwen-image-2.1-pro / 2.1-turbo（2026-10 上新；Qwen-Image 系列，图像线已自 Wan*-Image 移交；qwen-image-3.0-pro 仍在售） | 2.1 系列：北京 + 新加坡；3.0-pro / 3.0：北京 + 新加坡 |

### 踩坑记录

| 问题 | 原因 | 解决方案 | 记录日期 |
|------|------|----------|----------|
| 500 并发 deepseek-v4-flash（0731）吞吐反而下降 | 客户端自我 DDoS，超过 RPM 软限后重试风暴挤占资源 | 并发控制在甜点（~200），需更高吞吐走多账号池化 | 2026-05-22 |
| 创建多个 API Key 后 TPM 未提升 | API Key 同账号额度共享 | 注册 N 个独立阿里云账号，业务层路由 | 2026-05-22 |
| 同一 deepseek-v4 在 base_url 不匹配的地域报无权限 | API Key 与 base_url 地域必须匹配 | 为每个账号记录正确的 base_url，在路由器中绑定 | 2026-05-22 |

## 竞品快速对照

| 维度 | QwenCloud | AWS Bedrock | GCP Vertex AI |
|------|------|-------------|---------------|
| 限流颗粒度 | 账号（UID） | 账号+区域+模型 | 项目（Project）+区域+模型 |
| 限流提额 | 控制台 "限流提额" 页 | Quota 表单 + AWS Support | Quota Increase Request |
| 多账号扩额可行性 | 可行（官方未禁，实测验证 8.5×）| 可行但复杂（多 Account/IAM） | 可行（多 Project） |
| OpenAI 兼容 API | 是 | 否（需 SDK 转换）| 是（OpenAI 兼容 endpoint） |

## 参考资料

- [QwenCloud 限流官方文档](https://www.alibabacloud.com/help/en/model-studio/rate-limit)
- [DeepSeek API 接入说明](https://www.alibabacloud.com/help/en/model-studio/deepseek-api)
- [Harness 调用层治理模式](../../knowledge/ai-general-notes/harness.md#调用层-harness容量与限流治理)
- 2026-05-22 双 UID deepseek-v4-flash 压测实践（1.84M TPM 验证）
- 评测/实测报告：[第三方模型双协议面接入实测：kimi-k3.1-pro Responses / Anthropic Messages（2026-11-19）](maas-solution-and-api-sample/test_kimi_k31_protocol_support_results_20261119.md) — MaaS 专属端点下同一个模型 ID 是否能走两套协议面的实测结论

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-04-20 | 初始创建，定义百炼为阿里云 MaaS 平台 |
| 2026-05-22 | 合并：inbox 多账号扩 TPM 实践。新增地域与接入点表、限流机制（UID 级、RPM/TPM/RPS/TPS）、文档 vs 实测差异、多账号扩 TPM 方案（8.5× 实测验证）、选型建议、踩坑记录、与 Bedrock/Vertex AI 竞品快照。状态仍为 Draft（仅补充限流主题，其他产品能力待补） |
| 2026-06-09 | 修正：选型建议模型名更新为当前主推（qwen3.7-max / qwen3.7-plus / qwen3.6-flash / wan2.7） |
| 2026-07-08 | 选型建议表移除 qwen3.6-flash（已非主推），中文生成推荐更新为 qwen3.7-plus |
| 2026-09-02 | 校验修复（knowledge-verifier 2026-09-02 报告）：选型建议表更新—— 中文推理主推切换 qwen3.7-max → qwen3.8-max；图像生成 wan2.7 → qwen-image-3.0-pro（Wan*-Image 图像线已移交 Qwen-Image）；状态 Draft → Published |
| 2026-11-05 | 模型代际同步：地域接入点表 DeepSeek-V4 / V3.2 → V4.1-Flash / V4-Pro（V3.2 已于 2026-07-24 下线，V4-Flash 0731 已于 2026-09-10 下线）；选型建议「思考推理」行更新为 deepseek-v4.1-flash，「中文推理/中文生成」行去除已退出主推的 qwen3.7-plus、改推 qwen3.8-max / qwen3.8-27b / qwen3.8-flash；历史压测记录（deepseek-v4-flash-0731）统一加旧快照标注 |
| 2026-11-24 | 校验修复：中文推理主推由 qwen3.8-max 更新为 qwen4-max（2026-11-16 GA，取代 3.8-Max） |
| 2026-12-04 | 校验修复：图像生成选型更新为 qwen-image-2.1 系列并回填地域（百炼 上新页）；备用模型去掉过期快照名；修正 4 处错字 |
| 2026-12-08 | 校验修复：qwen-image-3.0-pro 地域由「仅北京」改为北京+新加坡（QwenCloud SG 目录已列入 3.0-pro / 3.0） |
| 2026-12-08 | 索引补录：参考资料新增 kimi-k3.1-pro 双协议面接入实测报告链接（之前全库无引用）；内容无改动 |
| 2026-12-10 | 平台名称改为 QwenCloud（原百炼，历史记录保留原名）；「常搭配」补 AI 内容安全围栏；吞吐口径修订：平台已上线 AutoTPM 模式，原先「超高吞吐不适用」的限制取消，「不适用」、限流机制与选型决策表同步调整（AutoTPM 口径为用户口述，官方文档链接待补充） |
| 2026-12-10 | 型号口径修正：定位、地域接入点表与适用场景中的视频线由 Wan 改为 HappyWan（Wan 系列已进入退役流程，由 HappyWan 替代） |
