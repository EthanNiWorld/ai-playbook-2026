set -euo pipefail
cd /opt/deepswe
export JOB=${JOB:-qwen4-max-deepswe-v1.1-full-v4}
.venv/bin/python - <<'PY'
import json, os, subprocess
from pathlib import Path

job = os.environ["JOB"]
runner = json.loads((Path("results/runner") / f"{job}.json").read_text())
print("runner:", runner.get("status"), "concurrency=", runner.get("concurrency"), "exit=", runner.get("exit_code"))
root = Path("results/runs") / job
results = sorted(root.glob("*/result.json"))
passed = failed = errors = 0
exc_names = []
for r in results:
    d = json.loads(r.read_text())
    exc = d.get("exception_info")
    reward = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    if exc:
        errors += 1
        exc_names.append(f"{r.parent.name}:{exc.get('exception_type')}")
    elif reward == 1:
        passed += 1
    elif reward == 0:
        failed += 1
    else:
        errors += 1
job_path = root / "result.json"
if job_path.exists():
    stats = json.loads(job_path.read_text()).get("stats", {})
    print("stats: completed=", stats.get("n_completed_trials"), "running=", stats.get("n_running_trials"),
          "pending=", stats.get("n_pending_trials"), "errors=", stats.get("n_errored_trials"))
print(f"results: total={len(results)} passed={passed} failed={failed} errors={errors}")
if exc_names:
    print("exceptions:", "; ".join(exc_names[:8]))
containers = subprocess.run(["docker", "ps", "-q"], capture_output=True, text=True).stdout.split()
disk = subprocess.run(["df", "-h", "/"], capture_output=True, text=True).stdout.strip().splitlines()[-1]
print("containers=", len(containers), "disk:", " ".join(disk.split()[2:4]))
PY
