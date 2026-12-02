# DeepSeek 推理基础设施（DeepInfer + 昇腾适配）

> 最后更新: 2026-12-02
> 所属厂商: DeepSeek（深度求索）
> 产品类别: AI Infra（推理框架 / 算子库 / 国产芯片适配）
> 状态: Published（持续迭代中）

**定位**: DeepSeek 面向 V4.1 Flash 的**自研生产级推理栈**——底层算子库（TileLang / DeepGEMM / FlashMLA / DeepEP / TileKernels / DeepSelect）+ 顶层推理框架 DeepInfer，**英伟达 SM100 与华为昇腾 950 双平台并行维护**，是当前国产算力上最完整、且有真实线上数据背书的 LLM 推理软件栈
**适用**: 评估「DeepSeek 能否在昇腾上跑、跑得怎么样」；国产算力推理方案选型；理解 DeepSeek 推理系统架构（EPD 分离 / Wide-EP / 3FS KV Cache）
**不适用**: 直接拿来当通用推理框架（仅支持 DeepSeek-V4.1-Flash 一个模型；昇腾仅适配 950 系列）；完整在线服务（KV cache 系统、EPD 编排、负载均衡三件未开源）

## 一、一句话结论（2026-12-02 口径）

| 问题 | 结论 | 来源 |
|------|------|------|
| DeepSeek 有没有自研推理框架？ | 有，**DeepInfer**，支撑 DeepSeek 线上 V4.1 Flash 服务；2026-10-20 以 Apache 2.0 开源，**2026-12-01 开源昇腾生产级推理代码** | [DeepInfer README](https://github.com/deepseek-ai/DeepInfer)、[部署 Q&A](https://github.com/deepseek-ai/DeepInfer/blob/main/doc/inference_deployment_qa.md) |
| 国产 GPU 适配到什么程度？ | **仅华为昇腾 950 系列**（950DT 验证，需 aarch64 主机 + CANN 9.3）；其他国产卡（寒武纪 / 摩尔线程 / 海光等）未见 DeepSeek 官方适配 | DeepInfer / FlashMLA / DeepGEMM-Ascend README |
| 每卡能跑出多少？ | 算子层：稀疏注意力 Prefill **425 TFLOPS（98.5% 硬件极限）**、Decode **372 TFLOPS（86.1%）**；服务层：生产环境 98K 输入下 P50 TTFT **277 ms**、单流 **138 tokens/s**；商业层：每卡每小时收入 **$17.6**（昇腾 950DT）vs **$47.5**（SM100），约为英伟达的 **37%** | FlashMLA README、部署 Q&A、每经 |
| 六项昇腾组件分别是什么？ | TileLang（算子编程语言）、DeepGEMM-Ascend（矩阵乘）、DeepEP-Ascend（MoE 通信）、TileKernels（算子合集）、FlashMLA（稀疏注意力）、DeepSelect（TopK 选择），**与英伟达版本一一对应、API 一致** | 2026-09-30 开源公告、各仓库 README |

> ⚠️ **口径提醒**：「98.5% / 86.1%」是**单个算子**对硬件峰值的利用率，不是整机吞吐；「每卡每小时收入」是按**闲时价格 + 80% 负载**折算的营收口径，不是 tokens/s。对外沟通时三者不可混用。

## 二、DeepInfer：DeepSeek 自研推理框架

### 2.1 基本信息

| 项 | 内容 |
|------|------|
| 定位 | 支撑 DeepSeek 大规模生产服务的高性能推理框架（官方 README 原文：the high-performance inference framework that powers DeepSeek's large-scale production services） |
| 支持模型 | **仅 DeepSeek-V4.1-Flash**（默认 checkpoint `deepseek-ai/DeepSeek-V4.1-Flash-1017`） |
| 支持硬件 | NVIDIA **SM100** GPU（B200 / GB200，CUDA ≥ 13.2）；华为**昇腾 950** NPU（aarch64 主机，CANN 9.3） |
| 开源许可 | Apache 2.0（模型权重另为 MIT） |
| 出身 | 最初主要基于 **vLLM** 构建，参考 SGLang 与 TensorRT-LLM [来源: README Acknowledgments] |
| 时间线 | 2026-10-20 首次提交并宣布全面开源 → 2026-11-28 昇腾 950DT 性能更新 → **2026-12-01 昇腾生产级推理代码集中开源**（单次提交 259 个文件） |

### 2.2 能力清单

- 优化算子：FlashMLA、DeepGEMM、DeepEP、TileKernels、DeepSelect、自定义 TileLang kernel
- 并行：Attention **DP** / 均衡 CP；MoE **EP + EPLB**（专家并行 + 专家负载均衡）
- **DSpark** 推测解码 + 置信度调度验证（动态草稿长度，生产工作点吞吐 +4%~+7%）
- **SWA 有界重放**（Decoder 侧只重算最后 128 token，prefill 计算量近乎减半）
- 异步调度（零开销 batch scheduler，CPU 调度与设备执行重叠）
- **Batch-invariant 推理**（不同 batch 组合结果一致）+ **确定性采样**
- 结构化输出（regex / JSON schema / EBNF）
- 配套 **deepseek-recipe**（MIT）：多协议（Chat Completions / Responses / Messages）与 token 序列互转，处理逻辑与官方 API 对齐

### 2.3 生产架构（官方 Q&A 披露）

```
请求 → Entrypoint（前缀匹配 / 路由）
        ├─ VE 视觉编码器（单卡实例，可用便宜卡）
        ├─ Prefill（EP2–8 / DP2–8，普通 8 卡机）
        └─ Decode（EP64–128 Wide-EP，64–128 卡超节点）
        └─ KVCache Store（3FS 专用存储集群，~100 PiB SSD）
```

| 维度 | 口径 |
|------|------|
| 并行策略 | Prefill 用 HBM 允许的**最小** EP/DP；Decode 用**最大** EP/DP（Wide-EP）；TP、CP 暂不使用 |
| 最小部署单元 | 1P + 1D 可跑；实践中 P:D ≈ **1:1**；推荐 Decode ≥ EP64 → **最小高效单元 64 卡 Prefill + 64 卡 Decode** |
| KV Cache | 块 KV 存 3FS 集群（10+2 纠删码），每 GPU 约 **14.4 TB** 逻辑容量；TTL Agent 流量 **3 天** / Chatbot **7 天**；目标保留 >72 小时 |
| 跨机房 | KV 压缩后 P/D 跨机房可行，预算每 8 卡约 **400 Gbps** 互联 |
| 低精度 | 主 KV per-16 e4m3（类 NVFP4 无全局 scale）；Indexer KV 与 MoE 路由专家权重 MXFP4（per-32 ue8m0） |
| 负载均衡效果 | 线上约为理想均衡离线基准的 **80%** |

### 2.4 未开源部分（"生产级"的边界）

官方 README 明确列出构建完整推理服务**尚未包含**的三件：

1. KV cache 系统（与内部 3FS 基础设施耦合）
2. VE / Prefill / Decode 分离部署编排（引擎侧大部分功能已实现）
3. Prefill 与 Decode 的 DP 副本负载均衡

> 对企业的含义：`offline_inference.py` 拉起的是**离线推理**能力；要对外提供在线服务，存储、路由、调度需自建。

## 三、六项昇腾基础组件：各自作用与对应关系

2026-09-30 DeepSeek 集中开源六个昇腾组件，官方强调「与此前基于英伟达平台的开源工具一一对应」。其中四个是**原生跨平台项目新增昇腾后端**，两个是**为昇腾新建的独立仓库**（API 与英伟达版对齐）。

| 组件 | 作用（解决什么问题） | 英伟达对应 | 开源形态 | 关键性能（昇腾 950DT） |
|------|------|------|------|------|
| **TileLang** | 算子编程语言（DSL）：用类 Python 语法按「分块（tile）」描述算子，比直接写 CUDA 简单且不损性能；是整套体系的编译层 | 对标 CUDA 编程模型（原生跨平台） | 新增昇腾后端，运行时自动选择 | — |
| **DeepGEMM-Ascend** | 矩阵乘法（GEMM）核心库：所有线性层 / 专家计算的基础，含 MQA logits、MegaMoE 算子 | DeepGEMM | 昇腾独立仓库，API 完全兼容 | Dense GEMM 最高 **99.8%** 硬件极限；M-Grouped（MoE 专家）约 818–862 TFLOPS |
| **DeepEP-Ascend** | MoE 跨设备通信库：专家并行 all-to-all 的 **dispatch（分发 token 给专家）/ combine（回收专家输出）**，支持 FP8 dispatch | DeepEP | 昇腾独立仓库，buffer API 对齐 | Dispatch EP8 **373–375 GB/s**、EP32 335–340、EP128 313–320；≤EP32 达物理带宽上限 **90%–95%** |
| **TileKernels** | 基于 TileLang 的算子合集：MoE 路由、Engram、量化、mHC（流形超连接）等训练推理常见操作 | TileKernels（原生跨平台） | 新增昇腾支持 | — |
| **FlashMLA** | 多头潜在注意力（MLA）+ **DSA 稀疏注意力**的高效算子，服务 Prefill 与 Decode | FlashMLA（原生跨平台） | 新增昇腾 kernel + 融合算子 | 稀疏 Prefill **425 TFLOPS（98.5%）**、Decode **372 TFLOPS（86.1%）** |
| **DeepSelect** | DSA 稀疏注意力与采样器专用 **TopK** 算子（从候选中选最相关的 token） | DeepSelect（原生跨平台） | 新增昇腾 TopK kernel | 相对 `torch.topk` 加速 **2–20 倍** |

> 补充：DeepEP-Ascend 运行时通过 **DeepJIT**（DeepSeek 另一开源仓库）编译昇腾内核；有解读将其视为「通信 / 计算 / 编译」三层之外的第三块拼图。

### 3.1 为什么是这六件（之所以然）

一次 MoE 模型前向的时间去向，决定了需要优化哪六件事：

1. **矩阵乘**占算力大头 → DeepGEMM-Ascend（专家与投影层）+ FlashMLA（注意力的 QK^T / PV）
2. **注意力**在长上下文下是访存瓶颈 → FlashMLA 稀疏注意力 + DeepSelect（决定哪些 token 参与注意力）
3. **MoE 把 token 路由到其他卡的专家** → 通信成为新瓶颈 → DeepEP-Ascend
4. 以上算子都要**有人写** → TileLang（语言）+ TileKernels（现成算子）
5. 昇腾与英伟达的**缩放因子存储格式不同**（每对 UE8M0 沿 K 维打包进 int16、MN-major 排列），必须单独移植 → 这就是 DeepGEMM-Ascend / DeepEP-Ascend 要建独立仓库的原因

> 迁移成本设计：六个组件的**安装包名与调用方式与英伟达版本保持一致**，开发者从 NVIDIA 迁到昇腾基本不用改代码，换环境重装即可。

### 3.2 性能演进：9 月首版 → 11 月底更新

| 指标 | 2026-09-30 首版 | 2026-11-26 更新 | 利用率变化 |
|------|------|------|------|
| FlashMLA 稀疏 Prefill | 410 TFLOPS（95%） | **425 TFLOPS** | → **98.5%** |
| FlashMLA 稀疏 Decode | 360 TFLOPS（83%） | **372 TFLOPS** | → **86.1%** |
| FlashMLA 融合算子（norm+RoPE+attn+RoPE+cast） | — | Prefill 406 / Decode 350 TFLOPS | 新增 |
| DeepEP-Ascend Dispatch 带宽 | EP8 373–375 GB/s | 同左 | ≤EP32 物理上限 90%–95% |

> **怎么读这两个百分比**：任何硬件实际算力都低于理论峰值，业内经验是算子能跑满七成已算优秀。注意力算子访存模式复杂，比规则矩阵乘更难打满——Prefill 98.5% 意味着这块芯片的算力被「吃干榨尽」；Decode 是逐 token 生成、访存碎片化，利用率天然低一截，86.1% 是对内存子系统细抠的结果。

## 四、昇腾 vs 英伟达：每卡能跑出多少

### 4.1 三个口径的对比（均为 DeepSeek 官方或官方转述）

| 口径 | 昇腾 950DT | NVIDIA（SM100 / B200） | 昇腾占比 | 来源 |
|------|------|------|------|------|
| **算子层**：稀疏注意力 Prefill | 425 TFLOPS | 1350 TFLOPS（媒体转述 FlashMLA 须知） | ≈ 31.5% | 凤凰网科技 |
| **算子层**：稀疏注意力 Decode | 372 TFLOPS | 1024 TFLOPS | ≈ 36.3% | 凤凰网科技 |
| **算子层**：融合算子 Prefill / Decode | 406 / 350 TFLOPS | 1460 / 950 TFLOPS（B200, CUDA 13.3） | ≈ 28% / 37% | FlashMLA README |
| **商业层**：每加速器小时收入（闲时价） | **$17.6**（950DT-PC16 UBL128） | **$47.5**（SM100） | **≈ 37%** | 部署 Q&A |
| **商业层**：每卡每小时收入（人民币） | ¥117.9（80% 负载） | ¥318.1（未具名竞品） | ≈ 37.1% | 凤凰网科技 / 每经 |

> 关于「竞品」：凤凰网科技称媒体综合公开资料推测为 B200 或 GB200，**DeepSeek 官方未具名**。

### 4.2 昇腾 950DT 上的生产服务指标（V4.1 Flash）

| 指标 | 数值 | 条件 |
|------|------|------|
| 平均输入长度 | 98K tokens | 重度推理 / Agent 调用场景 |
| P50 首字时延（TTFT） | **277 ms** | P90 459 ms |
| 单流输出速度 | **138 tokens/s** | — |
| 集群规模 | 单集群 **155 万亿 tokens/天** | DeepSeek 官方 Q&A（未区分昇腾 / 英伟达占比） |
| 官方基准拓扑 | Prefill **8 NPU** + Decode **64 NPU**，同一 scale-up 域 | SM100 对应为 4 GPU + 64 GPU |

### 4.3 硬件要求（昇腾路线）

- 昇腾 950 系列 NPU（DeepInfer / FlashMLA / DeepGEMM-Ascend 均在 **950DT** 验证）+ **aarch64** 主机
- **CANN 9.3**（DeepGEMM-Ascend 性能数据在 CANN 9.20 测得；DeepEP-Ascend 在 9.2.0）
- Linux、GCC ≥ 13.0、Python 3.12；PyTorch 2.13 + torch_npu 2.13
- DeepEP-Ascend 满带宽依赖 Atlas 850E **Q3 商用版 HDK**（华为计划 2026-10 中旬开放）；README 数据基于提供给 DeepSeek 的 PoC 版 HDK，早期版本用户可能观察到带宽偏低
- 首次运行需编译模型与算子 kernel，可能超过 20 分钟（非卡死）

### 4.4 昇腾路线的已知限制

- Engram 的 CPU offload 在 NPU 上**尚不支持**，全部驻留 NPU 显存
- Decode 推荐 EP64 以上 → 最小高效单元 **128 卡**（64P + 64D），小规模部署不经济
- 在线服务三件（KV cache / EPD 编排 / 负载均衡）未开源
- 仅昇腾 950 系列；其他昇腾代际与其他国产品牌未建立 kernel 支持

## 五、为什么 DeepSeek 要给别人的芯片写优化（之所以然）

1. **算力供给确定性**：英伟达产能与出口管制不可控，昇腾是「确定能拿到的算力」，代价是软件生态要自己补——DeepSeek 用开源把这份代价摊薄给全行业。
2. **架构与算子协同**：V4.1 Flash 的 CED 架构、MXFP4 低精度、DSA 稀疏注意力都是 DeepSeek 自己定义的，通用框架（vLLM / SGLang）适配滞后；自研 DeepInfer 可让模型与 kernel 同步演进（官方称内部版与开源版端到端差距 ≤5%）。
3. **商业账**：按闲时价，昇腾每卡每小时收入约为 SM100 的 37%，但昇腾租金显著更低；有分析据此得出昇腾收入留存比例（86.6%）高于竞品（79%）——**该测算来自媒体 / 社区，非官方口径**。
4. **下一步**：多家媒体称 DeepSeek 将基于**下一代昇腾芯片训练新一代模型**，挑战从「国产芯片推理」升级到「国产芯片训练」[⚠️ 待官方确认]。

## 六、对企业选型的含义

| 问题 | 回答 |
|------|------|
| 客户问「DeepSeek 能在国产卡上跑吗？」 | 能，官方路径是 **昇腾 950 + DeepInfer**（Apache 2.0）或社区路径 **vLLM-Ascend**（已有 V4.1-Flash 教程）；仅限昇腾 950 系列 |
| 能否直接替代现有 vLLM 集群？ | 不能。DeepInfer 仅支持 V4.1-Flash 一个模型，且缺在线服务三件套；定位是「DeepSeek 模型专用路径」而非通用框架 |
| 最小经济规模？ | 推理侧 64 卡 Prefill + 64 卡 Decode（128 卡起），再加 3FS KV cache 存储集群 |
| 性能预期怎么给？ | 用「约为英伟达同代 1/3 吞吐」做保守估算（算子层 28%–37%，商业层 37%），并强调这是 2026-11 底的最新数据、仍在迭代 |

## 参考资料

- [DeepInfer GitHub README](https://github.com/deepseek-ai/DeepInfer)（支持模型 / 硬件 / 特性 / 2026-11-28 更新 / 基准拓扑 / 未包含组件）
- [DeepInfer 推理部署 Q&A](https://github.com/deepseek-ai/DeepInfer/blob/main/doc/inference_deployment_qa.md)（生产架构、155 万亿 tokens/天、$17.6 vs $47.5、3FS KV cache、并行策略）
- [FlashMLA GitHub README](https://github.com/deepseek-ai/FlashMLA)（2026-09-30 / 2026-11-26 昇腾算子性能、融合算子 B200 对比）
- [DeepGEMM-Ascend GitHub README](https://github.com/deepseek-ai/DeepGEMM-Ascend)（Dense / Grouped GEMM 性能表、缩放因子格式差异）
- [DeepEP-Ascend GitHub README](https://github.com/deepseek-ai/DeepEP-Ascend)（Dispatch / Combine 带宽表、HDK 依赖）
- [DeepSeek 开源昇腾基础组件：6 个项目分别是什么（鲲鹏昇腾开发者社区，2026-09-30）](https://hwcomputing.csdn.net/6abc7661ad85947e68cd29ad.html)（六组件定位与英伟达对应表、DeepSelect 2–20×）
- [InfoQ：DeepSeek 开源昇腾平台基础设施组件（2026-09-30）](https://www.infoq.cn/article/t5i2Yv2z0LwIbK36lteR)
- [每日经济新闻：DeepSeek 开源生产级昇腾推理代码（2026-12-01）](https://www.nbd.com.cn/articles/2026-12-01/4664910.html)（98K 输入 / P50 277 ms / 138 tokens/s / ¥118 每卡每小时）
- [凤凰网科技：DeepSeek 揭秘！昇腾每卡每小时挣 118 元（2026-12-02）](https://tech.ifeng.com/c/8yVBvU1zY2I)（117.9 vs 318.1、FlashMLA B200 对比、六项组件与 11 月底性能更新）
- [七牛云：DeepInfer 是什么、怎么部署、哪些组件还没开源（2026-12-01）](https://news.qiniu.com/articles/deepinfer-deepseek-ascend-inference-guide)（259 文件提交、部署步骤、未开源组件表）
- [搜狐：98.5% 的峰值利用率；DeepSeek 又给昇腾压榨了一轮（2026-11-28）](https://www.sohu.com/a/1108433345_116365)（410→425 / 360→372 性能演进、DeepJIT）
- [腾讯云开发者社区：DeepSeek 开源推理框架 DeepInfer（2026-10-22）](https://developer.cloud.tencent.com/article/2766514)（CANN / CUDA 版本要求）
- 相关文档：[DeepSeek V 系列](../deepseek-v-series.md) · [DeepSeek 公司分析](../general_intro.md) · [推测解码](../../ai-general-notes/speculative-decoding.md) · [vLLM](../../ai-general-notes/inference-serving-stack/vllm.md)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-02 | 新建文档：DeepInfer 推理框架（10-20 开源 / 12-01 昇腾生产级代码）、六项昇腾组件作用与对应关系、9 月→11 月性能演进（FlashMLA 425 / 372 TFLOPS）、昇腾 vs 英伟达三口径对比（$17.6 vs $47.5）、部署要求与企业选型含义 |
