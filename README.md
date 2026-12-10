# 🌐 AI Playbook 2026

> **AI 解决方案售前知识库** — 模型选型 · 竞品对比 · 行业方案 · 技术通识，一站式参考
>
> 最后更新：2026-12-10

<p align="center">
  <img src="https://img.shields.io/badge/覆盖厂商-16-blue?style=for-the-badge" alt="覆盖厂商 16 家：阿里云 + 15 家外部厂商">
  <img src="https://img.shields.io/badge/结构化文档-130-orange?style=for-the-badge" alt="结构化文档 130 篇">
  <img src="https://img.shields.io/badge/知识维度-4-green?style=for-the-badge" alt="知识维度 4 类：通识 · 产品 · 对比 · 方案">
  <img src="https://img.shields.io/badge/核心阵地-阿里云-purple?style=for-the-badge" alt="核心阵地：阿里云 MaaS · Coding · App · Infra">
  <img src="https://img.shields.io/badge/最后更新-2026--12--10-lightgrey?style=for-the-badge" alt="最后更新 2026-12-10">
</p>

<!-- 统计口径：结构化文档 = alibaba-ai-hub/ 与 knowledge/ 下 *.md（排除 _ 开头模板与 .venv）；HTML/PNG 交付件不计入。最近一次 find 实测为 2026-12-10（53 + 77 = 130 篇；含 alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend 与 knowledge/ai-general-notes 下另一会话新增的 single-node-with-kvcachestore-g3 各 1 篇）。修改门面数字前请用 find 重测，勿凭报告/印象自增 -->

<p align="center">
  <a href="index.md"><img src="https://img.shields.io/badge/📋-全局索引-blue?style=for-the-badge" alt="全局索引"></a>
  <a href="#-快速导航"><img src="https://img.shields.io/badge/🧭-快速导航-orange?style=for-the-badge" alt="快速导航"></a>
  <a href="#-精华速览"><img src="https://img.shields.io/badge/⭐-精华速览-gold?style=for-the-badge" alt="精华速览"></a>
  <a href="#-知识全景"><img src="https://img.shields.io/badge/🗺️-知识全景-green?style=for-the-badge" alt="知识全景"></a>
</p>

---

## 🧭 快速导航

<table>
<tr>
<td width="50%" valign="top">

**☁️ 阿里云 AI 全栈**
> 53 篇 · MaaS / Coding / App / Infra / 安全 / 行业方案 全链路

[QwenCloud](alibaba-ai-hub/maas/overview.md) · [Qwen](alibaba-ai-hub/maas/qwen.md) · [HappyWan](alibaba-ai-hub/maas/happywan.md) · [决策模型](alibaba-ai-hub/maas/decision-model.md) · [Qoder](alibaba-ai-hub/ai-coding/qoder.md) · [QwenWork](alibaba-ai-hub/ai-application/qwen-work.md) · [GPU](alibaba-ai-hub/ai-infra/gpu-product-line.md) · [真武系列](alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md) · [KVCacheStore](alibaba-ai-hub/ai-infra/kvcachestore.md) · [AI 护栏](alibaba-ai-hub/ai-guardrails/ai-guardrails.md) · [全部 53 篇 → index.md](index.md)

</td>
<td width="50%" valign="top">

**🔀 竞品对比**
> SA 打法建议 + 差异化分析

[Qoder vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) · [Qwen vs Hy4](alibaba-ai-hub/competitive-analysis/qwen-vs-hy/overview.md) · [Qwen vs Doubao](alibaba-ai-hub/competitive-analysis/qwen-vs-doubao/overview.md) · [真武 vs 昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)

</td>
</tr>
<tr>
<td width="50%" valign="top">

**🏷️ 模型选型与定价**
> 16 家厂商模型能力 / 定价 / 定位

[Qwen](alibaba-ai-hub/maas/qwen.md) · [Claude](knowledge/anthropic/claude-api.md) · [GPT-6](knowledge/openai/gpt-6-series.md) · [Gemini](knowledge/google/maas/gemini.md) · [DeepSeek](knowledge/deepseek/deepseek-v-series.md) · [GLM](knowledge/zhipu/glm-series.md) · [Kimi](knowledge/moonshot/kimi-k-series.md) · [全部厂商 → index.md](index.md)

