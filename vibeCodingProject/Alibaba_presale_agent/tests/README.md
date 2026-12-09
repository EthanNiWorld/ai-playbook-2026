# 测试与验收

分两类：**离线单测**（不依赖网络/服务）与 **联调脚本**（需先启动服务）。

## 1. 离线单测

```bash
.venv/bin/python tests/test_self.py
```

覆盖价格问题识别、模型名提取、BM25 分词与检索、prompt 硬约束、SQLite 落库与反馈回写等纯逻辑，不调 LLM、不打外部搜索。改了 `price_verifier.py` / `knowledge.py` / `store.py` 后先跑它。

价格结构类断言用**真实页面 / 真实接口响应的逐字节选**做夹具（`tests/e2e/assets/pricing_page_20261203_trimmed.html`、`pricing_page_20261209_badge_trimmed.html`、`qwencloud_catalog_20261203_sample*.json`、`qwencloud_catalog_20261204_sample*.json`），不用手工构造的结构——手工夹具会把已被官方下线的页面结构冻结在测试里，造成线上缓存价丢失、离线却全绿（2026-12-03 事故：当时 432 通过 / 0 失败）。

抓取函数要有一条**只替换网络层**（`httpx.MockTransport`）的用例，不要整段桩掉抓取函数：整段桩替换会连请求体编码一起跳过，2026-12-03 实测 httpx 0.28 下 `AsyncClient` 的 `data=[(k, v), ...]` 会抛 "Attempted to send an sync request"，离线 472 全绿而线上目录恒不可用，直到服务冒烟才暴露。表单一律传 `dict`。

型号裁决的回归点在「目录裁决 / 型号裁决」一组用例：版本号长短不同的型号不算同款（问 `glm5.4` 不得拿到 `glm-5` 的价，也不得把 `glm-5` 当目录候选），同族不同款（`qwen3.8-27b` 与 `qwen3.8-flash`）各自命中，省略档位后缀（`kimi-k3.1` → `kimi-k3.1-pro`）仍收敛。改 `_resolve_official_ids` / `_catalog_candidates` / `_id_in_query` 后必跑。

百炼未上架型号的口径是应用层通用机制：`app/unlisted.py` 管措辞（`RESALE_NOTES` 登记有转售 / 替代信息的型号，没登记的只回「未上架 + 联系我的义父」），`verify_price_for` 返回 `unlisted` / `sources_ok` 做判定，`pipeline._unlisted_block` 把原句放到用户问题旁边。新增此类型号只在 `RESALE_NOTES` 加一行；改判定逻辑后跑「未上架判定 / 未上架口径块」用例（已上架不判、来源没取到不判、有目录候选不判）。

## 2. 联调脚本（需服务已在 8000 端口运行）

```bash
python run.py &          # 独立终端启动，或按 README 用 docker compose up -d

.venv/bin/python tests/e2e/test_followup.py    # 追问链：基线价格问 → 「呢？」→「价格。」
.venv/bin/python tests/e2e/test_colloquial_model.py  # 口语模型名：'kimi k3.1 pro' 归一 / 家族词守卫不挪用历史模型
.venv/bin/python tests/e2e/test_qwen4_alias.py  # qwen4 .0 别名 / 在售目录候选重核 / SG+BJ 缓存读写价与地域隔离
.venv/bin/python tests/e2e/test_param_suffix_models.py  # 参数量后缀：27b/a95b 目录优先裁决 / 详情页缓存价 / 用量拆分计价不拒答
.venv/bin/python tests/e2e/test_product_pricing.py  # 产品定价：Qoder 等非百炼模型产品不注入百炼回落证据
.venv/bin/python tests/e2e/test_price_followup_competitor.py  # 表格追问 + 竞品比价 + 单节点成本汇总（默认 SG / 明确北京仅 BJ）
.venv/bin/python tests/e2e/test_toolloop_fx_clarify.py  # v3 工具循环：换算题不被缺型号反问劫持；快路径（缺型号反问/纯汇率）秒回回归
.venv/bin/python tests/e2e/test_pitfall_regressions.py  # 历史踩坑原句：汇率折扣互斥双答案 / 折扣口径 / 视频按秒 / 生图按张
.venv/bin/python tests/e2e/test_screenshot_qa.py  # 截图问答：模型读图调 verify_price / 历史重发截图追问 / 纯图回归
.venv/bin/python tests/e2e/test_screenshot_unit_price.py  # 带用量截图问单价不误判成本题 / 省略后缀 kimi-k3.1 收敛到 pro / 成本闸门回归保护
.venv/bin/python tests/e2e/test_toolcall_probe.py  # 探针：DashScope 流式 tool_calls 格式验证（直连模型，无需服务）
.venv/bin/python tests/e2e/test_vision_probe.py  # 探针：图像 + tools + enable_thinking 流式共存（直连模型，无需服务）
.venv/bin/python eval-based-loop/judge_quality.py    # 回答质量：代码硬指标 + 交叉厂商 LLM 评审（评测闭环脚本，见 §3）
.venv/bin/python tests/e2e/ui_regression.py --mock  # UI 布局与模拟流式回归，不调用模型、不写问答记录
.venv/bin/python tests/e2e/ui_regression.py    # 前端 UI + 真实模型联调（CDP 驱动浏览器）
```

