set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
LOCK_DEADLINE=$((SECONDS + 600))
while fuser /var/lib/dpkg/lock-frontend /var/lib/apt/lists/lock /var/cache/apt/archives/lock >/dev/null 2>&1; do
  if [ "$SECONDS" -ge "$LOCK_DEADLINE" ]; then
    echo "APT_LOCK_TIMEOUT"
    exit 1
  fi
  sleep 5
done
apt-get update
apt-get install -y docker.io docker-compose-v2 docker-buildx git curl ca-certificates build-essential
systemctl enable --now docker
mkdir -p /opt/deepswe
cd /opt/deepswe
if [ ! -x /root/.local/bin/uv ]; then
  curl -LsSf https://astral.sh/uv/0.14.0/install.sh | sh
fi
export PATH="/root/.local/bin:$PATH"
if [ ! -x .venv/bin/python ]; then
  uv venv --python 3.14.11 --seed .venv
fi
VERSION=$(.venv/bin/python -c "import platform; print(platform.python_version())")
[ "$VERSION" = "3.14.11" ]
.venv/bin/python -m pip install -r requirements.txt
MIRROR=docker.m.daocloud.io/library/ubuntu:24.04
docker pull "$MIRROR"
.venv/bin/python scripts/configure_pier.py
if [ ! -d deep-swe/.git ]; then
  git clone https://github.com/datacurve-ai/deep-swe.git deep-swe
fi
git -C deep-swe checkout 0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea
TASK_COUNT=$(find deep-swe/tasks -mindepth 1 -maxdepth 1 -type d | wc -l)
[ "$TASK_COUNT" -eq 113 ]
docker info --format 'DOCKER_OK {{.ServerVersion}} {{.Architecture}}'
docker compose version
docker buildx version
.venv/bin/python -c "import sys, importlib.metadata as m; print('PYTHON', sys.version.split()[0]); print('PIER', m.version('datacurve-pier')); print('MINI_SWEA', m.version('mini-swe-agent'))"
printf 'TASKS=%s\n' "$TASK_COUNT"
touch BOOTSTRAP_OK
echo BOOTSTRAP_OK