</td>
<td width="50%" valign="top">

**🏭 行业方案**
> 可落地的端到端解决方案

[企业 AI 平台](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) · [短剧出海](alibaba-ai-hub/ai-industry-solutions/vertical-short-drama/overview.md) · [商业地产](alibaba-ai-hub/ai-industry-solutions/commercial-real-estate/overview.md) · [IPC 安防](alibaba-ai-hub/ai-industry-solutions/vertical-ipc/overview.md)

</td>
</tr>
<tr>
<td width="50%" valign="top">

**⌨️ AI Coding & App**
> IDE 插件 · Agent 办公 · 桌面协作

[Qoder](alibaba-ai-hub/ai-coding/qoder.md) · [Claude Code](knowledge/anthropic/claude-code.md) · [Codex](knowledge/openai/codex.md) · [QwenWork](alibaba-ai-hub/ai-application/qwen-work.md) · [Claude Cowork](knowledge/anthropic/claude-cowork.md)

</td>
<td width="50%" valign="top">

**📚 AI 通识**
> Agent · Harness · Prompt · Benchmark

[Agent](knowledge/ai-general-notes/agent-def.md) · [Harness](knowledge/ai-general-notes/harness.md) · [Prompt](knowledge/ai-general-notes/prompt-engineering.md) · [Benchmark](knowledge/ai-general-notes/benchmark-coding-agentic.md) · [记忆系统](knowledge/ai-general-notes/agent-memory.md) · [ReAct](knowledge/ai-general-notes/Memory-ReAct.md) · [长程任务](knowledge/ai-general-notes/long-horizon-task.md) · [推理服务栈](knowledge/ai-general-notes/inference-serving-stack/Mooncake.md) · [Prefill/Decode 瓶颈](knowledge/ai-general-notes/inference-serving-stack/prefill-decode-bottlenecks.md) · [存储超级周期](knowledge/ai-general-notes/ai-memory-supercycle.md) · [算子经济学](knowledge/ai-general-notes/operator-kernel-economics.md) · [Loop Transformer](knowledge/ai-general-notes/loop-transformer-latent-reasoning.md) · [全部 41 篇 → index.md](index.md)

</td>
</tr>
</table>

---

## ⭐ 精华速览

> 新读者从这 30 篇开始，10 分钟建立 AI 技术全景认知。

### 🟧 阿里云产品实战

| 文档 | 一句话价值 |
|------|-----------|
| [QwenCloud](alibaba-ai-hub/maas/overview.md) | UID 级限流、多账号扩 TPM（8.5× 实测）、deepseek-v4-flash 压测 |
| [QwenCloud 安全合规](alibaba-ai-hub/maas/model_studio_security-compliance_cn.md) | SOC 2 / ISO 42001 / CMaaS / Geo-fencing，企业级安全应答 |
| [Qwen 系列](alibaba-ai-hub/maas/qwen.md) | Qwen4-Max 🚩（2.4T/71B 激活旗舰，1M ctx，文本+图像+视频，任务成本较上代降约 60%）/ 35B-A3B（Qwen4-Open-Source 首款，1M ctx，最低成本档）/ 3.8-27B（开源 Dense 视觉语言）/ 3.8-Flash（Next 架构轻量） |
| [HappyWan](alibaba-ai-hub/maas/happywan.md) | Wan + HappyHorse 团队合并后的新一代视频线（替代 Wan3.0）：45 秒单次生成 + 70 路参考输入；需 30 fps 原生输出时过渡期对照 [万相 Wan3.0](alibaba-ai-hub/maas/wan-tobe-retired.md)（30 秒 / 30 fps，已入退役流程） |
| [Qoder](alibaba-ai-hub/ai-coding/qoder.md) | 企业级 AI Coding IDE，vs Claude Code / Trae 定位差异 |
| [GPU 产品线选型](alibaba-ai-hub/ai-infra/gpu-product-line.md) | 阿里云 GPU 全线产品对比 + 场景选型决策树 |
| [平头哥真武 vs 华为昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) | 国产算力两条路线：大容量 HBM + 主流框架兼容 vs 自研片上内存 PR / DT 分档；含规格口径、超节点、软件生态、市场份额与 SA 打法 |
| [企业自建 AI 平台](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) | Higress AI 网关 + 灵骏 GPU + QwenCloud Fallback 完整方案 |
| [Qoder vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) | 企业级 vs 个人开发者 AI Coding 定位差异 |

