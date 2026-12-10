#!/usr/bin/env bash
# Deploy G3 on the GPU node the manual way, in three stages:
#   0. environment check (read-only; the report is written to $BENCH_ROOT)
#   1. install: Redis in a container, then kvcs-efc / kvcs-master /
#      kvcs-node-manager as systemd services. No Kubernetes.
#   2. acceptance: node registration, local and pooled reads and writes, and
#      the throughput of the backend at a small value size.
# EFC uses the fs backend on /data. This script never formats a disk and never
# calls kvcs-ctl init-disks. Run again on an installed node, it installs the
# same pinned versions and recreates the Redis container.
# Usage: bash install_g3.sh
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

# ---- 0. environment check ----
FAIL=0
ok() { echo "PASS: $*"; }
warn() { echo "WARN: $*"; }
fail() { echo "FAIL: $*"; FAIL=1; }

mkdir -p "$BENCH_ROOT"
REPORT="$BENCH_ROOT/preflight-$(date -u +%Y%m%dT%H%M%SZ).txt"
exec > >(tee "$REPORT") 2>&1
echo "report: $REPORT"

# 0.1 OS and privileges
echo "os: $(. /etc/os-release && echo "$PRETTY_NAME"), kernel: $(uname -r), arch: $(uname -m)"
case "$(uname -r)" in
  5.10.134-*|6.8.0-79*) ok "kernel is in the officially verified list" ;;
  *) warn "kernel is not in the verified list (Alibaba Cloud Linux 3 5.10.134-13+, Ubuntu 24.04 6.8.0-79+); compatibility is unverified" ;;
esac
[ "$(id -u)" -eq 0 ] && ok "running as root" || fail "run as root"
# is-system-running is non-zero for a degraded but working system; only the manager matters here.
[ -d /run/systemd/system ] && systemctl list-units >/dev/null 2>&1 \
  && ok "systemd is managing services" || fail "systemd is not available"

# 0.2 tools
for t in docker curl python3 ss; do command -v "$t" >/dev/null && ok "$t found" || fail "$t is missing"; done
if [ -x "$VLLM_BIN" ]; then ok "bench client $VLLM_BIN"; else ok "no host vLLM; the bench client runs inside $IMAGE"; fi

# 0.3 ports used by G3 (8000 is checked by the deploy script)
# After stage 1 the G3 services and Redis hold these ports themselves.
others=$(ss -ltnp 2>/dev/null | awk '$4 ~ /:(6379|9091|9092|9093|9191|9192|22101|22202)$/ {print $4, $6}' \
  | grep -v -E 'kvcs|docker-proxy' || true)
[ -z "$others" ] && ok "G3 ports are free or held by the G3 services and Redis" || fail "G3 ports are held by other processes: $others"

# 0.4 data disk. G3 uses the fs backend inside KVCS_ROOT; nothing is ever formatted.
if mountpoint -q /data; then
  free_gb=$(df -BG --output=avail /data | tail -1 | tr -dc '0-9')
  ok "/data is a mount point, ${free_gb}G free"
  [ "$free_gb" -ge 200 ] || warn "less than 200G free: lower NUM_PREFIXES in run_kvcs_bench.sh"
else
  fail "/data is not a mount point; KVCS_ROOT would land on the system disk"
