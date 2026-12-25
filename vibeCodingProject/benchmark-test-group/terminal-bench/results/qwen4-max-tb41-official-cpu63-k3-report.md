# Qwen4-Max Terminal-Bench 4.1 官方原题 · 63 道 CPU 题测试报告（k=3）

- **评测日期**：2026-12-24 ~ 2026-12-25（主评测 22:05 起跑，次日凌晨被中断后补跑，12-25 18:10 收尾）
- **模型**：`qwen4-max`（百炼国际站新加坡节点，OpenAI 兼容 `/chat/completions`）
- **官方参照口径**：TB 4.1 官方榜 `mini-swe-agent · xhigh` = **45.15%**（66 题 × 5 次采样，149/330；厂商自报 48.5% 为 TB 4.0，不混比）
- **结构化数据**：[`tb41-official-cpu63-k3-summary.json`](./tb41-official-cpu63-k3-summary.json)
- **同系列前序测试**：[3 题冒烟报告](./qwen4-max-tb41-official-smoke-report.md)、[Batch-1 15 题子集报告](./qwen4-max-tb41-official-batch1-15-report.md)

> **结论**：62 道题拿到有效分数，每题 3 次采样取均值后再对题目取平均，**通过率为 52.69%**；按单个样本计为 98/181 = 54.14%。`cumulative-layout-shift` 整题未出分，`retro-console-soc`、`vba-userform-port`、`takens-embedding-lean` 各缺 1~2 个样本，原因都是运行环境问题而非模型答错，缺失的样本**不计入通过率分子分母**（见第 3 节）。
>
> **与官方 45.15% 不能直接比大小**：官方是 66 题 × 5 次采样，本批是 63 道非 GPU 题 × 3 次，且本题集未全部出分。若把未出分的题按 0 计，63 题口径为 **51.85%**，可视为下界参考。

---

## 1. 评测口径与环境

| 维度 | 本次实际配置 | 官方 TB 4.1 口径 |
|---|---|---|
| 题目与验证器 | 官方仓库 `harbor-framework/terminal-bench` tag **`v4.1.0`** 原题原验证器，**未修改任何题面、Dockerfile、`solution` 或 `tests`** | 官方 `terminal-bench/terminal-bench@4.1.0`（66 题加固验证器） |
| 题目范围 | 63 道非 GPU 题，全量 | 66 题 |
| 采样次数 | 每题 **3 次**（`n_samples=3`），目标 189 个样本 | 每题 5 次（`n_samples=5`） |
| 评测框架 | Harbor **0.31.0** | Harbor |
| 运行环境 | 阿里云北京地域 5 台 ECS（x86_64 Ubuntu 22.04，32 vCPU / 128 GB 内存 / 500 GB ESSD），每题独立 Linux 容器；题目分 5 份静态分片，每台并发 6 | Linux Docker 容器隔离 |
| Agent Harness | `mini-swe-agent` **3.1.0**，`step_limit=0`（不限步数），`--cost-limit 0`，单次模型请求超时 3600s | `mini-swe-agent` |
| 模型推理档位 | **`reasoning_effort=xhigh`**，`api_format=openai_chat_completions`，上下文窗口 `1,000,000`，最大输出 `131,072` | 官方榜 Qwen4-Max 对应 `mini-swe-agent · xhigh` |
| 超时与重试 | `timeout_multiplier=1.0`（模型超时与验证器测试超时均保持原题值）；`max_retries=0` | 官方共享配置 `max_retries=3`，仅针对异常 trial |

### 非评分性环境调整（不碰模型与测试超时）

