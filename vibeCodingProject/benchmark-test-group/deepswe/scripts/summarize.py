#!/usr/bin/env python3
"""Summarize a Pier DeepSWE job without copying raw prompts, secrets or cloud identifiers."""
import argparse
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]

# Exceptions proven to be caused by the model's own action/patch rather than harness or infrastructure.
MODEL_CAUSED_EXCEPTIONS = {
    "datacurve/opa-template-string-reconstruction": (
        'Agent executed `pkill -f "opa"`, which matched its own mini-swe-agent command line '
        '(containing the task description "OPA ...") and sent SIGTERM to itself (exit 143); '
        'the verifier still completed and returned reward=0.'
    ),
    "datacurve/koota-composite-trait-aspects": (
        "After the model patch was applied, the verifier's hidden test "
        "`vitest run tests/aspect.test.ts` spun at ~100% CPU past the 30-minute verifier timeout; "
        "baseline suites finished quickly before it, so the hang is caused by the model patch."
    ),
}


def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def seconds_between(start, end):
    start_dt, end_dt = parse_time(start), parse_time(end)
    return max(0.0, (end_dt - start_dt).total_seconds()) if start_dt and end_dt else None


def timing_seconds(timing):
    if not timing:
        return None
    return seconds_between(timing.get("started_at"), timing.get("finished_at"))


def compact_number(value):
    return round(value, 3) if isinstance(value, float) else value


def trajectory_reasoning_tokens(job_dir, trial_name):
    agent_dir = job_dir / trial_name / "agent"
    preferred = agent_dir / "mini-swe-agent.trajectory.json"
    matches = [preferred] if preferred.exists() else sorted(agent_dir.glob("*trajectory.json"))
    if not matches:
        return None
    for path in matches:
        try:
            trajectory = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        total = 0
        found = False
        for message in trajectory.get("messages", []):
            extra = message.get("extra") or {}
            response = extra.get("response") or {}
            usage = response.get("usage") or message.get("usage") or {}
            details = usage.get("completion_tokens_details") or usage.get("output_tokens_details") or {}
            value = details.get("reasoning_tokens")
            if isinstance(value, int):
                total += value
                found = True
        if found:
            return total
    return None


def summarize_trial(trial, job_dir):
    verifier = trial.get("verifier_result") or {}
    rewards = verifier.get("rewards") or {}
    reward = rewards.get("reward")
    exception = trial.get("exception_info") or {}
    valid = not exception and isinstance(reward, (int, float)) and reward in (0, 1)
    agent = trial.get("agent_result") or {}
    input_tokens = agent.get("n_input_tokens")
    output_tokens = agent.get("n_output_tokens")
    total_tokens = (
        input_tokens + output_tokens
        if isinstance(input_tokens, int) and isinstance(output_tokens, int)
        else None
    )
    return {
        "task_name": trial.get("task_name"),
        "trial_name": trial.get("trial_name"),
        "status": "passed" if valid and reward == 1 else "failed" if valid else "run_error",
        "reward": reward if valid else None,
        "prompt_tokens": input_tokens,
        "cached_tokens": agent.get("n_cache_tokens"),
        "completion_tokens": output_tokens,
        "reasoning_tokens": trajectory_reasoning_tokens(job_dir, trial.get("trial_name", "")),
        "total_tokens": total_tokens,
        "agent_steps": trial.get("n_agent_steps") or agent.get("n_agent_steps"),
        "wall_s": compact_number(seconds_between(trial.get("started_at"), trial.get("finished_at"))),
        "environment_setup_s": compact_number(timing_seconds(trial.get("environment_setup"))),
        "agent_setup_s": compact_number(timing_seconds(trial.get("agent_setup"))),
        "agent_execution_s": compact_number(timing_seconds(trial.get("agent_execution"))),
        "verify_s": compact_number(timing_seconds(trial.get("verifier"))),
        "exception_type": exception.get("exception_type") if exception else None,
    }