fi
case "$KVCS_ROOT" in
  /data/*) ok "G3 data directory $KVCS_ROOT is under /data" ;;
  *) fail "KVCS_ROOT must be under /data, got $KVCS_ROOT" ;;
esac

# 0.5 host memory for the DRAM tier and the SDK shared-memory buffers
mem_avail_gb=$(awk '/MemAvailable/ {printf "%d", $2 / 1048576}' /proc/meminfo)
shm_gb=$(df -BG --output=size /dev/shm | tail -1 | tr -dc '0-9')
echo "MemAvailable: ${mem_avail_gb}G, /dev/shm: ${shm_gb}G"
[ "$mem_avail_gb" -ge 100 ] || warn "MemAvailable is below 100G; lower HOST_TIER_GIB"
[ "$shm_gb" -ge 20 ] || warn "/dev/shm is small; the SDK ring buffers count against it"
# 0.6 information only
echo "candidate node IP: $(hostname -I 2>/dev/null | awk '{print $1}')"
lsblk -o NAME,PATH,SIZE,TYPE,FSTYPE,MOUNTPOINT

[ "$FAIL" = 0 ] && echo "ENVIRONMENT CHECK PASSED" || { echo "ENVIRONMENT CHECK FAILED"; exit 1; }

# ---- 1. install ----
KVCS_VERSION=${KVCS_VERSION:-0.8.0}          # server packages; must match the SDK wheel version
KVCS_FS_DIR=$KVCS_ROOT/fs0
NODE_IP=${NODE_IP:-$(hostname -I | awk '{print $1}')}
OSS=https://kvcachestore.oss-cn-hangzhou.aliyuncs.com

[ "$(id -u)" -eq 0 ] || { echo "run as root" >&2; exit 1; }
[ -n "$NODE_IP" ] || { echo "cannot determine the node IP; set NODE_IP" >&2; exit 1; }
case "$KVCS_FS_DIR" in /data/*) ;; *) echo "KVCS_FS_DIR must be under /data" >&2; exit 1 ;; esac

# 1. package repository
install -d -m 0755 /etc/apt/keyrings
# Requests to the bucket time out now and then from outside mainland China; retry.
for i in $(seq 1 5); do
  curl -fsSL -m 30 "$OSS/gpg/kvcachestore-release.asc" -o /etc/apt/keyrings/kvcachestore-release.asc \
    && [ -s /etc/apt/keyrings/kvcachestore-release.asc ] && break
  sleep 5
  [ "$i" = 5 ] && { echo "cannot download the signing key from $OSS" >&2; exit 1; }
done
echo "deb [signed-by=/etc/apt/keyrings/kvcachestore-release.asc] $OSS stable main" \
  > /etc/apt/sources.list.d/kvcachestore.list
apt-get update -o Dir::Etc::sourcelist=sources.list.d/kvcachestore.list \
  -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0

echo "available versions:"
apt-cache madison kvcs-efc kvcs-master kvcs-node-manager || true
# A pinned install keeps the server packages on the SDK version; never fall back silently.
for pkg in kvcs-efc kvcs-master kvcs-node-manager; do
  apt-get install -y "$pkg=$KVCS_VERSION"* || {
    echo "no $pkg build for $KVCS_VERSION; set KVCS_VERSION to one of the versions listed above" >&2; exit 1; }
done

# 2. Redis: metadata only. The password is generated here and never printed.
mkdir -p "$KVCS_ROOT/redis/data"
chmod 700 "$KVCS_ROOT/redis" "$KVCS_ROOT/redis/data"
if [ ! -s "$KVCS_ROOT/redis.pass" ]; then openssl rand -hex 24 > "$KVCS_ROOT/redis.pass"; fi
chmod 600 "$KVCS_ROOT/redis.pass"
( umask 077; cat > "$KVCS_ROOT/redis/redis.conf" <<EOF
bind 0.0.0.0
port 6379
requirepass $(cat "$KVCS_ROOT/redis.pass")
maxmemory-policy noeviction
appendonly yes
dir /data
EOF
)
PASS_FILE=$KVCS_ROOT/redis.pass
# Preferred: Redis 7 from the container registry, as in the guide. When the registry
# is unreachable from this node, use the distribution package instead.
REDIS_MODE=apt
if timeout 900 docker pull redis:7 >/dev/null 2>&1; then REDIS_MODE=docker; fi
if [ "$REDIS_MODE" = "docker" ]; then
  docker rm -f kvcs-redis >/dev/null 2>&1 || true
  # The entrypoint always switches to the image's redis user (uid 999), which
  # cannot read a root-only configuration file or write to a root-owned data directory.
  chown -R 999:999 "$KVCS_ROOT/redis"
  chmod 750 "$KVCS_ROOT/redis" "$KVCS_ROOT/redis/data"
  chmod 640 "$KVCS_ROOT/redis/redis.conf"
  docker run -d --name kvcs-redis --restart unless-stopped \
    -p 127.0.0.1:6379:6379 -v "$KVCS_ROOT/redis:/etc/kvcs-redis" redis:7 \
    redis-server /etc/kvcs-redis/redis.conf >/dev/null
  redis_ping() { docker exec kvcs-redis redis-cli --no-auth-warning -a "$(cat "$PASS_FILE")" ping 2>/dev/null; }
else
  # The include sits at the end of redis.conf, so these settings win.
  DEBIAN_FRONTEND=noninteractive apt-get install -y redis-server redis-tools
  ( umask 077; cat > /etc/redis/kvcs-override.conf <<EOF
requirepass $(cat "$PASS_FILE")
maxmemory-policy noeviction
appendonly yes
EOF
  )
  grep -q kvcs-override.conf /etc/redis/redis.conf || echo "include /etc/redis/kvcs-override.conf" >> /etc/redis/redis.conf
  systemctl enable redis-server >/dev/null 2>&1
  systemctl restart redis-server
  redis_ping() { redis-cli --no-auth-warning -a "$(cat "$PASS_FILE")" ping 2>/dev/null; }
fi
for i in $(seq 1 30); do
  [ "$(redis_ping)" = "PONG" ] && break
  sleep 2
done
[ "$(redis_ping)" = "PONG" ] && echo "redis ready ($REDIS_MODE)" || { echo "redis ($REDIS_MODE) did not answer PONG" >&2; exit 1; }

# 3. component configuration (values from the official manual deployment guide)
install -d -m 0755 /etc/kvcs
for f in efc master nodemanager; do
  [ -f "/etc/kvcs/$f.yaml" ] && [ ! -f "/etc/kvcs/$f.yaml.pkg-default" ] && cp -a "/etc/kvcs/$f.yaml" "/etc/kvcs/$f.yaml.pkg-default"
done
install -d -m 0755 "$KVCS_FS_DIR"
( umask 077; cat > /etc/kvcs/efc.yaml <<EOF
node_id: "$NODE_IP:22101"
grpc_socket: /var/run/kvcs/efc-grpc.sock

# Storage backend: a directory on the data disk. The ECS node has no spare raw
# disk, and the one data disk also holds the model. The standalone file takes a
# flat fs_dirs list; the Helm chart nests the same setting under efc.fs.dirs.
# kvcs_efc_server --check-config validates the file before the services start.
backend: fs
fs_dirs: [$KVCS_FS_DIR]

remote_io_threads: 4
metrics_addr: 127.0.0.1:9093
log_dir: /var/log/kvcs/server
log_level: info
EOF
cat > /etc/kvcs/master.yaml <<EOF
redis:
  addr: "127.0.0.1:6379"
  password: "$(cat "$KVCS_ROOT/redis.pass")"

health_addr: "127.0.0.1:9191"
metrics_addr: ":9091"
reaper_grace: 600
gc_max_shards_per_tick: 10000
EOF
cat > /etc/kvcs/nodemanager.yaml <<EOF
cluster: $KVCS_CLUSTER

node:
  socket: /var/run/kvcs/efc-grpc.sock
  node_class: "1"
  location:
    region: ${KVCS_REGION:-local}
    az: ${KVCS_AZ:-local}
    hpn_zone: ${KVCS_HPN_ZONE:-local}

redis:
  addr: "127.0.0.1:6379"
  password: "$(cat "$KVCS_ROOT/redis.pass")"

gc:
  high_watermark: 0.85
  low_watermark: 0.75
heartbeat:
  interval_seconds: 5
health_addr: "127.0.0.1:9192"
metrics_addr: ":9092"
EOF
)
kvcs_efc_server --check-config=/etc/kvcs/efc.yaml

# 4. asynchronous I/O limit and service start (EFC, then Node-Manager; Master at any time)
sysctl -w fs.aio-max-nr=1048576 >/dev/null
echo "fs.aio-max-nr = 1048576" > /etc/sysctl.d/99-kvcs-aio.conf
systemctl enable --now kvcs-efc kvcs-master kvcs-node-manager >/dev/null 2>&1
sleep 20
systemctl is-active kvcs-efc kvcs-master kvcs-node-manager

echo "installed versions:"
dpkg-query -W -f='${Package} ${Version}\n' kvcs-efc kvcs-master kvcs-node-manager
test -S /var/run/kvcs/efc-grpc.sock && echo "kvcs-efc socket created"

# ---- 2. acceptance ----
R=(--redis 127.0.0.1:6379 --redis-password "$(cat "$KVCS_ROOT/redis.pass")")
BENCH_SECONDS=${BENCH_SECONDS:-15}
OUT="$BENCH_ROOT/g3"
mkdir -p "$OUT"

# 1. services
systemctl status kvcs-master kvcs-node-manager kvcs-efc --no-pager | grep -E "●|Active:" || true
curl -sf http://127.0.0.1:9191/readyz && echo " master-ready"
curl -sf http://127.0.0.1:9192/readyz && echo " nm-ready"
test -S "$KVCS_SOCKET" && echo "efc socket present"

# 2. node registration
kvcs_cli node-list --cluster "$KVCS_CLUSTER" --status online "${R[@]}" | tee "$OUT/node-list.txt"

# 3. local data plane (bypasses metadata)
kvcs_cli stat | tee "$OUT/efc-stat.txt"
kvcs_cli put --low-level --key probe --value hello-g3
got=$(kvcs_cli get --low-level --key probe)
echo "low-level get: $got"
[ "$got" = "hello-g3" ] || { echo "low-level read did not return hello-g3" >&2; exit 1; }

# 4. pooled path (SDK picks a node and registers the location)
NS="g3-check-$(date +%s)-$$"
kvcs_cli ns-create --name "$NS" --space-limit 1073741824 "${R[@]}"
kvcs_cli put --ns "$NS" --key probe-pooled --value hello-pooled "${R[@]}" --trace | tee "$OUT/pooled-put-trace.txt"
got=$(kvcs_cli get --ns "$NS" --key probe-pooled "${R[@]}")
echo "pooled get: $got"
[ "$got" = "hello-pooled" ] || { echo "pooled read did not return hello-pooled" >&2; exit 1; }
kvcs_cli delete --ns "$NS" --key probe-pooled "${R[@]}"
kvcs_cli ns-delete --name "$NS" "${R[@]}"

# 5. backend throughput and latency at a small value size. This shows the
# per-operation overhead of small objects, not the bandwidth at the size of a
# stored KV block (about 14.55 MB); measure that separately when needed.
# Treat every number as a characterization of this node's data disk, not of
# the product hardware.
if [ "$BENCH_SECONDS" -gt 0 ]; then
  BN="bench-$$"
  kvcs_cli ns-create --name "$BN" --space-limit 0 "${R[@]}"
  PREFIX="bench-$(date +%s)"
  kvcs_cli bench --op put --ns "$BN" --duration "$BENCH_SECONDS" \
    --value-size 131072 --batches 8 --batch-size 32 --key-size 64 --key-prefix "$PREFIX" "${R[@]}" \
    | tee "$OUT/kvcs-bench-put.txt"
  kvcs_cli bench --op get --ns "$BN" --duration "$BENCH_SECONDS" \
    --value-size 131072 --batches 8 --batch-size 32 --key-size 64 --key-prefix "$PREFIX" --skip-warmup "${R[@]}" \
    | tee "$OUT/kvcs-bench-get.txt"
  kvcs_cli ns-delete --name "$BN" "${R[@]}"
fi

echo "G3 VERIFIED"