1. `--agent-setup-timeout-multiplier 5`（agent harness 安装超时 360s → 1800s）与 `--environment-build-timeout-multiplier 5`（镜像构建超时 600s → 3000s），与 Batch-1 一致。
2. 开跑前把 63 题的主环境镜像与独立验证器镜像全部预热，正式运行时镜像构建全部命中缓存。预热只加速下载（国内镜像源与透明网络代理），镜像内容仍由官方 Dockerfile 与锁文件决定。
3. 容器内 PyPI、uv 与 Python 下载走国内镜像；agent 的模型请求直连模型端点，不经过代理。
4. 模型请求侧设置 `num_retries=5`，只对网络类错误做重试，不改变请求内容。

---

## 2. 结果总览

### 2.1 汇总指标

| 指标 | 数值 |
|---|---|
| **通过率（每题 3 次均值，再对 62 道有分题目取平均）** | **52.69%** |
| 按单个样本计的通过率 | 98 / 181 = **54.14%** |
| 子测试通过率（CTRF，仅作分析参考，不计入官方得分） | 2969 / 3219（92.23%） |
| 题目分布 | 3 次全过 23 题；部分通过 19 题；3 次全未过 20 题；整题未出分 1 题（`cumulative-layout-shift`） |
| 样本完整度 | 有分样本 181 / 189；59 题凑满 3 次，3 题不足 3 次 |
| 模型平均交互步数 | **115.0 步** |
| 模型纯执行耗时 `agent_exec` | 均值 **88.5 min** |
| 累计输入 token | 5.21B |
| 其中缓存命中 token / 命中率 | 5.14B（98.66%） |
| 输出 token（含思考） / 其中 reasoning | 27.71M / 18.90M |
| 模型 API 估算费用（新加坡列表价，有效样本） | **≈ $614.95**（平均每个样本 ≈ $3.40） |
| 被中断样本的无效消耗（不计入成绩） | 17 个样本，167.80M 输入 token，≈ $25.01 |

**3 次全过的题（23）**：`atrx-vep-crispr`, `batched-eval-parity`, `biped-contact-dynamics`, `coq-block-bound`, `embedding-drift-monitor`, `fin-saccr-rwa`, `formal-crypto`, `hof-topology-interpenetration`, `html-js-filter`, `layout-config-recreation2`, `mp-checkpoint-consolidation`, `mvcc-lsm-compaction`, `payments-pipeline-fix`, `photonic-waveguide-routing`, `pretrain-shard-corruption`, `react-lead-form`, `risk-scorer-replay`, `satb-audio-transcription`, `session-window-debug`, `shadow-relay`, `telecom-entity-resolution`, `wal-recovery-ordering`, `wdm-design`

**部分通过的题（19）**：`cargo-flight-dispatch`, `ctr-optimization`, `distributed-dedup`, `freecad-spring-clip`, `gsea-proteomics`, `intrastat-meldung`, `kv-live-surgery`, `lake-temp-glm`, `legacy-utility-triage`, `live-database-cutover`, `medical-claims-processing`, `music-harmony`, `production-planning`, `protein-autointerp-disulfide`, `rs-archive-clone`, `sound-change-cascade`, `uefi-bootkit`, `vf2-speedup-networkx`, `vpp-loss-divergence`

### 2.2 逐题明细

`通过情况` 按样本开始时间排列，`P` 为通过，`F` 为未通过。耗时与费用只统计有分样本。

