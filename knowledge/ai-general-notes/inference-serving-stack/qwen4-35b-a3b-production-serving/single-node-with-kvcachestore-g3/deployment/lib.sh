#!/usr/bin/env bash
# Shared helpers for the single-node KVCacheStore G3 A/B. Source it; never execute it.
# Everything runs on the GPU node. Override values with env vars.
#
#   KVCS_ROOT    G3 data (fs backend), Redis data and the generated passwords
#   BENCH_ROOT   per-arm results
#   CACHE_EPOCH  tag appended to the cache key; a new value means an empty cache

KVCS_ROOT=${KVCS_ROOT:-/data/kvcs-g3}
BENCH_ROOT=${BENCH_ROOT:-/data/kvcs-bench}
MODEL_PATH=${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}
VLLM_BIN=${VLLM_BIN:-/data/venv/bin/vllm}
IMAGE=${IMAGE:-vllm-openai:qwen4-kvcs}
IMAGE_BASE=${IMAGE_BASE:-vllm/vllm-openai:qwen4}
KVCS_SOCKET=${KVCS_SOCKET:-/var/run/kvcs/efc-grpc.sock}
KVCS_CLUSTER=${KVCS_CLUSTER:-g3-pool}
BLOCK_SIZE=${BLOCK_SIZE:-16}
PORT=${PORT:-8000}
ARMS="baseline host kvcs"

container_name() { echo "qwen4-tp1-$1"; }

# Is the KVCacheStore tier wired into this arm?
arm_has_secondary() { [ "$1" = "kvcs" ]; }

stop_arms() {
  local a
  for a in $ARMS; do docker rm -f "$(container_name "$a")" >/dev/null 2>&1 || true; done
  clean_offload_shm
}

# vLLM's DRAM tier keeps 32 memory-mapped files (44 GiB at the default tier
# size) in /dev/shm for every engine start. They stay behind after a crash or a
# restart, and with --ipc=host they live on the host, where a second engine
# then cannot get its region. Remove them only while no arm container runs.
clean_offload_shm() {
  local running
  running=$(docker ps --format '{{.Names}}' | grep -c '^qwen4-tp1-' || true)
  [ "$running" = "0" ] || { echo "an arm container is running; /dev/shm left alone" >&2; return 0; }
  find /dev/shm -maxdepth 1 -name 'vllm_offload_*.mmap*' -delete 2>/dev/null || true
}

wait_health() { # container port
  local name=$1 port=$2 i
  for i in $(seq 1 180); do
    if curl -sf "http://127.0.0.1:$port/health" >/dev/null; then
      echo "healthy after about $((i * 10))s"; return 0
    fi
    if [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" = "false" ]; then
      echo "container $name exited"; docker logs --tail 80 "$name"; return 1
    fi
    sleep 10
  done
  echo "service not healthy"; docker logs --tail 80 "$name"; return 1
}

# Prefix-cache counters, same source as single-node/scripts/run_baseline_bench.sh.
# With an offloading connector the "hits" counter may not include external hits;
# the storage-side number comes from parse_kvcs_log.py instead.
cache_counters() {
  curl -s "http://127.0.0.1:$PORT/metrics" | awk '
    $1 ~ /^vllm:prefix_cache_hits/ {h=$2}
    $1 ~ /^vllm:prefix_cache_queries/ {q=$2}
    END {print int(h), int(q)}'
}

utc_now() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# Restart the engine of one arm: stop, free the stale shared memory, start.
restart_arm() { # arm
  docker stop "$(container_name "$1")" >/dev/null
  clean_offload_shm
  docker start "$(container_name "$1")" >/dev/null
  wait_health "$(container_name "$1")" "$PORT"
}

# vLLM container log lines for one round (the KvcsSecondaryTierManager lines).
vllm_log_window() { # arm since until out
  docker logs --since "$2" --until "$3" "$(container_name "$1")" > "$4" 2>&1 || true
}

efc_snapshot() { curl -s http://127.0.0.1:9093/metrics > "$1" 2>/dev/null || true; }

# Bench client. A node restored from the PD image has no host vLLM, so fall
# back to the one inside the serving image (inside the running arm's container
# when there is one). Same vLLM build as the server in both cases.
vllm_bench() {
  if [ -x "$VLLM_BIN" ]; then "$VLLM_BIN" bench serve "$@"; return; fi
  if [ -n "${ARM:-}" ] && [ "$(docker inspect -f '{{.State.Running}}' "$(container_name "$ARM")" 2>/dev/null)" = "true" ]; then
    docker exec "$(container_name "$ARM")" vllm bench serve "$@"
  else
    docker run --rm --network host --entrypoint vllm "$IMAGE" bench serve "$@"
  fi
}

require_kvcs_socket() {
  arm_has_secondary "$1" || return 0
  if [ ! -S "$KVCS_SOCKET" ]; then
    echo "EFC socket $KVCS_SOCKET is missing; run install_g3.sh first" >&2
    exit 1
  fi
}
