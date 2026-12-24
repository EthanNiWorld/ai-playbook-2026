set -euo pipefail
cd /opt/deepswe
JOB=qwen4-max-deepswe-v1.1-smoke-v5
.venv/bin/python scripts/summarize.py \
  --job-name "$JOB" \
  --output "results/summary_${JOB}.json" \
  --report "results/smoke_${JOB}_report.md"