| 脚本 | 依赖 | 副作用 |
|---|---|---|
| `test_followup.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写入回答记录 |
| `test_colloquial_model.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写入回答记录 |
| `test_qwen4_alias.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写 5 条回答记录 |
| `test_param_suffix_models.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写 4 条回答记录 |
| `test_product_pricing.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写入回答记录 |
| `test_price_followup_competitor.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写入 4 条回答记录；竞品比价需联网搜索 |
| `test_toolloop_fx_clarify.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写 3 条回答记录 |
| `test_pitfall_regressions.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写 4 条回答记录 |
| `test_screenshot_qa.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写 3 条回答记录（含截图） |
| `test_screenshot_unit_price.py` | 服务 + 有效 `DASHSCOPE_*` | 向 `data/qa.db` 写 3 条回答记录（含截图） |
| `test_toolcall_probe.py` | 有效 `DASHSCOPE_*`（无需服务） | 无 |
| `test_vision_probe.py` | 有效 `DASHSCOPE_*` + `/tmp/apa_probe.png`（无需服务） | 无 |
| `eval-based-loop/judge_quality.py` | 服务 + `DASHSCOPE_*` | 每个 case 写 1 条记录；报告落 `data/reports/` |
| `ui_regression.py --mock` | 服务 + 本机 Chrome | 浏览器内模拟问答与反馈；不写数据库；截图落 `/tmp/` |
| `ui_regression.py` | 服务 + 本机 Chrome | 写 1 条回答 + 1 条点踩反馈；截图落 `/tmp/` |

联调脚本默认会真实调用 LLM 并消耗额度。本地启动服务时 `DASHSCOPE_API_KEY` 必须与 `DASHSCOPE_BASE_URL` 配对（workspace 密钥 `sk-ws-` 配专属端点，配公网默认端点会 401）；根目录 `.env` 只有带后缀的密钥变量，需显式映射一对再启动。仅改动 `static/` 时优先运行 `ui_regression.py --mock`，覆盖首屏布局、侧栏折叠、流式状态、反馈显隐、价格表横滑、移动端入口、中文输入法保护与异常后的新会话恢复；需要验证模型链路时再运行默认模式。

> `data/` 已在 `.gitignore` 与 `.dockerignore` 中排除，测试产生的记录不会进入仓库或镜像。

## 3. 评测闭环与线上交付日报（eval-based-loop/）

评测闭环脚本集中在项目根目录 `eval-based-loop/`（不进镜像）：`eval_harness.py`（build / run / refresh / diagnose 四命令，设计见 [docs/design.md](../docs/design.md)「评测与自迭代闭环」）、`judge_quality.py`、`daily_audit.py` 及两者的离线回归。

```bash
# 架构回归评测：build 挖历史生成 golden set → run 回放对比基线 → refresh 增量入集 → diagnose 重放定界
.venv/bin/python eval-based-loop/eval_harness.py run

# 中断后接着跑：复用断点里已有回答的 case，只补跑剩余与失败的（断点 data/eval/eval-partial.json）
.venv/bin/python eval-based-loop/eval_harness.py run --resume

# judge 并发提高到 8：回答仍串行；若出现限流或排队恶化则降回 4
EVAL_JUDGE_CONCURRENCY=8 .venv/bin/python eval-based-loop/eval_harness.py run --resume

