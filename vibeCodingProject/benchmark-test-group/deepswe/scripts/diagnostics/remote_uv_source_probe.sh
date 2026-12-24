set -euo pipefail
cd /opt/deepswe
echo "=== host uv ==="
which uv || true
uv --version 2>/dev/null || true
ls -la /root/.local/bin/uv* 2>/dev/null || true
echo "=== base image probe ==="
IMG=$(docker images --format '{{.Repository}}:{{.Tag}}' | grep -i swe-bench | head -n 1 || true)
echo "img=$IMG"
if [ -n "$IMG" ]; then
  docker run --rm --entrypoint bash "$IMG" -lc 'command -v python3; python3 --version; command -v pip3 || true; python3 -m pip --version 2>&1 | head -n 1; command -v curl; ls /root/.local/bin 2>/dev/null || true' || true
fi
echo "=== host github reachability ==="
curl -sS -o /dev/null -w 'github_http=%{http_code} time=%{time_total}\n' --max-time 25 -I https://github.com/astral-sh/uv/releases/download/0.7.13/uv-x86_64-unknown-linux-gnu.tar.gz || echo github_fail
echo "=== host pypi mirror ==="
curl -sS -o /dev/null -w 'aliyun_pypi=%{http_code} time=%{time_total}\n' --max-time 10 https://mirrors.aliyun.com/pypi/simple/uv/ || echo aliyun_fail
echo "=== uv cache/proxy assets dir ==="
ls -la /opt/deepswe/assets 2>/dev/null || echo no_assets_dir
