set -euo pipefail
cd /opt/deepswe
echo "=== containers ==="
docker ps --format '{{.Names}} {{.Status}}'
echo "=== job trial dirs ==="
for d in results/runs/qwen4-max-deepswe-v1.1-full-v3/*/; do
  has_result=no
  [ -f "$d/result.json" ] && has_result=yes
  age=$(( $(date +%s) - $(stat -c %Y "$d") ))
  echo "$(basename "$d") result=$has_result"
done
echo "=== runner pid ==="
cat results/runner/qwen4-max-deepswe-v1.1-full-v3.pid
ps -eo pid,ppid,comm,etime | grep -E 'pier|run_benchmark' | grep -v grep || true
echo "=== job config concurrency ==="
grep -n "n_concurrent_trials" results/runs/qwen4-max-deepswe-v1.1-full-v3/config.json
