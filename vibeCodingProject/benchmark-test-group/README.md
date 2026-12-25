# Benchmark Test Group — 模型 Benchmark 测试方案与实测结果集

本目录用于持续沉淀各类模型 Benchmark 的**测试方案、可复现评测脚本与实测结果**，统一测试环境隔离规范、指标记录口径与数据落盘格式，便于跨模型、跨时间进行横向与纵向对比。

## 1. 目录索引

| Benchmark | 目录 | 测试方案 | 已沉淀测试结果 | 最近评测模型 | 最近测试日期 |
|---|---|---|---|---|---|
| Terminal-Bench（本地模拟 + 官方 4.1 Harbor 直跑） | [`terminal-bench/`](./terminal-bench/) | [测试方案 README](./terminal-bench/README.md)（第 9 节官方直跑） | 本地模拟：[qwen4-max 模拟报告](./terminal-bench/results/qwen4-max-tb41-sim-report.md)（[汇总 JSON](./terminal-bench/results/summary_merged.json)）；官方原题冒烟：[3 题冒烟报告](./terminal-bench/results/qwen4-max-tb41-official-smoke-report.md)（[汇总 JSON](./terminal-bench/results/tb41-official-smoke-summary.json)）；官方 15 题子集：[Batch-1 报告](./terminal-bench/results/qwen4-max-tb41-official-batch1-15-report.md)（6/15=40.0%，[汇总 JSON](./terminal-bench/results/tb41-official-batch1-15-summary.json)）；官方 63 道 CPU 题 k=3 全量：[Batch-2 报告](./terminal-bench/results/qwen4-max-tb41-official-cpu63-k3-report.md)（62 题有分，每题 3 次均值 52.69%，181/189 个样本有分，[汇总 JSON](./terminal-bench/results/tb41-official-cpu63-k3-summary.json)） | `qwen4-max`（国际站新加坡节点） | 2026-12-24 |
| DeepSWE v1.1（云端 Linux Docker） | [`deepswe/`](./deepswe/) | [测试方案 README](./deepswe/README.md) | 正式全量：[qwen4-max DeepSWE v1.1 报告](./deepswe/results/qwen4-max-deepswe-v1.1-report.md)（80/113=70.80%，模型侧异常按未通过计；[汇总 JSON](./deepswe/results/summary_qwen4-max-deepswe-v1.1-full-v3.json)） | `qwen4-max`（国内站） | 2026-12-24 |
| OSWorld-Verified 单步动作预测（方案 B 代理测试，扁平目录） | [`osworld_verified_proxy/`](./osworld_verified_proxy/) | [测试方案 README](./osworld_verified_proxy/README.md) | [2026-06-16 HTML 对比报告](./osworld_verified_proxy/results/report_20260616.html)（单张 GUI 截图 → 预测下一步动作） | `qwen3.7-plus`、`qwen3.7-max-2026-06-08`、`qwen3.7-max`、`kimi-k2.7-code` | 2026-06-16 |

## 2. 目录组织规范（新增 Benchmark 时遵循）

每个 Benchmark 在根下建一个独立子目录，统一采用以下结构：

```
benchmark-test-group/
├── README.md                        # 本文件：总索引 + 通用测试规范
└── <benchmark-slug>/                # 例如 terminal-bench / swebench-verified / gaia 等
    ├── README.md                    # 测试方案文档（官方口径、本地/官方方案、环境隔离、指标口径、复现命令、已知局限）
    ├── scripts/                     # 评测 harness、任务/题目集（或官方数据集拉取脚本）、验证器、自测脚本、结果汇总脚本
    └── results/
        ├── <model>-<date>-report.md # 面向阅读的测试报告（Markdown）
        ├── summary_merged.json      # 结构化汇总结果（JSON，含逐题指标）
        └── runs/                    # 原始运行产物（每次运行独立 run_<UTC时间戳>/，含 results/ 与 traces/）
```

后续每完成一次新评测：
1. 原始运行产物存入对应 Benchmark 的 `results/runs/`，不覆盖历史 run 目录（保留可追溯性）。
2. 生成或更新该 Benchmark 的测试报告，并在 `results/` 保存最新汇总 JSON。
3. 更新本 `README.md` 第 1 节索引表（若该模型在该 Benchmark 已有多次测试，可在该 Benchmark 自己的 README/报告中维护历史记录，总表保留最新一次摘要）。

### 2.1 结果入库边界

- `results/` 中的阅读版报告与脱敏汇总 JSON 入库；各 run 的 `meta.json` 与 `summary.json` 可保留用于参数和批次溯源。
- 完成标记 `DONE`、完整 `traces/`，以及已被 `summary.json` 完整承载的逐题 `results/` 仅保留本地，不入库。
- 含云资源状态、完整 trajectory、未脱敏日志等运行现场时，应像 DeepSWE 一样将整个 `results/runs/` 排除；不得为追求可追溯性而公开敏感现场。
- 各 Benchmark 使用自己的 `.gitignore` 落实上述边界。新增产物入库前仍须完成密钥、个人信息与账号资源标识扫描。

## 3. 通用测试规范（所有 Benchmark 共用）