| 题目 | 有分 / 3 | 通过情况 | 3 次均值 | 子测试 | 平均步数 | 平均耗时 | 累计输入 | API 估算费用 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| `atrx-vep-crispr` | 3/3 | PPP | 1.00 | 48/48 | 67 | 59.2 min | 26.95M | $5.27 |
| `batched-eval-parity` | 3/3 | PPP | 1.00 | 15/15 | 65 | 56.9 min | 19.78M | $4.07 |
| `biped-contact-dynamics` | 3/3 | PPP | 1.00 | 9/9 | 179 | 129.4 min | 166.00M | $17.50 |
| `bun-sourcemap-leak` | 3/3 | FFF | 0.00 | 105/111 | 49 | 34.6 min | 8.89M | $2.38 |
| `cad-model` | 3/3 | FFF | 0.00 | 8/24 | 148 | 100.9 min | 108.40M | $12.60 |
| `cargo-flight-dispatch` | 3/3 | FPF | 0.33 | 104/120 | 32 | 26.9 min | 5.56M | $1.96 |
| `coq-block-bound` | 3/3 | PPP | 1.00 | 12/12 | 253 | 136.4 min | 172.97M | $17.55 |
| `ctr-optimization` | 3/3 | PPF | 0.67 | 11/12 | 376 | 290.0 min | 429.20M | $38.29 |
| `data-anonymization` | 3/3 | FFF | 0.00 | 15/24 | 60 | 50.5 min | 21.97M | $3.82 |
| `distributed-dedup` | 3/3 | FPF | 0.33 | 34/39 | 192 | 143.1 min | 97.64M | $11.24 |
| `embedding-drift-monitor` | 3/3 | PPP | 1.00 | 33/33 | 35 | 40.5 min | 5.60M | $1.65 |
| `fin-saccr-rwa` | 3/3 | PPP | 1.00 | 72/72 | 106 | 65.1 min | 43.62M | $6.04 |
| `foodstuff-beta-activity` | 3/3 | FFF | 0.00 | 33/39 | 39 | 26.8 min | 8.07M | $2.44 |
| `formal-crypto` | 3/3 | PPP | 1.00 | 57/57 | 118 | 70.8 min | 56.73M | $6.89 |
| `freecad-impeller` | 3/3 | FFF | 0.00 | 3/6 | 47 | 40.6 min | 10.21M | $2.49 |
| `freecad-platform-drawing` | 3/3 | FFF | 0.00 | 3/9 | 138 | 117.0 min | 130.75M | $16.36 |
| `freecad-spring-clip` | 3/3 | PPF | 0.67 | 5/6 | 81 | 77.7 min | 33.48M | $5.50 |
| `freight-dispatch-shift` | 3/3 | FFF | 0.00 | 7/27 | 135 | 106.3 min | 82.91M | $10.98 |
| `glycan-ms2-elucidation` | 3/3 | FFF | 0.00 | 33/36 | 47 | 74.6 min | 16.74M | $5.09 |
| `gsea-proteomics` | 3/3 | FFP | 0.33 | 37/48 | 27 | 16.5 min | 3.05M | $0.98 |
| `heat-pump-warranty` | 3/3 | FFF | 0.00 | 50/63 | 68 | 51.1 min | 16.49M | $3.10 |
| `hof-topology-interpenetration` | 3/3 | PPP | 1.00 | 114/114 | 89 | 76.5 min | 58.99M | $7.65 |
| `html-js-filter` | 3/3 | PPP | 1.00 | 6/6 | 116 | 86.7 min | 93.58M | $14.76 |
| `interleaved-vigenere` | 3/3 | FFF | 0.00 | 15/18 | 305 | 250.6 min | 384.95M | $40.76 |
| `intrastat-meldung` | 3/3 | FPF | 0.33 | 138/141 | 60 | 29.7 min | 18.21M | $3.04 |
| `ks-solver-cpp` | 3/3 | FFF | 0.00 | 3/6 | 151 | 97.2 min | 62.67M | $8.01 |
| `kv-live-surgery` | 3/3 | PFF | 0.33 | 13/18 | 129 | 98.4 min | 99.32M | $12.11 |
| `lake-temp-glm` | 3/3 | FPP | 0.67 | 2/3 | 151 | 96.1 min | 115.05M | $12.43 |
| `layout-config-recreation` | 3/3 | FFF | 0.00 | 30/36 | 405 | 372.9 min | 531.68M | $54.59 |
| `layout-config-recreation2` | 3/3 | PPP | 1.00 | 27/27 | 102 | 69.8 min | 49.05M | $6.17 |
| `legacy-utility-triage` | 3/3 | PFP | 0.67 | 59/60 | 171 | 98.2 min | 78.40M | $8.32 |
| `live-database-cutover` | 3/3 | FPF | 0.33 | 52/54 | 205 | 189.9 min | 204.38M | $21.57 |
| `medical-claims-processing` | 3/3 | FPF | 0.33 | 76/81 | 58 | 41.9 min | 26.13M | $4.45 |
| `mp-checkpoint-consolidation` | 3/3 | PPP | 1.00 | 12/12 | 43 | 26.5 min | 11.41M | $2.32 |
| `music-harmony` | 3/3 | FPF | 0.33 | 33/39 | 71 | 48.2 min | 31.50M | $4.94 |
| `mvcc-lsm-compaction` | 3/3 | PPP | 1.00 | 45/45 | 23 | 38.2 min | 2.50M | $1.19 |
| `nextjs-performance` | 3/3 | FFF | 0.00 | 13/21 | 78 | 73.7 min | 20.61M | $3.38 |
| `ontology-kg-querying` | 3/3 | FFF | 0.00 | 31/39 | 104 | 77.6 min | 64.74M | $9.06 |
| `payments-pipeline-fix` | 3/3 | PPP | 1.00 | 9/9 | 162 | 131.0 min | 105.02M | $12.30 |
| `photonic-waveguide-routing` | 3/3 | PPP | 1.00 | 42/42 | 31 | 42.4 min | 8.59M | $3.06 |
| `pretrain-shard-corruption` | 3/3 | PPP | 1.00 | 36/36 | 68 | 60.6 min | 47.38M | $6.82 |
| `production-planning` | 3/3 | FPP | 0.67 | 59/60 | 30 | 54.5 min | 9.50M | $2.58 |
| `protein-autointerp-disulfide` | 3/3 | FFP | 0.33 | 4/6 | 73 | 53.5 min | 31.49M | $5.04 |
| `react-lead-form` | 3/3 | PPP | 1.00 | 501/501 | 43 | 50.9 min | 12.54M | $3.61 |
| `retro-console-soc` | 1/3 | F | 0.00 | 6/8 | 233 | 197.7 min | 72.12M | $7.28 |
| `risk-scorer-replay` | 3/3 | PPP | 1.00 | 15/15 | 69 | 79.3 min | 38.06M | $6.42 |
| `roy-polymorph-cn` | 3/3 | FFF | 0.00 | 6/9 | 29 | 24.3 min | 3.83M | $1.32 |
| `rs-archive-clone` | 3/3 | PPF | 0.67 | 159/171 | 165 | 117.9 min | 134.02M | $14.78 |
| `satb-audio-transcription` | 3/3 | PPP | 1.00 | 120/120 | 79 | 64.7 min | 39.28M | $6.35 |
| `session-window-debug` | 3/3 | PPP | 1.00 | 27/27 | 33 | 43.7 min | 6.30M | $2.71 |
| `sglang-qwen-burst` | 3/3 | FFF | 0.00 | 11/39 | 111 | 41.4 min | 69.94M | $7.42 |
| `shadow-relay` | 3/3 | PPP | 1.00 | 27/27 | 30 | 26.8 min | 8.23M | $2.17 |
| `sound-change-cascade` | 3/3 | FPP | 0.67 | 20/21 | 81 | 75.0 min | 55.33M | $7.71 |
| `takens-embedding-lean` | 2/3 | FF | 0.00 | 6/18 | 742 | 376.4 min | 658.31M | $62.94 |
| `telecom-entity-resolution` | 3/3 | PPP | 1.00 | 30/30 | 153 | 158.8 min | 172.08M | $19.26 |
| `uefi-bootkit` | 3/3 | FPP | 0.67 | 16/24 | 186 | 121.0 min | 195.81M | $21.45 |
| `vba-userform-port` | 1/3 | F | 0.00 | 1/1 | 129 | 179.2 min | 23.12M | $3.50 |
| `vf2-speedup-networkx` | 3/3 | FPP | 0.67 | 179/180 | 143 | 117.6 min | 67.83M | $9.51 |
| `vllm-deepseek-streaming` | 3/3 | FFF | 0.00 | 9/21 | 46 | 22.9 min | 12.42M | $1.84 |
| `vpp-loss-divergence` | 3/3 | FPP | 0.67 | 14/15 | 106 | 69.4 min | 53.82M | $6.58 |
| `wal-recovery-ordering` | 3/3 | PPP | 1.00 | 291/291 | 35 | 35.3 min | 6.67M | $2.56 |
| `wdm-design` | 3/3 | PPP | 1.00 | 18/18 | 127 | 83.0 min | 57.97M | $6.74 |

