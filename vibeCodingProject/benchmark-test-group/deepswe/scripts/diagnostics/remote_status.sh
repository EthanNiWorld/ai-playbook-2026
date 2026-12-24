set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY'
import json
from pathlib import Path
for path in sorted(Path("results").glob("**/result.json")):
    try:
        data = json.loads(path.read_text())
    except Exception:
        continue
    stats = data.get("stats", {})
    print(json.dumps({
        "job": str(path.parent.relative_to(Path("results"))),
        "completed": stats.get("n_completed_trials", 0),
        "running": stats.get("n_running_trials", 0),
        "pending": stats.get("n_pending_trials", 0),
        "errors": stats.get("n_errored_trials", 0),
        "finished": bool(data.get("finished_at")),
    }))
PY
printf 'docker_containers=%s\n' "$(docker ps -q | wc -l)"
docker ps --format '{{.Names}} {{.Status}}' | head -n 12
df -h /opt/deepswe | tail -n 1
