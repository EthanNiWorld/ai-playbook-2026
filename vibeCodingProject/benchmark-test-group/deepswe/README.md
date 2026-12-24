# DeepSWE v1.1 — qwen4-max 可复用评测方案

本目录保存 qwen4-max 在 DeepSWE v1.1 上的独立评测方案、云端运行脚本与结果汇总。DeepSWE 与 Terminal-Bench 是不同基准，本文结果不得标注或换算为 Terminal-Bench 分数。

## 1. 固定评测口径

| 项目 | 固定值 |
|---|---|
| Benchmark | DeepSWE v1.1，113 道长时程仓库工程任务 |
| 数据集 | `datacurve-ai/deep-swe` |
| 数据集 commit | `0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea` |
| Harness | Pier 0.3.1 + mini-swe-agent 2.2.6 |
| 模型 | `qwen4-max` |
| API | 阿里云百炼国内站公共 OpenAI-compatible Chat Completions 端点 |
| 密钥变量 | `DASHSCOPE_API_KEY_CN_TEST` |
| 思考档位 | `reasoning_effort=xhigh` |
| 单次请求输出预算 | `max_tokens=32768`，思考与回答共享 |
| 评分 | 每题独立 verifier 的二元 reward；通过题数 / 113 题（模型自身异常按未通过计） |
| 并发 | 本次运行 4 → 8 并发；下一轮默认 16 并发（ECS→百炼 xhigh 探测 8/16/24 并发全部成功）；每题 Agent 与 verifier 使用隔离环境 |

官方任务默认允许 Agent 最长 10,800 秒、verifier 最长 1,800 秒。Pier 的 trial 自动重试默认关闭；mini-swe-agent 单次模型请求最多尝试 3 次。所有重试消耗如成功写入 trajectory，均计入该题 token。

## 2. 干净环境与记忆屏蔽

被测模型不通过 Qoder Agent 运行。宿主对话只负责启动 Pier，不进入模型消息：

- `run_benchmark.py` 使用环境变量白名单，仅传递 Docker 运行必需变量和 API 配置；拒绝任何名称含 `QODER` 的变量。
- 模型消息仅包含 mini-swe-agent 自身的通用编码 Agent 提示、官方 `instruction.md` 和终端工具反馈。
- 不注入用户对话、长期记忆、知识库文档、IDE 打开文件、答案、参考 patch 或 held-out tests。
- 每题独立消息会话、独立任务容器；Agent 结束后，Pier 收集 commit patch，并在独立 verifier 环境中应用和评分。
- Agent 容器不能读取 verifier 的 held-out tests；参考解只在独立 oracle 对照中使用，不进入模型试次。
- 预检请求与正式 benchmark 分开记录，预检 token 不计入 DeepSWE 总消耗。

## 3. 云端 Docker 环境

本次使用 `Aliyun-AccessKey-ID` / `Aliyun-AccessKey-Secret` 通过阿里云 CLI 创建独立资源：

- 地域：杭州；Ubuntu 24.04 x86_64。
- 规格：`ecs.g9i.2xlarge`，8 vCPU / 32 GB。
- 系统盘：300 GB ESSD（本次运行在规则更新前创建；`scripts/cloud.py` 现默认 500 GiB）；按量付费，公网按流量计费。
- 公网带宽：创建时为 20 Mbit/s，运行中途通过 `ModifyInstanceSpec` 升至 95 Mbit/s（按流量计费、Running 状态即时生效，流量单价不变）。按流量计费模式下入向下载峰值与出向一致，20 Mbit/s 时实测被限在 ~2.5 MB/s。
- 安全组：不创建任何入站放行规则；安装和运行通过云助手，不依赖 SSH。
- Docker：本次运行为 4 路起步、续跑后 8 路并发；每题之间容器隔离，verifier 与 Agent 阶段资源由 Pier 管理。
- 真实实例 ID、VPC ID、公网 IP 只保存在被 `.gitignore` 排除的 `results/cloud/state.json`，报告使用脱敏信息。

国内网络构建适配（仅作用于 Docker 构建网络，不改题目、Agent 策略或 verifier）：

