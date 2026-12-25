#!/usr/bin/env python3
"""Terminal-Bench 官方题集 Harbor 直跑包装器（对齐官方榜 mini-swe-agent 口径）。

在已安装 `harbor`（本测试用 0.31.0）的 Linux Docker 主机上运行。
凭证通过 python-dotenv 从仓库根 `.env`（或 `--dotenv` 指定文件）读取，不回显明文。

默认与官方榜对齐的关键项：
- 模型 `qwen4-max`（`openai/qwen4-max`），`--api-format openai_chat_completions`
- `reasoning_effort=xhigh`（官方 Qwen4-Max TB 4.1 榜 45.15% 对应档位）
- `context_window=1000000` + `litellm_model_registry`（避免 litellm 不识别新模型导致 context_window 缺失报错）
- `--timeout-multiplier 1.0`（官方 agent 超时保持 task.toml 的 28800s，测试超时保持原值）

仅放宽「纯环境准备」时间（不进入模型能力评分口径）：
- `--agent-setup-timeout-multiplier`（默认 5，放宽 Harbor 默认 360s 的安装超时）
- `--environment-build-timeout-multiplier`（默认 5，放宽 Harbor 默认 600s 的镜像构建超时；国内直连 files.pythonhosted.org 下载 verifier 依赖很慢）

复现本次冒烟示例（在 ECS 上执行）：
    python run_tb_official.py \
      --tasks-dir /root/tb41_smoke/tasks \
      --include bun-sourcemap-leak --include cargo-flight-dispatch --include session-window-debug \
      --output-dir /root/tb41_smoke_jobs --job-name smoke-xhigh \
      --uv-mirror http://172.17.0.1:18080 --concurrency 3
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values


def find_dotenv(cli_path: str | None) -> Path | None:
    if cli_path:
        return Path(cli_path).expanduser().resolve()
    # scripts/ -> terminal-bench/ -> benchmark-test-group/ -> vibeCodingProject/ -> repo root
    default_root = Path(__file__).resolve().parents[4] / ".env"
    if default_root.exists():
        return default_root
    for parent in Path(__file__).resolve().parents:
        cand = parent / ".env"
        if cand.exists():
            return cand
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Run official Terminal-Bench tasks via Harbor")
    ap.add_argument("--tasks-dir", required=True, help="Directory containing official task subdirectories")
    ap.add_argument("--include", action="append", default=[], help="Task name to include (repeatable); empty = all tasks under --tasks-dir")
    ap.add_argument("--model", default="openai/qwen4-max", help="Harbor model identifier (provider/model)")
    ap.add_argument("--model-short-name", default="qwen4-max", help="Bare model name used for litellm registry key")
    ap.add_argument("--reasoning-effort", default="xhigh", choices=["low", "medium", "high", "xhigh"])
    ap.add_argument("--context-window", type=int, default=1000000)
    ap.add_argument("--max-output-tokens", type=int, default=131072)
    ap.add_argument("--n-samples", "-k", type=int, default=1, help="Samples per task (official leaderboard uses 5)")
    ap.add_argument("--concurrency", "-n", type=int, default=3, help="Concurrent trials")
    ap.add_argument("--max-retries", type=int, default=0, help="Harbor trial retries (official shared config uses 3)")
    ap.add_argument("--timeout-multiplier", type=float, default=1.0)
    ap.add_argument("--agent-setup-timeout-multiplier", type=float, default=5.0)
    ap.add_argument("--environment-build-timeout-multiplier", type=float, default=5.0)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--job-name", default=None)
    ap.add_argument("--harbor-bin", default=None, help="Path to harbor binary (default: from PATH)")
    ap.add_argument("--dotenv", default=None, help="Path to .env file")
    ap.add_argument("--key-env-name", default="DASHSCOPE_API_KEY_INTL_SG_TEST", help="Env/.env variable holding API key")
    ap.add_argument("--url-env-name", default="DASHSCOPE_API_KEY_INTL_SG_TEST_URL", help="Env/.env variable holding base URL")
    ap.add_argument("--uv-mirror", default=None, help="Optional local UV_PYTHON_INSTALL_MIRROR URL for containers")
    ap.add_argument("--pypi-index", default="https://mirrors.aliyun.com/pypi/simple/", help="UV_INDEX_URL for agent setup; set empty to disable")
    ap.add_argument("--extra-ae", action="append", default=[], help="Extra container env KEY=VALUE passed to --ae (repeatable)")
    ap.add_argument("--extra-ak", action="append", default=[], help="Extra agent kwarg KEY=VALUE passed to --ak (repeatable, e.g. version=3.1.0)")
    ap.add_argument("--extra-ha", action="append", default=[], help="Extra raw harbor run argument (repeatable, passed through verbatim, e.g. --extra-docker-compose=/path.yaml)")
    ap.add_argument("--agent-step-limit", type=int, default=None, help="Cap mini-swe-agent steps (merged into agent config); used by preflight probes only")
    args = ap.parse_args()

    dotenv_path = find_dotenv(args.dotenv)
    vals = dotenv_values(dotenv_path) if dotenv_path and dotenv_path.exists() else {}
    api_key = os.getenv(args.key_env_name) or vals.get(args.key_env_name)
    base_url = os.getenv(args.url_env_name) or vals.get(args.url_env_name)
    if not api_key or not base_url:
        print(f"ERROR: missing {args.key_env_name} or {args.url_env_name} in env or {dotenv_path}", file=sys.stderr)
        return 2

    harbor_bin = args.harbor_bin or shutil.which("harbor") or sys.executable.replace("python", "harbor")
    if not os.path.exists(harbor_bin) and not shutil.which(harbor_bin):
        print(f"ERROR: harbor binary not found ({harbor_bin})", file=sys.stderr)
        return 2

    # num_retries=5 inside model_kwargs is forwarded to litellm.completion so transient
    # network errors retry inside the SDK instead of aborting mini-swe-agent (--exit-immediately).
    cfg = {"model": {"context_window": args.context_window, "model_kwargs": {"num_retries": 5}}}
    if args.agent_step_limit is not None:
        cfg["step_limit"] = args.agent_step_limit
    cfg_json = json.dumps(cfg)
    reg_json = json.dumps({args.model: {"max_input_tokens": args.context_window, "max_output_tokens": args.max_output_tokens}})

    cmd = [
        harbor_bin, "run",
        "-p", str(Path(args.tasks_dir).resolve()),
        "-a", "mini-swe-agent",
        "-m", args.model,
        "--base-url", base_url,
        # 刻意不传 --api-key-name：Harbor 在该参数下会把 key 拼成
        # -c model.model_kwargs.api_key=... 命令行参数，bash 展开后明文进入容器内
        # mini-swe-agent 进程 argv（容器内 `ps` 可见，既易回显泄露也让被测模型可窃取）。
        # 不传时 Harbor 自动从环境变量 OPENAI_API_KEY 读取，litellm 原生支持。
        "--api-format", "openai_chat_completions",
        "--ak", f"reasoning_effort={args.reasoning_effort}",
        "--ak", f"config={cfg_json}",
        "--ak", f"litellm_model_registry={reg_json}",
        "--timeout-multiplier", str(args.timeout_multiplier),
        "--agent-setup-timeout-multiplier", str(args.agent_setup_timeout_multiplier),
        "--environment-build-timeout-multiplier", str(args.environment_build_timeout_multiplier),
        "-k", str(args.n_samples),
        "-n", str(args.concurrency),
        "--max-retries", str(args.max_retries),
        "-o", str(Path(args.output_dir).resolve()),
    ]
    if args.job_name:
        cmd += ["--job-name", args.job_name]
    for inc in args.include:
        cmd += ["-i", inc]
    if args.uv_mirror:
        cmd += ["--ae", f"UV_PYTHON_INSTALL_MIRROR={args.uv_mirror}"]
    if args.pypi_index:
        cmd += ["--ae", f"UV_INDEX_URL={args.pypi_index}"]
    for kv in args.extra_ae:
        cmd += ["--ae", kv]
    for kv in args.extra_ak:
        cmd += ["--ak", kv]
    cmd += args.extra_ha

    env = dict(os.environ)
    env["OPENAI_API_KEY"] = api_key
    env["OPENAI_BASE_URL"] = base_url
    # Do not echo env or full argv containing credentials; print only sanitized flags summary
    print(f"Starting harbor run: tasks_dir={args.tasks_dir} include={args.include or 'ALL'} model={args.model} effort={args.reasoning_effort} k={args.n_samples} n={args.concurrency}")
    proc = subprocess.run(cmd, env=env)
    print(f"harbor exited with code {proc.returncode}")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
