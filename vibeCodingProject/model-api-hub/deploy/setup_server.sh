#!/usr/bin/env bash
# 在服务器上以 root 执行：安装 Docker，启动 New API、PostgreSQL、Redis。
# 安装目录下需已放入 docker-compose.yml 和 .env。
# 可重复执行。
#
# 用法：
#     sudo bash setup_server.sh [安装目录]
set -euo pipefail

INSTALL_DIR="${1:-/opt/model-api-hub}"
cd "$INSTALL_DIR"

if [ ! -f docker-compose.yml ] || [ ! -f .env ]; then
  echo "安装目录缺少 docker-compose.yml 或 .env" >&2
  exit 1
fi
chmod 600 .env

if ! command -v docker >/dev/null; then
  # 新服务器开机后常在跑自动更新并占用安装锁，等它结束，最多等 10 分钟
  echo "等待系统自带的软件更新结束"
  for _ in $(seq 1 60); do
    if ! fuser /var/lib/dpkg/lock-frontend >/dev/null 2>&1 && ! pgrep -f "[u]nattended-upgrade" >/dev/null; then
      break
    fi
    sleep 10
  done
  echo "安装 Docker"
  apt-get update
  if curl -fsSL --max-time 60 https://get.docker.com -o /tmp/get-docker.sh && sh /tmp/get-docker.sh; then
    :
  else
    echo "官方安装脚本未成功，改用系统软件源安装"
    DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io
  fi
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "安装 Docker Compose 插件"
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y docker-compose-v2
fi

echo "拉取镜像"
docker compose pull

echo "启动服务"
docker compose up -d

# 轮询到 New API 接口有响应为止，最多等 90 秒
for _ in $(seq 1 18); do
  if curl -fsS -o /dev/null --max-time 5 http://127.0.0.1:3000/api/status; then
    echo "New API 已就绪"
    docker compose ps
    exit 0
  fi
  sleep 5
done

echo "New API 未在 90 秒内就绪" >&2
docker compose ps >&2
docker compose logs --tail 40 new-api >&2
exit 1
