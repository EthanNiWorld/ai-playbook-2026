# 昇腾系列（Ascend）

> 最后更新: 2026-12-11
> 所属厂商: 华为（海思半导体）
> 产品类别: AI Infra / 国产 AI 芯片（NPU）
> 状态: Published

<!-- SUMMARY_START -->
**定位**：华为国产 AI 芯片产品线建档——以昇腾 950 系列（950PR / 950DT）为主，按《昇腾950 NPU架构白皮书》与华为官方口径收录内存分档、算力、SKU、互联与路标（960 / 970）
**适用**：国产算力选型、昇腾与真武 / NVIDIA 的规格对照、昇腾 950 型号与 SKU 辨识
**不适用**：跨厂商横向选型结论与销售打法（见 [真武 vs 昇腾 950 竞争分析](../../alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)）；华为公司级介绍与昇腾软件栈实操（本文未覆盖）
**竞品**：阿里云平头哥真武系列、NVIDIA H20 / H200、寒武纪思元系列
**常搭配**：[真武 vs 昇腾 950 竞争分析](../../alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)（跨厂商对照） · [Prefill / Decode 瓶颈](../ai-general-notes/inference-serving-stack/prefill-decode-bottlenecks.md)（PR / DT 分治的负载依据） · [DeepSeek 推理基础设施](../deepseek/gpu-infra/deepseek-inference-infra.md)（950 上的模型侧适配）
<!-- SUMMARY_END -->

## 产品原理解析

### 一句话定位

