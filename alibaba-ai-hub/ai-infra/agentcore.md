# AgentCore（智能体构建和治理平台）

> 最后更新: 2026-12-24
> 所属厂商: 阿里云
> 产品类别: AI Infra / Agent 构建与治理 PaaS（控制面）
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 多来源智能体（自研、开源 Harness、商业 SaaS Agent）的统一构建与治理平台，以构建与运行、协作与治理、观测与评估三大能力覆盖 Agent 全生命周期，解决企业 Agent「建得快、管得住、协作好」。
**适用**: 数字员工、智能客服、智能问数、AI 编程助手等需要统一身份鉴权、凭证托管、Team 协作编排、权限审计与 Token 成本归因的企业 Agent 场景。
**对照**: AgentRun（函数计算 FC 的高代码 Agentic 运行底座，偏数据面）互补；百炼是模型服务平台，AgentCore 内置模型为独立计费通道、无需开通百炼。
<!-- SUMMARY_END -->

## 产品原理解析

### 产品形态与核心能力

资源以 **Workspace** 为隔离边界（按项目或业务线分配），内部独立维护模型、Agent、Team、MCP 工具。三大能力与文档化功能地图：

| 能力组 | 包含内容 |
|--------|----------|
| Agent 构建 | 托管 Harness Agent、高代码 Agent、纳管 Agent、Agent 配置模板、Agent 入站权限控制 |
| Agent 资产 | 模型与模型连接、Skill、MCP、凭证、记忆、知识库、连接器 |
| Agent 协作 | Team 协作管理、SubAgent |
| 可观测 | Workspace 观测、Agent 观测（Tracing 写入 CMS 云监控） |
| 身份与集成 | 账号集成（钉钉/微信/飞书）、身份管理、Workspace 权限控制 |
| 开发参考 | API 参考、AG-UI 参考、SDK 参考 |

**Agent 三种形态（选型核心）**：

| 形态 | 执行逻辑由谁实现 | 运行位置 | 交付物 | 适用场景 |
|------|------------------|----------|--------|----------|
| 托管 Harness Agent | 平台运行框架，控制台配置（SOUL.MD / AGENT.MD、模型、SubAgent、资源规格、Skill/MCP 绑定） | AgentCore 云端 | 配置 | 提示词 + 工具组合即可表达任务，快速上线 |
| 高代码 Agent | 应用代码（代码包或容器镜像，需适配平台运行时与协议） | AgentCore 云端 | 代码/镜像 + 启动、健康检查、网络、存储配置 | 自定义流程/框架/依赖、已有应用上云 |
| 本地纳管 Agent | 保留原实现，先开通 Team 协作再登记并连接 | 用户自有机器/环境 | Agent 配置 + 本地运行时连接 | 必须保留运行位置与本地资源访问 |

另有「注册 Agent」官方标注**待上线**。

**模型与资产**：模型连接分自建连接（配供应商、API 端点、协议、凭证）与平台内置连接（只读、免 API Key）两类；内置模型可选型号随 Workspace 地域而异，按 Token 用量单独计费；使用自定义模型连接时 AgentCore 不收内置模型调用费。资产含 Agent 模板、Skill（ZIP / Nacos CLI / 预置模板，SKILL.md 的 name/description 映射控制台字段）、MCP（HTTP TO MCP 与直接代理，要求网络可达）、凭证（Key-Value 集中保存、Value 默认隐藏）、记忆、知识库、连接器。

### 使用边界

| 边界项 | 适用条件 | 约束与说明 |
|--------|----------|------------|
| 高代码 Agent 能力获得 | 代码包 / 镜像部署 | 模型、技能、工具调用由应用代码负责，上传代码不自动获得这些能力；平台在线对话调试需实现受支持协议 |
| 本地纳管 Agent 调试 | 所有纳管 Agent | 不提供平台侧在线对话调试入口；不等于迁移上云，也不是把任意 HTTP 服务注册为托管 Agent |
| 注册 Agent | 全部 | 官方标注待上线 |
| 内置模型范围 | 平台内置连接 | 仅 5 款内置模型且随地域而异，不等于百炼模型目录全量；其他模型须走自定义模型连接 |
| 依赖产品 | 全部 | CMS 云监控（Tracing）、PrivateLink（私网）、SchedulerX3（调度）按各自规则独立计费 |

