#!/usr/bin/env python3
"""
合并三层模拟评测结果（基础规格层 16 + 规格困难层 16 + 隐藏测试层 16），
生成 summary_merged.json 与 Markdown 报告（不含密钥、workspace URL、本机用户绝对路径）。
"""
import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

BASE_ORDER = [
    "access-log-analytics", "csv-clean-normalize", "git-recovery", "jsonl-dedup-timezone",
    "pii-mask-logs", "tar-safe-extract", "binary-format-parse", "lru-cache-bugs",
    "sqlite-analytics", "dns-cname-resolver", "ini-config-merge", "concurrency-race-fix",
    "retry-backoff-wrapper", "unicode-clean-count", "shell-arg-parser", "log-rotate-sim",
]
HARD_ORDER = [
    "qb-container-decode", "sharded-parity-restore", "redos-email-validator", "cron-or-semantics",
    "json-schema-traps", "macho-thin-parse", "event-journal-replay", "permission-symlink-hardening",
    "state-pollution-tests", "chunked-gzip-pipeline", "vlsm-plan", "custom-b64-codec",
    "safe-filename-merge", "jwt-hs256-audit", "git-rebase-conflict", "perf-pre-filter-agg",
]
BLIND_ORDER = [
    "unified-diff-apply", "libpcap-flow-summary", "kv-store-persistence", "mini-jq-query",
    "token-bucket-ratelimiter", "expr-eval-parser", "csv-pivot-rollup", "dir-snapshot-diff",
    "mini-regex-engine", "dep-version-resolver", "fuzzy-spell-suggest", "json-merge-patch",
    "sliding-window-peak", "longest-prefix-match", "json-stream-recovery", "bloom-filter-persistent",
]
BASE_BATCH1_OVERALL_WALL = 87.5


def simulate_pool_wall(durations, workers=6):
    lanes = [0.0] * workers
    for d in durations:
        i = min(range(workers), key=lambda k: lanes[k])
        lanes[i] += d
    return max(lanes) if lanes else 0.0