### 🟦 通识基石

| 文档 | 一句话价值 |
|------|-----------|
| [Agent 定义与框架](knowledge/ai-general-notes/agent-def.md) | Agent 的 for 循环本质、Model+Harness 框架、平台战略拐点 |
| [Harness 治理层](knowledge/ai-general-notes/harness.md) | 企业战略级资产、约束治理层、调用层容量与限流治理 |
| [Prompt Engineering](knowledge/ai-general-notes/prompt-engineering.md) | 防幻觉四层机制、第一性原理、博弈论应用 |
| [AI 能力边界](knowledge/ai-general-notes/ai-capability-and-deployment.md) | 锯齿状能力边界、迭代部署哲学、Personal AGI 终局 |
| [模型自我进化](knowledge/ai-general-notes/agent-self-evolution.md) | MiniMax M2.7 实践：模型自主驱动训练，100+ 迭代 30% 提升 |
| [AI Agent 记忆系统](knowledge/ai-general-notes/agent-memory.md) | ChatGPT Dreaming V3、人脑记忆工程同构、个性化护城河 |
| [ReAct 范式](knowledge/ai-general-notes/Memory-ReAct.md) | Reasoning and Acting 范式，LLM Agent 最小可行范式，Memory 是最后一公里 |
| [AI 公司增长飞轮](knowledge/ai-general-notes/ai-company-growth-flywheel.md) | Killer App × 企业信任 × 消费制收入，Anthropic 17 个月 47 倍 |
| [AI Agent Benchmark](knowledge/ai-general-notes/benchmark-coding-agentic.md) | 三维度评估框架：操作执行力（SWE-bench/TB/OSWorld）+ 学术推理力（HLE）+ 知识工作力（GDPval-AA） |
| [安全护栏粒度](knowledge/ai-general-notes/safety-guardrail-granularity.md) | 从「按领域封禁」到「按危害环节封禁」；危险能力是通用智能的副产物，护栏粒度直接决定可服务市场大小 |
| [AI 存储超级周期](knowledge/ai-general-notes/ai-memory-supercycle.md) | HBM 产能虹吸机制、KV-cache 需求归因、上下文扩容受益链（算力拿基数/存储拿增速/压缩拿毛利/缓存层拿锁定） |
| [算子与算子优化经济学](knowledge/ai-general-notes/operator-kernel-economics.md) | 「算法决定上限 × 算子决定兑换率」；开源与否是利润池位置的函数，算子是快速折旧资产 |
| [Agent Native 存储](knowledge/ai-general-notes/agent-native-storage.md) | 用户形态从「人」变「百万级 Agent」打破四个假设；隔离单元从 bucket→目录→独立 inode 空间下沉 |
| [Loop Transformer 与隐式推理](knowledge/ai-general-notes/loop-transformer-latent-reasoning.md) | 参数量与有效计算深度解耦；从头训 vs 改造已训基座两条路径，loop 落地必配门控与 KV 远共享，代价是延迟随轮数线性上升 |

### 🔵 他厂精选

