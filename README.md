# 🌐 AI Playbook 2026

> **以阿里云 AI 全栈为核心（MaaS / AI Native Application / Agentic Cloud Infra / 行业 AI 方案），横向对标 17 家主流厂商的模型选型与竞品参考，由 AI 流水线持续维护。**

<p align="center">
  <img src="https://img.shields.io/badge/核心阵地-阿里云_AI_全栈-orange?style=for-the-badge" alt="核心阵地：阿里云 AI 全栈">
  <img src="https://img.shields.io/badge/横向对标-18_家厂商-blue?style=for-the-badge" alt="横向对标 18 家厂商：阿里云 + 17 家外部厂商">
  <img src="https://img.shields.io/badge/最后更新-2026--12--30-lightgrey?style=for-the-badge" alt="最后更新 2026-12-30">
</p>

<p align="center">
  <a href="index.md"><img src="https://img.shields.io/badge/📋-全局索引-blue?style=for-the-badge" alt="全局索引"></a>
  <a href="#-快速导航"><img src="https://img.shields.io/badge/🧭-快速导航-orange?style=for-the-badge" alt="快速导航"></a>
  <a href="#-精华速览"><img src="https://img.shields.io/badge/⭐-精华速览-gold?style=for-the-badge" alt="精华速览"></a>
</p>

---

## 🧭 快速导航

<table>
<tr>
<td width="50%" valign="top">

**☁️ 阿里云 AI 全栈**
> MaaS / AI Native Application / Agentic Cloud Infra / 行业方案

[QwenCloud](alibaba-ai-hub/maas/overview.md) · [Qwen](alibaba-ai-hub/maas/qwen.md) · [Qwen-Image](alibaba-ai-hub/maas/qwen-image.md) · [HappyWan](alibaba-ai-hub/maas/happywan.md) · [HappyShrimp](alibaba-ai-hub/maas/happyshrimp.md) · [Qoder](alibaba-ai-hub/ai-native-application/qoder.md) · [KVCacheStore](alibaba-ai-hub/ai-infra/kvcachestore.md) · [AgentCore](alibaba-ai-hub/ai-infra/agentcore.md) · [GPU](alibaba-ai-hub/ai-infra/gpu-product-line.md) · [真武系列](alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md) · [更多 → index.md](index.md)

</td>
<td width="50%" valign="top">

**🔀 竞品对比**
> SA 打法建议 + 差异化分析

[Qoder vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) · [Qwen vs Hy4](alibaba-ai-hub/competitive-analysis/qwen-vs-hy/overview.md) · [Qwen vs Doubao](alibaba-ai-hub/competitive-analysis/qwen-vs-doubao/overview.md) · [真武 vs 昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) · [HappyWan vs Seedance 2.6](alibaba-ai-hub/competitive-analysis/happywan-vs-seedance/overview.md)

</td>
</tr>
<tr>
<td width="50%" valign="top">

**🏷️ 模型选型与定价**
> 18 家厂商模型能力 / 定价 / 定位

[Qwen](alibaba-ai-hub/maas/qwen.md) · [Claude](knowledge/anthropic/claude-api.md) · [GPT-6](knowledge/openai/gpt-6-series.md) · [Grok](knowledge/xai/grok-series.md) · [xAI 公司](knowledge/xai/general_intro.md) · [NVIDIA](knowledge/nvidia/general_intro.md) · [Gemini](knowledge/google/maas/gemini.md) · [DeepSeek](knowledge/deepseek/deepseek-v-series.md) · [GLM](knowledge/zhipu/glm-series.md) · [Kimi](knowledge/moonshot/kimi-k-series.md) · [全部厂商 → index.md](index.md)

</td>
<td width="50%" valign="top">

**🏭 行业方案**
> 可落地的端到端解决方案

[企业 AI 平台](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) · [短剧出海](alibaba-ai-hub/ai-industry-solutions/vertical-short-drama/overview.md) · [商业地产](alibaba-ai-hub/ai-industry-solutions/commercial-real-estate/overview.md) · [IPC 安防](alibaba-ai-hub/ai-industry-solutions/vertical-ipc/overview.md)

</td>
</tr>
<tr>
<td width="50%" valign="top">

**⌨️ AI Native Application**
> IDE 插件 · Agent 办公 · 桌面协作

[Qoder](alibaba-ai-hub/ai-native-application/qoder.md) · [Claude Code](knowledge/anthropic/claude-code.md) · [Codex](knowledge/openai/codex.md) · [QwenWork](alibaba-ai-hub/ai-native-application/qwen-work.md) · [QoderWake](alibaba-ai-hub/ai-native-application/qoderwake.md)

</td>
<td width="50%" valign="top">

**📚 AI 通识**
> Agent · Harness · Prompt · Benchmark

[Agent](knowledge/ai-general-notes/agent-def.md) · [Harness](knowledge/ai-general-notes/harness.md) · [Prompt](knowledge/ai-general-notes/prompt-engineering.md) · [Benchmark](knowledge/ai-general-notes/benchmark-coding-agentic.md) · [记忆系统](knowledge/ai-general-notes/agent-memory.md) · [推理服务栈](knowledge/ai-general-notes/inference-serving-stack/Mooncake.md) · [更多 → index.md](index.md)

