# Qoder（产品家族：智能工作台 / Qoder IDE / CLI / 企业版）

> 最后更新: 2026-12-23
> 所属厂商: Alibaba (Alibaba Cloud)
> 产品类别: AI Native Application（智能体编程 + 通用智能工作台）
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 面向真实工作的 AI 智能体产品家族，以编程智能体为核心引擎，从软件开发扩展到终端工作流、云端托管执行、日常办公与数字岗位；包含全新 Qoder 智能工作台、Qoder IDE、JetBrains 插件、CLI、Agent SDK、Cloud Agents、QoderWake 等形态，组织版分 Teams 与 Enterprise  
**适用**: 研发团队统一 AI 工具链与集中治理；非纯编码岗位用「全新 Qoder 智能工作台」处理文档、网页、数据、建站等通用任务  
**不适用**: 个人采购场景（个人订阅不经阿里云下单，需用户直接在 qoder.com 官网订阅）；要求 Qoder 与 Qoder CN 账号/数据互通的场景  
**竞品**: Kiro (AWS), Cursor, GitHub Copilot, Trae (ByteDance)；通用办公侧参照 Claude Cowork、Claude Code（办公扩展）  
**常搭配**: 百炼平台（MaaS，BYOK 支持百炼 Token Plan 一键授权）、QoderWake（常驻数字员工）、阿里云国际站企业采购渠道
<!-- SUMMARY_END -->

## 产品原理解析

### 一句话定位

Qoder 产品系列（/ˈkoʊdər/）是**面向真实工作的 AI 智能体产品家族**，围绕「理解任务与上下文 → 制定计划 → 调用工具执行 → 验证结果 → 持续迭代交付」的完整任务闭环工作，核心理念为增强上下文工程、Agent 自主性与目标导向闭环 `[来源: docs.qoder.com/zh/product-series/what-is-qoder]`。

**关键演进（定位不再局限于 AI Coding）**：
- 2025-08：Qoder IDE 首发，主打编辑器内 AI 编程（NEXT 补全、Agentic Chat、Quest 等）。官方披露全球用户已超 600 万、服务超 10 万家企业。
- **2026-08-27**：**全新 Qoder（0.1.0）正式发布**——官方定义为「**面向所有人、以编程智能体为核心引擎的智能体工作台**」，判断「Coding 正在成为数字世界的通用能力」，工作对象从代码工程变为智能体任务，工作方式从亲手生产变为委派与验收。
- 当前官方关系：**全新 Qoder（智能工作台）与 Qoder IDE 是两款独立产品，并行提供、互不替代**（全新 Qoder 源自 Qoder IDE 的 Quest 模式；两者历史会话和记忆彼此独立，支持从 Qoder IDE 导入数据）。需要在编辑器中直接编码选 Qoder IDE；需要在 Agent 工作台委派开发或通用任务选全新 Qoder。

### 核心模式与研发编排

| 模式 | 功能 | 主要载体 / 场景 |
|------|------|----------|
| **NEXT** | 智能代码补全与行间建议预测 | Qoder IDE，日常编码提效 |
| **Agentic Chat** | 对话式智能体协同，理解意图、拆解任务 | Qoder IDE，规划、编码与交付协同 |
| **Quest** | 自主智能体端到端独立完成长周期任务 | Qoder IDE 首发；独立演进为「全新 Qoder」桌面工作台 |
| **RepoWiki** | 从代码和对话沉淀团队知识引擎 | 代码库文档化与架构理解（Qoder 工作台亦内置） |
| **Forge（Beta）** | 按研发阶段（开发、测试、评审）指定模型与分工，对照验收标准决定是否接受变更 | 全新 Qoder（2026-12 更新日志） |
| **Experts 专家团** | 多 Agent 协作拆解并并行完成复杂开发任务，覆盖规划、编码、测试与质检 | 付费方案高级功能 |

### 产品形态（官方产品系列口径）

