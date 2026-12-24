#!/usr/bin/env python3
"""Pre-pull DeepSWE task and verifier base images before a full benchmark run."""
import argparse
import concurrent.futures
import re
import subprocess
import time
from pathlib import Path

DEFAULT_TASKS_DIR = Path("/opt/deepswe/deep-swe/tasks")
DOCKER_IMAGE_RE = re.compile(r'^docker_image\s*=\s*"([^"]+)"', re.MULTILINE)
FROM_RE = re.compile(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", re.IGNORECASE | re.MULTILINE)


def collect_images(tasks_dir):
    images = set()
    task_count = 0
    for task_dir in sorted(tasks_dir.iterdir()):
        if not task_dir.is_dir():
            continue
        task_count += 1
        task_toml = task_dir / "task.toml"
        if task_toml.is_file():
            match = DOCKER_IMAGE_RE.search(task_toml.read_text())
            if match:
                images.add(match.group(1))
        verifier_dockerfile = task_dir / "tests" / "Dockerfile"
        if verifier_dockerfile.is_file():
            images.update(FROM_RE.findall(verifier_dockerfile.read_text()))
    return task_count, sorted(images)


def pull(image):
    started = time.monotonic()
    for attempt in range(2):
        result = subprocess.run(
            ["docker", "pull", "--quiet", image],
            capture_output=True,
            text=True,
            timeout=1800,
        )
        if result.returncode == 0:
            return image, True, time.monotonic() - started, ""
        if attempt == 0:
            time.sleep(3)
    tail = (result.stderr or result.stdout or "").strip().splitlines()[-1:]
    return image, False, time.monotonic() - started, (tail[0] if tail else "docker pull failed")[:160]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks-dir", default=str(DEFAULT_TASKS_DIR))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    tasks_dir = Path(args.tasks_dir)
    task_count, images = collect_images(tasks_dir)
    print(f"PREFETCH_PLAN tasks={task_count} images={len(images)} workers={args.workers}")
    if args.dry_run:
        for image in images:
            print(image)
        return

    started = time.monotonic()
    succeeded = failed = 0
    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(pull, image) for image in images]
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            image, ok, elapsed, error = future.result()
            if ok:
                succeeded += 1
            else:
                failed += 1
                failures.append((image, error))
            if index % 10 == 0 or index == len(images):
                print(f"PREFETCH_PROGRESS {index}/{len(images)} ok={succeeded} failed={failed}")
    elapsed = time.monotonic() - started
    print(f"PREFETCH_DONE images={len(images)} ok={succeeded} failed={failed} elapsed_s={elapsed:.1f}")
    for image, error in failures:
        print(f"PREFETCH_FAILED {image} :: {error}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