</td>
</tr>
</table>

---

## ⭐ 精华速览

> 如果想先挑重点看，推荐这 12 篇。

| 方向 | 文档 | 一句话价值 |
|------|------|-----------|
| 阿里云 | [QwenCloud](alibaba-ai-hub/maas/overview.md) | 百炼平台能力与限流机制总览，含多账号扩 TPM 实测 |
| 阿里云 | [Qwen 系列](alibaba-ai-hub/maas/qwen.md) | Qwen 各档位模型定位、上下文与成本快速对照 |
| 阿里云 | [HappyWan](alibaba-ai-hub/maas/happywan.md) | 新一代视频生成模型：45s 单次生成与多路参考输入 |
| 阿里云 | [Qoder](alibaba-ai-hub/ai-native-application/qoder.md) | Qoder 产品家族定位，及与 Claude Code / Trae 的差异 |
| 阿里云 | [GPU 产品线选型](alibaba-ai-hub/ai-infra/gpu-product-line.md) | 阿里云 GPU 产品矩阵对比与场景选型决策树 |
| 竞品对比 | [真武 vs 昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) | 国产算力两条路线：规格、软件生态与差异化分析 |
| 行业方案 | [企业自建 AI 平台](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) | Higress AI 网关 + 灵骏 GPU + 百炼 Fallback 端到端方案 |
| 通识 | [Agent 定义与框架](knowledge/ai-general-notes/agent-def.md) | 从 Model + Harness 视角理解 Agent 的本质与边界 |
| 通识 | [Harness 治理层](knowledge/ai-general-notes/harness.md) | Agent 规模化落地的约束治理、容量与限流管理 |
| 通识 | [推理服务栈：Mooncake](knowledge/ai-general-notes/inference-serving-stack/Mooncake.md) | 从推理架构看 KVCache 池化与调度设计 |
| 他厂 | [DeepSeek V 系列](knowledge/deepseek/deepseek-v-series.md) | DeepSeek V 系列架构演进、推理效率与定价策略 |
| 他厂 | [Claude API](knowledge/anthropic/claude-api.md) | Claude 各档位模型定位与 API 选型参考 |

<details>
<summary>🗺️ 点击展开：知识全景图</summary>

```mermaid
mindmap
  root((AI Playbook 2026))
    AI 通识
      Agent 与 Harness
        Agent 定义与框架
        Harness 治理层
        记忆系统 / ReAct / 长程任务
      Prompt 与评估
        Prompt Engineering
        Benchmark 三维度
        模型自我进化
      推理与算子
        推理服务栈 vLLM / SGLang / Mooncake
        Prefill / Decode 瓶颈
        算子经济学
      存储与增长
        AI 存储超级周期
        Agent Native 存储
        AI 公司增长飞轮
    阿里云 AI 全栈
      MaaS
        QwenCloud 平台与限流
        Qwen 系列 / 决策模型
        Qwen-Image 图像生成
        HappyWan 视频生成
        HappyOyster 世界模型
        HappyShrimp 音乐生成
        Qwen-Audio 语音系列
      AI Native Application
        Qoder 家族
        QwenWork / QoderWake
        Claw 龙虾家族 / 万镜一刻
      Agentic Cloud Infra
        GPU 选型 / 真武系列
        AgenticFS / KVCacheStore
        AgentCore 智能体治理
      AI 安全护栏
        产品文档与架构
        拦截与延迟实测
    厂商与模型
      海外厂商
        Anthropic · Claude / Claude Code
        OpenAI · GPT-6 / Codex
        xAI / SpaceXSI · Grok
        Google · Gemini / Genie / TPU
        Microsoft AI / Meta
      国产模型厂商
        DeepSeek · V / R / 推理基础设施
        智谱 GLM / 月之暗面 Kimi
        MiniMax / 字节跳动
        腾讯混元 / 小米 / 阶跃 / 蚂蚁百灵
      算力厂商
        NVIDIA · GPU / Nemotron
        华为昇腾 950 系列
    竞品对比
      Coding 工具
        Qoder vs Trae
      模型能力
        Qwen vs Hy4 / Doubao
        HappyWan vs Seedance 2.6
      国产算力
        真武 vs 昇腾 950
    行业方案
      企业 AI 平台
        Higress 网关 + 灵骏 GPU + 百炼 Fallback
      短剧出海 / IPC 安防 / 商业地产
```

</details>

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

## 📂 仓库结构

```
.
├── alibaba-ai-hub/           ← 阿里云 AI 全栈（核心阵地）
│   ├── maas/                  ← MaaS 模型服务与平台能力
│   ├── ai-native-application/ ← Qoder / QwenWork 等应用
│   ├── ai-infra/              ← GPU / 真武 / Agentic Cloud Infra
│   ├── ai-guardrails/         ← AI 安全护栏
│   ├── competitive-analysis/  ← 竞品对比
│   └── ai-industry-solutions/ ← 行业 AI 方案
├── knowledge/                ← 跨厂商模型与 AI 通识
├── vibeCodingProject/        ← 验证代码（售前问答 Agent、短剧流水线、压测脚本等）
├── index.md                  ← 全局索引
└── README.md
```

更多细分文档请直接查看 [index.md 全局索引](index.md)。
