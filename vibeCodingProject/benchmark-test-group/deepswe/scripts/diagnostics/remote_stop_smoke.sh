set -euo pipefail
cd /opt/deepswe
JOB=qwen4-max-deepswe-v1.1-smoke-v5
PID=$(cat "results/runner/${JOB}.pid")
.venv/bin/python - "$PID" "$JOB" <<'PY'
import json
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path
pid = int(sys.argv[1])
job = sys.argv[2]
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
path = Path("results/runner") / f"{job}.json"
data = json.loads(path.read_text())
data.update(status="stopped_for_mirror_restart", finished_at=datetime.now(timezone.utc).isoformat())
path.write_text(json.dumps(data, indent=2))
print(f"STOPPED {job}; descendants={len(descendants)}")
PY
