#!/usr/bin/env python3
"""Remove Docker images of finished trials and stale build cache to protect disk space."""
import re
import subprocess
from pathlib import Path

RUNS = Path("/opt/deepswe/results/runs")
IMAGE_PATTERN = re.compile(r"^(?P<prefix>.+)-(?P<kind>main|pier-egress-proxy):latest$")


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def finished_prefixes():
    done = set()
    if not RUNS.exists():
        return done
    for result in RUNS.glob("*/*/result.json"):
        if result.is_file():
            done.add(result.parent.name.lower())
    return done


def main():
    done = finished_prefixes()
    listing = docker("images", "--format", "{{.Repository}}:{{.Tag}}")
    removed = []
    skipped = []
    for ref in listing.stdout.splitlines():
        match = IMAGE_PATTERN.match(ref)
        if not match or match.group("prefix").lower() not in done:
            continue
        in_use = docker("ps", "-q", "--filter", f"ancestor={ref}").stdout.strip()
        if in_use:
            skipped.append(ref)
            continue
        if docker("rmi", ref).returncode == 0:
            removed.append(ref)
        else:
            skipped.append(ref)
    cache = docker("builder", "prune", "-f", "--filter", "until=20m").stdout.strip()
    print(f"cleanup removed_images={len(removed)} skipped_images={len(skipped)}")
    for ref in removed:
        print(f"removed {ref}")
    if cache:
        print(cache.splitlines()[-1])


if __name__ == "__main__":
    main()
