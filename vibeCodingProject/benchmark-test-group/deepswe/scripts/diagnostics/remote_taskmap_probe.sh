set -euo pipefail
cd /opt/deepswe
echo "=== task dir structure ==="
ls deep-swe/tasks/tomlkit-toml-table-converters
find deep-swe/tasks/tomlkit-toml-table-converters -maxdepth 2 -type f | head -n 20
echo "=== find image refs ==="
grep -rn "swe-bench-202605" deep-swe/tasks/tomlkit-toml-table-converters 2>/dev/null | head -n 10
echo "=== sample task yaml ==="
ls deep-swe/tasks/tomlkit-toml-table-converters/*.yaml deep-swe/tasks/tomlkit-toml-table-converters/*.yml 2>/dev/null || true
echo "=== job.log head ==="
head -c 1200 results/runs/qwen4-max-deepswe-v1.1-full-v3/job.log
echo
echo "=== eth0 counters ==="
cat /proc/net/dev | grep eth0
echo "=== runner process open task? ==="
ls results/runs/qwen4-max-deepswe-v1.1-full-v3
