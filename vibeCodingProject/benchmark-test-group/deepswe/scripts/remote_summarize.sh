set -euo pipefail
cd /opt/deepswe
JOB=${JOB:-qwen4-max-deepswe-v1.1-full-v4}
.venv/bin/python scripts/summarize.py \
  --job-name "$JOB" \
  --output "results/summary_${JOB}.json" \
  --report "results/qwen4-max-deepswe-v1.1-report.md"