| 形态 | 说明 | 官方文档 |
|------|------|------|
| **Qoder（全新形态，智能工作台）** | 桌面端 Agent 工作台，编程与通用任务统一入口；支持本机工作区与云端执行、Office/PDF、图片视频生成、自动化、Qoder Bot 等。平台覆盖 macOS / Windows / Linux（含 ARM64、麒麟、龙芯适配）/ HarmonyOS | [overview](https://docs.qoder.com/zh/qoder/overview) |
| **Qoder IDE** | 原生 AI 编辑器（Editor），直接在编辑器内编码、规划与多文件修改 | [overview](https://docs.qoder.com/zh/desktop/overview) |
| **JetBrains 插件** | 将代码建议、Ask、Agent、MCP 和项目规则带入 JetBrains 全系 IDE | [introduction](https://docs.qoder.com/zh/plugins/introduction) |
| **Qoder CLI** | 终端原生编程 Agent，扩展到脚本、自动化与研发工作流 | [overview](https://docs.qoder.com/zh/cli/overview) |
| **Agent SDK** | TypeScript / Python SDK，在自有应用中集成 Agent 执行能力 | [overview](https://docs.qoder.com/zh/cli/sdk/overview) |
| **Cloud Agents** | 通过 API 配置 Agent 与 Environment、启动 Session 并流式获取托管任务执行结果 | [overview](https://docs.qoder.com/zh/cloud-agents/overview) |
| **QoderWake** | 数字员工（Waker）：持续性职责、会话任务、自动化与多阶段流程，详见 [qoderwake.md](qoderwake.md) | [overview](https://docs.qoder.com/zh/qoderwake/overview) |
| **移动端与网页版** | 远程跟进 Qoder / CLI 任务、处理审批，或使用云端任务 | [下载与说明](https://docs.qoder.com/zh/mobile/app/download) |
| **企业版（Teams / Enterprise）** | 集中采购、成员/身份/策略/知识/模型/市场/审计治理 | [enterprise](https://docs.qoder.com/zh/account/enterprise/pricing) |

> **QoderWork 承接关系修正（2026-12-23）**：此前记录「QoderWork 已下架（2026-09 用户口述）并由 QwenWork 承接」。官方文档与更新日志显示：全新 Qoder 支持**从 QoderWork 导入历史会话、记忆、技能和 MCP 等数据**（亦支持 Cursor、Codex、Kiro IDE、WorkBuddy 导入），Qoder 工作台已具备完整桌面通用 Agent 与 Office 能力。因此更准确的口径是：**原独立 QoderWork 的桌面通用 Agent 形态在 Qoder 产品体系内由「全新 Qoder 智能工作台」承接演进**；而 [QwenWork（千问办公）](qwen-work.md) 是阿里另一条面向办公市场的整合产品线（整合悟空/MuleRun 等，深度绑定钉钉生态与私有化部署），两者并行存在、定位与生态侧重不同。历史归档见 [qoder-work-retired-product.md](../retired-archive/qoder-work-retired-product.md)。

### Qoder CLI 技术栈演进

Qoder CLI 最初使用 **Go** 语言开发，后因不满足快速迭代需求，整体重构为 **TypeScript**。投入 7 人、30 天完成重写二十万行代码。可以作为 qoder 本身的案例 case `[来源: 用户口述]`。

**为什么从 Go 切换到 TypeScript？**

| 维度 | Go | TypeScript | 切换原因 |
|------|-----|-----------|----------|
| AI 工具链生态 | pkg.go.dev AI 库较少 | npm AI/LLM SDK 丰富（OpenAI、Anthropic、MCP 官方 SDK 均为 TS 优先） | TS 生态与 AI Coding 工具天然亲和 |
| 流式交互架构 | goroutine 强于高并发，但流式 UI 渲染需更多胶水 | async/await + ReadableStream 原生适配流式 LLM 输出 + 终端渲染 | AI CLI 核心是流式交互，TS 更自然 |
| IDE 生态亲和度 | 与 VSCode/LSP 生态距离较远 | VSCode 本身为 TS/Electron，LSP、tree-sitter TS binding 为一等公民 | 需深度集成 IDE 能力 |
| MCP 协议支持 | 需自行适配 | Anthropic MCP 官方 SDK 为 TS 优先 | 深度依赖 MCP 生态 |
| 终端 UI 框架 | cobra + bubbletea，生态较小 | Ink（React for CLI）、oclif、@inquirer 等 | 复杂终端交互开发效率更高 |
| 团队与代码复用 | Go 开发池较小，CLI 与插件需各写一套 | TS 全栈池大，CLI 与 IDE 插件共享核心逻辑（模型调用、MCP） | 消除跨形态重复开发 |

## 通用办公与日常工作能力（全新 Qoder 智能工作台）

Qoder 现在不只是 AI Coding 工具：官方 0.4.9–0.6.11 更新日志与概览页明确「**编程与通用任务共用一个工作台，无需切换模式**」，首页可直接发起「编程或通用任务」。

| 能力域 | 官方已落地功能 |
|--------|----------------|
| **Office 与 PDF** | Word 插件（在 Qoder 内打开、对话编辑并保存 DOCX）、Excel / PPT 办公插件；内置 PDF 编辑器与 PDF 起草；支持加密 Office 文档（密码打开 Word/Excel、编辑后加密保存） |
| **桌面与网页操控** | Browser Use 与 Computer Use 能力，像人一样操作网页与桌面应用；内置浏览器支持跨设备/远程会话中经授权控制本机浏览器 |
| **内容创作与建站** | 通过对话生成图片和视频（暂不支持 BYOK）；文档与站点设计画布（可视化调整页面布局与标注修改）；云端任务输入 `/sites` 模板化建站并预览迭代 |
| **云端与本机协同** | Qoder Bot：创建全天候 AI 团队/搭档，在云电脑上执行任务、主动跟进，或委派给已授权本机；支持指定企业用户申请企业可信云电脑并经内网连接桌面；支持连接局域网或跨网络的其他电脑处理任务 |
| **自动化与 IM 协同** | 自动化（Automations）按计划启动 Agent 工作并集中查看记录；企业微信插件接入（在企微对话、发起任务并接收回复）；支持 Issue 协作并指派给智能体 |
| **扩展与记忆** | Skills、Plugins、Connectors、Hooks、自定义智能体、自定义 UI 插件（常驻应用）；官方 0.1.0 发布口径生态规模为 70+ 插件、20,000+ 技能、40+ 连接器；知识库管理参考资料供任务复用 |
| **企业策略与模型接入** | 企业策略可限制「完全访问」和「自动审批」的可用性；支持 BYOK 自定义模型，添加百炼 Token Plan 模型支持浏览器一键授权（无需手填 API Key） |

### 与 QwenWork / QoderWake 的场景选型边界

| 诉求 | 首选形态 | 理由 |
|------|----------|------|
| 本机桌面任务委派（编程 + 文档/PPT/PDF/网页/本地文件混合处理），希望一个工作台搞定 | **全新 Qoder** | 编程与通用任务同一工作台，本地执行环境 + Browser/Computer Use + Office 插件 |
| 开发者日常在编辑器内敲代码、看 diff、写调试 | **Qoder IDE** / **JetBrains 插件** / **Qoder CLI** | 编辑器/终端原生体验，不离开研发环境 |
| 钉钉生态深度协同、Web 端为主或需要阿里云 VPC（K8s）私有化办公平台 | **QwenWork** | 千问办公侧重钉钉集成、Web 办公平台与私有化形态 `[来源: qwen-work.md]` |
| 7×24 常驻数字岗位、跨天跨周持续职责、无人值守定时响应 | **QoderWake** | 常驻运行环境 + 触发器 + 跨周期记忆，非单次桌面任务 |

## 核心能力与限制

- 全球 SOTA + 亚太 SOTA 多模型策略：内置模型可选，或由 Auto 智能调度在效果、速度、成本间匹配；支持 BYOK 自有 API Key。
- Harness 持续循环：规划、执行、验证与纠错，支持分级权限与工具白名单；工程知识引擎（记忆 + 全量实时代码检索）+ MCP 生态。

| 限制项 | 具体值 / 规则 | 说明 |
|--------|--------|------|
| Teams 席位 Credits | 3,000 Credits/席位/月 | 月度配额，不可席位间共享，月末清零；云市场新增席位按剩余时间比例发放 |
| Enterprise 席位 | 不带任何 Credits | 纯靠组织共享资源包（或成员自购个人资源包） |
| 组织共享资源包有效期 | **1 年**（自购买或兑换之日起） | 到期清零，购买后不支持退款、不可转让其他组织 |
| 消耗优先级 | ① 当前月度席位配额 → ② 成员自行购买的个人资源包 → ③ 组织共享资源包 | 同类型多个包按「最快到期优先」扣除；管理员可为成员设共享资源消耗上限 |
| Qoder vs Qoder CN | **不同产品体系，账号、任务和数据不互通** | 售前开通前必须确认客户使用国际版还是中国版 |
| Teams ↔ Enterprise | **独立隔离，不支持平滑升降级** | 官方文档明确，初始选型需评估到位 |

## 计费模式

> 以下为阿里云国际站 / Qoder 全球站 USD 官方企业版口径 `[来源: docs.qoder.com/zh/account/enterprise/pricing，2026-12-23 核对]`。
> **口径范围**：只收录可经阿里云下单的企业版（Teams / Enterprise）方案。**个人订阅方案不经阿里云下单**（用户在 qoder.com 官网自行购买），本文不展开个人档位与定价；但保留「成员自购个人资源包优先于组织共享包消耗」这一企业计费相关规则。

### Teams 与 Enterprise 对比

| 项目 | Teams | Enterprise |
|------|-------|------------|
| 席位价格 | $40/席位/月 | $20/席位/月 |
| 席位额度 | 3,000 Credits/席位/月（固定、不可共享、月末清零） | **不带任何 Credits** |
| 组织共享资源包 | **$40 / 3,000 Credits**（组织共享池，一次性购买可叠加，有效期 1 年） | 同左（主力额度来源） |
| 账号与身份 | SSO（SAML/OIDC）、角色管理 | 增加：**群组（Groups）** |
| 计费与配额 | 资源配额管理、共享资源包池化、用量统计 | 增加：**成员分组计费**（不同组设不同额度） |
| 知识中心 | RepoWiki / 知识卡、个人知识库云端存储 | 同左（早期口径个人知识库容量更大，最新对比表两版均标支持） |
| AI 扩展分发 | Plugin/Skill 分享 | 增加：**Plugin/Skill 统一下发、Plugin Marketplace** |
| AI 可信治理 | 隐私模式管理 | 增加：**模型路由策略管控、内容安全策略** |
| 安全合规与度量 | AI 编码数据度量 | 增加：**操作审计** |
| OpenAPI | 基础 API 开放 | 更丰富的 API 接口 |

> 官方定价页提示：价格不含适用税费（如 VAT、销售税）。企业版官方「支持产品形态」表当前列出的客户端为 Qoder IDE、QoderWake、JetBrains 插件、CLI、Cloud Agents、Qoder Mobile，**暂未单列全新 Qoder 智能工作台**（全新 Qoder 侧企业权益覆盖范围以官网实时说明为准 `[⚠️ 待官方验证]`）。

### 席位管理规则（官方口径）

- 支持随时增减席位：新购席位按当前计费周期剩余天数**按比例计费**（Teams 席位 Credits 同步按比例折算）；当前周期内**已购买但未分配**的空闲席位可随时减配，差额按剩余时间比例退还。
- **席位释放差异**：Enterprise 成员被移出组织后席位自动释放回待分配状态，当期可重新分配给其他人（无额外费用）；Teams 席位包含的 Credits 一旦被使用即绑定该成员账号，当期不可再分配给他人。
- 团队版席位不足时可再次前往云市场新购「Teams 席位·月」商品充值余额，加入新成员自动抵扣。
- 最少起购席位数早期口径为 2 席，最新下单起购量以云市场 SKU 页面为准。

## 购买渠道与国际站下单路径

### 路径一：阿里云国际站 Qoder 专题页（企业主推下单入口）

专题页：**https://www.alibabacloud.com/en/campaign/qoder-promotion**

页面结构（2026-12-23 实测页面 HTML）：
- **直接下单**：页面顶部 `Purchase Now` 按钮跳转页内 `#plan-pricing` 价格卡片区 → Teams（$40 / seat / month）或 Enterprise（$20 / seat / month，展示完整治理能力清单）卡片点击 **`Subscribe Now`** → 跳转阿里云国际云市场对应商品详情页下单。
- **售前询盘拿专属报价**：点击 `Contact Sales`（锚点 `#contact-form`）或页面底部 `Pre-Sales Consulting` 表单提交公司/邮箱/需求，官方提供 1-on-1 专家对接与灵活报价（`Get Your Exclusive Offers`），**批量采购折扣通过该通道谈，页面本身未公开固定折扣**。
- 页面内容主打「Agentic Coding for Enterprise AI Development」（模型自由选型/Auto 路由、企业知识引擎、度量洞察、ISO 27001 与 SOC 2 Type II 合规认证），但底层购买的企业订阅席位同样适用于组织内其他 Qoder 产品形态。

### 云市场商品链接对照

| 商品 | 云市场链接 | 备注 |
|------|------------|------|
| Teams 席位 | https://marketplace.alibabacloud.com/products/201076001/sgcmgj00036988.html | **专题页 Teams `Subscribe Now` 当前实际跳转链接**；早期文档另记录有 `sgcmgj00036615.html`（下单前核对商品规格与月/年周期） |
| Enterprise 席位 | https://marketplace.alibabacloud.com/products/201076001/sgcmgj00036896.html | 专题页 Enterprise `Subscribe Now` 与原文档一致 |
| 组织共享资源包 | https://marketplace.alibabacloud.com/products/201076001/sgcmgj00036655.html | 早期记录链接；亦可由组织管理员在官网「组织设置 > 组织用量 > Shared Add-on Credits」直接购买（$40 / 3,000 Credits） |

### 路径二：企业版官网直接购买（不经阿里云）

- 管理员在 qoder.com「组织设置 > 订阅和账单」直接下单、绑定信用卡、调整席位数；支持月付或年付，自动续费在周期到期前 9 天扣款。

### 开通流程

1. 注册 qoder.com 账号，创建组织并获取组织 ID（注意国际版与中国版 Qoder CN 不互通）。
2. 通过国际站专题页 / 云市场下单（云市场兑换码模式，购买后填写组织信息并在 Qoder 后台激活，参考 [Redemption Guide](https://docs.qoder.com/zh/account/teams/about-redeem)）；或直接在 qoder.com 官网支付开通（无需兑换码）。
3. 云市场 Teams 版本为「兑换码充值余额」模式，首次兑换激活时起算一个自然月周期，与官网订阅按零点归一化的周期规则不同，续费/升降配入口也分属云市场和 Qoder 后台两侧，售前交付时需向客户管理员说明。

## 适用边界分析

### ✅ 适用场景

| 场景 | 说明 | 典型客户 / 形态 |
|------|------|----------|
| 团队统一 AI 编程工具与治理 | 集中计费、模型/内容安全策略、知识沉淀、审计 | 中大型研发团队（Teams / Enterprise） |
| 复杂研发任务自动化与专家协作 | Quest 端到端、Forge 分阶段编排、Experts 专家团 | 技术领导者、研发提效团队 |
| 非研发岗位桌面通用 Agent 任务 | 文档/PPT/表格处理、PDF 编辑、网页与本地应用操作、资料整理 | 运营、产品、职能办公（全新 Qoder 工作台） |
| 轻量建站与内容生产 | `/sites` 模板建站、图片/视频生成、企业微信内发起任务 | 业务团队、市场与内容团队 |
| 跨区域企业部署 | SSO + 域限制 + 集中计费 + 可信云电脑内网接入 | 跨国/跨地域组织 |

### ❌ 不适用场景

| 场景 | 不适用原因 | 替代方案 |
|------|-----------|----------|
| 个人采购需求 | 个人订阅方案不经阿里云下单，无阿里云账单与发票 | 引导用户直接在 qoder.com 官网订阅 |
| 需要国际版与中国版数据/账号互通 | Qoder 与 Qoder CN 账号、任务、数据互不互通 | 按客户数据合规地域选定单一体系 |
| 期望 Teams 中途无损升级 Enterprise | 官方明确两版本独立隔离、不支持平滑升降级 | 初始采购前明确治理需求选档 |
| 纯云端 7×24 常驻岗位 | 桌面工作台关机关联任务中断（云端任务除外） | QoderWake |

## 安全与合规

| 安全能力 | 说明 |
|----------|------|
| 数据加密与隐私 | 传输与存储全程加密，代码数据不用于模型训练；管理员可统一设置组织隐私模式 |
| 认证与审计 | ISO/IEC 27001:2022 认证、SOC 2 Type II 审计报告（国际站专题页公示）；Enterprise 提供完整操作审计日志 |
| SSO & RBAC | SAML 2.0 / OIDC 单点登录、角色与群组权限管理、账号域限制 |
| 终端执行管控 | 分级权限、工具白名单；企业策略可禁用「完全访问」和「自动审批」模式 |
| 信任中心 | https://qoder.com/trust ｜ 隐私政策：https://qoder.com/privacy-policy |

## 竞品快速对照

| 维度 | Qoder 产品家族 | Kiro (AWS) | Cursor | Claude Cowork（办公侧参照） |
|------|-------|-----------|--------|------|
| 定位 | 以编程智能体为核心引擎的智能体工作台家族（Coding + 通用任务） | Spec-driven AI IDE | AI Code Editor | 桌面通用 Agent |
| 产品矩阵 | 智能工作台 + IDE + JetBrains + CLI + SDK + Cloud Agents + 数字员工 | IDE 为主 | IDE + CLI 等 | 桌面端为主 |
| 模型策略 | 全球+亚太 SOTA 多模型 + Auto 调度 + BYOK | Claude 为主 | 多模型可选 | Anthropic 自研模型 |
| 团队功能 | Teams / Enterprise（分组计费、模型与内容策略、Marketplace、审计） | 企业功能 [⚠️ 待验证] | Teams / Enterprise | 企业版方案 |

## 参考资料

- 什么是 Qoder（产品系列总览）: https://docs.qoder.com/zh/product-series/what-is-qoder
- 快速入门（产品选型路线）: https://docs.qoder.com/zh/product-series/quick-start
- 全新 Qoder 智能工作台概览: https://docs.qoder.com/zh/qoder/overview
- Qoder 更新日志: https://changelog.qoder.com/zh/qoder
- 企业版定价与席位规则: https://docs.qoder.com/zh/account/enterprise/pricing
- 阿里云国际站 Qoder 下单专题页: https://www.alibabacloud.com/en/campaign/qoder-promotion
- 企业版官网: https://qoder.com/zh/enterprise ｜ 信任中心: https://qoder.com/trust

## Changelog
| 日期 | 变更内容 |
|------|----------|
| 2026-12-23 | 目录由 `ai-coding/` 并入 `ai-native-application/`；按官方文档新增全新 Qoder 智能工作台（2026-08-27 发布，编程与通用任务统一）及通用办公能力/选型边界、产品系列全景，修正 QoderWork 承接关系；更新组织共享资源包规格与有效期、消耗优先级与席位释放/版本隔离规则（清除旧版「成员不可购个人资源包」「资源包有效期偏短」等过时口径），个人方案因不经阿里云下单不予展开；新增国际站专题下单路径与云市场商品链接；同步修复仓库 `ai-application/` 历史断链 |
| 2026-12-18 | 增量：QoderWake 产品形态描述按官方口径更新（后台智能任务执行 → Waker 数字员工），并链接新建的 qoderwake.md |
| 2026-10-19 | 校验修复（knowledge-verification-2026-10-19）：产品形态表 QoderWork 行断链修复 |
| 2026-09-17 | 增量：用户口述 - QoderWork 已停止独立提供并标注下架（2026-12-23 已按官方数据导入与全新 Qoder 承接关系修正） |
| 2026-04-20 | 初始创建（Draft） |
| 2026-05-26 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20260526.md - 完善产品定位、4大核心模式、计费模式、安全合规、竞品对照 |
| 2026-06-08 | 增量：用户口述 - 新增 Qoder CLI 技术栈演进（Go → TypeScript）及切换原因分析 |
| 2026-07-01 | 合并：inbox/ai-knowledge-by-qoder-ai-native-agent-20260701.md - 新增 Enterprise 版本能力与计费模型、产品形态补全、席位管理规则 |
| 2026-07-09 | 增量：用户口述 - 补充 Enterprise 席位云市场下单链接 |
