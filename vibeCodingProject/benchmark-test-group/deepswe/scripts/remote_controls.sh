set -euo pipefail
cd /opt/deepswe
TASK=deep-swe/tasks/tomlkit-toml-table-converters
.venv/bin/pier run -p "$TASK" --agent nop --job-name verifier-control-nop-v2 --jobs-dir results/controls --n-concurrent 1
.venv/bin/pier run -p "$TASK" --agent oracle --job-name verifier-control-oracle-v2 --jobs-dir results/controls --n-concurrent 1
.venv/bin/python - <<'PY'
import json
from pathlib import Path
for name, expected in (("verifier-control-nop-v2", 0), ("verifier-control-oracle-v2", 1)):
    data = json.loads((Path("results/controls") / name / "result.json").read_text())
    evals = data["stats"]["evals"]
    metrics = next(iter(evals.values()))["metrics"]
    assert len(metrics) == 1
    reward = metrics[0]["reward"]
    errors = data["stats"]["n_errored_trials"]
    print(f"{name}: reward={reward}, errors={errors}")
    assert reward == expected and errors == 0
print("VERIFIER_CONTROLS_OK")
PY
