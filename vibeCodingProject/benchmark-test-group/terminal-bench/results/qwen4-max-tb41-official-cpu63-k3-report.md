# Qwen4-Max Terminal-Bench 4.1 官方原题 · 63 道 CPU 题全量测试报告（k=3）

> **状态：阶段性更新，评测仍在进行中（数据快照 2026-12-24 23:46 CST）。** 下文数字只覆盖当时已出分的 28 个样本，**不是最终成绩**，也不代表整体难度分布。评测结束后会用同一文件替换为最终结果。

- **评测日期**：2026-12-24（干净重跑自 22:05 CST 开始）
- **模型**：`qwen4-max`（百炼国际站新加坡节点，OpenAI 兼容 `/chat/completions`）
- **官方参照口径**：TB 4.1 官方榜 `mini-swe-agent · xhigh` = **45.15%**（66 题 × 5 次采样，149/330；厂商自报 48.5% 为 TB 4.0，不混比）
- **结构化数据**：[`tb41-official-cpu63-k3-summary.json`](./tb41-official-cpu63-k3-summary.json)（`status = interim_in_progress`）
- **同系列前序测试**：[3 题冒烟报告](./qwen4-max-tb41-official-smoke-report.md)、[Batch-1 15 题子集报告](./qwen4-max-tb41-official-batch1-15-report.md)

> **口径边界**：本批是官方 66 题中 **63 道非 GPU 题、每题采样 3 次**的结果，汇总取每题 3 次的均值（pass@1 均值），**不取 3 次中最好的那次**。另有 3 道官方 GPU 题（`fp8-rmsnorm-gemm`、`jax-speedrun-gpu`、`math-eval-grader`）记 **N/A（未执行）**：不算测试失败、不记 `reward=0`、不进通过率分子分母。与官方 45.15% 并列时，分母（63 题 vs 66 题）和采样次数（3 vs 5）都不同，不能直接作差。

---

## 1. 评测口径与环境

| 维度 | 本次实际配置 | 官方 TB 4.1 口径 |
|---|---|---|
| 题目与验证器 | 官方仓库 `harbor-framework/terminal-bench` tag **`v4.1.0`** 原题原验证器，**未修改任何题面、Dockerfile、`solution` 或 `tests`** | 官方 `terminal-bench/terminal-bench@4.1.0`（66 题加固验证器） |
| 题目范围 | 63 道非 GPU 题，全量 | 66 题 |
| 采样次数 | 每题 **3 次**（`n_samples=3`），共 189 个样本 | 每题 5 次（`n_samples=5`） |
| 评测框架 | Harbor **0.31.0** | Harbor |
| 运行环境 | 阿里云北京地域 5 台 ECS（x86_64 Ubuntu 22.04，32 vCPU / 128 GB 内存 / 500 GB ESSD），每题独立 Linux 容器；题目按 5 份静态分片，每台并发 6（合计 30 个样本同时运行） | Linux Docker 容器隔离 |
| Agent Harness | `mini-swe-agent` **3.1.0**，`step_limit=0`（不限步数），`--cost-limit 0`，单次模型请求超时 3600s | `mini-swe-agent` |
| 模型推理档位 | **`reasoning_effort=xhigh`**，`api_format=openai_chat_completions`，上下文窗口 `1,000,000`，最大输出 `131,072` | 官方榜 Qwen4-Max 对应 `mini-swe-agent · xhigh` |
| 超时与重试 | `timeout_multiplier=1.0`（模型超时与验证器测试超时均保持原题值）；`max_retries=0`，模型跑过但验证器未出分的样本用官方 `harbor trial regrade` 只重评验证器 | 官方共享配置 `max_retries=3`，仅针对异常 trial |

### 非评分性环境调整（不碰模型与测试超时）

1. `--agent-setup-timeout-multiplier 5`（agent harness 安装超时 360s → 1800s）与 `--environment-build-timeout-multiplier 5`（镜像构建超时 600s → 3000s），与 Batch-1 一致。
2. 开跑前把 63 题的主环境镜像与独立验证器镜像全部预热完成，正式运行时镜像构建 100% 命中缓存。预热只加速下载（国内镜像源与透明网络代理），镜像内容仍由官方 Dockerfile 与锁文件决定。
3. 容器内 PyPI、uv 与 Python 下载走国内镜像；agent 的模型请求直连模型端点，不经过代理。
4. 模型请求侧设置 `num_retries=5`，只对网络类错误做重试，不改变请求内容。
5. **首轮运行已整体作废**：首轮开跑约 15 分钟后发现本地代理的一个 15 秒 socket 超时会掐断思考时间较长的模型请求，导致部分样本报连接错误。受影响的整轮结果已归档（未删除）、**不计入任何统计**，修复代理后于 22:05 CST 干净重跑，本报告只使用干净重跑的数据。

---

## 2. 阶段性结果（快照 23:46 CST，评测进行中）

### 2.1 汇总

