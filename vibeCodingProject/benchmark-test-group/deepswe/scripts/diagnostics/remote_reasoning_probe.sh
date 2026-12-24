set -euo pipefail
cd /opt/deepswe
JOB=qwen4-max-deepswe-v1.1-smoke-v5
ls results/runs/$JOB
TRIAL=$(ls -d results/runs/$JOB/tomlkit-* | head -n 1)
find "$TRIAL/agent" -maxdepth 1 -type f -printf '%f %s\n'
.venv/bin/python - "$TRIAL" <<'PY'
import json, sys
from pathlib import Path
trial = Path(sys.argv[1])
data = json.loads((trial / "result.json").read_text())
print("trial_name_from_result=", data.get("trial_name"))
print("task_name=", data.get("task_name"))
for f in sorted((trial / "agent").glob("*trajectory.json")):
    traj = json.loads(f.read_text())
    msgs = traj.get("messages", [])
    samples = []
    total = 0
    found = False
    for m in msgs:
        extra = m.get("extra") or {}
        resp = extra.get("response") or {}
        usage = resp.get("usage") or m.get("usage") or {}
        details = usage.get("completion_tokens_details") or usage.get("output_tokens_details") or {}
        v = details.get("reasoning_tokens")
        if isinstance(v, int):
            total += v; found = True
        if usage and len(samples) < 2:
            samples.append({k: usage.get(k) for k in ("prompt_tokens","completion_tokens","completion_tokens_details","output_tokens_details")})
    print(f.name, "msgs=", len(msgs), "reasoning_total=", total, "found=", found)
    print("usage_samples=", json.dumps(samples)[:600])
PY
