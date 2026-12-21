# 改动前后评测对照（eval-based loop）

问答链路（`app/` 下的 tools / price_verifier / prompts / pipeline / ga_price / ecs_price 等）每次改动，
**push 与部署前必须跑一轮改前/改后同口径评测**，用数据判断影响，而不是只看单测。

## 1. 前置：确认「改前」基线进程没被污染

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN                 # 谁在监听
ps -o pid,lstart -p <pid>                        # 它的启动时刻
stat -f '%Sm %N' -t '%Y-%m-%d %H:%M:%S' app/*.py # 代码最后修改时刻
```

8000 上常驻进程必须**早于**本次改动，才能当改前对照；若晚于，说明它已含改动，
必须先 kill 重启（否则评测跑的是旧进程内存里的字节码，结论全部失真）。

## 2. 新代码另起端口，不动 8000

```bash
.venv/bin/python - <<'PY'   # 凭证用 dotenv_values 从工作区根 .env 注入，全程不打印值
import os, subprocess
from pathlib import Path
from dotenv import dotenv_values
vals = dotenv_values(Path("<工作区根>/.env"))
env = dict(os.environ)
env.pop("QA_MODEL", None); env.pop("EVAL_BASE", None)
env["DASHSCOPE_API_KEY"] = vals.get("DASHSCOPE_API_KEY_INTL_SG_TEST") or ""
env["DASHSCOPE_BASE_URL"] = vals.get("DASHSCOPE_API_KEY_INTL_SG_TEST_URL") or ""
p = subprocess.Popen([".venv/bin/python", "run.py", "--port", "8001"], env=env,
                     stdout=open("/tmp/qa8001.log", "w"), stderr=subprocess.STDOUT,
                     start_new_session=True)
print("pid:", p.pid)
PY
```

起完先核实进程在、端口在监听、`/api/health` 返回 `ok:true`，再进入评测。

## 3. 新能力先补 golden set case

`data/eval/golden_set.json`（已 gitignore）里的 case 只覆盖已有题型。
**新增或变更某类能力时必须先补 case**，否则评测只能证「没有回归」，证不了「改动生效」。

- `type` 填 `price` 才会走价格硬门（改前若回 clarify，会直接判「价格未官方核实」fail）。
- `must_contain` / `must_avoid` 只写稳定要点，**不写具体价格数字**（官方调价会造成假回归）。
- 非模型产品（如 GA 全球加速）的表格不含 `Cache Input` 表头，`cache_gate` / `region_gate` 会自动跳过。

## 4. 两轮对照（必须串行）

```bash
# 改前（默认打 8000）
.venv/bin/python -u eval-based-loop/eval_harness.py run

# 改后（打新代码端口，基线显式指向改前报告）
EVAL_BASE=http://127.0.0.1:8001 .venv/bin/python -u eval-based-loop/eval_harness.py run \
    --baseline data/reports/eval-<改前时间戳>.json
```

- 提问端口由 `EVAL_BASE` 统一控制（`judge_quality.BASE` 与 `eval_harness` 同源）。
- **两轮必须串行**：各自评审并发默认 4，并行会叠成 8 路 GLM 请求易限流。
- 等待用完成信号，不要固定 sleep：`until ! ps -p <pid>; do sleep 20; done`。
- 29 case 一轮约 10 分钟；中断后可用 `--resume` 从 `data/eval/eval-partial.json` 续跑。
- `--ids` 试跑同样会生成报告并顶替「上次报告」默认基线，验证完要删掉。

## 5. 怎么读结论

| 信号 | 判定 |
|---|---|
| 硬门退化（pass→fail 且含 hard_fail） | 一票否决，不许上线 |
| judge 判定退化（无硬门失败） | 可能评审噪声，换档或复跑确认 |
| 通过率↑，或持平且 p95↓ | 改进 |
| 通过率↓ / 耗时明显上升 | 需定位后再决定 |

价格硬门只作用于 `type==price`：要求 `price_status==official`、审计非 `mismatch`，
外加内部路径泄漏、缓存价硬门（官方目录公布过缓存命中价的型号，回答表 Cache Input 列不得为占位符）、
地域硬门（行标签地域与 scope 自相矛盾）。

judge 用 `glm-5.3`，默认 `reasoning_effort=low`（`EVAL_JUDGE_EFFORT` 置空恢复长思考）；
与历史长思考报告对比时边界题可能翻转，报告里会注明档位差异。

## 6. 一次实际记录（2026-12-21，GA 全球加速能力上线前）

评测集 29 case（27 原有 + 2 个新增 GA case），改前 = 8000 上 12-18 启动的旧进程，改后 = 8001 新代码。

| 指标 | 改前 | 改后 | Δ |
|---|---|---|---|
| 通过率 | 17.2%（5 / 17 / 7） | 24.1%（7 / 18 / 4） | +6.9pp |
| 耗时 avg / p95 | 9.3s / 25.8s | 9.4s / 24.1s | +0.1s / −1.7s |
| coverage 均分 | 2.72 | 3.03 | +0.31 |
| 退化 case | — | 无 | ✅ |

GA 两题从「硬门失败 `价格未官方核实(clarify)` + judge FAIL（答非所问）」翻为 PASS
（coverage 5 / structure 5 / caliber 5 / brevity 4 / usability 5）。