### 3.1 干净测试环境与记忆屏蔽

- **被测模型与 IDE/宿主 Agent 隔离**：被测模型通过纯 API 调用（或独立 harness 子进程）运行，不使用 Qoder Agent 代答，不把 Qoder 的长期记忆、用户偏好或知识库检索结果注入被测模型的上下文。
- **系统提示最小化**：只提供完成该类任务必需的最小通用 Agent 指令（如终端协议说明、工具调用约定），不夹带答案提示、解法套路或知识库内部文档。
- **会话隔离**：每道题开启全新 `messages` 会话，禁止跨题共享对话历史或共享推理缓存；若协议涉及思考内容回传，按模型官方要求配置（如 qwen4 代多轮配置 `preserve_thinking=False`）。
- **进程与文件系统隔离**：每题在系统临时目录（如 `/tmp`）下使用独立工作目录、独立 `HOME`、独立 `TMPDIR`；命令子进程采用最小环境变量白名单（仅保留 `PATH`、`HOME`、`TMPDIR`、`LANG`、`LC_ALL` 等运行必需项），不继承评测宿主的全部环境变量与密钥。验证器/评分脚本放在被测沙箱目录之外，模型执行期间不可读取。

### 3.2 密钥与隐私安全

- 密钥统一通过环境变量 + 仓库根目录 `.env` 注入，Python 代码使用 `python-dotenv`（`load_dotenv()` 默认不覆盖已有环境变量）读取；代码中禁止硬编码密钥。
- 选定节点密钥后配套使用该节点的端点变量（如新加坡测试 Key `DASHSCOPE_API_KEY_INTL_SG_TEST` 配套 `DASHSCOPE_API_KEY_INTL_SG_TEST_URL`），不跨节点混用。
- 任何报告、JSON 汇总、日志提交 Git 前必须扫描：
  - 真实 API Key / Secret 明文（禁止回显或落盘）；
  - workspace 级专属端点域名（含 workspace ID 的 `llm-xxx.*.maas.aliyuncs.com` 等）；
  - 本机用户绝对路径（`/Users/<用户名>/...`）与账号 UID、公网 IP、云实例 ID。
  - 沙箱临时路径（如 `/tmp/...`）不属于隐私路径，可保留用于复查现场。

### 3.3 统一指标口径

每次测试至少记录以下三类核心指标：

1. **得分 / 通过率（Score）**
   - 明确题数、通过判定方式（确定性验证器 / 官方测试套件 / LLM-as-judge）与评分公式。
   - 若题目难度分层（如基础/困难/隐藏测试层），**同时给出各层通过率与总通过率**，避免题集偏易触发天花板效应造成虚高误导。
   - 明确区分「官方榜单口径分数」与「本地模拟子集分数」，禁止把模拟分直接标注为官方分数。

2. **Token 消耗**
   - 逐题与汇总记录：`prompt_tokens`、`completion_tokens`、`total_tokens`、`reasoning_tokens`（思考部分，含在输出内）、`cached_tokens`（缓存命中部分，含在输入内）。
   - 汇总总消耗时说明是否包含中断重跑、重试等额外开销；若 harness 中途异常导致部分调用未落盘统计，必须显式注释。

3. **耗时（以任务端到端完成时间为主）**
   - 主口径为每题端到端墙钟时间 `wall_s`（从任务下发到验证完成，包含模型推理、工具执行、验证脚本与等待重试），记录平均值、中位数、最大/最小值与任务耗时之和。
   - 辅助拆解：`model_time_s`（各次模型 API 请求往返耗时累加）、`exec_time_s`（命令执行耗时）、`verify_s`（验证器耗时）、批次并发墙钟时间（`overall_wall_s`）与并发数。
   - **不单独采集或强调 TTFT**（除非某 Benchmark 本身属于推理服务 SLA 验收场景）。

### 3.4 验证器可靠性与防作弊要求

- **先自测再跑模型**：每道自研任务的验证器必须先通过本地自测：初始未解状态 verify 失败（非空题），参考解执行后 verify 通过。
- **防止模型利用 harness 异常误判**：读取子进程输出使用 `encoding="utf-8", errors="replace"`（防止二进制输出导致 harness 崩溃丢统计）；单轮执行与验证均设置超时与整组进程回收（`start_new_session=True` + `os.killpg`）；单轮 harness 异常应反馈给模型继续而非直接丢弃整题数据。
- **防硬编码答案**：对函数型/脚本型任务，评分时在临时干净目录中重跑模型产物，并使用新生成的隐藏样本（新随机输入、新 token、新依赖图）调用模型函数动态复核。
- **API 重试策略**：429/5xx/连接重置错误使用 full-jitter 指数退避重试（有最大重试次数上限），重试次数计入统计，禁止固定间隔同步重试。

## 4. 复现脚本运行环境说明

- 运行 harness 的 Python 解释器需安装 `openai` 与 `python-dotenv`（沙箱内模型命令不依赖第三方包，仅使用标准库与系统工具）。
- 密钥写入仓库根目录 `.env`（已在 `.gitignore` 忽略），不要把真实 `.env` 提交到 Git。
