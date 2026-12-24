set -euo pipefail
cd /opt/deepswe
JOB=qwen4-max-deepswe-v1.1-full-v3
echo "=== processes ==="
ps -eo pid=,ppid=,stat=,comm=,etimes= | grep -E '(pier|run_benchmark|docker|buildkit|containerd|uv|git|curl)' | grep -v grep | head -n 30 || true
echo "=== docker df ==="
docker system df
echo "=== trial dirs ==="
ls results/runs/$JOB | head -n 20
for d in $(ls -d results/runs/$JOB/*/ 2>/dev/null | head -n 4); do
  echo "--- $d"
  ls "$d" 2>/dev/null | head -n 12
  if [ -f "$d/trial.log" ]; then tail -n 3 "$d/trial.log"; fi
  if [ -f "$d/exception.txt" ]; then echo "EXCEPTION:"; tail -n 3 "$d/exception.txt"; fi
done
echo "=== runner log tail ==="
tail -n 8 results/runner/${JOB}.log
