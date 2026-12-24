set -euo pipefail
cd /opt/deepswe
echo "=== pier top-level commands ==="
.venv/bin/pier --help 2>&1 | sed -n '1,80p'
echo "=== job/ jobs help ==="
.venv/bin/pier job --help 2>&1 | sed -n '1,60p' || true
echo "=== exception types ==="
.venv/bin/python - <<'PY'
import json
from pathlib import Path
root = Path("results/runs/qwen4-max-deepswe-v1.1-full-v3")
for r in sorted(root.glob("*/result.json")):
    d = json.loads(r.read_text())
    exc = (d.get("exception_info") or {})
    v = (d.get("verifier_result") or {}).get("rewards") or {}
    if exc or v.get("reward") is None:
        print(r.parent.name, "reward=", v.get("reward"), "exc_type=", exc.get("exception_type"))
    else:
        print(r.parent.name, "reward=", v.get("reward"))
PY
