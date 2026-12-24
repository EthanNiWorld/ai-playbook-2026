set -euo pipefail
cd /opt/deepswe/results/runs/qwen4-max-deepswe-v1.1-full-v3
for d in */; do
  echo "--- $d"
  head -n 3 "$d/agent-build-context/Dockerfile" 2>/dev/null || true
done
echo "=== task env dockerfiles ==="
for t in opa-template-string-reconstruction skrub-duration-encoding sql-formatter-bigquery-pipe-format sqlite-utils-safe-import-checkpoint; do
  echo "--- $t"
  head -n 6 "/opt/deepswe/deep-swe/tasks/$t/environment/Dockerfile" 2>/dev/null || true
done
echo "=== seed image refs in tasks ==="
grep -rh "^FROM " /opt/deepswe/deep-swe/tasks/*/environment/Dockerfile 2>/dev/null | sort | uniq -c | head -n 10
