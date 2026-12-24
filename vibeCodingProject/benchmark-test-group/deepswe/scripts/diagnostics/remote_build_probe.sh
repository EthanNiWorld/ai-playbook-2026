set -euo pipefail
ps -eo pid=,ppid=,stat=,comm=,etimes= | grep -E '(pier|run_benchmark|docker|buildkit|containerd|uv|git|curl)' | grep -v grep || true
docker system df
find /opt/deepswe/results/runs/qwen4-max-deepswe-v1.1-smoke-v5 -maxdepth 3 -type f -printf '%P\n' | head -n 40
