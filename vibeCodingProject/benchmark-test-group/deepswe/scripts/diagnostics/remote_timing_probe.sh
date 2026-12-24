set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY'
import json
from pathlib import Path
from datetime import datetime

job = "qwen4-max-deepswe-v1.1-full-v3"
root = Path("results/runs") / job

def secs(t):
    if not t: return None
    a = datetime.fromisoformat(t["started_at"].replace("Z","+00:00"))
    b = datetime.fromisoformat(t["finished_at"].replace("Z","+00:00"))
    return round((b - a).total_seconds(), 1)

rows = []
for r in sorted(root.glob("*/result.json")):
    d = json.loads(r.read_text())
    agent = d.get("agent_result") or {}
    ver = d.get("verifier_result") or {}
    rows.append({
        "trial": r.parent.name,
        "reward": (ver.get("rewards") or {}).get("reward"),
        "exception": (d.get("exception_info") or {}).get("exception_type"),
        "wall": secs({k: d[k] for k in ("started_at","finished_at") if k in d}),
        "env_setup": secs(d.get("environment_setup")),
        "agent_setup": secs(d.get("agent_setup")),
        "agent_exec": secs(d.get("agent_execution")),
        "verify": secs(d.get("verifier")),
        "steps": d.get("n_agent_steps") or agent.get("n_agent_steps"),
        "in_tok": agent.get("n_input_tokens"),
        "out_tok": agent.get("n_output_tokens"),
    })
print("completed=", len(rows))
for row in rows:
    print(json.dumps(row))
job_res = json.loads((root / "result.json").read_text())
s = job_res.get("stats", {})
print("stats=", {k: s.get(k) for k in ("n_completed_trials","n_running_trials","n_pending_trials","n_errored_trials","n_input_tokens","n_output_tokens")})
PY
echo "=== docker stats ==="
docker stats --no-stream --format '{{.Name}} cpu={{.CPUPerc}} mem={{.MemUsage}}' | head -n 12
echo "=== memory ==="
free -h | head -n 2
df -h / | tail -n 1