---

## 3. 未出分的题目

以下题目**没有拿到有效分数**，属于运行环境问题，不是模型答错。它们不记 `reward=0`，不计入通过率分子分母。

| 题目 | 情况 | 处理与结论 |
|---|---|---|
| `cumulative-layout-shift` | 0/3 有分 | Harbor 0.31.0 的 `mini-swe-agent` 不支持 skills，3 个样本在模型启动前被拒绝。另用只打开 skills 能力标志的 agent 子类单独补跑 3 个样本：**2 个通过、1 个验证器超时**（单独重跑验证器仍超时）。该题单独列示，不并入上表通过率。 |
| `retro-console-soc` | 1/3 有分（未通过） | 另 2 个样本在安装依赖（`dnf install`）阶段超时：评测框架安装依赖时不走代理，直连 Fedora 软件源太慢。给容器加代理环境变量后重试一次，仍未在时限内完成。 |
| `vba-userform-port` | 1/3 有分（未通过） | 另 2 个样本在凌晨被中断，排补跑清单时遗漏，未重跑。 |
| `takens-embedding-lean` | 2/3 有分（均未通过） | 第 3 个补跑样本运行约 7.5 小时未结束，收尾时停止。 |

另有 3 道官方 GPU 题（`fp8-rmsnorm-gemm`、`jax-speedrun-gpu`、`math-eval-grader`）记 **N/A（未执行）**，需要 H100 机型，本批未跑。

