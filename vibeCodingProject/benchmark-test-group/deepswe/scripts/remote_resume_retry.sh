set -euo pipefail
cd /opt/deepswe
JOB=${JOB:-qwen4-max-deepswe-v1.1-full-v4}
CONCURRENCY=${CONCURRENCY:-16}
if [ -f "results/runner/${JOB}.pid" ] && kill -0 "$(cat "results/runner/${JOB}.pid")" 2>/dev/null; then
  echo RESUME_ALREADY_RUNNING
  exit 0
fi
nohup .venv/bin/python scripts/run_benchmark.py --job-name "$JOB" --concurrency "$CONCURRENCY" --resume \
  > "results/runner/${JOB}.log" 2>&1 &
PID=$!
printf '%s\n' "$PID" > "results/runner/${JOB}.pid"
sleep 5
kill -0 "$PID"
echo "RESUME_STARTED job=${JOB} concurrency=${CONCURRENCY}"
tail -n 12 "results/runner/${JOB}.log" || true
