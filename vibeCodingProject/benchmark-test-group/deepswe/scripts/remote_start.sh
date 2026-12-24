set -euo pipefail
cd /opt/deepswe
mkdir -p results/runner
JOB=${JOB:-qwen4-max-deepswe-v1.1-full-v4}
CONCURRENCY=${CONCURRENCY:-16}
if [ -f "results/runner/${JOB}.pid" ] && kill -0 "$(cat "results/runner/${JOB}.pid")" 2>/dev/null; then
  echo "BENCHMARK_ALREADY_RUNNING"
  exit 0
fi
nohup .venv/bin/python scripts/run_benchmark.py --job-name "$JOB" --concurrency "$CONCURRENCY" \
  > "results/runner/${JOB}.log" 2>&1 &
PID=$!
printf '%s\n' "$PID" > "results/runner/${JOB}.pid"
sleep 5
kill -0 "$PID"
test -s "results/runner/${JOB}.json"
echo "BENCHMARK_STARTED job=${JOB} concurrency=${CONCURRENCY}"