## 适用场景

### 推荐场景

| 场景 | 为什么适用 | 公开案例（如有） |
|------|------------|------------------|
| 数字员工 | Harness 配置化创建即可上线，IM 渠道直连办公场景，记忆库与知识库积累业务上下文 | 官方应用场景（入职办理、单据审核、工单值守） |
| 智能客服 | 沙箱运行时弹性伸缩应对流量高峰，身份与权限约束数据访问，可观测与评估支撑全链路追溯与调优 | 官方应用场景 |
| 智能问数 | Agent Team 拆解任务，多 Agent 经 MCP 工具接入数据源完成取数、建模与归因 | 官方应用场景 |
| AI 编程助手 | 多种存量编程 Agent 原样纳管、按需组队，研发任务全链路可观测、可干预，Token 消耗可归因、可管控、可审计 | 官方应用场景 |

### 常见误解

| 误解 | 事实 |
|------|------|
| 「AgentCore 是 AgentRun 的改名 / 替代」 | 二者分层：AgentRun 是函数计算 FC 的 Agentic 运行底座（数据面），AgentCore 是构建与治理控制面，互补而非改名 |
| 「内置模型就是百炼模型目录，可用百炼额度与折扣」 | 内置模型为独立计费通道，仅 5 款且随地域；百炼免费额度、折扣和资源包不适用于 AgentCore 内置模型 |
| 「本地纳管 = 把 Agent 迁移到 AgentCore 云端」 | 纳管保留原有运行位置，进程、依赖、网络仍由用户维护 |

## 交付、计费与合规

**支持地域**：杭州、上海、北京、深圳、中国香港、新加坡（ap-southeast-1）、德国法兰克福（eu-central-1）。依赖产品：CMS 云监控（Tracing）、PrivateLink（私网访问）、SchedulerX3（分布式任务调度）。

**按量计费**（官方中文计费页 CNY 目录价，2026-12-24 核实；未据此换算 USD，新加坡等地域 CU 单价与内置模型可选型号以控制台 / 价格页为准）：月费 = 算力 CU + 网关 CU + 存储 CU + 公网流量；内置模型调用费另计。

| 计费项 | 计量规则 | 北京/杭州/上海/深圳 | 香港/新加坡/法兰克福 |
|--------|----------|---------------------|----------------------|
| 算力 CU | 1 vCPU·秒 = 1 CU；1 GB 内存·秒 = 0.5 CU | 0.0000694 元/CU | 0.0001 元/CU |
| 网关 CU | 1 次请求 = 1 CU；长连接（流式响应、MCP 长连接、Agent 长会话）每 30 秒折算 1 次 | 0.0000015 元/CU | 同左 |
| 存储 CU | 1 GB·小时 = 1 CU | 0.00025 元/CU | 0.00028 元/CU |
| 公网流量 | 由云数据传输 CDT 统一计费出账 | 上海参考 0.8 元/GB | 按 CDT 规则 |

参考量级：1 vCPU + 2GB 内存运行 1 小时 = 7200 CU ≈ 0.4997 元；10GB 存储一个月（720 小时）≈ 1.8 元。请求体 / 响应体数据量另按「数据处理量」计费，不影响网关请求次数。

**内置模型目录价**（元/百万 tokens，北京/杭州/上海/深圳一致，含缓存价）：

| 模型 ID | 输入 | 输入（缓存命中） | 输出 | 显式缓存创建 |
|---------|------|------------------|------|--------------|
| glm-5.4 | 9.6 | 2.4 | 33.6 | — |
| kimi-k3.1-pro | 15.6 | 1.56 | 81.6 | 5 分钟 15.6 / 1 小时 31.2 |
| qwen3.8-flash | 0.96 | 0.12 | 3.24 | 5 分钟 1.5 |
| qwen4-max | 12 | 0.6 | 36 | 5 分钟 15 / 1 小时 24 |
| deepseek-v4.1-flash-1214 | 忙时 2.4 / 闲时 1.2 | 忙时 0.048 / 闲时 0.024 | 忙时 9.6 / 闲时 4.8 | 支持闲时计量（忙闲时段以正式公布为准） |