def stats(values):
    values = [value for value in values if isinstance(value, (int, float))]
    if not values:
        return {"sum": None, "mean": None, "median": None, "min": None, "max": None}
    return {
        "sum": compact_number(sum(values)),
        "mean": compact_number(statistics.mean(values)),
        "median": compact_number(statistics.median(values)),
        "min": compact_number(min(values)),
        "max": compact_number(max(values)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job-name", default="qwen4-max-deepswe-v1.1-full-v3")
    parser.add_argument("--output")
    parser.add_argument("--report")
    args = parser.parse_args()
    job_dir = BASE_DIR / "results" / "runs" / args.job_name
    source = job_dir / "result.json"
    if not source.exists():
        raise SystemExit(f"Missing job result: {source}")
    job = json.loads(source.read_text())
    trial_results = job.get("trial_results") or []
    if not trial_results:
        for trial_path in sorted(job_dir.glob("*/result.json")):
            trial = json.loads(trial_path.read_text())
            if trial.get("task_name"):
                trial_results.append(trial)
    tasks = [summarize_trial(trial, job_dir) for trial in trial_results]
    tasks.sort(key=lambda item: item["task_name"] or "")
    model_caused = []
    for item in tasks:
        note = MODEL_CAUSED_EXCEPTIONS.get(item["task_name"])
        if item["status"] == "run_error" and note:
            item["recorded_status"] = "run_error"
            item["status"] = "failed"
            item["failure_cause"] = "model"
            item["exception_note"] = note
            model_caused.append({
                "task_name": item["task_name"],
                "trial_name": item["trial_name"],
                "exception_type": item["exception_type"],
                "note": note,
            })
    passed = sum(item["status"] == "passed" for item in tasks)
    explicit_failed = sum(
        item["status"] == "failed" and not item.get("failure_cause") for item in tasks
    )
    failed = sum(item["status"] == "failed" for item in tasks)
    errors = sum(item["status"] == "run_error" for item in tasks)
    scored = passed + failed
    expected = job.get("n_total_trials", 113)
    valid_reward_scored = passed + explicit_failed
    runner_path = BASE_DIR / "results" / "runner" / f"{args.job_name}.json"
    runner = json.loads(runner_path.read_text()) if runner_path.exists() else {}
    summary = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "benchmark": "DeepSWE v1.1",
        "dataset_commit": "0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea",
        "model": "qwen4-max",
        "agent": "mini-swe-agent==2.2.6",
        "pier": "0.3.1",
        "reasoning_effort": "xhigh",
        "concurrency": runner.get("concurrency", 8),
        "concurrency_history": runner.get("concurrency_history") or [
            {"concurrency": runner.get("concurrency", 8), "started_at": runner.get("started_at")}
        ],
        "clean_environment": True,
        "qoder_context_injected": False,
        "api_key_variable": "DASHSCOPE_API_KEY_CN_TEST",
        "status": "complete" if job.get("finished_at") else "running",
        "expected_tasks": expected,
        "completed_tasks": len(tasks),
        "scored_tasks": scored,
        "run_errors": errors,
        "model_caused_exceptions_counted_as_failures": len(model_caused),
        "passed_tasks": passed,
        "failed_tasks": failed,
        "pass_rate_percent": round(100 * passed / scored, 2) if scored else None,
        "pass_rate_excluding_exceptions_percent": (
            round(100 * passed / valid_reward_scored, 2) if valid_reward_scored else None
        ),
        "full_113_score_valid": expected == 113 and len(tasks) == 113 and scored == 113 and errors == 0,
        "score_formula": (
            "100 * passed_tasks / scored_tasks; exceptions caused by the model's own action or patch "
            "are counted as failures, infra run errors excluded"
        ),
        "overall_wall_s": compact_number(runner.get("wall_time_sec") or seconds_between(job.get("started_at"), job.get("finished_at"))),
        "task_wall_s": stats([item["wall_s"] for item in tasks]),
        "agent_execution_s": stats([item["agent_execution_s"] for item in tasks]),
        "verify_s": stats([item["verify_s"] for item in tasks]),
        "tokens": {
            "prompt": sum(item["prompt_tokens"] or 0 for item in tasks),
            "cached": sum(item["cached_tokens"] or 0 for item in tasks),
            "completion": sum(item["completion_tokens"] or 0 for item in tasks),
            "reasoning": sum(item["reasoning_tokens"] or 0 for item in tasks),
            "total": sum(item["total_tokens"] or 0 for item in tasks),
            "note": "Token totals cover recorded model responses only; rejected responses without persisted usage and preflight calls are excluded.",
        },
        "tasks": tasks,
        "model_caused_exception_tasks": model_caused,
        "run_error_tasks": [
            {
                "task_name": item["task_name"],
                "trial_name": item["trial_name"],
                "exception_type": item["exception_type"],
            }
            for item in tasks
            if item["status"] == "run_error"
        ],
    }
    output = Path(args.output) if args.output else BASE_DIR / "results" / f"summary_{args.job_name}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.report:
        report = Path(args.report)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(render_markdown(summary))
    print(json.dumps({key: value for key, value in summary.items() if key != "tasks"}, ensure_ascii=False, indent=2))


def render_markdown(summary):
    lines = [
        "# qwen4-max — DeepSWE v1.1 实测结果",
        "",
        f"> 状态：{summary['status']}；生成时间：{summary['generated_at']}",
        "",
        "## 汇总",
        "",
        "| 指标 | 结果 |",
        "|---|---:|",
        f"| 完成 / 预期题数 | {summary['completed_tasks']} / {summary['expected_tasks']} |",
        f"| 通过 / 失败 | {summary['passed_tasks']} / {summary['failed_tasks']} |",
        f"| 通过率（真实水平，全题计） | {summary['pass_rate_percent']}% |",
        f"| 辅助参考：仅有效 0/1 reward 题通过率 | {summary['pass_rate_excluding_exceptions_percent']}% |",
        f"| 模型侧异常（已按未通过计） / 基础设施异常 | {summary['model_caused_exceptions_counted_as_failures']} / {summary['run_errors']} |",
        f"| 完整 113 题分数有效 | {summary['full_113_score_valid']} |",
        f"| 整批墙钟时间（秒） | {summary['overall_wall_s']} |",
        f"| 并发调度 | {' → '.join(str(item['concurrency']) for item in summary.get('concurrency_history', []))} |",
        f"| 输入 / 缓存命中 token | {summary['tokens']['prompt']} / {summary['tokens']['cached']} |",
        f"| 输出 / 其中思考 token | {summary['tokens']['completion']} / {summary['tokens']['reasoning']} |",
        f"| 总 token | {summary['tokens']['total']} |",
        "",
        "主口径通过率为 `passed_tasks / scored_tasks`（113 题全计，模型自身异常导致的不通过按失败计）；仅有效 0/1 reward 题的口径作为辅助参考。基础设施异常不计 0 分，单独列示。",
        "",
    ]
    if summary.get("model_caused_exception_tasks"):
        lines.extend([
            "## 模型侧异常（按未通过计）",
            "",
            "| Task | Trial | 异常类型 | 归因 |",
            "|---|---|---|---|",
        ])
        for item in summary["model_caused_exception_tasks"]:
            lines.append(
                f"| {item['task_name']} | {item['trial_name']} | {item['exception_type'] or ''} | {item['note']} |"
            )
        lines.append("")
    if summary.get("run_error_tasks"):
        lines.extend([
            "## 运行异常明细",
            "",
            "| Task | Trial | 异常类型 |",
            "|---|---|---|",
        ])
        for item in summary["run_error_tasks"]:
            lines.append(
                f"| {item['task_name']} | {item['trial_name']} | {item['exception_type'] or ''} |"
            )
        lines.append("")
    lines.extend([
        "## 逐题结果",
        "",
        "| Task | 状态 | 输入 | 输出 | 思考 | 总 token | Agent 秒 | 验证秒 | 总耗时秒 | 异常 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ])
    for item in summary["tasks"]:
        lines.append(
            f"| {item['task_name']} | {item['status']} | {item['prompt_tokens']} | {item['completion_tokens']} | "
            f"{item['reasoning_tokens']} | {item['total_tokens']} | {item['agent_execution_s']} | "
            f"{item['verify_s']} | {item['wall_s']} | {item['exception_type'] or ''} |"
        )
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
