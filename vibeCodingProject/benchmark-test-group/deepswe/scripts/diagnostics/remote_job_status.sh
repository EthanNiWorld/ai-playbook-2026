set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY'
import json
from pathlib import Path
names = ("qwen4-max-deepswe-v1.1-smoke-v5", "qwen4-max-deepswe-v1.1-full-v3")
for name in names:
    runner_path = Path("results/runner") / f"{name}.json"
    job_path = Path("results/runs") / name / "result.json"
    item = {"job": name}
    if runner_path.exists():
        runner = json.loads(runner_path.read_text())
        item.update(runner_status=runner.get("status"), wall_s=runner.get("wall_time_sec"), exit_code=runner.get("exit_code"))
    if job_path.exists():
        job = json.loads(job_path.read_text())
        stats = job.get("stats", {})
        item.update(completed=stats.get("n_completed_trials"), running=stats.get("n_running_trials"), pending=stats.get("n_pending_trials"), errors=stats.get("n_errored_trials"), finished=bool(job.get("finished_at")))
        item.update(input_tokens=stats.get("n_input_tokens"), output_tokens=stats.get("n_output_tokens"))
    print(json.dumps(item))
PY
printf 'docker_containers=%s\n' "$(docker ps -q | wc -l)"
docker ps --format '{{.Names}} {{.Status}}' | head -n 8
