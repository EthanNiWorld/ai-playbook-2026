set -euo pipefail
cd /opt/deepswe
echo "=== interfaces ==="
cat /proc/net/dev | awk 'NR>2 {print $1, $2, $10}'
sleep 5
echo "=== after 5s ==="
cat /proc/net/dev | awk 'NR>2 {print $1, $2, $10}'
echo "=== progress quick ==="
.venv/bin/python - <<'PY'
import json
from pathlib import Path
job = "qwen4-max-deepswe-v1.1-full-v3"
p = Path("results/runs") / job / "result.json"
if p.exists():
    s = json.loads(p.read_text()).get("stats", {})
    print({k: s.get(k) for k in ("n_completed_trials","n_running_trials","n_pending_trials","n_errored_trials","n_input_tokens","n_output_tokens")})
print("trial_results=", len(list(Path(f"results/runs/{job}").glob("*/result.json"))))
print("containers=", __import__("subprocess").run(["docker","ps","-q"],capture_output=True,text=True).stdout.split().__len__())
PY
echo "=== dns resolution ecr ==="
getent hosts public.ecr.aws || true
echo "=== curl speed probe ecr manifest ==="
curl -sS -o /dev/null -w 'ecr_root=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttl=%{time_total}\n' --max-time 20 https://public.ecr.aws/v2/ || true
echo "=== docker info registry ==="
cat /etc/docker/daemon.json 2>/dev/null || echo no_daemon_json
