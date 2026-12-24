set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY'
import json
from pathlib import Path
lock = json.loads(Path("results/runs/qwen4-max-deepswe-v1.1-full-v3/lock.json").read_text())
print("top_keys=", list(lock.keys()))
cfg = lock.get("config") or {}
print("config_keys=", list(cfg.keys()))
print("lock_n_concurrent=", cfg.get("n_concurrent_trials"))
print("trial_configs_len=", len(lock.get("trial_configs") or []))
print("invocation_keys=", list((lock.get("invocation") or {}).keys()))
print("pier=", lock.get("pier"))
print("created_at=", lock.get("created_at"))
PY
echo "=== build_job_lock source ==="
grep -rn "def build_job_lock" -A 60 /opt/deepswe/.venv/lib/python3.14/site-packages/pier/ | head -n 90
