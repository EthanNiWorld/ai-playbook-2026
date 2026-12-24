set -euo pipefail
cd /opt/deepswe
JOB=qwen4-max-deepswe-v1.1-full-v3
.venv/bin/python - <<'PY'
import json
from pathlib import Path
job = "qwen4-max-deepswe-v1.1-full-v3"
runner_path = Path("results/runner") / f"{job}.json"
print("runner=", json.loads(runner_path.read_text()) if runner_path.exists() else None)
job_path = Path("results/runs") / job / "result.json"
if job_path.exists():
    job_data = json.loads(job_path.read_text())
    print("job_stats=", json.dumps(job_data.get("stats", {}), ensure_ascii=False)[:1500])
results = sorted(Path(f"results/runs/{job}").glob("*/result.json"))
print("trial_result_files=", len(results))
for r in results:
    d = json.loads(r.read_text())
    v = (d.get("verifier_result") or {}).get("rewards") or {}
    exc = (d.get("exception_info") or {}).get("exception_type")
    print(r.parent.name, "reward=", v.get("reward"), "exception=", exc)
PY
docker ps -q | wc -l
df -h / | tail -n 1
journalctl -u deepswe-image-cleanup.service -n 5 --no-pager 2>/dev/null | tail -n 5 || true
