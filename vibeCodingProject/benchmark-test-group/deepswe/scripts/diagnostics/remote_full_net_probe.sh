set -euo pipefail
echo "=== images ==="
docker images --format '{{.Repository}}:{{.Tag}} {{.Size}} {{.CreatedSince}}'
echo "=== containers ==="
docker ps --format '{{.Names}} {{.Status}}'
echo "=== ingest files ==="
ls -la /var/lib/docker/tmp 2>/dev/null | tail -n 10 || true
du -sh /var/lib/docker 2>/dev/null || true
echo "=== network conns (dockerd/buildkit) ==="
ss -tpn 2>/dev/null | grep -E 'pid=(7815|9982)' | head -n 20 || true
echo "=== buildx progress via trial logs ==="
for d in /opt/deepswe/results/runs/qwen4-max-deepswe-v1.1-full-v3/*/; do
  code=$(ls "$d" 2>/dev/null | wc -l)
  echo "$(basename "$d") files=$code"
done