| 文档 | 一句话价值 |
|------|-----------|
| [MiniMax Agent Team](knowledge/minimax/agent-team.md) | Leader–Worker–Verifier 对抗制衡、多 Agent runtime 设计哲学 |
| [DeepSeek V 系列](knowledge/deepseek/deepseek-v-series.md) | V4.1 Flash CED 非对称架构（输入 8B / 输出 16B 激活）、原生视觉、峰谷分时定价 |
| [DeepSeek 推理基础设施](knowledge/deepseek/gpu-infra/deepseek-inference-infra.md) | 自研推理框架 DeepInfer + 六项昇腾组件，昇腾 950 上 FlashMLA 98.5% / 86.1% 峰值利用率，每卡收入约为英伟达 SM100 的 37% |
| [GLM 系列](knowledge/zhipu/glm-series.md) | GLM-5.4 🚩（11-23 首个 Loop Transformer 旗舰，Coding Plan 阶段、QwenCloud 北京节点 12-02 上架，权重/定价待开放）/ GLM-5.3 / 5.3-Flash 开源 SOTA，Terminal-Bench 4.1 41.21%，1M 上下文 |
| [Kimi K 系列](knowledge/moonshot/kimi-k-series.md) | K3.1 Pro（10-24 后训练旗舰，$2/$10，权重已按期开放）/ K3 2.8T / 1M 上下文，K3 系已全部开源 |
| [Claude API](knowledge/anthropic/claude-api.md) | Fable 5.2（最高能力档，AA v5.0.1 榜首）+ Claude 5.5 家族（Opus 5.5 $4/$20 / Sonnet 5.5 / Haiku 5.5 分层定价 $0.10/$0.50），护栏从领域级下沉到任务阶段级 |
| [GPT-6 系列](knowledge/openai/gpt-6-series.md) | 🚩 GPT-6.2 Astra（11-17 接任旗舰，$8/$40，AA v5.0.1=62 总榜第二，token 效率主引擎）/ GPT-6.2 Sol（$2/$10）/ 6.1 Terra（性价比档）/ Luna（272K 分段 $0.10/$0.50），1M+ 上下文 |

---

## ☁️ 阿里云 AI 全栈速览

> **53 篇深度文档，覆盖从底层算力到上层应用的完整 AI 产品矩阵（含行业方案）。**

| 层级 | 核心产品 | 快速入口 |
|------|---------|---------|
| 🧠 **MaaS 模型即服务** | QwenCloud · Qwen4-Max · 向量与重排序 · HappyWan | [QwenCloud](alibaba-ai-hub/maas/overview.md) · [Qwen](alibaba-ai-hub/maas/qwen.md) · [向量与重排序](alibaba-ai-hub/maas/qwen-embedding-rerank.md) · [HappyWan](alibaba-ai-hub/maas/happywan.md) · [售前工具](alibaba-ai-hub/maas/sales-tools/) |
| ⌨️ **AI Coding** | Qoder（企业级 AI Coding） | [Qoder](alibaba-ai-hub/ai-coding/qoder.md) · [Qoder 架构分析](alibaba-ai-hub/ai-coding/qoder_survey_20260622.md) · [vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) |
| 🤖 **AI 应用平台** | QwenWork · Claw | [QwenWork](alibaba-ai-hub/ai-application/qwen-work.md) · [Claw](alibaba-ai-hub/ai-application/claw-family.md) |
| ⚡ **AI Infra（存储 / 算力）** | GPU 选型 · 国产 GPU · AgenticFS · KVCacheStore | [GPU 选型](alibaba-ai-hub/ai-infra/gpu-product-line.md) · [平头哥真武](alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md) · [AgenticFS](alibaba-ai-hub/ai-infra/agenticfs.md) · [KVCacheStore](alibaba-ai-hub/ai-infra/kvcachestore.md) |
| 🛡️ **AI 安全** | AI 安全护栏（LLM 输入输出防护） | [AI 安全护栏](alibaba-ai-hub/ai-guardrails/ai-guardrails.md) |
| 🥊 **竞品对比** | vs Trae · vs Hy4 · vs Doubao · 真武 vs 昇腾 | [Qoder vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) · [Qwen vs Hy4](alibaba-ai-hub/competitive-analysis/qwen-vs-hy/overview.md) · [Qwen vs Doubao](alibaba-ai-hub/competitive-analysis/qwen-vs-doubao/overview.md) · [真武 vs 昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) |

> 💡 **重点推荐**：[企业自建 AI 平台方案](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) — Higress AI 网关 + 灵骏 GPU + QwenCloud Fallback 全栈方案

---

## 📊 知识全景

