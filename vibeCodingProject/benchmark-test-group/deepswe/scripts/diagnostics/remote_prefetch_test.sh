set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY' > /tmp/prefetch_target.txt
import re
from pathlib import Path
tasks_dir = Path("/opt/deepswe/deep-swe/tasks")
runs_dir = Path("/opt/deepswe/results/runs/qwen4-max-deepswe-v1.1-full-v3")
tasks = sorted(p.name for p in tasks_dir.iterdir() if (p / "task.toml").exists())
started = {p.name for p in runs_dir.iterdir() if p.is_dir()} if runs_dir.exists() else set()
m = 0
while m < len(tasks) and tasks[m] in started:
    m += 1
print(f"total={len(tasks)} started={len(started)} m={m} next={tasks[m:m+6]}")
target = tasks[m + 4] if m + 4 < len(tasks) else None
img = None
if target:
    text = (tasks_dir / target / "task.toml").read_text()
    match = re.search(r'docker_image\s*=\s*"([^"]+)"', text)
    img = match.group(1) if match else None
print(f"target={target}")
print(f"image={img}")
PY
cat /tmp/prefetch_target.txt
IMG=$(grep '^image=' /tmp/prefetch_target.txt | cut -d= -f2-)
if [ -z "$IMG" ] || [ "$IMG" = "None" ]; then echo NO_TARGET; exit 0; fi
echo "=== already local? ==="
docker images --format '{{.Repository}}:{{.Tag}}' | grep -F "$IMG" || echo not_present
echo "=== eth0 before ==="
cat /proc/net/dev | grep eth0
START=$(date +%s)
docker pull "$IMG" 2>&1 | tail -n 25 || true
END=$(date +%s)
echo "pull_seconds=$((END-START))"
echo "=== eth0 after ==="
cat /proc/net/dev | grep eth0