- `scripts/configure_pier.py` 给 Pier 安装源码打幂等补丁：
  - egress-proxy 镜像 `FROM ubuntu:24.04` 改为 `docker.m.daocloud.io/library/ubuntu:24.04`；
  - apt 安装层临时导出 `http_proxy=http://172.17.0.1:18081`，apt 后立即清空；若镜像内已有 `curl`、`git`、`gcc/cc`（抽查的一个基础镜像已自带 curl/git/gcc/make/uv；缺失会自动回退 apt）则跳过 apt update/install，缺失时才走代理安装；
  - mini-swe-agent 安装层复用镜像自带的 `/usr/local/bin/uv`（缺失才回退官方安装），并导出 `UV_DEFAULT_INDEX` / `UV_INDEX_URL` 指向阿里云 PyPI 镜像、`UV_PYTHON_DOWNLOADS=never`；
  - 跳过每任务构建时从 GitHub 刷新 LiteLLM model cost map 的步骤（运行期已设 `LITELLM_LOCAL_MODEL_COST_MAP=true`，不参与打分），减少构建耗时与 GitHub 依赖。
- `scripts/apt_proxy.py` + `scripts/remote_setup_apt_proxy.sh` 在 ECS 宿主机起 systemd 服务，作为 HTTP-only apt 反代：仅白名单 Debian/Ubuntu apt 路径转发到 `mirrors.cloud.aliyuncs.com:80`，拒绝 `CONNECT` 与非白名单 host，不代理模型 HTTPS API。
- `scripts/prefetch_images.py` + `scripts/remote_prefetch.sh` 在正式跑批前并行 6 路预取 113 题基础镜像；实测 `tests/Dockerfile` 的 `FROM` 与 `task.toml` 的 `docker_image` 完全一致（113 个镜像集合重叠 113），一次预取同时覆盖 Agent 与 verifier 的基础镜像，把镜像拉取移出每题关键路径。
- `scripts/image_cleanup.py` + `scripts/remote_setup_cleanup.sh` 在 ECS 宿主机上以 systemd timer 每 5 分钟清理已完成 trial（有 `result.json`）的 main/egress 镜像与 20 分钟前的 build cache，避免 113 题各自的 5–8 GB 镜像写满磁盘；不动基础镜像与在跑容器。
- 模型凭证：`run_benchmark.py` 只给 Pier 的宿主进程注入 `OPENAI_API_KEY` 与 `OPENAI_BASE_URL`。Pier 只要看到 `MSWEA_API_KEY` 就只传该变量，而 mini-swe-agent 2.2.6 的 litellm 模型不读 `MSWEA_API_KEY`，会导致 `Missing credentials`；去掉 `MSWEA_API_KEY` 后 Pier 会按模型 provider 注入 `OPENAI_API_KEY`。

云端计划价格由 `DescribePrice` 实测；API token 费用、公网流量费另计，不能用 ECS 小时价代替模型成本。

## 4. 指标定义

### 4.1 得分

每题以 verifier 的二元 reward 判定通过；模型自身动作或补丁导致的异常按未通过计：

- `passed`：reward = 1。
- `failed`：reward = 0，模型补丁未满足全部要求；也包括模型自身动作或补丁导致的异常（如 Agent 自杀退出、补丁导致隐藏测试挂起超 verifier 超时），按模型真实水平计为未通过。
- `run_error`：仅指基础设施/harness 侧异常（API 故障、容器启动失败等），不计 0 分，单独列示。
- `pass_rate = passed / expected_tasks`（113 题全计，模型侧异常按未通过计）；辅助口径 `passed / (passed + 仅有效 0/1 reward 失败)` 仅作参考。
- 113 题全部完成且无基础设施异常时标记 `full_113_score_valid=true`（本次为 true；2 个模型侧异常按未通过计）。

厂商自报分数、官方榜单分数与本次自跑分数必须分别标注 harness、思考档位和日期，不因题集相同就默认完全可比。

### 4.2 Token

逐题与总计记录：

- `prompt_tokens`：输入 token，包含缓存命中部分。
- `cached_tokens`：输入中命中缓存的部分，不额外加到输入总量。
- `completion_tokens`：输出 token，包含 reasoning。
- `reasoning_tokens`：输出中的思考部分，从原始 trajectory 的 `completion_tokens_details` 汇总。
- `total_tokens = prompt_tokens + completion_tokens`。