```mermaid
mindmap
  root((AI Playbook 2026))
    道:AI 通识 41 篇
      Agent 定义与框架
      Harness 治理层
      Prompt Engineering
      Benchmark 三维度
      记忆系统 / ReAct
      安全护栏 / 长程任务 / 存储超级周期 / Prefill-Decode 瓶颈
      算子经济学 / Agent Native 存储
    点:厂商与产品
      阿里云 ☁️ 53 篇
        MaaS: Qwen4-Max / HappyWan
        AI Coding: Qoder
        AI App: QwenWork / Claw
        AI Infra: GPU 选型 / 真武系列 / AgenticFS / KVCacheStore
        AI 安全: AI 护栏
      Anthropic
        Fable 5.2 / Opus 5.5 / Sonnet 5.5 / Haiku 5.5 · Claude Code
      OpenAI
        GPT-6.2 Astra·Sol / Terra·Luna · Codex
      Google
        Gemini 4 Neon·Carbon·Hydrogen·Live（Argon 已弃用）/ Orchestrator · Vertex AI · TPU 8tx/8i Max
      Microsoft AI
        MAI-Thinking-1 / MAI-Code-1-Flash
      Meta
        Muse Wonder Full·Wonder·Ember · Muse Code
      DeepSeek
        V4.1 Flash / V4-Pro GA / R1
      智谱
        GLM-5.4 Loop 旗舰 / 5.3 / 5.3-Flash 开源 SOTA
      月之暗面
        Kimi K3.1 Pro / K3：2.8T / 1M
      MiniMax
        M4 旗舰 2.74T / M3.1-Flash / H3-Image / H3 视频 / Agent Team
      字节跳动
        Doubao-Seed-2.1 Pro 260915 / Evolving / Lite 260915 · Seedance 2.5
      腾讯混元
        Hy4 正式版 / Hy4 flash / Hy3
      小米 MiMo
        V2.6 Flash / Pro
      阶跃星辰
        Step 5 / Step 3.7 Flash / AI+终端
      蚂蚁百灵
        Ling-3.1-flash：560B/25B / 1M
      华为昇腾
        昇腾 950PR / 950DT：自研 HiBL / HiZQ 内存
    线:竞品对比
      Qoder vs Trae
      Qwen vs Hy4 / Doubao
      真武 vs 昇腾 950
    体:行业方案
      企业自建 AI 平台
      短剧出海 / IPC / 商业地产
```

---

## 🏗️ 背后：三 Agent 协同的知识生产流水线

```mermaid
flowchart LR
    A([💬 用户提问]) --> B{🧠 ai-native-expert}
    B -->|联网搜索+深度分析| C[📥 inbox/ 原始素材]
    C --> D{⛏️ ai-knowledge-miner}
    D -->|脱敏+结构化+合并| E[📚 knowledge/ 知识文档]
    E --> F[📋 index.md 全局索引]
    E --> V{🔍 knowledge-verifier}
    V -->|校验 Benchmark/在售状态/断链+点状修复| E
    C -->|归档| G[🗄️ archive/]

    style B fill:#667eea,color:#fff
    style D fill:#f09,color:#fff
    style E fill:#0d7,color:#fff
    style V fill:#f80,color:#fff
```

| Agent | 角色 | 触发词 |
|-------|------|--------|
| 🧠 **ai-native-expert** | 联网深度分析 AI 问题，产出 inbox 素材 | 模型对比、选型、API 问题、竞品分析 |
| ⛏️ **ai-knowledge-miner** | 提炼 inbox/notes 为结构化知识文档 | 提炼、沉淀、处理 inbox、knowledge miner |
| 🔍 **knowledge-verifier** | 定期校验 Benchmark/在售状态/断链，点状修复 | 校验、验证、检查 benchmark、健康检查 |

---

## 📂 目录结构

> **色彩图例**：🟦 通识层 · 🟧 阿里云（主推） · 🔵 海外厂商 · 🟣 国产厂商 · 🟩 行业方案