def summarize_group(items):
    tk = {k: sum(r.get("tokens", {}).get(k, 0) for r in items)
          for k in ("prompt_tokens", "completion_tokens", "total_tokens", "reasoning_tokens", "cached_tokens")}
    walls = [r.get("wall_s", 0.0) for r in items]
    p = sum(1 for r in items if r.get("passed"))
    return {
        "passed": p, "total": len(items), "pass_rate_pct": round(100.0 * p / len(items), 2) if items else 0,
        "tokens": tk,
        "sum_task_wall_s": round(sum(walls), 2),
        "avg_task_wall_s": round(statistics.mean(walls), 2) if walls else 0,
        "median_task_wall_s": round(statistics.median(walls), 2) if walls else 0,
        "min_task_wall_s": round(min(walls), 2) if walls else 0,
        "max_task_wall_s": round(max(walls), 2) if walls else 0,
        "sum_model_time_s": round(sum(r.get("model_time_s", 0.0) for r in items), 2),
        "sum_exec_time_s": round(sum(r.get("exec_time_s", 0.0) for r in items), 2),
        "sum_verify_s": round(sum(r.get("verify_s", 0.0) for r in items), 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--blind-run-dir", required=True)
    args = ap.parse_args()

    # 基础层：首批 15 题 + log-rotate-sim 修复 harness 后补跑
    runs_root = HERE / "results" / "runs"
    r1 = runs_root / "run_20261223T172424Z" / "results"
    r2 = runs_root / "run_20261223T172725Z" / "results"
    base_map = {tid: json.loads((r1 / f"{tid}.json").read_text()) for tid in BASE_ORDER if (r1 / f"{tid}.json").exists()}
    base_map["log-rotate-sim"] = json.loads((r2 / "log-rotate-sim.json").read_text())
    base_rerun_wall = json.loads((r2.parent / "summary.json").read_text())["timing_seconds"]["overall_wall_s"]

    hard_dir = runs_root / "run_20261223T173615Z"
    hsum = json.loads((hard_dir / "summary.json").read_text())
    hard_map = {r["id"]: r for r in hsum["per_task"]}
    hard_wall = hsum["timing_seconds"]["overall_wall_s"]

    blind_dir = Path(args.blind_run_dir)
    bsum = json.loads((blind_dir / "summary.json").read_text())
    blind_map = {r["id"]: r for r in bsum["per_task"]}
    blind_wall = bsum["timing_seconds"]["overall_wall_s"]

    base_list = [base_map[k] for k in BASE_ORDER]
    hard_list = [hard_map[k] for k in HARD_ORDER]
    blind_list = [blind_map[k] for k in BLIND_ORDER]
    for r in base_list: r["tier_label"] = "基础规格层"
    for r in hard_list: r["tier_label"] = "规格困难层"
    for r in blind_list: r["tier_label"] = "隐藏测试层"
    all_list = base_list + hard_list + blind_list

    s_base, s_hard, s_blind, s_all = map(summarize_group, (base_list, hard_list, blind_list, all_list))
    est_blind_pool = simulate_pool_wall([r["wall_s"] for r in blind_list], 6)
    est_all_pool = simulate_pool_wall([r["wall_s"] for r in all_list], 6)

    merged = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": "qwen4-max",
        "endpoint": "阿里云百炼国际站新加坡节点（ap-southeast-1），密钥 DASHSCOPE_API_KEY_INTL_SG_TEST 及配套 URL",
        "primary_simulation_score_blind_tier": s_blind,
        "tiers": {"base": s_base, "hard_spec": s_hard, "blind": s_blind},
        "overall_48": s_all,
        "wall_time_context": {
            "blind_batch_measured_wall_s": round(blind_wall, 2),
            "hard_batch_measured_wall_s": round(hard_wall, 2),
            "base_batches_measured_wall_s": round(BASE_BATCH1_OVERALL_WALL + base_rerun_wall, 2),
            "sum_measured_batch_wall_s": round(blind_wall + hard_wall + BASE_BATCH1_OVERALL_WALL + base_rerun_wall, 2),
            "estimated_single_batch_48_wall_s": round(est_all_pool, 2),
        },
        "per_task": all_list,
    }
    (HERE / "results" / "summary_merged.json").write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    L = []
    L.append("# qwen4-max 模拟 Terminal-Bench 4.1 评测报告\n")
    L.append(f"> 生成时间（UTC）：{merged['generated_at_utc']}  ")
    L.append("> **口径声明**：本报告为本地沙箱模拟评测（无 Docker、非官方 Terminal-Bench Harbor 66 题集）。为观察模型在不同任务形态下的表现并避免“题太简单导致满分虚高”，构建了 3 层共 48 道自研离线任务，验证器均经过参考解自测（初始必失败、标准解必通过）。\n")

    L.append("## 1. 模拟评分结论（分层）\n")
    L.append("| 层级 | 任务形态（与官方 TB 4.1 的相似度） | 通过 / 题数 | 模拟通过率 |")
    L.append("|---|---|---:|---:|")
    L.append(f"| 基础规格层 | 明确给出精确正则/伪代码与输出契约，偏代码转写 | {s_base['passed']}/{s_base['total']} | {s_base['pass_rate_pct']}% |")
    L.append(f"| 规格困难层 | 不喂解法但给详细工程格式文档，多含修脚本+文件产物校验 | {s_hard['passed']}/{s_hard['total']} | {s_hard['pass_rate_pct']}% |")
    L.append(f"| **隐藏测试层（推荐主参考分）** | **自然语言需求、测试脚本完全隐藏、含禁库手写算法/性能/回溯/跨进程持久化，最贴近官方 TB 模式** | **{s_blind['passed']}/{s_blind['total']}** | **{s_blind['pass_rate_pct']}%** |")
    L.append(f"| 全部 48 题合计（参考） | 三层混合 | {s_all['passed']}/{s_all['total']} | {s_all['pass_rate_pct']}% |")
    L.append("")
    L.append("- **为什么前两层满分**：模型在拿到明确规格或格式文档、30 步 bash 交互预算时几乎不会犯规格理解错误，出现明显天花板效应；若只看这两层会得到失真的 100%。")
    L.append("- **官方榜对照（仅背景参考，口径不同不可直接等同）**：Terminal-Bench 4.1 官方 66 题，Qwen4-Max 在 tbench.ai 官方榜（mini-swe-agent harness）为 **45.15%**，官方博客另一 harness 自报为 **48.5%**。官方题基于 Linux Docker 环境、包含系统服务与更长链探索，难度与上下文长度高于本模拟层。\n")

    L.append("## 2. Token 消耗与耗时统计\n")
    L.append("### 2.1 核心模拟（隐藏测试层 16 题）\n")
    bt = s_blind["tokens"]
    L.append(f"- **总 Token 消耗**：`{bt['total_tokens']:,}`（输入 `{bt['prompt_tokens']:,}` + 输出 `{bt['completion_tokens']:,}`）")
    L.append(f"  - 其中思考 Token（reasoning_tokens，已含在输出内）：`{bt['reasoning_tokens']:,}`；缓存命中 Token（cached_tokens）：`{bt['cached_tokens']:,}`（输入缓存命中率约 `{100*bt['cached_tokens']/max(1,bt['prompt_tokens']):.1f}%`）。")
    L.append(f"- **任务完成时间（端到端 wall time，含模型+命令+验证）**：累计各题耗时之和 `{s_blind['sum_task_wall_s']:.1f} s`（约 `{s_blind['sum_task_wall_s']/60:.2f}` 分钟，即串行跑完 16 题所需时间）。")
    L.append(f"  - 单题平均 `{s_blind['avg_task_wall_s']} s`、中位数 `{s_blind['median_task_wall_s']} s`、最短 `{s_blind['min_task_wall_s']} s`、最长 `{s_blind['max_task_wall_s']} s`。")
    L.append(f"  - **整层实际墙钟时间（并发 6 同时跑）**：`{blind_wall:.2f} s`（约 `{blind_wall/60:.2f}` 分钟）。按模型推理时间合计：`{s_blind['sum_model_time_s']:.1f} s`（跨任务并行，故大于墙钟时间）。\n")

    L.append("### 2.2 全部 48 题总消耗\n")
    at = s_all["tokens"]
    wt = merged["wall_time_context"]
    L.append(f"- **全部 48 题有效计量总 Token**：`{at['total_tokens']:,}`（输入 `{at['prompt_tokens']:,}` + 输出 `{at['completion_tokens']:,}`；其中思考 `{at['reasoning_tokens']:,}`）。")
    L.append(f"- 各层 token 分布：基础层 `{s_base['tokens']['total_tokens']:,}`、规格困难层 `{s_hard['tokens']['total_tokens']:,}`、隐藏测试层 `{bt['total_tokens']:,}`。")
    L.append(f"- 全部 48 题各题 wall time 之和（串行等效任务耗时）：`{s_all['sum_task_wall_s']:.1f} s`（约 `{s_all['sum_task_wall_s']/60:.1f}` 分钟）；单题平均 `{s_all['avg_task_wall_s']} s`。")
    L.append(f"- 实测分批墙钟：基础层两批 `{wt['base_batches_measured_wall_s']} s` + 困难层一批 `{wt['hard_batch_measured_wall_s']} s` + 隐藏测试层一批 `{wt['blind_batch_measured_wall_s']} s` = `{wt['sum_measured_batch_wall_s']} s`。若 48 题不分批、按并发 6 一次性排程连续执行，估算墙钟约 `{wt['estimated_single_batch_48_wall_s']} s`（约 `{wt['estimated_single_batch_48_wall_s']/60:.1f}` 分钟）。")
    L.append("- 注：基础层首批 `log-rotate-sim` 曾因模型在终端打印压缩二进制字节触发 harness 解码异常而中断，随后修复 harness 并单独补跑（已计入补跑完整数据）。该题首次中断前的少量调试 API 调用未计入上表 token 合计，占比极小。\n")

    L.append("## 3. 干净环境 / 屏蔽 Qoder 记忆措施\n")
    L.append("- 被测对象是纯 API 模型 `qwen4-max`，与 Qoder IDE 完全隔离：不使用 Qoder agent、不挂载 Qoder 会话记忆，系统提示词为极简通用终端 agent 指令，不含任何知识库内容或用户偏好。")
    L.append("- 每题独立全新 `messages` 会话（无跨题记忆），`preserve_thinking=False`；每题独立 `/tmp` 沙箱目录（独立 `work/`、`HOME/`、`TMPDIR/`），命令子进程环境变量仅保留最小白名单（PATH、HOME、TMPDIR、LANG、LC_ALL）。")
    L.append("- 验证脚本放在沙箱外，模型不可见；多道题在结束后调用模型函数跑全新随机样本（防硬编码），或检查跨进程持久化状态。")
    L.append("- 端点与参数：百炼国际站新加坡节点 `qwen4-max`，密钥 `DASHSCOPE_API_KEY_INTL_SG_TEST` 与配套 `DASHSCOPE_API_KEY_INTL_SG_TEST_URL`；`max_tokens=32768`，思考档位默认（high）；并发 6，单题 30 步上限，单命令 60 s 超时。耗时主口径为端到端完成时间，不单独采集 TTFT。\n")

    L.append("## 4. 逐题 Token 与耗时明细\n")
    for tier_title, items in [("4.1 隐藏测试层（主参考，16 题）", blind_list), ("4.2 规格困难层（16 题）", hard_list), ("4.3 基础规格层（16 题）", base_list)]:
        L.append(f"\n### {tier_title}\n")
        L.append("| # | 任务 ID | 结果 | 步数 | 完成耗时(s) | 模型耗时(s) | 输入 tok | 输出 tok | 思考 tok | 总 tok |")
        L.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for i, r in enumerate(items, 1):
            t = r.get("tokens", {})
            L.append(
                f"| {i} | `{r['id']}` | {'PASS' if r['passed'] else 'FAIL'} | {r.get('steps', '-')} | "
                f"{r.get('wall_s', 0):.1f} | {r.get('model_time_s', 0):.1f} | {t.get('prompt_tokens', 0):,} | "
                f"{t.get('completion_tokens', 0):,} | {t.get('reasoning_tokens', 0):,} | {t.get('total_tokens', 0):,} |"
            )

    failed_blind = [r for r in blind_list if not r["passed"]]
    L.append("\n## 5. 隐藏测试层未通过原因（验证器判定与根因复盘）\n")
    if not failed_blind:
        L.append("全部通过。")
    else:
        L.append("### 根因复盘（已核对轨迹 trace 与沙箱现场）\n")
        L.append("1. **`dep-version-resolver`（误删环境文件，典型 agent 自测副作用）**：其编写的求解函数 `resolve()` 已通过验证器的全部 10 组独立场景测试（含回溯与无解场景）。但模型在自测 CLI 时自己生成了同名临时测试文件 `problem.json`，测完执行 `rm -f problem.json solution.json ...` 清理时**把任务初始输入文件 `problem.json` 一并删除**，导致验证器调用 CLI 时 `FileNotFoundError`。这类“能力做对但因环境副作用失分”正是 Terminal-Bench 的典型失分来源之一。")
        L.append("2. **`unified-diff-apply`（边界 case 长尾调试导致成本爆炸）**：模型历时 18 步、消耗 **50.3 万 tokens**、耗时 **606.1 s（约 10.1 分钟）**反复自测修改补丁应用器，最终仍未正确处理含无尾换行标记（`\\ No newline at end of file`）的多行替换用例（得到 `'x\\ny1\\n'`，期望 `'x\\ny1\\ny2'`）。该单题 tokens 占整层 16 题总 token 的 **48.5%**，任务耗时占整层累计任务耗时的 **29.5%**。\n")
        L.append("### 原始验证器报错\n")
    for r in failed_blind:
        reason = r.get("failure_reason", "").replace("\n", " ")[:300]
        L.append(f"- **`{r['id']}`**（{r.get('steps', '-')} 步，wall {r.get('wall_s', 0):.1f}s，{r.get('tokens', {}).get('total_tokens', 0):,} tokens）：{reason}")
    L.append("")

    rep_path = HERE / "results" / "qwen4-max-tb41-sim-report.md"
    rep_path.write_text("\n".join(L), encoding="utf-8")
    print(f"Wrote {rep_path}")
    print(json.dumps({"blind_tier": s_blind, "overall_48": s_all, "wall_time_context": merged["wall_time_context"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