若被拒绝的响应未在 trajectory 持久化 usage，汇总可能低于账单；报告保留这一限制。预检、oracle 和 nop 对照不计入模型正式试次 token。

### 4.3 时间

主指标为任务端到端 wall time，不单独采集 TTFT：

- `wall_s`：trial 开始至结束，包含环境准备、Agent、命令执行和 verifier。
- `agent_execution_s`：Agent 执行阶段。
- `verify_s`：独立 verifier 阶段。
- `overall_wall_s`：整个 113 题批次的并发墙钟时间，不等于逐题耗时之和。

## 5. 文件组织

```text
benchmark-test-group/deepswe/
├── configs/qwen4-max-deepswe-v1.1.yaml  # Pier 固定配置（n_concurrent_trials: 16）
├── scripts/cloud.py                     # ECS 计划、创建、云助手执行（支持 --env 传参）与文件注入
├── scripts/run_benchmark.py             # 干净环境启动器
├── scripts/preflight.py                 # API 与 bash 工具调用预检
├── scripts/prefetch_images.py           # 跑批前并行预取 113 题镜像
├── scripts/summarize.py                 # reward、token、耗时汇总
├── scripts/configure_pier.py            # Pier 构建网络与构建耗时适配（幂等）
├── scripts/remote_*.sh                  # 云端安装、预取、启动、状态检查与续跑
├── scripts/diagnostics/                 # 一次性排障/探针脚本（40 个，不参与常规跑批）
├── results/preflight_qwen4-max.json     # 独立预检结果
├── results/summary_*.json               # 脱敏结构化汇总
└── results/*report.md                   # 阅读版报告
```

原始 trial、trajectory、日志和云资源状态默认只保留在运行环境，并由本地 `.gitignore` 排除；入库的是脱敏汇总与报告。

## 6. 复现命令

以下命令均从本目录执行。创建云端资源会产生费用：

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

# 只读查询镜像与小时价格
.venv/bin/python scripts/cloud.py plan

# 创建独立 ECS / VPC / 无入站规则安全组
.venv/bin/python scripts/cloud.py create

# 上传配置并安装 Linux Docker / Python 3.14 / Pier
.venv/bin/python scripts/cloud.py put --local requirements.txt --remote /opt/deepswe/requirements.txt
.venv/bin/python scripts/cloud.py put --local configs/qwen4-max-deepswe-v1.1.yaml --remote /opt/deepswe/configs/qwen4-max-deepswe-v1.1.yaml
.venv/bin/python scripts/cloud.py put --local scripts/run_benchmark.py --remote /opt/deepswe/scripts/run_benchmark.py
.venv/bin/python scripts/cloud.py put --local scripts/preflight.py --remote /opt/deepswe/scripts/preflight.py
.venv/bin/python scripts/cloud.py put --local scripts/summarize.py --remote /opt/deepswe/scripts/summarize.py
.venv/bin/python scripts/cloud.py put --local scripts/configure_pier.py --remote /opt/deepswe/scripts/configure_pier.py
.venv/bin/python scripts/cloud.py put --local scripts/apt_proxy.py --remote /opt/deepswe/scripts/apt_proxy.py
.venv/bin/python scripts/cloud.py put --local scripts/image_cleanup.py --remote /opt/deepswe/scripts/image_cleanup.py
.venv/bin/python scripts/cloud.py put --local scripts/prefetch_images.py --remote /opt/deepswe/scripts/prefetch_images.py
.venv/bin/python scripts/cloud.py run --script scripts/remote_bootstrap.sh --timeout 1800
.venv/bin/python scripts/cloud.py run --script scripts/remote_setup_apt_proxy.sh --timeout 120
.venv/bin/python scripts/cloud.py run --script scripts/remote_setup_cleanup.sh --timeout 120

# 将百炼密钥写入远端 0600 文件；不回显密钥
.venv/bin/python scripts/cloud.py put-secret

# API 与 bash 工具调用预检（不计入正式 token）
.venv/bin/python scripts/cloud.py run --script scripts/remote_preflight.sh --timeout 300

# 可选：nop 应得 0、oracle 应得 1，验证独立 verifier 链
.venv/bin/python scripts/cloud.py run --script scripts/remote_controls.sh --timeout 1800