昇腾 950 系列是**同一颗计算 Die 配两种自研内存**形成的双 SKU 芯片：950PR 面向推理 Prefill 与推荐（算力密集），950DT 面向推理 Decode 与训练（带宽密集）。（来源：[华为全联接大会 2025 徐直军主题演讲](https://www.huawei.com/cn/news/2025/9/hc-xu-keynote-speech)）

### 950 系列规格事实卡

下表为白皮书公开口径；页码级数值经华为 CANN 开源知识库卡片转引（见文末「信源说明」）。

| 项 | 昇腾 950PR | 昇腾 950DT |
|----|-----------|-----------|
| 高速片上内存 | 自研 **HiBL 1.0**，合封 **8 个**内存模块 | 自研 **HiZQ 2.0**，合封 **4 个**内存模块 |
| 容量 | 最高 **128GB**，SKU 档 **112GB** | 最高 **144GB**，SKU 档 **96GB** |
| 带宽 | **1.6TB/s**；112GB 档 **1.4TB/s** | **4TB/s**；96GB 档带宽不变 |
| 面向场景 | 推理 Prefill、推荐业务 | 推理 Decode、训练 |
| AI 子系统（每个 1 Cube + 2 Vector 核） | 满片 36 个；SKU 为 32 / 28 核 | 满片 36 个；SKU 为 36 / 32 / 28 核 |
| MXFP4 算力（TFLOPS） | 1784（32 核）/ 1561（28 核） | 2007 / 1784 / 1561（36 / 32 / 28 核） |
| FP8 / HiF8 / MXFP8 算力（TFLOPS） | 919 / 804 | 1034 / 919 / 804 |
| BF16 / FP16 算力（TFLOPS） | 486 / 425 | 547 / 486 / 425 |
| L2 Cache | 128MB（SKU 档 112MB） | 128MB |
| 片间互联 | 灵衢 2.0，2TB/s（官方口径，较 910C 提升 2.5 倍） | 同左 |
| 封装 | 多 Die 合封：2 个 AI Die + 2 个 IO Die + 内存模块 | 同架构，内存模块数不同 |
| 上市 | 2026 年 Q1 推出（发布时路标）；首款整卡为 Atlas 350 加速卡 | 发布时路标为 2026 年 Q4 |

> 算力为 Cube + Vector 合计的厂商峰值口径。发布会宣传的「FP8 1 PFLOPS / MXFP4 2 PFLOPS」是取整值，对应上表 919–1034 与 1784–2007 TFLOPS。（来源：华为主题演讲；CANN 知识库转引白皮书表 3-1）

### 芯片上限 ≠ 在售整卡规格

白皮书给的是**芯片各 SKU 的上限**，实际整卡产品用的是其中一档，两者不矛盾：

| 产品形态 | 对应 SKU | 内存 | 算力 |
|---------|---------|------|------|
| Atlas 350 加速卡（950PR） | 28 核档 | 112GB @ 1.4TB/s | 1561 TFLOPS MXFP4 / 804 TFLOPS FP8 |
| Atlas 650E 整机（950DT，8 卡） | 28 核档 | 8 × 96GB @ 4TB/s | 12.48 PFLOPS MXFP4（整机） |

> 来源：鲲鹏昇腾开发者社区《2026 国产 AI 芯片规格与路线分析》（2026-12-03，转述昇腾官网产品页）；Atlas 350 的 1.56P / 1.4TB/s 另有展会报道旁证。昇腾社区硬件页为 JS 渲染，本次未能直接读取整卡规格表，采购前请以官网型号页复核。

### 底层原理（通俗版）

- **为什么要分两颗**：Prefill 一次处理整段输入，是矩阵乘密集型，吃算力、不太吃带宽；Decode 每生成一个 token 都要把权重和 KV Cache 读一遍，吃带宽。同一颗芯片同时伺候两种负载，总有一部分的内存成本花在用不上的地方。950PR 用低成本的 HiBL 1.0 压低 Prefill 与推荐的投资，950DT 用 HiZQ 2.0 把带宽拉到 4TB/s。（来源：华为主题演讲）
- **模块多不等于带宽高**：950PR 有 8 个内存模块但总带宽 1.6TB/s，950DT 只有 4 个却有 4TB/s。按均值折算，单个 HiBL 模块约 200GB/s，单个 HiZQ 模块约 1TB/s，两者是不同的内存技术，模块数只决定可挂的容量。（折算值为本文推算，非官方数字）
- **容量降档不等于带宽等比下降**：950DT 的 96GB 档仍是 4TB/s，950PR 的 112GB 档为 1.6TB/s 的 87.5%。容量档位与带宽档位是两个独立维度，选型时应分开看。（来源：[快科技白皮书报道](https://finance.sina.com.cn/tech/roll/2026-06-12/doc-iniazyeh5485624.shtml)）
- **950DT 的 144GB / 96GB 是同一颗 die 的两种层数启用档**：4 个 HiZQ 2.0 模块数不变、接口位宽不变，变的只是每个 stack 启用多少层 die，因此两档带宽都是 4TB/s。按单 stack 口径折算：144GB = 3GB/die × 12-Hi = 36GB/stack × 4 stack；96GB = 3GB/die × 8-Hi = 24GB/stack × 4 stack，即每 stack 少启用 4 层、4 个 stack 共少 16 层。带宽由 stack 数 × 接口位宽决定，与堆叠层数无关。（折算值与层数为本文推算，非官方数字）
- **为什么降档值是 96GB 而不是 108GB**：若走「废掉整 stack」路线，3 stack × 36GB = 108GB，带宽会掉到 3TB/s，与「96GB 档带宽不变」直接冲突。白皮书给 96GB 且带宽不变，恰好说明该档走的是层级屏蔽而非 stack 级屏蔽，设计上以保住 4TB/s 为约束。（本文推算）
- **950PR 的降档与 950DT 不是同一机制**：950PR 的 112 / 128 = 1.4 / 1.6 = 87.5%，容量与带宽同比例下降，指向模块维度的屏蔽（8 个 HiBL 模块按 7 个计：7 × 16GB = 112GB、7 × 200GB/s = 1.4TB/s）；950DT 的 96GB 档 stack 数未变，带宽才得以保持。跨 SKU 引用降档逻辑时不能互相套用。（折算值为本文推算，非官方数字）

> 上述层数与 3GB/die 为按 HBM 惯例的类比推算：HiZQ 2.0 是华为自研内存而非 JEDEC HBM，单 stack die 容量与堆叠层数无官方公开值；「少启用几层」的具体实现（堆叠前 KGD 筛选直接做 8-Hi，或堆 12 层后电学屏蔽坏层）白皮书未公开，两种机制对「带宽不变」的结论无影响。HAMi 转述的 SKU 表另列有 56GB 等档位（56 ÷ 4 stack = 14GB，非 3GB 整数倍），3GB/die 假设未必覆盖全部档位。

- **为什么自研内存**：官方定位 HiBL 1.0 为「相比高性能、高价格的 HBM3e/4e 大幅降低投资」的低成本 HBM。对国产芯片而言，内存供应同时是成本问题和产能问题。（来源：华为主题演讲）

### 核心限制

| 限制项 | 具体值 | 说明 |
|--------|--------|------|
| 软件生态 | 需迁移至 CANN / MindSpore，不能直接运行 CUDA 代码 | 生态迁移是主要切换成本，需在自有模型上实测 |
| 路标稳定性 | 950DT 发布时路标为 2026 Q4；2026-06 有「8 月上华为云」的计划口径，2026-10 的访谈转述称超节点仍在测试、规模供货预计年底或明年初 | 时间口径多次变化，以官方上市公告为准 |
| 第三方评测 | 本次检索未见 MLPerf 等受控横评中的昇腾 950 成绩 | 公开的对标 H20 / H200 数据多为厂商自测 |
| 页码级数值 | 白皮书 PDF 原文本次未能全文解析 | 见文末「信源说明」，引用前建议回原 PDF 复核 |

## 适用边界分析

### ✅ 适用场景

| 场景 | 说明 | 典型客户/案例 |
|------|------|--------------|
| Prefill 推理、推荐系统 | 950PR：算力优先、低成本内存 | 电商与内容平台推荐、长上下文首 token |
| Decode 推理、训练 | 950DT：4TB/s 带宽，面向带宽密集负载 | [DeepSeek 推理基础设施](../deepseek/gpu-infra/deepseek-inference-infra.md) 收录了 950 上的适配实测 |
| 国产化集群 | Atlas 950 超节点（发布口径：8192 张 950DT 卡） | 华为云昇腾 950 智算集群服务（2026-09 国内商用，媒体口径） |

### ❌ 不适用场景

| 场景 | 不适用原因 | 替代方案 |
|------|-----------|----------|
| 依赖 CUDA 专有算子的存量服务 | 需重写或迁移算子，迁移成本可能超过硬件差价 | 先做算子覆盖度评估，或继续使用 NVIDIA 平台 |
| 需要 128GB / 144GB 大容量的单卡部署 | 在售整卡为 112GB / 96GB 档，上限档的供货情况未确认 | 多卡切分，或确认所能采购到的具体 SKU |

### ⚠️ 常见误解

| 误解 | 事实 |
|------|------|
| 950PR 只有 128GB 一个容量，「112GB」是媒体笔误 | 112GB 与 1.4TB/s 是白皮书列出的官方 SKU 档位，Atlas 350 整卡即为此档；128GB / 1.6TB/s 是上限档 |
| 型号写着 950DT 就是 36 核满配 | 950DT 有 36 / 32 / 28 核三档，950PR 有 32 / 28 核两档，核数需按设备实际读取 |
| 用 FLOPS 比较 PR 与 DT 可分高下 | 两者算力档位有重叠（32 核档算力相同），差异主要在内存子系统，应按负载类型选 |
| 白皮书里的最高算力就是买到手的算力 | 在售整卡对应的是 28 核档，峰值算力低于满片 |

## 关键配置与最佳实践

### 踩坑记录

| 问题 | 原因 | 解决方案 | 记录日期 |
|------|------|----------|----------|
| 按型号名推算 AI 核数或可用内存 | 同一型号名下有多个 SKU，核数与内存由熔断配置决定 | 读取该 SKU 的完整 `soc_version` 对应的 `platform_config` ini 中的 `ai_core_cnt` 等字段；不要用 family 级的短版本名作键（来源：[CANN 知识库 950DT/950PR 差异卡](https://gitcode.com/cann/cannbot-knowledge/blob/master/knowledge/common/platforms/concepts/ascend950dt_vs_pr_overrides.md)，含 950DT_9582 实测：32 核、96GB） | 2026-12-10 |

## 路线图

| 芯片 | 发布时路标 | 相对 950 的变化 |
|------|-----------|----------------|
| 昇腾 950PR / 950DT | 2026 Q1 / 2026 Q4 | FP8 1 PFLOPS、FP4 2 PFLOPS，互联 2TB/s |
| 昇腾 960 | 2027 年四季度 | 算力、带宽、容量、互联端口数翻倍，支持自研 HiF4 |
| 昇腾 970 | 2028 年四季度 | FP4 / FP8 算力与互联带宽再翻倍，访存带宽至少提升 1.5 倍 |

> 来源：华为全联接大会 2025 主题演讲（2025-09-18）。这是发布时口径，后续如有调整以华为官方公告为准。

## 竞品快速对照

昇腾与真武 M890 / V900 的跨厂商对照表统一维护在 [真武 vs 昇腾 950 竞争分析](../../alibaba-ai-hub/competitive-analysis/zhenwu-vs-ascend/overview.md)，真武单厂商规格见 [平头哥真武系列](../../alibaba-ai-hub/ai-infra/alibaba-domestic-gpu.md)，本文不重复。

## 信源说明

- 白皮书原文为 PDF，本次抓取只拿到二进制、未能解析正文。事实卡中的页码级数值取自华为 CANN 开源知识库对白皮书的转引（其标注了白皮书页码与 PDF 的 SHA-256），并与以下来源交叉核对一致：华为官方主题演讲（144GB / 4TB/s、互联 2TB/s、1P / 2P）、快科技白皮书报道（112GB / 96GB 两档、PR 带宽 1.4TB/s）、昇腾社区产品页搜索摘要（950PR 最大 1784 TFLOPS）。引用具体页码前请回原 PDF 复核。
- 第三方 HAMi 文档转述的厂商 SKU 对比表列出了更多容量档（56–144GB），白皮书公开口径只列 144GB / 96GB 两档，其余档位未在白皮书核实。

## 参考资料

- [《昇腾950 NPU架构白皮书》PDF（华为官方）](https://public-download.obs.cn-east-2.myhuaweicloud.com/ascend/%E6%98%87%E8%85%BE950%20NPU%E6%9E%B6%E6%9E%84%E7%99%BD%E7%9A%AE%E4%B9%A6.pdf)
- [徐直军华为全联接大会 2025 主题演讲：超节点互联技术与昇腾芯片路标](https://www.huawei.com/cn/news/2025/9/hc-xu-keynote-speech)（2025-09-18）
- [昇腾社区：Ascend 950PR 产品页](https://www.hiascend.com/hardware/processor)（JS 渲染页）
- [CANN 知识库：950DT 与 950PR 差异与 SKU 表](https://gitcode.com/cann/cannbot-knowledge/blob/master/knowledge/common/platforms/concepts/ascend950dt_vs_pr_overrides.md)（转引白皮书）
- [cann-bench：950PR / 950DT 硬件常量与互联口径](https://gitcode.com/cann/cann-bench/blob/master/docs/hap_thw_model/mc2_a5.md)
- [HAMi：Ascend950DT SKU 参考](https://project-hami.io/zh/docs/userguide/ascend-device/examples/950dt-sku-reference)
- [快科技：华为昇腾 950 白皮书公布（新浪科技转载）](https://finance.sina.com.cn/tech/roll/2026-06-12/doc-iniazyeh5485624.shtml)（2026-06-11）
- [鲲鹏昇腾开发者社区：2026 国产 AI 芯片规格与路线分析](https://hwcomputing.csdn.net/6b110d8a40858c2d881fdb6f.html)（2026-12-03，社区分析）
- [搜狐：昇腾 950 NPU 架构白皮书摘要](https://www.sohu.com/a/1034057245_121752158)（2026-06-09，二手转述）

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-11 | 补充：950DT 的 144GB / 96GB 容量档机制（4 stack × 每 stack 有效层数，层数降档不改带宽；排除 108GB 的 stack 级屏蔽路线）、950PR 降档走模块维度屏蔽的对照；层数与 3GB/die 明确标注为推算 |
| 2026-12-10 | 链接修正：三处「跨厂商对照」引用由真武单厂商文档改指 competitive-analysis/zhenwu-vs-ascend/overview.md（跨厂商对照表与销售打法） |
| 2026-12-10 | 新建：昇腾 950 系列（950PR / 950DT）白皮书规格建档——内存模块数与容量 / 带宽分档、分格式算力、SKU 核数、在售整卡对应档位、常见误解与 SKU 读取踩坑；收录 960 / 970 发布时路标 |
