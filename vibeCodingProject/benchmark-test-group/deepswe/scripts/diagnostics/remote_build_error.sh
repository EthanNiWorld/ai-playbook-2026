set -euo pipefail
cd /opt/deepswe
TRIAL=$(ls -d results/runs/qwen4-max-deepswe-v1.1-smoke-v5/tomlkit-* | head -n 1)
echo "=== Dockerfile ==="
cat "$TRIAL/agent-build-context/Dockerfile"
echo "=== build error lines ==="
grep -n -iE "error|failed|denied|timeout|refused|proxy|unable|no such host|resolve" "$TRIAL/trial.log" | head -n 80
echo "=== compose log tail ==="
ls "$TRIAL" 2>/dev/null || true
if [ -f "$TRIAL/docker-compose-build.log" ]; then tail -n 60 "$TRIAL/docker-compose-build.log"; fi
echo "=== proxy service ==="
systemctl is-active deepswe-apt-proxy.service || true