```
.
├── alibaba-ai-hub/     ← 🟧 阿里云 AI 全栈（核心阵地·主推，53 篇）
│   ├── maas/                  ← MaaS 模型服务（QwenCloud / Qwen / Qwen Embedding & Rerank / Wan / HappyWan / CosyVoice / FunASR / Qwen-Audio TTS / Qwen-Audio ASR / Qwen-Audio Realtime / sales-tools）
│   ├── ai-coding/             ← Qoder（企业级 AI Coding IDE）
│   ├── ai-application/        ← QwenWork / Claw / 万镜一刻
│   ├── ai-infra/              ← GPU 选型 / 平头哥真武系列（M890 / V900）/ AgenticFS（Agent 原生文件存储）/ KVCacheStore（推理 KVCache 存储）
│   ├── ai-guardrails/         ← AI 安全护栏（产品文档 + 实测报告 + 架构图）
│   ├── competitive-analysis/  ← 竞品对比（vs Trae / vs Hy4 / vs Doubao / 真武 vs 昇腾）
│   └── ai-industry-solutions/ ← 🟩 行业方案（企业AI平台 / 短剧出海 / IPC / 商业地产）
├── inbox/              ← 📥 原始素材暂存（处理后自动归档）
├── archive/            ← 🗄️ 已处理素材备份
├── knowledge/          ← 🎯 结构化知识库（通识 + 他厂商，77 篇）
│   ├── ai-general-notes/   ← 🟦 AI 通识（41 篇：Agent / Harness / Prompt / 记忆 / ReAct / 增长飞轮 / Benchmark / RL 算法选型 / 开源定价套利 / 算子经济学 / Agent Native 存储 / 推理服务栈（vLLM/SGLang/Mooncake/EPD/Prefill-Decode 瓶颈/Qwen3.8-27B 部署实测/Qwen4-35B-A3B 生产部署调研）/ 存储超级周期…）
│   ├── google/             ← 🔵 Google（4 篇：MaaS / Platform / TPU）
│   ├── anthropic/          ← 🔵 Anthropic（5 篇：MaaS / Coding / App）
│   ├── openai/             ← 🔵 OpenAI（4 篇：公司分析 / GPT-6系列 / GPT-5系列 / Codex）
│   ├── microsoft/          ← 🔵 Microsoft AI（1 篇：MAI 模型家族）
│   ├── meta/               ← 🔵 Meta（1 篇：Muse 系列）
│   ├── deepseek/           ← 🟣 DeepSeek（4 篇：公司分析 / V系列 / R系列 / 推理基础设施 + 知识地图 HTML）
│   │   └── gpu-infra/       ← DeepInfer 推理框架与昇腾 950 适配
│   ├── minimax/            ← 🟣 MiniMax（5 篇：公司分析 / M系列 / H系列 / MSA论文 / Agent Team）
│   ├── moonshot/           ← 🟣 月之暗面（2 篇：公司分析 / Kimi K系列）
│   ├── bytedance/          ← 🟣 字节跳动（2 篇：Doubao-Seed-2.1 / Seedance 系列）
│   ├── zhipu/              ← 🟣 智谱 AI（2 篇：公司分析 / GLM系列）
│   ├── stepfun/            ← 🟣 阶跃星辰（2 篇：公司分析 / Step 系列）
│   ├── tencent/            ← 🟣 腾讯混元（1 篇：混元系列 Hy4 / Hy4 flash / Hy3）
│   ├── xiaomi/             ← 🟣 小米 MiMo（1 篇：MiMo 系列）
│   ├── ant/                ← 🟣 蚂蚁百灵（1 篇：Ling 系列）
│   └── huawei/             ← 🟣 华为昇腾（1 篇：昇腾系列 950PR / 950DT）
├── vibeCodingProject/  ← 🧪 实验代码（Demo 脚本、CHM 查看器）
│   ├── Alibaba_presale_agent/ ← 售前问答 Agent：回答模型价格、能力选型与 Agent 产品问题；价格先取官方实时证据、无证据则拒答，回答落库并支持反馈闭环
│   └── short_drama_pipeline/  ← 短剧批量生产流水线 Demo：剧本分镜 → 海报/角色图 → 质量验收 → HappyWan 整场一镜成片 → 字幕擦除与剪辑合成
├── index.md            ← 📋 全局索引导航
└── README.md
```

---

> *AI Native 领域结构化知识库 — 三 Agent 协同，持续进化*
>
> **ai-native-expert** 联网深度分析 AI 问题，产出原始素材；
> **ai-knowledge-miner** 提炼 inbox/notes 为脱敏、结构化的知识文档，自动入库；
> **knowledge-verifier** 定期校验 Benchmark/在售状态与内部链接（定价不纳入校验范围），保持知识库可信。