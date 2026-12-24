set -euo pipefail
cd /opt/deepswe
JOB=qwen4-max-deepswe-v1.1-full-v3
PID=$(cat "results/runner/${JOB}.pid")
.venv/bin/python - "$PID" <<'PY'
import os, signal, sys, time
from pathlib import Path
pid = int(sys.argv[1])
children = {}
for entry in Path("/proc").iterdir():
    if not entry.name.isdigit():
        continue
    try:
        fields = (entry / "stat").read_text().split()
        children.setdefault(int(fields[3]), []).append(int(entry.name))
    except (OSError, ValueError, IndexError):
        pass
descendants = []
def collect(parent):
    for child in children.get(parent, []):
        collect(child)
        descendants.append(child)
collect(pid)
for target in [*descendants, pid]:
    try:
        os.kill(target, signal.SIGTERM)
    except ProcessLookupError:
        pass
deadline = time.time() + 15
while time.time() < deadline:
    alive = []
    for target in [*descendants, pid]:
        try:
            os.kill(target, 0)
            alive.append(target)
        except ProcessLookupError:
            pass
    if not alive:
        break
    time.sleep(0.5)
for target in alive:
    try:
        os.kill(target, signal.SIGKILL)
    except ProcessLookupError:
        pass
print(f"STOPPED {pid}; descendants={len(descendants)}; forced={len(alive)}")
PY
sleep 2
echo "=== leftover containers ==="
docker ps --format '{{.Names}}' || true
docker ps -q | xargs -r docker rm -f >/dev/null 2>&1 || true
echo "containers_after=$(docker ps -q | wc -l)"
.venv/bin/python - "$JOB" <<'PY'
import json, sys
from pathlib import Path
job = sys.argv[1]
path = Path("results/runs") / job / "config.json"
config = json.loads(path.read_text())
config["n_concurrent_trials"] = 8
path.write_text(json.dumps(config, indent=4))
print("job_config_concurrency=", config["n_concurrent_trials"])
PY
nohup .venv/bin/python scripts/run_benchmark.py --job-name "$JOB" --concurrency 8 --resume \
  > "results/runner/${JOB}.log" 2>&1 &
NEWPID=$!
printf '%s\n' "$NEWPID" > "results/runner/${JOB}.pid"
sleep 3
kill -0 "$NEWPID"
test -s "results/runner/${JOB}.json"
echo RESUME_STARTED