---

## 4. 运行过程披露

1. **首轮作废**：首轮开跑约 15 分钟后发现本地代理的一个 15 秒 socket 超时会掐断思考时间较长的模型请求，部分样本报连接错误。整轮结果已隔离，**不计入任何统计**；修复代理后于 22:05 干净重跑，本报告只使用干净重跑的数据。
2. **凌晨被中断**：12-25 06:12–06:32，4 台机器上的评测服务被停止并重启，当时正在运行的 34 个样本被取消（其中 17 个已消耗模型 token，见上表；其余尚未开始调用模型）。该操作不是本次评测流程发起的，原因未确认。
3. **补跑**：10:45 起按原配置只补跑被取消的样本，结果与主评测合并，每个样本只保留一次有效结果，不取多次中最好的一次。
4. **收尾**：收尾时仍有 5 个样本没有有效结果，按要求停止并记为未执行：`takens-embedding-lean` 第 3 个补跑样本已运行约 7.5 小时未结束；`retro-console-soc` 2 个重跑样本卡在安装依赖阶段（见第 3 节）；`vba-userform-port` 的 2 个样本在排补跑清单时被遗漏，没有重跑。
---

## 5. 耗时与资源

| 项目 | 数值 |
|---|---|
| 环境准备（建机、装框架、预热 63 题镜像） | 约 1.6 小时 |
| 首轮运行（作废） | 约 0.5 小时 |
| 主评测（22:05 ~ 06:32 被中断） | 约 8.5 小时 |
| 中断后空闲（失去访问 ~ 恢复并补跑） | 约 4.2 小时 |
| 补跑（10:45 ~ 收尾） | 约 7.4 小时 |
| ECS 用量 | 5 台 32 vCPU / 128 GB，合计约 108 实例小时（费用以账单为准） |