# 手动运行：云助手只读快照 → 私有 OSS → 本地检查；最多抽审 8 条
.venv/bin/python eval-based-loop/daily_audit.py --instance-id <ECS_INSTANCE_ID>

# 复用已下载快照，只做确定性检查，不产生评审模型费用
.venv/bin/python eval-based-loop/daily_audit.py --skip-sync --no-judge

# daily_audit 自身的离线回归
.venv/bin/python eval-based-loop/test_daily_audit.py

# eval_harness 缓存价 / 地域两道硬门自身的离线回归（不联网、不调评审模型）
.venv/bin/python eval-based-loop/test_eval_gates.py
```

`eval_harness.py run` 对价格题除 `price_status==official` 且审计非 mismatch 外，另有两道不依赖 judge 的确定性硬门：**缓存价硬门**（以官方结构化价格目录为 oracle，公布过缓存命中价的型号，回答表 Cache Input 列不得为占位符——旧硬门在缓存列全是「—」时照样放行）与**地域硬门**（行标签的地域与 scope 自相矛盾即错标，如 `China (Beijing) · Virginia`）。目录不可达时缓存价硬门记为跳过，不判失败。

最终判定 = 硬门失败 fail > judge fail > 评审无可用结果 warn > judge warn > 弱分（任一维度 ≤3）warn > pass。「评审无可用结果」靠评审结果的 `raw_ok` 字段区分。2026-12-04 修复：此前 `run` 的评审结果从不带 `raw_ok`，全部 case 被判 warn，pass 分支走不到——11-12 至 12-04 的报告全部 pass=0，退化检测（pass→fail）从未触发。现在 `_run_judge` 补 `raw_ok`（verdict 是 pass/warn/fail 之一且有非空 scores 才算可用）。**旧报告不改文件**：与基线对比时（`_compare`）两边的逐 case 判定与通过率都按现行规则重算，只在两边都有的 case 上比（`--ids` 跑子集时基线是全集，直接比通过率口径不一致）。重算后改前基线 11.1% → 12-04 改后 22.2%。

`run` 的耗时与续跑：
- **提问串行、评审并发**：回答逐个提问（一次只有一个在途请求，`latency_ms` 不受并发干扰），评审提交到线程池与后续 case 的生成重叠，并发数默认 4，可通过 `EVAL_JUDGE_CONCURRENCY=8` 提高；`eval_harness.py run` 与独立 `judge_quality.py` 共用该配置。评审的模型、提示词、参数不变，报告仍按 case 原顺序输出，判定口径与串行一致。并发提高不代表线性提速，需观察评审端 TPM、队列与限流。
- **思考强度**：qwen4 回答侧默认 `QA_REASONING_EFFORT=low`，用于减少每轮生成耗时。GLM-5.3 judge 在当前端点强制思考：传 `enable_thinking=False` 直接 400；`thinking_budget` 被接受但**静默无效**（设 1024 实际仍思考 8665）；压低 `max_tokens` 会让思考挤空正文、评分解析失败。可用且有效的只有 `reasoning_effort`（端点只接受 `low` / `high` / `max`），默认 `low`，`eval_harness.py run` 与 `judge_quality.py` 共用 `EVAL_JUDGE_EFFORT`，置空即恢复模型默认长思考。默认取 `low` 的依据（2026-12-04，同一批已记录回答对照重判）：53 次 verdict 一致 51 次，不一致的 2 次是同一道卡在 warn/fail 边界的题；coverage 分差全部在 ±1 内；单次评审耗时中位 35~42s → 3.5~4.4s。注意历史报告由长思考评出，判定层面可与之对比，但边界题可能翻转；发布门禁类终审建议把变量置空。报告 json 的 `judge_effort` 记录当轮档位（旧报告无该字段，按 `default` 长思考读），与基线档位不同时终端与 md 对比段会注明；pass→fail 且无硬门失败的退化建议换档复跑再下结论。`--resume` 复用的断点结果沿用当时的档位，换档续跑会得到混合档位的报告。
- **逐 case 落盘**：每完成一个评审就写断点 `data/eval/eval-partial.json`；`--resume` 复用断点里已有回答且评审有评分的 case，问答失败或评审三次重试均失败的 case 会重跑。整轮成功后断点自动删除；`--ids` 只补跑子集且断点里还有范围外结果时保留断点。
- **瞬态容错**：问答拿到空响应（无 SSE 事件）时自动重试一次；评审客户端超时 `EVAL_JUDGE_TIMEOUT`（默认 300 秒），超时走 `_llm_json` 的三次重试。
- **退出码**：有 case 判 fail 即返回 1（与「被中断」同码）。用脚本循环 `--resume` 时须以断点文件是否存在区分「还有剩余」与「已出报告」，不要只看退出码。

2026-12-04 实测：评审端变慢（单次 70~95 秒，前一日约 5 秒）时，串行结构把评审耗时原样传导到总时长（27 case 约 100 秒/case）；并发化后回答 6 分钟内收齐、整轮约 10 分钟。评审端在 4 个并发下并不给出 4 倍吞吐（更像按 TPM/队列限速），瓶颈仍在评审模型本身。

日报读取 `answers` 中上一游标后的新记录，默认限近 24 小时，排除 `judge-/replay-/diagnose-/daily-audit-` 会话。全量检查踩、价格审计、中断、内部路径、来源和耗时；按风险优先最多抽审 8 条。报告与游标分别落 `data/reports/daily-<时间戳>.md/.json` 和 `data/eval/daily_audit_state.json`，原始问答不进入 Git。

日报同时消费 `tool_trace_json` / `history_json` / `image_count` 三列（`pipeline.py` 落库）：

- **确定性信号**：工具 `status=error` 标 `tool_error`；带图成本测算题未调 `calculate_token_cost` 标 `cost_without_calculator`（#198 模型心算事故的代码级证据）。两者无语义证据时只升到 warn，不直接判 fail。
- **耗时拆分**：`非工具耗时 = latency_ms − 工具耗时之和`，归因慢在工具还是检索/生成。
- **评审输入**：`tool_calls` 与 `history_json`（本轮实际注入的脱敏历史）进入 `system_meta`；没有落库历史时退回同会话既有记录反推，并告知评审「未必等于当时上下文」。
- **旧快照降级**：部署前拉的快照没有这三列，按 `PRAGMA table_info` 探测后再拼 SQL，报告标「旧快照缺列 N 条」，不把「无轨迹」误判成「未调工具」。

副作用与边界：

- 远端只执行容器内 `VACUUM INTO` 和 OSS 上传，**不停止/重启服务、不改配置、不新增线上问答**；OSS 会覆盖同一个 `presale-agent/eval/remote-qa.db.gz` 快照对象。
- 语义抽审调用 `DAILY_JUDGE_MODEL`（默认 `glm-5.2`、关闭思考）并消耗少量 token；深度 `eval_harness` 仍默认用 `glm-5.3`。`--no-judge` 可完全关闭。未抽审记录标 `unreviewed`，绝不算通过。
- 优化建议只含证据、候选文件、影响和回归入口，**不会自动改代码**。`needs_replay=true` 表示必须带原 history 重放后才能定界，不能用单轮回放代替。

### 每天 08:00（macOS launchd，默认不启用）

模板为 `deploy/com.alibaba.presale-agent.daily-audit.plist`。确认启用时，在项目目录执行（会把模板中的 `__PROJECT_ROOT__` 替换为当前项目路径，并写入当前用户的 LaunchAgents）：

```bash
mkdir -p "$HOME/Library/LaunchAgents"
sed -e "s|__PROJECT_ROOT__|$PWD|g" -e "s|__ECS_INSTANCE_ID__|<ECS_INSTANCE_ID>|g" \
  deploy/com.alibaba.presale-agent.daily-audit.plist \
  > "$HOME/Library/LaunchAgents/com.alibaba.presale-agent.daily-audit.plist"
launchctl bootstrap "gui/$UID" "$HOME/Library/LaunchAgents/com.alibaba.presale-agent.daily-audit.plist"
```

运行环境要求：本机 `.venv`、阿里云 CLI 与 `ecsdeploy` profile 可用，工作区 `.env` 含 OSS 与评审模型配置；实例 ID 在上方安装命令中写入用户级 plist，不进入公开仓库。时间按 Mac 系统时区；睡眠时错过的任务通常会在唤醒后补跑，关机期间不能保证 08:00 准点。日志在 `/tmp/alibaba-presale-agent-daily-audit.log`，成功后发送 macOS 通知。模板和脚本仅入库，安装前不会注册任何定时任务。