| 指标 | 阶段性数值 |
|---|---|
| 已出分样本 | **28 / 189**（覆盖 28 道题，每题暂有 1 个样本出分，另 2 个在跑或排队） |
| 其中通过（`reward=1`） | **13** |
| 已出分样本的通过比例 | **46.4%（13/28）**，仅为已完成部分的读数 |
| 模型已跑但未出分 | 0 |
| 模型运行前失败（未执行，不计入分母） | 1 个样本：`cumulative-layout-shift`（原因见 2.3） |
| 累计输入 token | 247.21M |
| 其中缓存命中 | 240.99M（97.5%） |
| 输出 token（含思考） | 2.70M |
| 模型 API 估算费用（新加坡列表价） | **≈ $39.53**（平均每个样本 ≈ $1.41） |

各分片按题目字母序推进，先完成的题目不代表整体难度，**请勿把 46.4% 当作最终通过率**，也不宜与官方 45.15% 比较。

### 2.2 逐题阶段性明细

`通过情况` 一栏按样本开始时间排列，`P` 为通过，`F` 为未通过。评测结束后补齐每题 3 次的结果与均值。

| 题目 | 已出分 / 3 | 通过情况 | 累计输入 | 输出（含思考） | 单样本耗时 | API 估算费用 |
|---|---:|---|---:|---:|---:|---:|
| `atrx-vep-crispr` | 1/3 | P | 10.06M | 165K | 59.4 min | $1.93 |
| `batched-eval-parity` | 1/3 | P | 8.08M | 133K | 61.2 min | $1.55 |
| `bun-sourcemap-leak` | 1/3 | F | 2.98M | 105K | 37.5 min | $0.89 |
| `cad-model` | 1/3 | F | 23.76M | 140K | 70.0 min | $2.93 |
| `cargo-flight-dispatch` | 1/3 | F | 1.83M | 73K | 26.2 min | $0.63 |
| `data-anonymization` | 1/3 | F | 8.12M | 106K | 56.7 min | $1.40 |
| `embedding-drift-monitor` | 1/3 | P | 2.90M | 85K | 33.2 min | $0.79 |
| `fin-saccr-rwa` | 1/3 | P | 10.39M | 110K | 42.4 min | $1.67 |
| `foodstuff-beta-activity` | 1/3 | F | 3.87M | 132K | 38.1 min | $1.24 |
| `formal-crypto` | 1/3 | P | 16.14M | 95K | 60.7 min | $2.05 |
| `freecad-impeller` | 1/3 | F | 1.96M | 73K | 28.5 min | $0.66 |
| `freecad-spring-clip` | 1/3 | P | 9.19M | 130K | 53.3 min | $1.61 |
| `gsea-proteomics` | 1/3 | F | 0.71M | 28K | 12.1 min | $0.28 |
| `heat-pump-warranty` | 1/3 | F | 5.13M | 97K | 31.5 min | $1.09 |
| `hof-topology-interpenetration` | 1/3 | P | 17.94M | 109K | 60.9 min | $2.37 |
| `intrastat-meldung` | 1/3 | F | 6.67M | 59K | 22.5 min | $1.05 |
| `kv-live-surgery` | 1/3 | P | 30.70M | 183K | 100.7 min | $3.74 |
| `lake-temp-glm` | 1/3 | F | 28.88M | 115K | 81.8 min | $3.27 |
| `layout-config-recreation2` | 1/3 | P | 13.74M | 98K | 55.8 min | $1.87 |
| `mp-checkpoint-consolidation` | 1/3 | P | 1.72M | 41K | 18.9 min | $0.48 |
| `music-harmony` | 1/3 | F | 11.71M | 96K | 54.8 min | $1.69 |
| `mvcc-lsm-compaction` | 1/3 | P | 1.62M | 52K | 27.6 min | $0.49 |
| `nextjs-performance` | 1/3 | F | 9.70M | 68K | 55.9 min | $1.32 |
| `production-planning` | 1/3 | F | 5.35M | 98K | 43.6 min | $1.22 |
| `react-lead-form` | 1/3 | P | 1.42M | 89K | 38.5 min | $0.68 |
| `risk-scorer-replay` | 1/3 | P | 9.45M | 147K | 61.7 min | $1.83 |
| `roy-polymorph-cn` | 1/3 | F | 1.13M | 51K | 21.3 min | $0.46 |
| `sglang-qwen-burst` | 1/3 | F | 2.08M | 15K | 14.6 min | $0.35 |

### 2.3 `cumulative-layout-shift`：主流程未执行，另行补跑

该题是 63 题中唯一声明了 `skills` 目录的题。Harbor 0.31.0 的 `mini-swe-agent` 把 skills 能力标为不支持，3 个样本都在模型启动前被拒绝（`ValueError`，token 消耗为 0）。按口径它们属于**未执行**，不计入通过率分母。

为了补齐 63 题，另用一个只把 skills 能力标志打开的 agent 子类，在同一台机器上单独跑了 3 个样本，结果与主流程分开汇报，不并入主口径。快照时第 1 个样本已跑完模型（累计输入约 25.95M token），但验证器超时、没有拿到分数；其余 2 个样本还在运行。评测结束后会在机器空闲时用官方 regrade 只重跑验证器，仍超时则单列为未出分。

---

## 3. 后续步骤

1. 等待 5 台机器跑完剩余样本（预计 2026-12-25 凌晨 05 点前后）。
2. 对模型已跑但未出分的样本做 regrade 补评。
3. 汇总 63 题最终结果（每题 3 次均值），补充步数、子测试通过率、耗时与费用明细，并替换本文件与汇总 JSON。
