# NVIDIA

> 最后更新: 2026-12-28
> 状态: Published

<!-- SUMMARY_START -->
**定位**: 覆盖 GPU、机柜系统、互联、软件与开放模型的全栈 AI 基础设施厂商；Nemotron 是其自有开放模型族。
**核心产品**: 数据中心 GPU 与 NVL72 系统、NVLink / 网络、CUDA / NeMo / NIM / Dynamo、Nemotron，以及 GeForce / RTX 产品。
**当前重点**: AI 数据中心已成为主要收入来源；供给评估需同时看物理 GPU 出货、芯片 TDP、理论算力和实际上线容量，而非只看卡数。
<!-- SUMMARY_END -->

> 出货与市场份额主要来自 Epoch AI 估算，不是 NVIDIA 逐型号官方披露；本文出货统计截至 2026-10-25，市场与预测数据使用前需复核。

## 公司概况

- **成立**：1993-04-05，由 Jensen Huang、Chris Malachowsky、Curtis Priem 联合创立。[NVIDIA 官方公司时间线](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/)
- **总部**：美国 Santa Clara。[NVIDIA 年报与 SEC 文件入口](https://investor.nvidia.com/financial-info/annual-reports-and-proxies/default.aspx)
- **性质**：上市公司，NASDAQ 股票代码 NVDA。[NVIDIA 财报入口](https://investor.nvidia.com/financial-info/financial-reports/default.aspx)
- **主营业务**：从 GPU 与加速计算扩展到数据中心系统、网络、AI 软件、开放模型和 AI 工厂基础设施。官方将自身定位为“full-stack AI infrastructure company powering the world's AI factories”。[NVIDIA 公司简介](https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/corporate-nvidia-in-brief.pdf)

## 创始团队与核心领导层

| 人物 | 创立时角色 / 现任职务 | 任职或变动时间 | 来源 |
|------|----------------------|----------------|------|
| Jensen Huang | 联合创始人；President、CEO、董事 | 1993 年联合创立；2026-11-23 复任上述职务 | [公司时间线](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/) · [复任公告](https://nvidianews.nvidia.com/news/nvidia-board-reinstates-jensen-huang-as-president-ceo-and-board-director) |
| Chris Malachowsky | 联合创始人 | 1993-04-05 | [公司时间线](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/) |
| Curtis Priem | 联合创始人 | 1993-04-05 | [公司时间线](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/) |
| Colette Kress | EVP、CFO；曾短暂担任 interim CEO | 2026-11-12 接任 interim CEO；2026-11-23 Huang 复任 | [领导层变动公告](https://nvidianews.nvidia.com/news/nvidia-announces-ceo-transition) · [复任公告](https://nvidianews.nvidia.com/news/nvidia-board-reinstates-jensen-huang-as-president-ceo-and-board-director) |

## 愿景与使命

- 官方公司口径强调以加速计算应对其他方式难以解决的问题，并将 AI 与数字孪生作为改变行业的重要方向。[NVIDIA 公司页](https://www.nvidia.com/en-us/about-nvidia/)
- 当前 AI 基础设施口径强调为“AI factories”提供全栈能力；这意味着其目标不仅是交付芯片，还包括可提高有效算力的系统、互联和软件。[NVIDIA 公司简介](https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/corporate-nvidia-in-brief.pdf)

## 关键产品矩阵

| 产品 / 系列 | 定位与分工 | 当前状态 | 产品档案 / 来源 |
|-------------|------------|----------|-----------------|
| 数据中心 GPU 与 NVL72 系统 | Ampere、Hopper、Blackwell / Blackwell Ultra、Vera Rubin；从单卡扩展到机柜级计算 | 当前核心基础设施产品线 | [NVIDIA 数据中心](https://www.nvidia.com/en-us/data-center/) |
| NVLink 与网络 | GPU 间互联、集群网络与机柜级系统协同 | 数据中心系统的重要组成部分 | [NVIDIA 公司简介](https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/corporate-nvidia-in-brief.pdf) |
| CUDA / NeMo / NIM / Dynamo / AI Enterprise | 加速计算、模型定制、推理微服务、分布式推理与企业支持 | 当前软件栈 | [Nemotron 与构建模块](https://www.nvidia.com/en-us/ai-data-science/foundation-models/nemotron/) |
| Nemotron | 面向长时 Agent 的多模态开放模型族，覆盖推理、视觉、语音、检索与安全 | 当前开放模型线；Nemotron 4 新家族于 2026-12-01 宣布 | [Nemotron 官方页](https://www.nvidia.com/en-us/ai-data-science/foundation-models/nemotron/) · [Nemotron 4 公告](https://nvidianews.nvidia.com/news/nvidia-open-models-advance-frontier-for-enterprises-and-industries) |
| GeForce / RTX | 消费、游戏、图形与边缘侧 GPU | 当前产品族；不计入本文数据中心 GPU 出货估算 | [Epoch 统计边界](https://epoch.ai/data/ai-chip-sales-documentation/methodology) |

> `Nemotron-4 340B` 是 2024 年历史型号名称，不与 2026 年宣布的 Nemotron 4 新家族混用。

## 战略动态

1. **从芯片供应商转为全栈 AI 基础设施商**：GPU、CPU、NVLink / 网络、NVL72、CUDA、NeMo、NIM、Dynamo 与 Nemotron 共同构成产品边界，收入不能按“卡数 × 单卡价格”理解。[NVIDIA 公司简介](https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/corporate-nvidia-in-brief.pdf)
2. **收入高度集中于 AI 数据中心**：FY2026 Data Center 约占总收入 90%，Q3 FY2027 单季约占 93%（按官方收入派生计算）。[NVIDIA 财报入口](https://investor.nvidia.com/financial-info/financial-reports/default.aspx)
3. **开放模型服务硬件与软件生态**：Nemotron 开放权重、训练数据和训练技术，并可经 NIM 部署。研判：其主要战略价值是降低下游定制门槛、提供参考工作负载并带动硬件和软件采用，不应据此宣称模型已成为主要独立收入来源。[Nemotron 官方页](https://www.nvidia.com/en-us/ai-data-science/foundation-models/nemotron/)

## 技术演进与研究影响力

### 核心产品与模型技术演进

| 版本 / 阶段 | 核心技术变化 | 独创性 | 能力 / 成本影响 | 来源 |
|-------------|--------------|--------|-----------------|------|
| 1999 GPU | 官方称发明 GPU，为后续加速计算奠定硬件基础 | 官方称首创 | 扩展图形与并行计算能力 | [公司时间线](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/) |
| 2006 CUDA | 向科学与研究开放 GPU 并行处理能力 | 🔧 组合创新 | 将硬件能力转化为通用开发生态 | [公司时间线](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/) |
| Blackwell / Blackwell Ultra | B200 / B300 与 GB200 / GB300 系统协同，出货统计采用系统内物理 GPU 数 | ⚙️ 工程优化 | 单卡 TDP 与理论算力上升，机柜、网络和供电的重要性提高 | [Epoch chip types](https://epoch.ai/data/ai_chip_sales_chip_types.csv) |
| Vera Rubin | 进入 Rubin GPU 出货估算，继续提高单卡 TDP 与 Dense FP8 纸面峰值 | ⚙️ 工程优化 | 理论算力增长不能等同实际 Token 吞吐或已上线容量 | [Epoch Rubin 分析](https://epoch.ai/latest/nvidia-rubin-ai-compute-buildout) |
| Nemotron 4 | 新开放模型家族与 Agent 工作负载、数据及部署工具结合 | 🔧 组合创新 | 强化模型—软件—硬件协同；具体型号规格另建产品档案 | [Nemotron 4 公告](https://nvidianews.nvidia.com/news/nvidia-open-models-advance-frontier-for-enterprises-and-industries) |

### 技术方向研判

- **持续投入**：从单卡峰值转向机柜级系统、互联、软件和模型协同，以有效算力而非单颗参数竞争。
- **供给衡量变化**：跨代比较需并列颗数、TDP 与理论算力；实际部署还要检查建筑、电力、网络、安装进度、利用率和退役情况。
- **模型开放边界**：Nemotron 的开放权重、数据与训练技术有利于生态复用，但公司页不替代逐型号事实卡；型号、规格、接入和生命周期需另行维护。

## 商业与经营数据

> NVIDIA 财年比日历年提前约 11 个月，例如 FY2026 截至 2026-01-25。下表为官方财报实际值；不能与下一节的日历年出货直接相除计算单卡收入。

单位：亿美元（USD 100M），按官方十亿美元值换算并保留一位小数。

| 财年 / 季度 | 截止日 | 总收入 | Data Center 收入 | 状态与其他官方口径 | 来源 |
|-------------|--------|--------|------------------|--------------------|------|
| FY2024 | 2024-01-28 | 609.2 | 475.3 | 官方财报；总收入同比 +126% | [FY2024](https://investor.nvidia.com/news/press-release-details/2024/NVIDIA-Announces-Financial-Results-for-Fourth-Quarter-and-Fiscal-2024/) |
| FY2025 | 2025-01-26 | 1,305.0 | 1,151.9 | 官方财报；Blackwell 于该财年发布 | [FY2025](https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-fourth-quarter-and-fiscal-2025) |
| FY2026 | 2026-01-25 | 2,159.4 | 1,937 | 官方财报；总收入同比 +65%；GAAP 净利润 1,201 亿美元、毛利率 71.1% | [FY2026](https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-fourth-quarter-and-fiscal-2026) |
| Q1 FY2027 | 2026-04-26 | 816 | 752 | 官方财报；总收入同比 +85% | [Q1 FY2027](https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-first-quarter-fiscal-2027) |
| Q2 FY2027 | 2026-07-26 | 962 | 890 | 官方财报；Data Center 同比 +117% | [Q2 FY2027](https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-second-quarter-fiscal-2027) |
| Q3 FY2027 | 2026-10-25 | 1,158 | 1,076 | 官方财报；总收入同比 +103%、Data Center 同比 +110%；GAAP 净利润 653 亿美元、毛利率 74.9% | [Q3 FY2027](https://investor.nvidia.com/news/press-release-details/2026/NVIDIA-Announces-Financial-Results-for-Third-Quarter-Fiscal-2027/) |

- **下一季指引**：Q4 FY2027 收入指引为 1,300 亿美元 ±3%，未假设来自中国的 Data Center Compute 收入；这是指引而非实际收入。[Q3 FY2027](https://investor.nvidia.com/news/press-release-details/2026/NVIDIA-Announces-Financial-Results-for-Third-Quarter-Fiscal-2027/)
- **口径边界**：Data Center 包含 Compute 与 Networking；Compute 还可能包含 GPU、CPU、互连、DGX Cloud 和软件，禁止直接除以估算 GPU 数推导单卡售价。[Epoch 方法论](https://epoch.ai/data/ai-chip-sales-documentation/methodology)

## 算力供给、出货与功耗

### NVIDIA 全球数据中心 AI GPU 出货估算

> 来源：Epoch AI 于 2026-12-23 更新的 AI Chip Sales 数据库及原始 CSV。下表为第三方估算，不含 GeForce 等消费 GPU，不等于已安装或已上线数量；2026 年仅截至 10 月 25 日。[数据集](https://epoch.ai/data/ai-chip-sales) · [方法论](https://epoch.ai/data/ai-chip-sales-documentation/methodology) · [时间线 CSV](https://epoch.ai/data/ai_chip_sales_timelines_by_chip.csv)

| 架构 / 指标 | 2022 | 2023 | 2024 | 2025 | 2026 截至 10/25 |
|-------------|------|------|------|------|-----------------|
| Ampere · A100（万颗） | 76.8 | 19.4 | — | — | — |
| Ampere · A800（万颗） | 2.8 | 9.3 | — | — | — |
| Hopper · H100 / H200（万颗） | 3.9 | 89.2 | 268.5 | 68.9 | 11.9 |
| Hopper · H800（万颗） | — | 11.6 | — | — | — |
| Hopper · H20（万颗） | — | — | 94.5 | 57.5 | — |
| Blackwell · B200（万颗，含 GB200 系统内 GPU） | — | — | 20.1 | 171.9 | 73.7 |
| Blackwell Ultra · B300（万颗，含 GB300 系统内 GPU） | — | — | — | 150.1 | 413.7 |
| Vera Rubin · R200 / Rubin（万颗） | — | — | — | — | 20.2 |
| **出货合计（万颗物理 GPU）** | **83.5** | **129.4** | **383.1** | **448.4** | **519.5** |
| **当年出货对应芯片 TDP 合计（GW，派生）** | **0.346** | **0.820** | **2.499** | **4.877** | **7.224** |
| **当年出货对应 Dense FP8 理论峰值（`ZFLOP/s`，派生）** | **0.573** | **2.173** | **6.598** | **17.635** | **28.138** |
| **加权平均 TDP（W/颗，派生）** | **414** | **634** | **652** | **1,088** | **1,390** |

- **累计口径**：2022 年至 2026-10-25 的原始 CSV 合计为 15,639,100 颗，约 1,563.9 万颗；累计出货对应 TDP 为 15.765GW，Dense FP8 理论峰值合计为 55.117 `ZFLOP/s`。这些累计值未扣除未安装、退役或故障设备。
- **派生方法**：\(GW=\sum(出货颗数\times 芯片TDP)/10^9\)；\(ZFLOP/s=\sum(出货颗数\times 单芯片Dense\ 8\text{-}bit\ OP/s)/10^{21}\)。`1 ZFLOP/s = 1,000 EFLOP/s`。
- **TDP 假设**：A100 / A800 / H20 为 `400W`；H100 / H200 / H800 为 `700W`；B200 按 GB200 为 `1,200W`；B300 按 GB300 为 `1,400W`；R200 按 Vera Rubin 为 `2,300W`。[Epoch chip types](https://epoch.ai/data/ai_chip_sales_chip_types.csv)
- **Dense `8-bit OP/s` 假设**：A100 / A800 为 `0.624 PFLOP/s`；H100 / H200 / H800 为 `1.979 PFLOP/s`；H20 为 `0.296 PFLOP/s`；B200 / B300 为 `5 PFLOP/s`；R200 为 `17.5 PFLOP/s`。[Epoch chip types](https://epoch.ai/data/ai_chip_sales_chip_types.csv)
- **不确定性**：Epoch 以收入、销售组合和估计 ASP 反推数量，并将财政季度插值到日历年季度；其多数置信区间存在显著不确定性，表中一位小数不能视为精确盘点。[Epoch 方法论](https://epoch.ai/data/ai-chip-sales-documentation/methodology)
- **直接披露锚点**：Epoch 方法论提到 NVIDIA 曾披露截至 2025 年 10 月约 400 万颗 Hopper、300 万颗 Blackwell，用于校验模型，不构成逐型号官方年度出货表。[同上](https://epoch.ai/data/ai-chip-sales-documentation/methodology)
- **Rubin 边界**：Epoch 对截至 2026-10-25 财政季度的估算中位数为 21 万颗，90% 区间约 17–24 万颗；交付给中间商不等于最终用户已安装上线。[Epoch Rubin 分析](https://epoch.ai/latest/nvidia-rubin-ai-compute-buildout)

**读数**：2025 年出货颗数同比约 +17%，芯片 TDP 合计约 +95%，Dense FP8 理论峰值约 +167%。理论算力增速高于颗数与功耗增速，反映产品组合升级及纸面每瓦算力提升；但 Dense FP8 是不含稀疏加速的纸面峰值，不等于真实训练或推理 Token 吞吐。

### 新增算力份额

Epoch 估计 2026 Q2 新增 AI 芯片供给按 H100e 算力计：NVIDIA 63%、Google 25%、Amazon 5%、AMD 4%、Huawei 3%、Cambricon <1%。因此，准确表述是“在 Epoch 跟踪的专用 AI 加速器新增算力中，NVIDIA 占多数”。[Epoch AI 市场份额](https://epoch.ai/graphs/ai-chip-market-share-by-designer)

该 63% 不是颗数份额或全球存量份额；H100e 是纸面 8-bit 峰值归一，不反映真实负载。数据集不含消费 GPU，也未覆盖 Microsoft Maia、Meta MTIA、Tesla Dojo 等所有自研芯片。

### 全球 AI / 数据中心 GW 口径

Epoch 的全球 AI 电力洞察按主要 AI 芯片累计销量估计功率存量，并在该文中以约 2.5× 芯片 TDP 推算数据中心容量：[Epoch 全球 AI 电力容量](https://epoch.ai/data-insights/ai-datacenter-power)

| 季度末 | 累计芯片功率（GW） | 推算数据中心功率容量（GW） | 状态 |
|--------|--------------------|----------------------------|------|
| 2022 Q4 | 0.35 | 0.88 | 模型估算 |
| 2023 Q4 | 1.48 | 3.69 | 模型估算 |
| 2024 Q4 | 5.40 | 13.50 | 模型估算 |
| 2025 Q4 | 12.50 | 31.24 | 原表标记 extrapolated，不是实测在线容量 |

Epoch 数据集 FAQ 另有“数据中心总功耗通常约为芯片 TDP 两倍”的宽泛说明；2× 与 2.5× 均为近似模型假设，引用时必须跟随具体文章，不合并成固定换算率。[Epoch FAQ](https://epoch.ai/data/ai-chip-sales)

SemiAnalysis 使用 Critical IT Power 口径，指机柜内 IT 设备容量，不含冷却、配电等设施功耗；电网侧还需考虑利用率和 PUE：

- 2024-03 的预测为全球数据中心 Critical IT Power 需求由 2023 年 49GW 增至 2026 年 96GW，其中 AI 约 40GW；不得回填为 2026 实际值。[SemiAnalysis：AI Datacenter Energy Dilemma](https://newsletter.semianalysis.com/p/ai-datacenter-energy-dilemma-race)
- 2026-10 的公开预测为 2027 年全球数据中心单年新增约 50GW；其跟踪的 40 个园区中超过 24GW 已进入后期建设。这是全行业建设预测，不是全为 AI 或 NVIDIA，也不是已投运容量。[SemiAnalysis：Datacenters 2027](https://newsletter.semianalysis.com/p/datacenters-2027-the-year-of-acceleration)

| 口径 | 衡量对象 | 能否视为已上线 / 实际用电 |
|------|----------|---------------------------|
| 颗数 | 已售或已交付的物理芯片 | 否 |
| H100e | 按纸面 FP8 / INT8 性能归一的新增算力 | 否，且不等于真实应用性能 |
| 芯片 TDP GW | 芯片额定持续功耗乘以数量 | 否，不含完整系统与设施 |
| Critical IT Power GW | 机柜内 IT 设备容量 | 通常是需求 / 建设口径，不等于电网侧功耗 |
| 数据中心功率 / 容量 GW | 依模型可含服务器、冷却和基础设施 | 仍须区分预测、在建、已交付与实际消耗 |

## 公司发展里程碑

| 时间 | 事件 |
|------|------|
| 1993-04-05 | NVIDIA 成立 |
| 1999 | 官方公司史记录 GPU 发明 |
| 2006 | 发布 CUDA 架构，向科学与研究开放 GPU 并行处理 |
| FY2025 | 发布 Blackwell 架构 |
| 2026-11-23 | Jensen Huang 复任 President、CEO 与董事 |
| 2026-12-01 | 宣布 Nemotron 4 开放模型新家族 |

## 参考来源

- [NVIDIA 公司历史](https://www.nvidia.com/en-us/about-nvidia/corporate-timeline/)
- [NVIDIA 公司简介](https://www.nvidia.com/content/dam/en-zz/Solutions/about-nvidia/corporate-nvidia-in-brief.pdf)
- [NVIDIA 财报入口](https://investor.nvidia.com/financial-info/financial-reports/default.aspx)
- [NVIDIA FY2026 10-K](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm)
- [NVIDIA Q3 FY2027 10-Q](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000101/nvda-20261025.htm)
- [Nemotron 官方页](https://www.nvidia.com/en-us/ai-data-science/foundation-models/nemotron/)
- [Epoch AI：AI Chip Sales](https://epoch.ai/data/ai-chip-sales)
- [Epoch AI：出货估算方法论](https://epoch.ai/data/ai-chip-sales-documentation/methodology)
- [Epoch AI：全球 AI 电力容量](https://epoch.ai/data-insights/ai-datacenter-power)
- [Epoch AI：市场份额](https://epoch.ai/graphs/ai-chip-market-share-by-designer)
- [SemiAnalysis：Datacenter Industry Model](https://semianalysis.com/datacenter-industry-model/)

## Changelog

| 日期 | 变更内容 |
|------|----------|
| 2026-12-28 | 新建 NVIDIA 厂商主文档：覆盖全栈产品与 Nemotron、官方财务、Epoch 出货 / 功耗 / Dense FP8 派生口径、新增算力份额及全球数据中心 GW 边界 |
