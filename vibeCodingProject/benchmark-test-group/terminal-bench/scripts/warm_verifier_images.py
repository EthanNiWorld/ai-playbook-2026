#!/usr/bin/env python3
"""预热 Terminal-Bench 官方任务 separate verifier 的 Docker 镜像层缓存。

解决的问题：TB 4.1 全部 66 题均为 `environment_mode = "separate"`，验证器镜像在
`tests/Dockerfile` 中执行 `uv sync --locked --default-index https://pypi.org/simple`，
锁文件中的 wheel URL 指向 files.pythonhosted.org。国内云 ECS 直连该 CDN 常只有几十 KB/s，
导致 Harbor 默认 600s 环境构建超时（`EnvironmentStartTimeoutError`）而无法评分。

本脚本**不修改任何官方任务文件与 Dockerfile**，仅预先执行 `docker build` 把依赖下载并
写入 Docker 层缓存（BuildKit 默认不把 HTTP_PROXY 等代理 build-arg 计入缓存键），之后
Harbor `run` 或 `trial regrade` 直接命中缓存秒过构建。下载包哈希仍由 `uv.lock` 严格校验。

用法：
    python warm_verifier_images.py --tasks-dir /path/to/tasks \
      --tasks session-window-debug bun-sourcemap-leak cargo-flight-dispatch \
      --apt-proxy http://172.17.0.1:18081 --workers 2
"""

from __future__ import annotations

import argparse
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def build_one(task_dir: Path, apt_proxy: str | None, log_dir: Path, https_proxy: str | None = None) -> tuple[str, int, float]:
    name = task_dir.name
    log_path = log_dir / f"warm_verifier_{name}.log"
    cmd = ["docker", "build"]
    if apt_proxy:
        for k in ("http_proxy", "HTTP_PROXY"):
            cmd += ["--build-arg", f"{k}={apt_proxy}"]
    if https_proxy:
        for k in ("https_proxy", "HTTPS_PROXY"):
            cmd += ["--build-arg", f"{k}={https_proxy}"]
    if apt_proxy or https_proxy:
        for k in ("no_proxy", "NO_PROXY"):
            cmd += ["--build-arg", f"{k}=172.17.0.1,localhost,127.0.0.1"]
    cmd += ["-t", f"tb41-warm-{name}-verifier", "."]
    t0 = time.time()
    with open(log_path, "w") as f:
        rc = subprocess.run(cmd, cwd=task_dir / "tests", stdout=f, stderr=subprocess.STDOUT).returncode
    return name, rc, round(time.time() - t0, 1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks-dir", required=True)
    ap.add_argument("--tasks", nargs="*", default=None, help="Task dir names; default = all with tests/Dockerfile")
    ap.add_argument("--apt-proxy", default=None, help="Optional HTTP proxy for Debian apt downloads inside build (e.g. http://172.17.0.1:18081)")
    ap.add_argument("--https-proxy", default=None, help="Optional proxy for HTTPS (PyPI) downloads inside build (e.g. http://172.17.0.1:18083)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--log-dir", default="/tmp/tb41_warm_logs")
    args = ap.parse_args()

    root = Path(args.tasks_dir).resolve()
    log_dir = Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    if args.tasks:
        task_dirs = [root / t for t in args.tasks]
    else:
        task_dirs = sorted(p for p in root.iterdir() if p.is_dir() and (p / "tests" / "Dockerfile").exists())

    task_dirs = [t for t in task_dirs if (t / "tests" / "Dockerfile").exists()]
    print(f"Warming {len(task_dirs)} verifier images with workers={args.workers}")
    failed = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for name, rc, secs in ex.map(lambda d: build_one(d, args.apt_proxy, log_dir, args.https_proxy), task_dirs):
            print(f"  {name}: rc={rc} took={secs}s log={log_dir / f'warm_verifier_{name}.log'}")
            if rc != 0:
                failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
