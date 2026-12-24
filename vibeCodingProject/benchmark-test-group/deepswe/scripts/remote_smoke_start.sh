set -euo pipefail
cd /opt/deepswe
mkdir -p results/runner
JOB=${JOB:-qwen4-max-deepswe-v1.1-smoke-v6}
if [ -f "results/runner/${JOB}.pid" ] && kill -0 "$(cat "results/runner/${JOB}.pid")" 2>/dev/null; then
  echo SMOKE_ALREADY_RUNNING
  exit 0
fi
nohup .venv/bin/python scripts/run_benchmark.py \
  --job-name "$JOB" --task tomlkit-toml-table-converters --concurrency 1 \
  > "results/runner/${JOB}.log" 2>&1 &
PID=$!
printf '%s\n' "$PID" > "results/runner/${JOB}.pid"
sleep 2
kill -0 "$PID"
test -s "results/runner/${JOB}.json"
echo SMOKE_STARTED