# 单题模型冒烟：Agent 与 verifier 全链通过后再跑全量（默认 job 名 smoke-v6，避免与旧目录冲突）
.venv/bin/python scripts/cloud.py run --script scripts/remote_smoke_start.sh --timeout 120

# 预取 113 题基础镜像（并行 6 路；实测 main/verifier FROM 为同一套 113 个镜像）
.venv/bin/python scripts/cloud.py run --script scripts/remote_prefetch.sh --timeout 2400

# 后台启动完整 113 题；脚本默认 job=full-v4、并发=16，可用 --env 覆盖
.venv/bin/python scripts/cloud.py run --script scripts/remote_start.sh --timeout 120
.venv/bin/python scripts/cloud.py run --script scripts/remote_start.sh --timeout 120 --env JOB=qwen4-max-deepswe-v1.1-full-v4 --env CONCURRENCY=16

# 状态查看与中断续跑（--env 覆盖 JOB/CONCURRENCY）
.venv/bin/python scripts/cloud.py run --script scripts/remote_status_compact.sh --timeout 120 --env JOB=qwen4-max-deepswe-v1.1-full-v4
.venv/bin/python scripts/cloud.py run --script scripts/remote_resume_retry.sh --timeout 120 --env JOB=qwen4-max-deepswe-v1.1-full-v4 --env CONCURRENCY=16

# 生成脱敏汇总（默认 JOB=full-v4；复现当前 v3 报告可 --env JOB=qwen4-max-deepswe-v1.1-full-v3）
.venv/bin/python scripts/cloud.py run --script scripts/remote_summarize.sh --timeout 120 --env JOB=qwen4-max-deepswe-v1.1-full-v4

