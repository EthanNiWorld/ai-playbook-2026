set -euo pipefail
cd /opt/deepswe
JOB=${JOB:-qwen4-max-deepswe-v1.1-full-v4}
PID_FILE="results/runner/${JOB}.pid"
if [ -f "$PID_FILE" ]; then
  PID=$(cat "$PID_FILE")
  if kill -0 "$PID" 2>/dev/null; then
    CHILDREN=$(pgrep -P "$PID" || true)
    if [ -n "$CHILDREN" ]; then
      kill -TERM $CHILDREN 2>/dev/null || true
    fi
    kill -TERM "$PID" 2>/dev/null || true
    echo "BENCHMARK_STOP_REQUESTED job=${JOB}"
  else
    echo BENCHMARK_NOT_RUNNING
  fi
else
  echo BENCHMARK_PID_MISSING
fi
