# 知识库全局索引

> 本文件是知识库的全局索引，Skill 必读。
> 最后更新：2026-12-28

## 目录

- [知识库全局索引](#知识库全局索引)
  - [目录](#目录)
  - [🔍 快速查找](#-快速查找)
  - [道：AI 领域知识（跨厂商）](#道ai-领域知识跨厂商)
    - [技术概念类（关键选型维度）](#技术概念类关键选型维度)
    - [概念洞察类（关键认知框架）](#概念洞察类关键认知框架)
  - [点：单产品知识](#点单产品知识)
    - [🟧 阿里云（核心阵地，53 篇深度文档）](#-阿里云核心阵地53-篇深度文档)
    - [Google](#google)
    - [NVIDIA](#nvidia)
    - [Anthropic](#anthropic)
    - [OpenAI](#openai)
    - [xAI](#xai)
    - [Microsoft AI (MAI)](#microsoft-ai-mai)
    - [Meta](#meta)
    - [DeepSeek（深度求索）](#deepseek深度求索)
    - [MiniMax](#minimax)
    - [智谱 AI（Zhipu）](#智谱-aizhipu)
    - [月之暗面（Moonshot AI）](#月之暗面moonshot-ai)
    - [字节跳动](#字节跳动)
    - [腾讯混元（Tencent Hunyuan）](#腾讯混元tencent-hunyuan)
    - [小米 MiMo（Xiaomi MiMo）](#小米-mimoxiaomi-mimo)
    - [阶跃星辰（StepFun）](#阶跃星辰stepfun)
    - [蚂蚁百灵（Ant Group）](#蚂蚁百灵ant-group)
    - [华为昇腾（Huawei Ascend）](#华为昇腾huawei-ascend)
  - [线：对比分析（阿里云视角）](#线对比分析阿里云视角)
  - [体：行业解决方案](#体行业解决方案)
  - [模板参考](#模板参考)

---

## 🔍 快速查找

按关键词或问题快速定位文档（⭐ 表示高频文档）：

| 我想找… | 文档 |
|---------|------|
| Qwen / 通义千问 / Qwen4-Max / 35B-A3B / 3.8-Max / 3.8-27B / 3.8-Flash / 旗舰 | [Qwen](alibaba-ai-hub/maas/qwen.md) |
| Qwen Embedding / Rerank / 向量化 / 重排序 / RAG 检索 / 精排 | [Qwen 向量与重排序](alibaba-ai-hub/maas/qwen-embedding-rerank.md) |
| Qwen-Image / 图像生成 / 生图 / 图像编辑 / 透明背景 / 多参考图 / 持续编辑 / 文生图 | [Qwen-Image](alibaba-ai-hub/maas/qwen-image.md) |
| HappyWan / 长视频 / 45 秒 / 多参考输入 / 视频编辑与续写 | [HappyWan](alibaba-ai-hub/maas/happywan.md) |
| HappyOyster / 世界模型 / Adventure / 实时交互 / RTC 世界探索 / 自由文本指令 | [HappyOyster](alibaba-ai-hub/maas/happyoyster.md) |
| HappyShrimp / 快乐虾米 / 音乐生成 / 歌曲创作 / 翻唱 / 音乐编辑 / 纯音乐配乐 | [HappyShrimp](alibaba-ai-hub/maas/happyshrimp.md) |
| Qwen-Audio-TTS / 语音合成 / TTS / 声音复刻 / 音频生成 / AudioGen / 多人播客 | [Qwen-Audio TTS](alibaba-ai-hub/maas/qwen-audio-tts.md) |
| 语音识别 / ASR / 说话人分离 | [Qwen-Audio ASR](alibaba-ai-hub/maas/qwen-audio-asr.md) |
| Qwen-Audio / Qwen-Audio-3.1-ASR / LLM 语音识别 / 即时热词 / 说话人分离 | [Qwen-Audio ASR](alibaba-ai-hub/maas/qwen-audio-asr.md) |
| 实时语音对话 / 实时双工 / Realtime / 语音助手 / smart_turn / 说话人增强 / vs Omni Realtime | [Qwen-Audio Realtime](alibaba-ai-hub/maas/qwen-audio-realtime.md) |
| 决策模型 / decision-model / System One / 工单分流 / 内容审核判断 | [QwenCloud 决策模型](alibaba-ai-hub/maas/decision-model.md) |
| QwenCloud / 原百炼 / 多账号 / TPM 扩量 / 限流 / AutoTPM | [QwenCloud](alibaba-ai-hub/maas/overview.md) |
| QwenCloud 安全 / SOC 2 / CMaaS / 数据主权 / 隔离 | [QwenCloud 安全合规](alibaba-ai-hub/maas/model_studio_security-compliance_cn.md) |
| AI 安全护栏 / 内容合规 / 提示词攻击 / 敏感数据 / 自定义词库 / 流式审核 / 准召 benchmark / Qwen3Guard vs Jev | [AI 安全护栏](alibaba-ai-hub/ai-guardrails/ai-guardrails.md) · [准召与决策模型对比](alibaba-ai-hub/ai-guardrails/qa-accuracy-and-decision-model-comparison.md) |
| QwenCloud 权限 / RAM / 工作空间 / API Key 配置 | [QwenCloud 权限指南](alibaba-ai-hub/maas/model_studio_config/model-studio-workspace-permission-guide.md) |
| QwenCloud API 网关 / 端点 DNS / NLB / istio-envoy / 连接重置 / 网关链路排障 | [QwenCloud API 网关技术链路](alibaba-ai-hub/maas/qwencloud-api-gateway-chain.md) |
| Salebook / ROI 计算器 / 售前工具 | [sales-tools/](alibaba-ai-hub/maas/sales-tools/) |
| Qoder / AI 编程 / IDE 插件 / Qoder 智能工作台 / Agent 办公 | [Qoder](alibaba-ai-hub/ai-native-application/qoder.md) |
| QoderWake / Waker / 数字员工 / 个人分身 / 自动化任务 / 无人值守 | [QoderWake](alibaba-ai-hub/ai-native-application/qoderwake.md) |
| 24 小时数字人分身 / 无影云电脑 / 常驻代答 / 思考中反馈 / 兜底话术 | [24 小时数字人分身方案](alibaba-ai-hub/ai-native-application/qoderwake-24h-avatar-solution.md) |
| Qoder 架构 / Harness 逆向 / 执行日志分析 | [Qoder IDE 架构逆向分析](alibaba-ai-hub/ai-native-application/qoder_survey_20260622.md) |
| QwenWork / 千问办公 / Agent 办公平台 | [QwenWork](alibaba-ai-hub/ai-native-application/qwen-work.md) |
| 万镜一刻 / WonderClip / AI视频创作 / 短剧 | [万镜一刻](alibaba-ai-hub/ai-native-application/wonderclip万镜一刻.md) |
| GPU 选型 / A100 / H100 / H20 | [GPU 选型决策树](alibaba-ai-hub/ai-infra/gpu-product-line.md) ⭐ |
| NVIDIA / 英伟达 / GPU 出货 / 财报 / TDP / GW / Dense FP8 / H100e / Nemotron | [NVIDIA 公司分析](knowledge/nvidia/general_intro.md) |
| 平头哥 / 真武 / 真武 M890 / V900 / PPU / SAIL 软件栈 / 灵骏真武超节点实例 / GP9A | [平头哥真武系列](alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md) |
| 昇腾 / Ascend / 950PR / 950DT / HiBL / HiZQ / 昇腾白皮书 / 国产 NPU / Atlas 350 | [昇腾系列](knowledge/huawei/ascend-series.md) · [真武 vs 昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) |
| KVCacheStore / KV Cache 存储 / 前缀缓存命中率 / 以存代算 / G3.5 / EBOF / KV 分层 | [KVCacheStore](alibaba-ai-hub/ai-infra/kvcachestore.md) |
| 灵骏 / 智算集群 / 灵骏真武超节点实例 / efg3.GP9A | [平头哥真武系列](alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md)（实例规格节） |
| Agent 定义 / Harness / 治理层 | [Agent](knowledge/ai-general-notes/agent-def.md) ⭐ · [Harness](knowledge/ai-general-notes/harness.md) ⭐ |
| ReAct / 推理+行动 / Thought-Action-Observation | [ReAct 范式](knowledge/ai-general-notes/Memory-ReAct.md) ⭐ |
| Agent 框架 / LangChain / LangGraph / Deep Agents / LlamaIndex / AutoGen / CrewAI / 框架选型 | [Agent 框架](knowledge/ai-general-notes/agent-frameworks.md) · [主流 Agent 框架调研](alibaba-ai-hub/AIAgentFrameworks/agent-frameworks-overview.md) |
| AI 记忆 / Memory / Dreaming | [AI Agent 记忆](knowledge/ai-general-notes/agent-memory.md) ⭐ |
| AI 公司增长 / ARR / 飞轮 | [AI 增长飞轮](knowledge/ai-general-notes/ai-company-growth-flywheel.md) ⭐ |
| Prompt 工程 / 防幻觉 | [Prompt Engineering](knowledge/ai-general-notes/prompt-engineering.md) ⭐ |
| SWE-bench / Terminal-Bench / OSWorld / HLE / Agent 评测 | [AI Agent Benchmark](knowledge/ai-general-notes/benchmark-coding-agentic.md) ⭐ |
| 长程任务 / Long Horizon / METR / 8 小时 / 策略切换 | [长程任务](knowledge/ai-general-notes/long-horizon-task.md) ⭐ |
| 前沿模型路线 / 选型框架 / Fable 5 vs Qwen vs GPT | [前沿模型定位](knowledge/ai-general-notes/frontier-model-positioning.md) |
| 推测解码 / Speculative Decoding / DSpark / 推理加速 | [推测解码](knowledge/ai-general-notes/speculative-decoding.md) ⭐ |
| vLLM / SGLang / 推理引擎 / PagedAttention / RadixAttention / PD 分离 / EPD 分离 / Mooncake / KV Cache 传输 / Prefill Decode 瓶颈 / compute-bound / memory-bound / 算术强度 / 推理优化通用方法 / SLA 预算反推 / Qwen3.8-27B 部署实测 | [vLLM](knowledge/ai-general-notes/inference-serving-stack/vllm.md) · [SGLang](knowledge/ai-general-notes/inference-serving-stack/sglang.md) · [Mooncake](knowledge/ai-general-notes/inference-serving-stack/Mooncake.md) · [EPD 分离](knowledge/ai-general-notes/inference-serving-stack/epd-disaggregation.md) · [Prefill/Decode 瓶颈](knowledge/ai-general-notes/inference-serving-stack/prefill-decode-bottlenecks.md) · [推理优化通用方法](knowledge/ai-general-notes/inference-serving-stack/inference-optimization-method.md) · [Qwen3.8-27B 部署实测](knowledge/ai-general-notes/inference-serving-stack/qwen3.8-27b-deploymentTest/README.md) · [TP2 专项](knowledge/ai-general-notes/inference-serving-stack/qwen3.8-27b-deploymentTest/TP2_README.md) · [NVFP4 对比](knowledge/ai-general-notes/inference-serving-stack/qwen3.8-27b-deploymentTest/TP2_NVFP4_README.md) · [原生 Sweep](knowledge/ai-general-notes/inference-serving-stack/qwen3.8-27b-deploymentTest/NATIVE_SWEEP_README.md) |
| 存储超级周期 / HBM / 内存涨价 / 上下文经济学 / KV cache 显存需求 / 三星利润超英伟达 | [AI 存储超级周期](knowledge/ai-general-notes/ai-memory-supercycle.md) |
| 安全护栏 / 分类器拦截 / 降级兜底 / 护栏粒度 / CVP | [安全护栏粒度](knowledge/ai-general-notes/safety-guardrail-granularity.md) ⭐ |
| MSA / 稀疏注意力 / MiniMax 架构 | [MSA 稀疏注意力](knowledge/minimax/msa-sparse-attention.md) |
| MFlashKV / KV Cache 存 SSD / 稀疏注意力卸载 / 2 层 lookahead / GPU 直驱 NVMe / HBM 容量瓶颈 / 昇腾 950DT 适配 | [MFlashKV](knowledge/minimax/mflashkv.md) |
| Claude / Opus 5.6 / Sonnet 5.6 / Haiku 5.5 / Fable 5.2 / 分层定价 / 高风险护栏 | [Claude API](knowledge/anthropic/claude-api.md) |
| S-1 / 招股书 / 营收增速 / 毛利率 / NRR / 客户分层 / IPO | [Anthropic 公司分析](knowledge/anthropic/general_intro.md) ⭐ + [看板](knowledge/anthropic/general_intro.html) |
| Claude Code / 竞品 | [Claude Code](knowledge/anthropic/claude-code.md) |
| Gemini / Helium / Gemini 4 Neon / Carbon / Gemini 4 Live / 实时语音 / Orchestrator / 1M 输出上限 / Google / Computer Use | [Gemini](knowledge/google/maas/gemini.md) |
| Genie 4 / Genie / 世界模型 / world model / 实时交互世界 / Project Genie | [Genie 世界模型](knowledge/google/maas/genie.md) |
| TPU / 8tx / 8i Max / 机密计算 / 长上下文 / Google 自研芯片 | [TPU 第八代](knowledge/google/ai-platform/tpu.md) |
| GPT-6 / GPT-6.1 / GPT-6.2 / GPT-6.3 / Astra / Sol / Terra / Luna / GPT-5 / ChatGPT / OpenAI / Codex | [GPT-6 系列](knowledge/openai/gpt-6-series.md) · [GPT-5 系列](knowledge/openai/gpt-5-series.md) · [Codex](knowledge/openai/codex.md) |
| Grok / xAI / SpaceX / SpaceXSI / Grok 4.7 / Grok 4.8 / 1.8T / 3.6T / Colossus / looped / k=2 | [Grok 系列](knowledge/xai/grok-series.md) · [xAI 公司分析](knowledge/xai/general_intro.md) |
| MAI / 微软自研 / Copilot 模型 | [MAI 模型家族](knowledge/microsoft/mai-models.md) |
| Meta / Muse / Wonder / Ember / Muse Code | [Muse 系列](knowledge/meta/muse-series.md) |
| DeepSeek / R1 / V4 / V4.1 Flash / 1017 / 1214 / 昇腾 950DT 联合训练 / 开源 | [DeepSeek](knowledge/deepseek/general_intro.md) ⭐ · [V 系列](knowledge/deepseek/deepseek-v-series.md) |
| DeepInfer / DeepSeek 推理框架 / 昇腾 950 / TileLang / DeepGEMM / FlashMLA / DeepEP / 国产算力适配 / DeepSeek 昇腾每卡吞吐 | [DeepSeek 推理基础设施](knowledge/deepseek/gpu-infra/deepseek-inference-infra.md) |
| Hy4 / Hy4.1 flash / 腾讯混元 / Hunyuan / 腾讯 AI Lab / 优图 / 姚顺雨 | [混元系列](knowledge/tencent/hunyuan.md) · [AI 组织与公司分析](knowledge/tencent/general_intro.md) |
| MiMo / 小米 / V2.6 / 全模态 | [MiMo 系列](knowledge/xiaomi/mimo-series.md) |
| StepFun / 阶跃星辰 / Step 5 / Step 3.7 Flash / AI+终端 | [StepFun](knowledge/stepfun/general_intro.md) · [Step 系列](knowledge/stepfun/step-series.md) |
| Qwen vs Hy4 / 混元竞争分析 | [Qwen4-Max / 3.8-27B vs Hy4](alibaba-ai-hub/competitive-analysis/qwen-vs-hy/overview.md) |
| Qwen vs Doubao / 豆包竞争分析 | [Qwen4-Max vs Doubao-Seed-2.1 Pro](alibaba-ai-hub/competitive-analysis/qwen-vs-doubao/overview.md) |
| 真武 vs 昇腾 / 阿里 GPU vs 华为 GPU / 平头哥 vs 昇腾 / 国产 GPU 竞争分析 | [真武 vs 昇腾 950 竞争分析](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) |
| HappyWan vs Seedance 2.6 / 视频生成竞争分析 / 45 秒 / 70 参考 / 1080P 定价 | [HappyWan vs Seedance 2.6](alibaba-ai-hub/competitive-analysis/happywan-vs-seedance/overview.md) |
| MiniMax / M4 / M3 / M3.1-Flash / MSA2 / MOPD / 多教师在线策略蒸馏 / 海螺 AI | [M 系列](knowledge/minimax/minimax-series.md) |
| H3-Image / 图像生成 / 4K / 开源图像 / MiniMax H 系列 | [H 系列](knowledge/minimax/h3-series.md) |
| Kimi / 月之暗面 / Moonshot / K3 / K3.1 Pro / K3.2 Flash | [Kimi K 系列](knowledge/moonshot/kimi-k-series.md) |
| GLM / 智谱 / GLM-5.4 / GLM-5.3 / GLM-5.3-Flash / FlashX / GLM-5.2 / Loop Transformer / 1M 上下文 / 长程任务 | [GLM 系列](knowledge/zhipu/glm-series.md) · [长程任务](knowledge/ai-general-notes/long-horizon-task.md) |
| Loop Transformer / 循环深度 / 隐式推理 / latent reasoning / 共享权重 / Relaxed Recursive / Huginn / Ouro / Dory / Grok | [Loop Transformer 与隐式推理](knowledge/ai-general-notes/loop-transformer-latent-reasoning.md) ⭐ |
| Engram / N-gram Embedding / 条件记忆 / 查表记忆 / 哈希嵌入 / PLE | [Engram 与 N-gram 条件记忆](knowledge/ai-general-notes/engram-conditional-memory.md) |
| Seedance / Seedance 2.6 / Seedance 2.5 Flash / 字节视频生成 / AI 短剧 / 火山方舟 | [Seedance 系列](knowledge/bytedance/seedance-series.md) |
| 字节跳动 / ByteDance / 豆包大模型 / 火山引擎 / 梁汝波 / 张一鸣 / 日均调用量 / 大模型 ARR / 飞书 ARR | [字节跳动公司分析](knowledge/bytedance/general_intro.md) |
| 蚂蚁 / 百灵 / Ling-3.1-flash / antdigital | [Ling 系列](knowledge/ant/ling-series.md) |
| GRPO / PPO / critic / RL 算法选型 / Agentic RL | [RL 算法选型](knowledge/ai-general-notes/rl-algorithm-selection-grpo-vs-ppo.md) |
| 蒸馏 / Distillation / CoT 蒸馏 / on-policy 蒸馏 / 多教师蒸馏 / MOPD / R1 蒸馏 / student teacher | [模型蒸馏](knowledge/ai-general-notes/model-distillation.md) |
| 视频模型数据策略 / 不蒸馏 / 数据质量密度 | [视频模型数据策略](knowledge/ai-general-notes/video-model-data-strategy.md) |
| API 定价 / 开源套利 / 架构降本 / Flash 低价可持续性 | [开源定价套利与架构降本](knowledge/ai-general-notes/open-weights-api-pricing-floor.md) |
| 企业自建推理 / Higress / AI 网关 | [企业自建 AI 推理平台](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) ⭐ |
| 算子 / Kernel / 算子优化 / 兑换率 / 算法 vs 算子 / 开源利润池 | [算子经济学](knowledge/ai-general-notes/operator-kernel-economics.md) ⭐ |
| Agent 存储 / AgenticFS / AgenticSpace / Agent 工作区 / 多租户隔离 / OSS vs NAS | [Agent Native 存储](knowledge/ai-general-notes/agent-native-storage.md) ⭐ · [AgenticFS](alibaba-ai-hub/ai-infra/agenticfs.md) |
| AgentCore / 智能体治理 / Workspace / 托管 Harness / 高代码 Agent / 纳管 Agent / AgentTeams 迁移 | [AgentCore](alibaba-ai-hub/ai-infra/agentcore.md) |

---

## 道：AI 领域知识（跨厂商）

### 技术概念类（关键选型维度）

- [Agent](knowledge/ai-general-notes/agent-def.md) ⭐ — for 循环本质、Model+Harness 框架、Agent 平台战略拐点、OpenAI 三大优先级
- [Harness](knowledge/ai-general-notes/harness.md) ⭐ — 企业战略级资产、约束治理层、Harness vs Prompt 区别、调用层容量与限流治理、Agent=Model+Harness 公式演进史、Model-Harness 协同演进厂商对比
- [Agent 框架](knowledge/ai-general-notes/agent-frameworks.md) — LangChain / LangGraph / Deep Agents 三层递进架构、选型决策树、与闭源 Deep Agent 产品关系
- [Prompt Engineering](knowledge/ai-general-notes/prompt-engineering.md) ⭐ — 防幻觉四层机制、第一性原理、博弈论应用
- [推理深度控制](knowledge/ai-general-notes/reasoning-effort.md) — reasoning_effort / thinking_budget 已成推理模型标配，Agent 场景动态调节策略
- [Prefill / Decode 瓶颈](knowledge/ai-general-notes/inference-serving-stack/prefill-decode-bottlenecks.md) — 同一份权重、两种瓶颈：Prefill 是 GEMM（compute-bound）、Decode 是 GEMV（memory-bandwidth-bound）；算术强度推导、decode 步骤拆解（以读权重 + 读 KV 为主）、瓶颈—优化手段对照表
- [推理优化通用方法](knowledge/ai-general-notes/inference-serving-stack/inference-optimization-method.md) — 量三个常数（Prefill 速度、单流 decode 间隔、KV 池容量），把延迟 SLO 反推成命中率下限、并发上限、Prefill 预算上限与传输预算；按过载特征定位资源、按成本排序选手段；Qwen3.8-27B 与 Qwen4-35B-A3B 两组实测交叉验证
- [Qwen4-35B-A3B 生产部署调研](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/README.md) — FP8 权重 39.7 GB + 1M 上下文 NVFP4 KV 仅 8 GiB + 20B N-gram 表在主机内存；GPU 选型（现有 gn9gc sm120 可零成本复用）、官方部署基线、TTFT/TPS 调优顺序、PD 分离的 hybrid 状态迁移风险与四阶段路线
  - 子文档：[AgentX 优化手册](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/agentx/optimization-playbook.md) · [单机部署](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/single-node/README.md) · [资源开通](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/provisioning/README.md) · [PD 分离](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/pd/README.md) · [AgentX 记录](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/agentx/README.md) · [KVCacheStore 对照](knowledge/ai-general-notes/inference-serving-stack/qwen4-35b-a3b-production-serving/single-node-with-kvcachestore-g3/README.md)
- [AI Agent Benchmark](knowledge/ai-general-notes/benchmark-coding-agentic.md) ⭐ — 三维度评估框架：操作执行力（SWE-bench Pro / Terminal-Bench / OSWorld）+ 学术推理力（HLE）+ 知识工作力（GDPval-AA）

### 概念洞察类（关键认知框架）

- [AI 能力边界与迭代部署](knowledge/ai-general-notes/ai-capability-and-deployment.md) ⭐ — 锯齿状能力边界、迭代部署哲学、Personal AGI 终局
- [模型自我进化](knowledge/ai-general-notes/agent-self-evolution.md) ⭐ — 模型自驱动训练、打破人工瓶颈、100+ 轮自主迭代带来 30% 效果提升；两条工程路径（Hy4 流程内嵌 vs MiMo RL 闭环）与真伪判断标尺
- [长程任务](knowledge/ai-general-notes/long-horizon-task.md) ⭐ — METR TH 1.1 与测量边界、阶梯型策略切换、反馈信号与自验证；旧厂商时间线仅作历史快照
- [前沿模型定位](knowledge/ai-general-notes/frontier-model-positioning.md) — 三正交轴选型框架（时间尺度 × 模态融合 × 泛化广度）
- [推测解码](knowledge/ai-general-notes/speculative-decoding.md) ⭐ — draft-and-verify 范式、DSpark/DFlash/Eagle3 方法对比、模型+系统联合优化趋势
- [视频模型数据策略](knowledge/ai-general-notes/video-model-data-strategy.md) — 数据质量密度决定生成模型上限、不蒸馏的必然性、UNet→DiT scaling 切换（Seedance 2.0 样本）
- [RL 算法选型：GRPO vs PPO](knowledge/ai-general-notes/rl-algorithm-selection-grpo-vs-ppo.md) — f(rollout 成本, 任务时程) 选型框架、长程 Agentic RL 重新拥 抱 critic（GLM-5.2 样本）
- [Loop Transformer 与隐式推理](knowledge/ai-general-notes/loop-transformer-latent-reasoning.md) ⭐ — 参数量与有效计算深度解耦、从头训 vs 改造已训基座两条路径、门控 / KV 复用 / 混合循环数等工程配套与延迟代价、Universal Transformer → Relaxed Recursive → Huginn / Ouro / Dory / GLM-5.4 / Grok 谱系
- [Engram 与 N-gram 条件记忆](knowledge/ai-general-notes/engram-conditional-memory.md) — MoE 之外的第二条稀疏轴：2/3-gram 多头哈希查表 + 上下文门控；DeepSeek 原创（arXiv:2601.07372，2026-01）→ Qwen 51B/328B → 混元 63.5B；U 型容量分配律与各家参数口径误区
- [模型蒸馏](knowledge/ai-general-notes/model-distillation.md) — 三条路线（数据蒸馏 / logit KD / on-policy）、R1 800k 样本案例、数据配比实践、蒸馏 API 请求样本识别标尺（kimi-k3.1-pro 真实样本）、多教师变体 MOPD（MiniMax-M4 3T 级落地）
- [AI Agent 记忆系统](knowledge/ai-general-notes/agent-memory.md) ⭐ — ChatGPT Dreaming V3、人脑记忆工程同构、个性化护城河
- [ReAct 范式](knowledge/ai-general-notes/Memory-ReAct.md) ⭐ — Reasoning and Acting 范式、Thought-Action-Observation 循环、Memory 是最后一公里
- [AI 公司增长飞轮](knowledge/ai-general-notes/ai-company-growth-flywheel.md) ⭐ — Killer App × 企业信任 × 消费制收入，Anthropic 17 个月 47 倍
- [安全护栏粒度](knowledge/ai-general-notes/safety-guardrail-granularity.md) ⭐ — 从「按领域封禁」到「按危害环节封禁」；危险能力是通用智能的副产物，护栏强度应是实测危害能力的函数（Opus 5 / Sonnet 5 样本）
- [开源定价套利与架构降本](knowledge/ai-general-notes/open-weights-api-pricing-floor.md) — 自部署套利约束定价上限、低价可持续性三判据、容量/计算解耦三维评价（Qwen3.8-Flash / GLM-5.3-Flash 样本）
- [AI 存储超级周期](knowledge/ai-general-notes/ai-memory-supercycle.md) — HBM 产能虹吸机制、KV-cache 需求归因、上下文扩容受益链（算力拿基数/存储拿增速/压缩拿毛利/缓存层拿锁定）
- [算子与算子优化经济学](knowledge/ai-general-notes/operator-kernel-economics.md) — 「算法决定上限 × 算子决定兑换率」框架；开源与否是利润池位置的函数（serving margin 守密 / adopt、芯片开源）；算子是快速折旧资产
- [Agent Native 存储](knowledge/ai-general-notes/agent-native-storage.md) — 用户形态从「人」变「百万级 Agent」打破四个假设；隔离单元从 bucket→目录→独立 inode 空间逐级下沉

---

## 点：单产品知识

> 分组顺序：**云厂商**（阿里云 / Google）→ **海外模型与算力厂商** → **中国模型厂商**。

### 🟧 阿里云（核心阵地，53 篇深度文档）

> **从底层算力到上层应用，覆盖 MaaS / AI Coding / AI App / AI Infra / 竞品对比全链路。**

**MaaS（模型即服务）**
- [QwenCloud](alibaba-ai-hub/maas/overview.md) — UID 级限流、AutoTPM 模式（亿级 TPM）、多账号扩 TPM（8.5× 实测）、deepseek-v4-flash 压测
- [QwenCloud 安全合规](alibaba-ai-hub/maas/model_studio_security-compliance_cn.md) — 算力隔离、SOC 2、ISO 42001、CMaaS、Geo-fencing、SLA
- [Qwen](alibaba-ai-hub/maas/qwen.md) — **Qwen4-Max 🚩（2026-11-16 GA 取代 3.8-Max：2.4T/71B 激活 + 328B N-gram，1M ctx，文本+图像+视频，Work360 52.69 / AA 39（2026-12-25 快照），任务成本降约 60%，本体闭源）** / 35B-A3B（Qwen4-Open-Source 首款，2026-12-04 SG/BJ 上架，1M ctx，AA 24）/ 3.8-27B（开源 Dense 视觉语言，GUI/视觉场景，可关思考）/ 3.8-Flash（Next 架构轻量，125B/6B 激活 + 51B N-gram，1M ctx）；3.8-Max 转存量（AA v5.0.1 重校准后 34，旧 v5=45 口径已修正）
- [Qwen 向量与重排序](alibaba-ai-hub/maas/qwen-embedding-rerank.md) — qwen3.7-text-embedding（向量旗舰，256~2560 维）/ flash（1/4 价轻量）/ text-rerank（500 条候选精排），RAG 两阶段检索，含北京/新加坡定价与限流
- [Qwen-Image](alibaba-ai-hub/maas/qwen-image.md) — 图像生成与编辑线（图像线已自 Wan*-Image 移交）：**`qwen-image-3.5` 🚩（2026-12-30 上线当日启用：生成+编辑一体、10 张参考图、持续编辑、RGBA 透明直出，输出单价为 3.0-Pro 约 1/3）** / 2.1-turbo（开源轻量档）；3.0-pro / 3.0 / 2.1-pro / 2.0 演进与定价、API 使用边界（negative_prompt 仅 3.0 系、consistent_edit 与 force_rgba 互斥）
- [HappyWan](alibaba-ai-hub/maas/happywan.md) — Wan + HappyHorse 团队合并后的新一代视频线（**替代 Wan3.0**）：单次最长 45 秒、默认 24fps、70 路参考输入（50 图 + 10 视频 + 10 音频）；1080P 新加坡 $0.20/秒（输入/输出同价，北京 ¥1.2/秒）
- [HappyOyster](alibaba-ai-hub/maas/happyoyster.md) — 阿里 ATH 实时交互开放式世界模型（区别于离线视频生成）：当前主推 `happyoyster-1.5-adventure`（2026-12-22 百炼上架、在售），横屏首帧 + prompt 预制可复用世界，RTC 实时流探索 + 自由文本改场景/角色，480p/720p、单局上限 60–600s、不支持暂停回溯；含 Adventure / Directing / Acting 三模式分工与 1.0 历史型号说明
- [HappyShrimp](alibaba-ai-hub/maas/happyshrimp.md) — 音乐生成线（接替 fun-music）：`happyshrimp-2.0` 同一异步接口覆盖文生 / 参考生 / 音乐编辑，1～3 条参考音频分工、双人对唱、10 分钟长时序、逐句时间戳；自定义歌词不改写，按首计费与时长无关；仅北京业务空间专属域名（不支持公共 dashscope 端点）；附开通实测、ASR 回验结论与接入排障顺序
- [Qwen-Audio TTS](alibaba-ai-hub/maas/qwen-audio-tts.md) — 语音合成主推：3.1 三档（flash 实时交互型 TTS / plus 精品音色 / next 音频生成 AudioGen，兼做 TTS + 多 voice 播客）北京 + 新加坡双节点，声音复刻 / 设计 / 指令控制 / 标签控制
- [Qwen-Audio ASR](alibaba-ai-hub/maas/qwen-audio-asr.md) — Qwen-Audio-3.1-ASR 四变体（flash / filetrans / streaming / message），上下文理解 + 说话人分离 + 原生润色，按 Token 计费；另有 3.1-captioner（2026-11-23 北京上架，待补研）；含 3.0 代际中英混说实测幻觉案例
- [Qwen-Audio Realtime](alibaba-ai-hub/maas/qwen-audio-realtime.md) — 端到端实时双工语音对话：3.1 flash（低延迟主力）/ plus（高表现力）北京 + 新加坡，语义轮次 smart_turn_v2、说话人增强、声音复刻；另有 3.1-live（2026-11-23 双节点上架，待补研）；含与 Qwen3.8-Omni-Flash-Realtime 的官方场景切分与逐项对比
- [QwenCloud 决策模型](alibaba-ai-hub/maas/decision-model.md) — decision-model（正式版，11-25 上架；System One 协议结构化决策：choice/noul/score 一次前向并行，文本+图像输入，实测 P50 144ms；含端点约束、概率校准实测与预览版 12-14 下线提示）
- [QwenCloud 网络接入方案](alibaba-ai-hub/maas/maas-solution-and-api-sample/bailian-network-access-solutions.md) — 跨云/跨境调用 QwenCloud API 的网络层选型（公网直连 / PrivateLink / GA 全球加速）
- [QwenCloud API 网关技术链路](alibaba-ai-hub/maas/qwencloud-api-gateway-chain.md) — 实测链路：DNS CNAME → NLB → TLS 1.3 多地域共享证书 → Envoy/Istio 网关（`server: istio-envoy`）；`ws-*` 工作空间直连 NLB、`llm-*`/trial 经 GSLB、公共端点独立 NLB/GTM；gzip 不解压与 ~10% TLS 握手重置快照、排障顺序
- [QwenCloud 权限配置指南](alibaba-ai-hub/maas/model_studio_config/model-studio-workspace-permission-guide.md) — RAM 子账号、工作空间、API Key 全流程截图

**售前工具（Sales Tools）**
- [QwenCloud API 销售指南 1230 版](alibaba-ai-hub/maas/sales-tools/QwenCloud-api-sales-guide-20261230.html)（HTML） — 售前话术、模型选型、客户问答
- [Token Plan 个人版 vs 团队版调研](alibaba-ai-hub/maas/sales-tools/token-plan-personal-vs-team-20261130.md) — 定位/定价/模型/数据安全/并发对比，单 Key 多人共用合规结论与 deepseek-v4.1-flash、qwen3.8-max 并发实测，流式 TTFT / 解码速度 / 吞吐阶梯及与按量付费端点对照（20261130）
- [DeepSeek-V4.1 Flash 折扣报告](alibaba-ai-hub/maas/sales-tools/deepseek-v4.1-flash-discount-report-20260914.html) · [DeepSeek-V4.1 Flash 工作日折扣报告](alibaba-ai-hub/maas/sales-tools/deepseek-v4.1-flash-workday-discount-report-20260914.html)（HTML，20260914）

**AI Native Application（Qoder 家族 / AI 编程与办公应用）**
- [Qoder](alibaba-ai-hub/ai-native-application/qoder.md) — Qoder 产品家族：全新 Qoder 智能工作台（编程+通用办公）、Qoder IDE / JetBrains / CLI / Agent SDK / Cloud Agents / QoderWake 等形态，含企业版计费与国际站下单路径
- [Qoder IDE 架构逆向分析](alibaba-ai-hub/ai-native-application/qoder_survey_20260622.md) — 基于执行日志逆向 Agent=Model+Harness 五子系统架构
- [Qoder Credits 省钱指南](alibaba-ai-hub/ai-native-application/qoder-credits-saving-tips.png) — 额度优化实战
- [万镜一刻](alibaba-ai-hub/ai-native-application/wonderclip万镜一刻.md) — 全链路AI视频创作平台，短漫剧+营销
- [QwenWork](alibaba-ai-hub/ai-native-application/qwen-work.md) — 千问办公，一站式 Agent 办公平台（整合 QoderWork / 悟空 / MuleRun）
- [QoderWake](alibaba-ai-hub/ai-native-application/qoderwake.md) — Qoder 家族唯一常驻岗位形态：Waker 数字员工（个人分身 / @Waker / 自主工作 / 记忆 / 云电脑与自建部署）
- [24 小时数字人分身方案](alibaba-ai-hub/ai-native-application/qoderwake-24h-avatar-solution.md) — 无影云电脑 + QoderWake 常驻代答：底座选型、不休眠保障、思考中反馈、非 AI 兜底、巡检与成本
- [龙虾家族](alibaba-ai-hub/ai-native-application/claw-family.md)

**AI Infra（GPU 算力 / AI 存储 / Agent 基础设施）**
- [GPU 产品线选型](alibaba-ai-hub/ai-infra/gpu-product-line.md) ⭐ — A100/H100/H20 选型决策树
- [平头哥真武系列](alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md) — 真武 810E / M890（144GB HBM、片间 800GB/s、64 卡 Scale-up 域；灵骏超节点实例 2026-08 上线，已服务 Kimi K3 / Qwen3.8 Max 等 2 万亿参数级模型）/ V900（216GB、片间 1200GB/s、原生 FP8 / FP4，2027Q1 量产）/ J900 路标；T-Head SAIL 软件栈兼容 PyTorch / vLLM / SGLang 等主流框架
- [AgenticFS](alibaba-ai-hub/ai-infra/agenticfs.md) — Agent 原生 Serverless 文件存储：per-AgenticSpace 独立 inode + QoS + 配额，单系统 50 万 Space，当前邀测
- [KVCacheStore](alibaba-ai-hub/ai-infra/kvcachestore.md) — 推理 KVCache 存储（G3.5 层，EBOF 闪存池 + RDMA）：起步 300 TiB / 最大 100 PiB，以共享池放大容量·共享范围·存活时间提升前缀命中率，LRU 淘汰不可关闭，当前邀测
- [AgentCore](alibaba-ai-hub/ai-infra/agentcore.md) — 智能体构建与治理控制面：Workspace 隔离 + 托管 Harness / 高代码 / 本地纳管三形态，Team 协作、凭证与权限治理、观测评估；CU + 内置模型独立计费，附 AgentTeams 迁移

**AI 安全（AI Guardrails）**
- [AI 安全护栏](alibaba-ai-hub/ai-guardrails/ai-guardrails.md) · [入华版 chatId 实测](alibaba-ai-hub/ai-guardrails/probe_pro_ec_chatid_results_20261202.md) — LLM 输入输出一 站式防护：内容合规/提示词攻击/敏感数据/幻觉/水印，双 SDK 接入、流式切片方案与计 费口径，含 2026-11-11 延迟与拦截实测；入华版 `*_guard_pro_ec` 仅在中国内地接入点有效、归属国际站商品，带 chatId + done 调用实测 200
- [护栏准召与 Jev 类决策模型对比](alibaba-ai-hub/ai-guardrails/qa-accuracy-and-decision-model-comparison.md) — Qwen3Guard 基座官方口径、技术报告分测试集 F1（中文涉政 88.6 vs LlamaGuard 19.8）、decision 类 51ms vs 护栏 200ms 耗时对比与同集 PoC 方案

**Agent 框架（AIAgentFrameworks）**
- [主流 Agent 框架调研](alibaba-ai-hub/AIAgentFrameworks/agent-frameworks-overview.md) — LangChain / LangGraph / LlamaIndex / AutoGen / CrewAI 五大框架的设计理念、创始团队、发布时间、五抽象对比与选型速查（AutoGen→AG2→Microsoft Agent Framework 演进链）

**竞品对比（阿里云视角）**
- [Qoder vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) — 企业级 vs 个人开发者定位差异
- [Qwen4-Max / 3.8-27B vs Hy4](alibaba-ai-hub/competitive-analysis/qwen-vs-hy/overview.md) — 旗舰+开源双档 vs 1M视觉+Computer Use
- [Qwen vs Doubao](alibaba-ai-hub/competitive-analysis/qwen-vs-doubao/overview.md) — Qwen4-Max 当前代公开数据与任务成本 vs Doubao Agent/GUI 历史数据；双方当前版均 1M，新版能力需同任务实测
- [平头哥真武 vs 华为昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) — 国产算力两条路线：大容量 HBM + 主流框架兼容 vs 自研片上内存 PR / DT 分档；含规格口径、超节点、软件生态、市场份额、场景推荐与 SA 打法
- [HappyWan vs Seedance 2.6](alibaba-ai-hub/competitive-analysis/happywan-vs-seedance/overview.md) — 视频生成对比：时长（45s vs 30s）、参考输入（70 vs 50）、1080P 定价与 Seedance 2.6 能力升级点；附极速版 happywan-prime 一句话注记

### Google

**MaaS**
- [Gemini Enterprise Agent Platform](knowledge/google/maas/overview.md)
- [Gemini](knowledge/google/maas/gemini.md) — **Helium（12/18，当前高量执行/parallel subagent，AA 55（2026-12-25 快照），Hydrogen 衍生）** / **4 Neon（11/18，深度与效率平衡，Carbon 衍生；AA 59（2026-12-25 快照），v5.0.1 历史口径 62）** / **4 Carbon 🚩（10/28 发布、11/10 公开 API，最难任务档）** / **4 Live / Live Translate（12/02，实时音频线）**；4 Hydrogen 转上一代 workhorse；**4 Argon 已弃用（12/15 起生效）**；3.5 Flash-Lite / Omni Flash 在售；3.8 Flash 与 3.1 Pro 移入历史；3.5 Pro 确认搁置；Fairwind 仅限无护栏 cyber 版
- [Genie 世界模型](knowledge/google/maas/genie.md) — **Genie 4 🚩**（`models/genie-4`，Live Interactions API `v1beta` 付费档可用；Gemini Omni Flash 基座 + Gemini 推理，720p24 流式世界 + 48 kHz 原生立体声，键盘操控 + 会话中自由文本改世界；单会话时长硬顶与仅付费档可用）；Genie 1–3 未开放公开 API，权重闭源；附 Genie 1–4 演进与 API 使用边界（含必须 `complete()` 停止计费等）

**AI Platform**
- [Vertex AI → Agent Platform](knowledge/google/ai-platform/vertex-ai.md) — 训练/部署/Agent
- [TPU 第八代](knowledge/google/ai-platform/tpu.md) — 8t/8i/8tx/8i Max 四系统（一年四款史上首次），机密计算 + 长上下文，双 die，8tx/8i Max 2027 上市（采访口径）

### NVIDIA

- 公司分析: [NVIDIA](knowledge/nvidia/general_intro.md) — 全栈 AI 基础设施（GPU / NVL72 / 网络 / CUDA / NIM）与 Nemotron 开放模型；收录 FY2024 至 Q3 FY2027 官方财务、2022 至 2026-10-25 数据中心 GPU 出货估算、芯片 TDP / GW、Dense FP8 理论峰值与全球数据中心电力口径

### Anthropic

- 公司分析: [Anthropic 公司分析](knowledge/anthropic/general_intro.md) + [📊 增长与单位经济看板](knowledge/anthropic/general_intro.html) — S-1/A 口径（2026.11.02 修正，财报至 2026.09.30）：前三季营收 $332.4 亿、Q3 单季 $169.5 亿（YoY +1,127% / QoQ +47%）、毛利率约 85%、NRR ~900%、1.19 万家 $10 万+ 客户、算力承诺 $8,954 亿
- MaaS: [Claude API](knowledge/anthropic/claude-api.md) — 🚩 Fable 5.2（最高能力档，官方最难技术工作）/ **⭐ Opus 5.6（12-21，AA 65（2026-12-25 快照榜首），视觉空间与复杂工程跃升）** / **Sonnet 5.6（高量 coding / Agent / 知识工作，AA 59（2026-12-25 快照））** / **Haiku 5.5（轻量高并发，Claude 系首个分层定价）**；Opus / Sonnet 5.5 转上一代但仍保留
- AI Coding: [Claude Code](knowledge/anthropic/claude-code.md) — 终端 AI 编程
- AI App: [Claude Cowork](knowledge/anthropic/claude-cowork.md) — 桌面通用知识工作 Agent · [Claude Managed Agents](knowledge/anthropic/claude-managed-agents.md)

### OpenAI

- 公司分析: [OpenAI 公司分析](knowledge/openai/general_intro.md) — GPT-6 系列、ChatGPT、Native Computer Use
- 模型系列: [GPT-6 系列](knowledge/openai/gpt-6-series.md) — 🚩 **GPT-6.3 Astra（12-11 接任旗舰，AA 61（2026-12-25 快照；v5.0.2 旧口径 64），原生音视频感知 + persistent mode；$8/$40 与 6.2 持平，>272K 输入按 $16/$60 阶梯价）** / **GPT-6.2 Sol（workhorse，AA 54（2026-12-25 快照；v5.0.1 旧口径 57），FrontierCode 2.0 近 Astra 成本 1/5）** / **Luna（轻量，272K 分段）** / **6.1 Terra（10-26 性价比档回归）**；GPT-6.2 Astra / GPT-6 Astra（🌟 前代模型监督训练 + 首个 Critical 级 cyber + Daybreak 门控）/ 6.1 Sol 均已被接替转上一代；[GPT-5 系列](knowledge/openai/gpt-5-series.md) — 历史世代（5.5 GA / 5.6 Sol·Terra·Luna 已被 GPT-6 取代）
- AI Coding: [Codex](knowledge/openai/codex.md) — 多形态 AI 编程 Agent 平台（CLI/IDE/Web/桌面），多 Agent 编排

### xAI

- 公司分析: [xAI（SpaceX Super Intelligence）](knowledge/xai/general_intro.md) — **2026-02-02 起已被 SpaceX 收购**；Grok、X、Colossus 与 SpaceX 工程体系垂直整合；覆盖创始 / 现任团队、融资交易、算力、组织文化与发展里程碑
- 模型系列: [Grok 系列](knowledge/xai/grok-series.md) — 🚩 **Grok 4.7**（2026-09-21 发布，长时 coding / Agent / 知识工作，文本 + 图像输入）；路线图另含 Grok 4.8 / 1.8T looped 与未命名 3.6T looped（从头训练、k=2，约 20 天为目标预测），不得按已发布处理

### Microsoft AI (MAI)

- 模型家族: [MAI 模型家族](knowledge/microsoft/mai-models.md) — Build 2026 首发 7 款自研模型：🚩 MAI-Thinking-1（推理旗舰，35B 激活/~1T 总参，AIME 2026 94.5%）/ MAI-Code-1-Flash（5B 激活，GitHub Copilot 原生集成）/ Image-2.5 / Transcribe-1.5 / Voice-2

### Meta

- 模型系列: [Muse 系列](knowledge/meta/muse-series.md) — 🚩 Wonder Full（旗舰，Muse Code 独占，AA 46（2026-12-25 快照））/ Wonder（API 主力，AA 40（2026-12-25 快照））/ Ember（性价比，AA v5.0.1=36，≥36 分档中每任务成本最低；Ember 1.1 新快照 37）；1M 上下文、闭权重

### DeepSeek（深度求索）

- 公司分析: [DeepSeek 公司分析](knowledge/deepseek/general_intro.md) ⭐ — MLA+MoE 架构创新、R1 纯 RL 推理、V4 开源 SOTA、557 万美元训练成本、"DeepSeek 时刻"、**Harness 团队组建（2026-05，对标 Claude Code）**
- 模型系列:
  - [V 系列](knowledge/deepseek/deepseek-v-series.md) — 官方 API 主力为 V4.1 Flash-1214；V4-Pro GA 仍提供。托管接入另查 [QwenCloud 的 DeepSeek API 文档](https://www.alibabacloud.com/help/en/model-studio/deepseek-api)。
  - [R 系列](knowledge/deepseek/deepseek-r-series.md) — 历史演进与 MIT 权重自托管；R2 不作为选型。
- 知识地图: [DeepSeek AI 知识全景图](knowledge/deepseek/deepseek-ai-knowledge-map-JD-202606.html) — 202606 全景图（HTML）
- AI Infra: [DeepSeek 推理基础设施（DeepInfer + 昇腾适配）](knowledge/deepseek/gpu-infra/deepseek-inference-infra.md) — 自研推理框架 DeepInfer（10-20 开源 / 12-01 昇腾生产级代码）、六项昇腾组件（TileLang / DeepGEMM / DeepEP / TileKernels / FlashMLA / DeepSelect）作用与英伟达对应关系、FlashMLA 425 / 372 TFLOPS（98.5% / 86.1%）、每加速器小时收入 $17.6（950DT）vs $47.5（SM100）、仅适配昇腾 950 系列

### MiniMax

- 公司分析: [MiniMax 公司分析](knowledge/minimax/general_intro.md) — 2026.01 港股 IPO（00100.HK）、海螺 AI / Talkie 全球化、M1/M2/M2.7 开源混合注意力，**M2.7 自我进化（模型自驱动训练）**；2026 H1 营收 1.17 亿美元（+283.1%）、**M4 已发布（12-03 API，权重待开放）**、M3.1-Flash 已上 QwenCloud、H3.1 仍路线图、H3 视频模型与 Music 3.0 开源
- 模型系列: [M 系列](knowledge/minimax/minimax-series.md) — **M4（🚩 12-03 旗舰，2.74T/66B 激活、1M、MSA2+MFlashKV；28 领域专家 RL 后以 MOPD 多教师在线策略蒸馏合并为单模型，arXiv:2612.11484）** / M3.1-Flash（1M、五档思考，QwenCloud 已上架）；M3/M2.7 转历史；原 M3 Pro 路线图项已以 M4 名义发布（命名对应待确认）
- H 系列: [H 系列](knowledge/minimax/h3-series.md) — **H3-Image（11-10 开源图像旗舰，33.1B DiT、10s 内 4K、AA 双榜开放权重第一）** / H3（视频）/ Music 3.0；H3.1 仍路线图
- 技术论文: [MSA 稀疏注意力](knowledge/minimax/msa-sparse-attention.md) — 块级稀疏注意力架构（arXiv:2606.13392）、Kernel 设计、选择粒度 × 硬件对齐
- 推理基础设施: [MFlashKV](knowledge/minimax/mflashkv.md) — KV Cache 存到分离式 SSD 池的模型–存储协同设计（arXiv:2612.09588，2026-12-07 开源 I/O 引擎）、2 层 lookahead 造 I/O 窗口、4 KiB 页对齐、GPU 直驱 NVMe
- Agent: [Agent Team](knowledge/minimax/agent-team.md) — Leader–Worker–Verifier 对抗制衡多 Agent 协作系统

### 智谱 AI（Zhipu）

- 公司分析: [智谱 AI 公司分析](knowledge/zhipu/general_intro.md) — 2026.01 港股 IPO（02513.HK，全球大模型第一股）、GLM-5 编程开源 SOTA、MaaS ARR 17 亿元
- 模型系列: [GLM 系列](knowledge/zhipu/glm-series.md) — GLM-4 / 4.5 / 4.6 / 5 / 5.1 / 5.2 / 5.3（8/14 发布，同基座后训练 Scaling，TB 4.1 41.21%，安全攻防涌现能力）/ 5.3-Flash（8/26 发布并开源，系列首个原生多模态，320B-A18B，AA 57）+ FlashX 高速服务档（9/18，同模型扩容集群 200 t/s），GLM-5.2 Solid 1M 上下文 + 长程任务开源 SOTA；GLM-Legal（10/12，首个自有品牌法律 Agent 模型，Harvey LAB 19.2% 开放权重第一，定价已公开·原 Beta 申请制）；**5.4 🚩（11/23 Coding Plan 全量，首个 Loop Transformer 旗舰：改造自 GLM-5 基座、28 层循环 2 遍、旗舰原生视觉；QwenCloud 新加坡 12/04 上架，Z.AI 已可按量调用，TB 4.1 44.24%、AA 37（2026-12-25 快照）；权重 12-23 已开源（754B，MXFP8/BF16，GLM-5.4 License 非 MIT））**

### 月之暗面（Moonshot AI）

- 公司分析: [月之暗面公司分析](knowledge/moonshot/general_intro.md) — 2023 成立、估值 ~$315 亿（投前）、累计融资超 376 亿元、ARR >$3 亿
- 模型系列: [Kimi K 系列](knowledge/moonshot/kimi-k-series.md) — **K3.2 Flash（12-22 首个 Flash 高量执行档，1M / 原生图像视频，权重计划开放）** / **K3.1 Pro（后训练旗舰，官方 4.1 榜 59.70% / 自报 65.7%，权重已开放）** / K3（2.8T / 1M，权重已开放）/ K2.7-Code / K2.6；K3.2 不取代 K3.1 Pro

### 字节跳动

- 公司分析: [字节跳动公司分析](knowledge/bytedance/general_intro.md) — 2012 成立、总部北京、董事长兼 CEO 梁汝波；2026-12 披露：豆包大模型日均调用量突破 400 万亿 Tokens（同比 +6 倍）；大模型业务总体 ARR 超 500 亿元；飞书 + 豆包工作企业客户合计 ARR 超 65 亿元；火山引擎 2026H1 中国 MaaS 份额 45.1% 第一
- 模型系列: [Doubao-Seed-2.1](knowledge/bytedance/doubao-seed-2.1.md) — Pro 260915（稳定旗舰）/ Evolving（周级迭代）/ Lite 260915（轻量全模态）/ Turbo（轻量）；260628 公开 benchmark 仅作历史口径
- 视频生成: [Seedance 系列](knowledge/bytedance/seedance-series.md) — 🚩 2.6（2026-12-16 发布，高动态/美感/指令遵循提升，30s 直出 + 50 全模态参考，取消 480p 与样片模式；2.6-Flash API 即将开放）；2.5 / 2.5 Flash / 2.0 / 2.0 Mini 仍在售，全球市占率第二仅次 Veo

### 腾讯混元（Tencent Hunyuan）

- 公司 / AI 组织: [腾讯混元与 AI 研发体系](knowledge/tencent/general_intro.md) — 聚焦 TEG 基础模型与 AI Infra、CSIG 应用及 WXG 边界；2026-03 AI Lab 撤销后仅部分人员进入混元，2026-07 大语言模型与多模态部门合并为基础模型部；优图融入 CSIG 其他部门而非混元
- 模型: [混元系列](knowledge/tencent/hunyuan.md) — 🚩 **Hy4（2026-11-04 正式版，首次视觉理解 + Computer Use；权重 11-20 已开源，Tencent Hy License）** / **Hy4.1 flash（2026-12-24 发布并开源，220B/12B，接替 Hy4 flash，同价 ¥0.5/¥2，OSWorld 2.1 74.9%）**

### 小米 MiMo（Xiaomi MiMo）

- 模型系列: [MiMo 系列](knowledge/xiaomi/mimo-series.md) — 原生全模态 + 1M 上下文 + MIT；**Flash（309B/15B，AA v5.0.1 重校准后 27，TB 4.1 16.06%；旧口径 38 为 v4.3.2）** / Pro（1.02T/42B）；RL 规模化 You Only RL Once，知识可靠性弱（AA-Omniscience −13）

### 阶跃星辰（StepFun）

- 公司分析: [StepFun 公司分析](knowledge/stepfun/general_intro.md) — 2026.01 B+轮超 50 亿人民币（印奇任董事长），"AI+终端"战略：手机装机 4200 万台 + 吉利 AgentOS 座舱，终端 Agent 大脑供应商定位
- 模型系列: [Step 系列](knowledge/stepfun/step-series.md) — **Step 5（当前旗舰，12-01，延续 Preview 稀疏 MoE 600B/27B、1M/64K，权重开放待验证）** / 3.7 Flash（效率型，198B/11B、256K、Advisor Mode）/ Step 3 / 3.5 Flash

### 蚂蚁百灵（Ant Group）

- 模型系列: [Ling 系列](knowledge/ant/ling-series.md) — 🚩 Ling-3.1-flash（2026.09.30，~560B/25B MoE，1M ctx / 256K 输出，纯文本，QwenCloud 北京，推理服务：蚂蚁数科）；系列另有 Ling-3.0-flash-VL / Ring-2.6-1T 等（待补研）

### 华为昇腾（Huawei Ascend）

> 本分区聚焦国产 AI 芯片（NPU），华为公司级介绍与昇腾软件栈未建档。

- AI Infra: [昇腾系列](knowledge/huawei/ascend-series.md) — 950PR（HiBL 1.0 × 8 模块，128GB / 112GB，1.6TB/s / 1.4TB/s，Prefill + 推荐）/ 950DT（HiZQ 2.0 × 4 模块，144GB / 96GB，4TB/s，Decode + 训练），同一计算 Die 配两种自研内存；含 SKU 核数算力区间、在售整卡对应档位（Atlas 350 为 28 核 + 112GB 档）与 960 / 970 路标；跨厂商对比与销售打法见 [真武 vs 昇腾 950 竞争分析](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)

---

## 线：对比分析（阿里云视角）

- [Qoder vs Trae](alibaba-ai-hub/competitive-analysis/qoder-vs-trae/overview.md) ⭐ — 企业级 vs 个人开发者定位差异
- [Qwen4-Max / 3.8-27B vs Hy4](alibaba-ai-hub/competitive-analysis/qwen-vs-hy/overview.md) — 旗舰+开源双档 vs 1M视觉+Computer Use，SA 打法建议
- [Qwen vs Doubao](alibaba-ai-hub/competitive-analysis/qwen-vs-doubao/overview.md) — Qwen4-Max 当前代公开数据与任务成本 vs Doubao Agent/GUI 历史数据；双方当前版均 1M，新版能力需同任务实测
- [平头哥真武 vs 华为昇腾 950](alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md) — 训推一体 + 大容量 HBM + SAIL 主流框架兼容 vs 自研片上内存 PR / DT 分档 + CANN 生态；含带宽与显存口径警示、市场份额与 SA 打法
- [HappyWan vs Seedance 2.6](alibaba-ai-hub/competitive-analysis/happywan-vs-seedance/overview.md) — 阿里云 vs 字节视频生成：45 秒 / 70 参考 vs 30 秒 / 50 参考，1080P 定价（北京 CNY）与 Seedance 2.6 能力升级点，含销售打法与禁用话术

---

## 体：行业解决方案

- [IPC 智能安防](alibaba-ai-hub/ai-industry-solutions/vertical-ipc/overview.md) — 视频监控、AI 质检
- [短剧出海](alibaba-ai-hub/ai-industry-solutions/vertical-short-drama/overview.md) — Qwen3.8-27B 原生 VL 视频理解 + 16 语言内容生成 + OpenSearch SEO，30 天 156 万条
- [商业地产](alibaba-ai-hub/ai-industry-solutions/commercial-real-estate/overview.md) — AI 质检、合同审查、知识库、智能客服、Qoder 提效
- [企业自建 AI 推理平台](alibaba-ai-hub/ai-industry-solutions/enterprise-ai-platform/overview.md) ⭐ — Higress AI 网关 + 灵骏 GPU + QwenCloud Fallback；含 AWS 迁移案例

---

## 模板参考

- [AI 通用笔记模板](knowledge/ai-general-notes/_template.md)
- [公司介绍模板](knowledge/_general_company_intro_template.md)
- [MaaS 产品模板](knowledge/_maas_template.md)
- [产品模板](knowledge/_product_template.md)
- [对比分析模板](alibaba-ai-hub/competitive-analysis/_template.md)
- [解决方案模板](alibaba-ai-hub/ai-industry-solutions/_template.md)