# 分块取回汇总与报告（云助手单条 stdout 上限约 24 KB，已内置 16 KB/块校验）
.venv/bin/python scripts/cloud.py get --remote /opt/deepswe/results/summary_qwen4-max-deepswe-v1.1-full-v3.json --local results/summary_qwen4-max-deepswe-v1.1-full-v3.json
.venv/bin/python scripts/cloud.py get --remote /opt/deepswe/results/qwen4-max-deepswe-v1.1-report.md --local results/qwen4-max-deepswe-v1.1-report.md
```

更换模型时复制配置并固定新的模型 ID、harness 版本、思考档位和运行日期；不得覆盖历史 run。

## 7. 已完成的运行自检

- API 预检：qwen4-max 返回 `bash` tool call，`finish_reason=tool_calls`；301 token（186 输入 + 115 输出，其中 82 reasoning），端到端 2.04 秒。详见 `results/preflight_qwen4-max.json`，不计入正式 benchmark。
- Verifier 对照：nop 在 `tomlkit-toml-table-converters` 上 reward=0，oracle 在同一题 reward=1，两者均无运行异常；证明空补丁和参考解能被正确区分。
- 首次 Compose 缺失和首次全量 Buildx 缺失均发生在相应任务的模型执行前，保留为环境排障记录，不进入正式分数。
- 单题模型冒烟 `qwen4-max-deepswe-v1.1-smoke-v5`（任务 `tomlkit-toml-table-converters`，单题并发 1）已全链通过：reward=1.0，f2p 60/60，p2p 964/964，0 errors；端到端 1105.8 秒（Agent 1071.6 秒 + verifier 14.9 秒）；prompt 5,323,624（cache 5,177,600）、completion 82,884、reasoning 54,908、total 5,406,508 tokens。该冒烟不计入正式 113 题分数。
- smoke-v1～v4 的失败均保留在远端 `results/runs/`，不进入正式分数：v1 为筛选参数缺 `--path`；v2 为默认源构建过慢人工终止；v3 为 GitHub 下载 uv 超时；v4 为凭据变量名不匹配导致 `Missing credentials`。
- 正式全量 `qwen4-max-deepswe-v1.1-full-v3` 已完整运行 113 题并结束（exit 0）：按模型真实水平口径（模型侧异常按未通过计）**80 通过 / 33 失败 = 80/113 = 70.80%**，`full_113_score_valid=true`（无基础设施异常）。辅助参考：仅有效 0/1 reward 的 111 题中通过 80 题 = 72.07%。
  - 整批并发墙钟：27,851.78 秒（约 7 小时 44 分）；并发调度 4（02:59–03:49 UTC）→ 8（03:49 UTC 起至结束）。
  - 逐题耗时：端到端平均 1499.09 秒、中位 1322.18 秒；Agent 执行平均 1221.52 秒、中位 1132.45 秒；verifier 平均 87.19 秒、中位 34.01 秒。
  - Token：prompt 944,098,250（其中缓存命中 926,443,008）、completion 9,190,133（其中 reasoning 5,608,812）、total 953,288,383。
  - 2 个模型侧异常（已按未通过计入 33 个失败）：`datacurve/opa-template-string-reconstruction`（`NonZeroAgentExitCodeError`，模型执行 `pkill -f "opa"` 匹配到自身含任务描述「OPA …」的命令行而自杀，exit 143；verifier 仍完成并给出 reward=0，失败明确）；`datacurve/koota-composite-trait-aspects`（`VerifierTimeoutError`，模型补丁应用后 baseline 测试很快通过，隐藏用例 `vitest run tests/aspect.test.ts` 持续 100% CPU 挂起超 30 分钟超时，归因于补丁挂死）。
  - 运行中途为提速做过一次续跑：已完成 5 题通过 `pier job resume` 跳过；2 个被中断的 `CancelledError` trial 自动清理并重跑。
  - 正式汇总与报告：`results/summary_qwen4-max-deepswe-v1.1-full-v3.json`、`results/qwen4-max-deepswe-v1.1-report.md`；冒烟汇总：`results/summary_qwen4-max-deepswe-v1.1-smoke-v5.json`。
  - 与官方数据及下一轮提速的完整复盘见第 10 节。

## 8. 结果状态与已知限制

- 运行中和完整完成的结果都必须保留状态字段；部分题通过率不得冒充完整 DeepSWE 分数。
- 不同 harness、reasoning effort、Agent 步数/超时和 API 重试策略会影响分数、token 与耗时。
- 本地方案只作为备用；本机 Apple Silicon Docker 与云端 x86_64 的容器性能不同，耗时不可直接混比。
- 云资源在任务结束后仍需显式释放；在释放前必须确认汇总与必要原始结果已取回。
- 单次 113 题 Pass@1 存在抽样波动：本次 80/113 = 70.80% 的 Wilson 95% CI 约 61.84%–78.39%（±8.4pp）；跨 harness、思考档位、时间或版本的分数不可直接做精确大小比较。

## 9. 官方来源

- DeepSWE 仓库与运行说明：https://github.com/datacurve-ai/deep-swe
- DeepSWE 官方榜（页面抓取受限，本次以第三方镜像核对）：https://deepswe.datacurve.ai/ ；镜像 https://benchlm.ai/benchmarks/deepswe （表日期 2026-09-01，检索 2026-12-24）
- Qwen4-Max 发布页：https://qwen.ai/blog?id=qwen4-max （厂商自报 DeepSWE v1.1 75.7%；BenchLM 模型页 https://benchlm.ai/models/qwen4-max 标注为 Reported by Alibaba）
- mini-swe-agent：https://github.com/SWE-agent/mini-swe-agent
- Pier 包：https://pypi.org/project/datacurve-pier/0.3.1/
- DashScope OpenAI 兼容模式：https://help.aliyun.com/zh/model-studio/compatibility-of-openai-with-dashscope

## 10. 复盘（2026-12-24）：是否符预期、官方对照与下次提速

### 10.1 本次结果与官方数据对照

| 来源 | 配置口径 | 结果 | 说明 |
|---|---|---:|---|
| 本次自跑 `full-v3` | Pier 0.3.1 + mini-swe-agent 2.2.6，`reasoning_effort=xhigh`，113 题单次 Pass@1，国内公共端点，干净环境 | **80/113 = 70.80%** | 113 题全完成，无基础设施异常；2 个模型侧异常按未通过计；有效 0/1 reward 辅助口径为 80/111 = 72.07% |
| Qwen4-Max 发布页（Alibaba 自报） | 自报，公开可见资料未披露完整 harness/agent/思考档/超时/重试细节 | **75.7%** | BenchLM 模型页标注「Reported by Alibaba」；未出现在官方独立榜 2026-09-01 镜像的 28 模型表中 |
| 官方独立榜镜像（`benchlm.ai/benchmarks/deepswe`，表日期 2026-09-01） | 官方口径：113 题 / 91 仓库 / 5 语言，Pass@1 + 置信区间；官方榜均由 Pier + mini-swe-agent 在 Modal 上跑出 | 头部参考：Gemini 3.8 Flash 73.8%、Claude Opus 5 73.6%、GPT-6 Astra 73.2%、GPT-5.6 Sol 72.7%、GLM-5.3 69.0%、Kimi K3 68.5%、GPT-5.5 67.0%、DeepSeek V4 Pro 62.8%、Claude Opus 4.8 59.0%、Qwen3.8 Max 57.5% | 镜像保存 cost/time/token 元数据；Qwen4-Max 不在该快照中 |

**如何解读：**

- 本次 70.80% 比 Qwen4-Max 自报 75.7% 低 **4.9pp**（约 5.6 题）。单次 113 题的 Wilson 95% 置信区间为 **61.84%–78.39%**（约 ±8.4pp），因此从抽样误差看不构成矛盾，但点估计确实低于厂商自报。
- 两者不是严格同条件：自报方未在可访问页面披露评测 harness、agent 版本、思考档、超时与重试细节；本次固定为 Pier 0.3.1 + mini-swe-agent 2.2.6 + `xhigh` + `max_tokens=32768` + 任务默认超时（Agent 10800s / verifier 1800s）+ 国内站公共端点 + 无 Qoder 上下文的干净环境。**不要将自报值或官方榜其它模型分数直接换算对比**。
- 可信性自检全部通过：113 个任务目录与 `manifest.json` 完全一致；nop=0、oracle=1；0 个基础设施异常；2 个模型侧异常按未通过计（见第 7 节）。70.80% 若仅作量级参照放入上述 28 模型快照，约处于第 5 位附近（介于 GPT-5.6 Sol 72.7 与 Claude Fable 5 69.7 之间），高于 Qwen3.8 Max 57.5%——属于符合预期的第一梯队同级表现，低于自报值约 5pp 也与单一 Pass@1 抽样与配置差异相符。
- 分语言通过率：Go 27/34 = 79.4%、Rust 4/5 = 80.0%、JavaScript 4/5 = 80.0%、Python 23/34 = 67.6%、TypeScript 22/35 = 62.9%；分类型：feature_request 76/106 = 71.7%、bugfix 2/4 = 50.0%、enhancement 2/3 = 66.7%。Rust/JS/ bugfix 样本量小，仅作观察。
- Token/步数：总 prompt 944,098,250（缓存命中 926,443,008，占 98.1%）、completion 9,190,133（其中 reasoning 5,608,812）、total 953,288,383；平均每题 prompt 8.35M、completion 81.3k、Agent 步数 84.4。官方榜也提供 cost/output token/agent steps 元数据，但当前快照无 Qwen4-Max 行，只能待后续官方条目出来后再逐项对齐。

### 10.2 本次耗时结构与瓶颈实测

| 阶段 | 均值（秒） | 中位（秒） | P90（秒） | 占总任务墙钟比例 |
|---|---:|---:|---:|---:|
| environment_setup | 174.7 | 129.8 | 336.0 | 11.66% |
| agent_setup | 0.1 | 0.1 | 0.1 | 0.01% |
| agent_execution | 1221.5 | 1132.5 | 1840.0 | 81.48% |
| verifier | 87.2 | 34.0 | 133.6 | 5.82% |
| 整批并发墙钟 | — | — | — | 27,851.78 秒（约 7 小时 44 分，4 → 8 并发） |

- 主要瓶颈是模型推理/工具循环（Agent 执行占 81.5%），其次是每题环境构建（11.7%，15 题超过 300s，最大 1209s），verifier 只占 5.8%（含 koota 单题 30 分钟超时）。
- 并发余量实测：ECS 为 8 vCPU / 30 GiB 可用内存；任务容器典型占用 0.2–1.5 GiB；8 并发时磁盘峰值 56 GB / 295 GB（5 分钟清理 timer 下更稳）。从 ECS 直连百炼做 `qwen4-max` + `xhigh` 并发探测：8 并发 8/8（平均延迟 1.72s）、16 并发 16/16（1.41s）、24 并发 24/24（1.50s），均无限流错误。
- 镜像结构实测：113 个任务的 `task.toml docker_image` 与 `tests/Dockerfile FROM` 集合完全重叠（113/113，同一套 113 个镜像）；抽查的一个基础镜像已自带 `curl`、`git`、`gcc`、`make`、`uv`，但原构建 Dockerfile 仍每任务执行 `apt-get update/install` 和从 GitHub 刷新 LiteLLM cost map，产生可裁剪开销。
- 之前已确认 GA/代理无用：`public.ecr.aws` DNS 已解析到 AWS Global Accelerator IP，共享层命中后单题 `docker pull` 仅约 11s / 新增 ~68MB；真实限制是带宽与并发调度，而不是缺少代理。

### 10.3 已落地的下一轮提速改动

1. **并发默认 8 → 16**：`configs/qwen4-max-deepswe-v1.1.yaml` 与 `run_benchmark.py` 默认并发改为 16，`remote_start.sh` / `remote_resume_retry.sh` 默认 `CONCURRENCY=16`、下一轮默认 job 名 `qwen4-max-deepswe-v1.1-full-v4`（可用 `cloud.py run --env JOB=... --env CONCURRENCY=...` 覆盖）。按线性估算可从 7h44m 降到 ~3.9h；若观测内存/CPU 仍宽松，可在首批 20–30 分钟后评估升到 24 并发（理论上限 ~2.6h）。
2. **跑批前并行预取 113 题镜像**：新增 `scripts/prefetch_images.py` 与 `scripts/remote_prefetch.sh`（6 路并发，自动去重 task/verifier 镜像，`PREFETCH_PLAN/DONE` 摘要输出），把镜像 pull 移出每题 `environment_setup` 关键路径，避免与 agent 工具阶段争抢带宽。
3. **裁剪每任务构建冗余**：`configure_pier.py` 新增幂等补丁——基础镜像已有 `curl`/`git`/`gcc(cc)` 时跳过 `apt-get update/install`；跳过每任务从 GitHub 刷新 LiteLLM model cost map（运行期使用 `LITELLM_LOCAL_MODEL_COST_MAP=true`，不影响判分）。仍保留 uv 复用与阿里云 PyPI 镜像。
4. **磁盘清理加速**：`remote_setup_cleanup.sh` 的 timer 从 10 分钟改为 5 分钟；`cloud.py` 新建 ECS 默认 500 GiB 系统盘与 95 Mbit/s 带宽。
5. **脚本参数化与目录整理**：`cloud.py run` 新增 `--env KEY=VALUE`（仅用于非密钥变量，如 JOB/CONCURRENCY）；40 个一次性排障探针脚本移至 `scripts/diagnostics/`，常规流程脚本保留在 `scripts/` 根下；冒烟默认 job 改为 `smoke-v6` 避免旧目录冲突。
6. **建议流程精简**：同一数据集 commit / 镜像 / harness 配置复跑时，首次部署仍必须做 nop/oracle 对照（证明 verifier 有效）；复跑可复用该结论，仅保留 1 题冒烟（约 18 分钟）验证新构建补丁；不要为了快而改模型 API 端点、`reasoning_effort`、agent 策略、verifier 或超时——这些会改变评测口径。

### 10.4 下次执行注意

- 以上优化只改在本地 `deepswe/` 文件；**当前线上 ECS 仍是旧构建补丁与 10 分钟清理 timer**，下次跑批前需按第 6 节重新上传 `prefetch_images.py`、`configure_pier.py`、`run_benchmark.py`、`cloud.py` 等，并重跑 `remote_configure_pier.sh` 与 `remote_setup_cleanup.sh`。
- 推荐顺序：re-upload → `remote_configure_pier.sh` → `remote_setup_cleanup.sh` → `remote_prefetch.sh`（timeout 2400s）→ `remote_preflight.sh` → 冒烟（`remote_smoke_start.sh` + `remote_wait_smoke.sh`）→ `remote_start.sh`（默认 16 并发）→ `remote_status_compact.sh` 监控 → `remote_summarize.sh --env JOB=...full-v4` → 分块 `get` 取回报告与 JSON。
- 预计耗时：预取镜像一次性约 10–15 分钟（新鲜 95 Mbit/s 主机）；全量 113 题在 16 并发 + 构建裁剪 + 预取下约 **3.5–4 小时**（较本次 7h44m 约减半）；若改 24 并发可进一步压缩，但需实时观察内存与 429。