计量规则：输入 = 总输入 − 缓存命中；显式缓存创建仅在模型开放且请求实际创建时计量；调试、API 直接调用与智能体运行采用相同计量规则；请求失败且无输出不计有效用量；百炼免费额度、折扣和资源包不适用于 AgentCore 内置模型。

## 关键配置与最佳实践

- **形态选型**：无既有代码、无本地运行要求时从托管 Harness 起步；已有应用优先高代码部署；必须保留运行环境再走本地纳管。先验证任务再扩展配置，分别确认运行条件与模型、工具、业务资源的访问条件。
- **官方最佳实践文档**：知识库最佳实践、企业计费与成本管理最佳实践、Team 协作最佳实践、工作空间与权限设计最佳实践（见参考资料文档首页）。

## 产品快速对照

| 维度 / 场景 | AgentCore | AgentRun | 百炼（Model Studio） |
|-------------|-----------|----------|----------------------|
| 在栈中的位置 | 智能体构建与治理**控制面** | Agentic **运行底座 / 数据面**（函数计算 FC） | 模型服务平台 |
| 核心问题 | 多来源 Agent 的统一身份、凭证、协作、权限、审计与成本归因 | Agent 的 Serverless 运行、沙箱隔离、模型代理与工具生态 | 模型 API 的提供与计费 |
| 模型关系 | 内置 5 款模型独立计费 + 自定义模型连接接多供应商 | 统一模型代理层（Fallback、负载均衡、限流、内容安全） | 模型目录全量，额度 / 折扣不通用到 AgentCore 内置模型 |

## 附记：AgentTeams → AgentCore 迁移

官方迁移指南为 **AgentTeams（AT）→ AgentCore（AC）**（交互式迁移服务：migrate-agentteams-agentcore Skill + 阿里云 CLI ≥3.3.0 + aliyun-cli-agentteams / aliyun-cli-agentcore 插件，主账号执行），迁移控制面资源：Workspace 网络配置、协作能力、本地 User、模型供应商/模型、凭证元数据、MCP、Skill、Agent 模板、纳管 Agent、Team 配置。**不迁**：OSS 运行时数据（配置、记忆、临时/任务产物）、钉钉/飞书同步配置、Agent 外部访问配置、历史任务/会话/调用/用量数据、业务验收。新 Workspace 生成新 Endpoint，需重绑 Credential 真实值、重置 Local User 密码、重配 IdP 与 IM Channel、External Agent 重新绑定运行时/模型/工具/凭据/网络，并切换调用方后业务验收；迁移期间暂停源端变更，失败不自动回滚。**未见 AgentRun → AgentCore 一键迁移文档**；AgentRun 上的高代码 Agent 应按纳管 / 重建路径评估。

## 参考资料

- [AgentCore 产品概述](https://help.aliyun.com/zh/agentcore/agentcore-product-overview)
- [AgentCore 基本概念](https://help.aliyun.com/zh/agentcore/agentcore-basic-concepts)
- [Agent 概述（三种形态对比与选型）](https://help.aliyun.com/zh/agentcore/agent-overview/)
- [AgentCore 计费说明](https://help.aliyun.com/zh/agentcore/agentcore-billing-instructions)
- [AgentCore 内置模型计量计费说明](https://help.aliyun.com/zh/agentcore/agentcore-builtin-model-billing)
- [AgentCore 文档首页（能力目录与最佳实践）](https://help.aliyun.com/zh/agentcore/)
- [AgentTeams 迁移至 AgentCore](https://help.aliyun.com/zh/agentcore/agentteams-has-been-migrated-to-agentcore)
- [什么是 AgentRun](https://help.aliyun.com/zh/agentrun/what-is-agentrun)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-24 | 新建：AgentCore 产品调研入库（官方产品概述 / 基本概念 / Agent 概述 / 计费文档），含三形态选型、内置模型与 CU 计费、能力边界与 AgentRun 分层对照；AgentTeams 迁移关系附记 |
