#!/usr/bin/env python3
"""Run Pier with an environment whitelist so no IDE or Qoder context reaches the agent."""
import argparse
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parents[1]
LOCAL_ENV = BASE_DIR / ".env"
ENV_FILE = LOCAL_ENV if LOCAL_ENV.exists() else BASE_DIR.parents[2] / ".env"
PUBLIC_CN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--job-name", required=True)
    parser.add_argument("--concurrency", type=int, default=16)
    parser.add_argument("--task", action="append", default=[])
    parser.add_argument("--n-tasks", type=int)
    parser.add_argument("--sample-seed", type=int)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    values = dotenv_values(ENV_FILE)
    api_key = values.get("DASHSCOPE_API_KEY_CN_TEST")
    if not api_key:
        raise SystemExit("DASHSCOPE_API_KEY_CN_TEST is not configured")

    env = {
        key: os.environ[key]
        for key in ("PATH", "HOME", "LANG", "LC_ALL", "DOCKER_HOST", "DOCKER_CONFIG")
        if os.environ.get(key)
    }
    env.update({
        "OPENAI_API_KEY": api_key,
        "OPENAI_BASE_URL": PUBLIC_CN_BASE_URL,
        "LITELLM_LOCAL_MODEL_COST_MAP": "true",
        "PYTHONUNBUFFERED": "1",
        "TERM": "dumb",
    })
    forbidden = [key for key in env if "QODER" in key.upper()]
    if forbidden:
        raise SystemExit(f"Qoder variables unexpectedly present: {forbidden}")

    if args.resume:
        job_dir = BASE_DIR / "results" / "runs" / args.job_name
        command = [str(BASE_DIR / ".venv" / "bin" / "pier"), "job", "resume", "-p", str(job_dir)]
    else:
        command = [
            str(BASE_DIR / ".venv" / "bin" / "pier"), "run",
            "--config", str(BASE_DIR / "configs" / "qwen4-max-deepswe-v1.1.yaml"),
            "--job-name", args.job_name, "--n-concurrent", str(args.concurrency),
        ]
        if args.task or args.n_tasks is not None or args.sample_seed is not None:
            command.extend(["--path", str(BASE_DIR / "deep-swe" / "tasks")])
        for task in args.task:
            command.extend(["--include-task-name", task])
        if args.n_tasks is not None:
            command.extend(["--n-tasks", str(args.n_tasks)])
        if args.sample_seed is not None:
            command.extend(["--sample-seed", str(args.sample_seed)])

    metadata_dir = BASE_DIR / "results" / "runner"
    metadata_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = metadata_dir / f"{args.job_name}.json"
    previous = json.loads(metadata_path.read_text()) if args.resume and metadata_path.exists() else {}
    started = time.monotonic()
    now = utc_now()
    started_at = previous.get("started_at") or now
    history = previous.get("concurrency_history") or [
        {"concurrency": previous.get("concurrency", args.concurrency), "started_at": started_at}
    ]
    if history and history[-1].get("concurrency") != args.concurrency:
        history.append({"concurrency": args.concurrency, "started_at": now})
    metadata = {
        "job_name": args.job_name,
        "benchmark": "DeepSWE v1.1",
        "dataset_commit": "0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea",
        "model": "qwen4-max",
        "agent": "mini-swe-agent==2.2.6",
        "pier": "0.3.1",
        "reasoning_effort": "xhigh",
        "concurrency": args.concurrency,
        "concurrency_history": history,
        "tasks": args.task or "all",
        "api_key_variable": "DASHSCOPE_API_KEY_CN_TEST",
        "base_url": PUBLIC_CN_BASE_URL,
        "clean_environment": True,
        "qoder_context_injected": False,
        "started_at": started_at,
        "status": "running",
    }
    if args.resume:
        metadata["resumed_at"] = now
        metadata["resume_count"] = int(previous.get("resume_count", 0)) + 1
    metadata_path.write_text(json.dumps(metadata, indent=2))

    def total_wall():
        return (datetime.now(timezone.utc) - datetime.fromisoformat(started_at)).total_seconds()

    try:
        result = subprocess.run(command, cwd=BASE_DIR, env=env)
        exit_code = result.returncode
    except BaseException:
        metadata.update(status="interrupted", wall_time_sec=total_wall())
        metadata_path.write_text(json.dumps(metadata, indent=2))
        raise
    metadata.update(
        status="completed" if exit_code == 0 else "failed",
        exit_code=exit_code,
        finished_at=utc_now(),
        process_wall_time_sec=time.monotonic() - started,
        wall_time_sec=total_wall(),
    )
    metadata_path.write_text(json.dumps(metadata, indent=2))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
