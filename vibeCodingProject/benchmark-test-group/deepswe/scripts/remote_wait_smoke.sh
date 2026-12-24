set -euo pipefail
cd /opt/deepswe
export JOB=${JOB:-qwen4-max-deepswe-v1.1-smoke-v6}
PID=$(cat "results/runner/${JOB}.pid")
DEADLINE=$((SECONDS + 10800))
DELAY=5
while kill -0 "$PID" 2>/dev/null; do
  if [ "$SECONDS" -ge "$DEADLINE" ]; then
    echo SMOKE_WAIT_TIMEOUT
    exit 1
  fi
  sleep "$DELAY"
  DELAY=$((DELAY < 60 ? DELAY * 2 : 60))
done
.venv/bin/python - <<'PY'
import json
import os
from pathlib import Path
name = os.environ["JOB"]
runner = json.loads((Path("results/runner") / f"{name}.json").read_text())
print(json.dumps({key: runner.get(key) for key in ("status", "exit_code", "wall_time_sec")}))
job_path = Path("results/runs") / name / "result.json"
if job_path.exists():
    job = json.loads(job_path.read_text())
    stats = job.get("stats", {})
    print(json.dumps({key: stats.get(key) for key in (
        "n_completed_trials", "n_errored_trials", "n_running_trials", "n_pending_trials"
    )}))
PY
echo SMOKE_PROCESS_FINISHED
