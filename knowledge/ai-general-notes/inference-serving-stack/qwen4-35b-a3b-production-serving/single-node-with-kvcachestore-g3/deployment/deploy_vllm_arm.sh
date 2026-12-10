#!/usr/bin/env bash
# Start one A/B arm of the Qwen4-35B-A3B-FP8 TP1 service on port 8000.
#   host      GPU + host DRAM tier
#   kvcs      GPU + host DRAM tier + KVCacheStore G3
# Both arms start from the flags of single-node/scripts/deploy_qwen4_tp1.sh and
# add the same flags (see README, experiment design). The GPU-only setup is not
# an arm here; it is the single-node baseline.
# Usage: ARM=kvcs CACHE_EPOCH=<tag> bash deploy_vllm_arm.sh            new container
#        ARM=kvcs bash deploy_vllm_arm.sh --restart                     same container
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

ARM=${ARM:?set ARM=host|kvcs}
case "$ARM" in host|kvcs) ;; *) echo "unknown arm $ARM" >&2; exit 1 ;; esac
NAME=$(container_name "$ARM")

# Restart the engine of a running arm and keep its cache keys: stop the
# container, free the stale shared memory, start it again. Never use
# `docker restart` for this; the buffers left in /dev/shm block the next start.
if [ "${1:-}" = "--restart" ]; then
  restart_arm "$ARM"
  exit 0
fi
HOST_TIER_GIB=${HOST_TIER_GIB:-44}
MAX_MODEL_LEN=${MAX_MODEL_LEN:-auto}
CACHE_EPOCH=${CACHE_EPOCH:-}
DROP_SPEC=${DROP_SPEC:-0}     # 1 removes speculative decoding in every arm, for a compatibility fallback
OUT="$BENCH_ROOT/$ARM"
mkdir -p "$OUT"

require_kvcs_socket "$ARM"
stop_arms

# Startup flags of single-node/scripts/deploy_qwen4_tp1.sh.
ARGS=(
  "$MODEL_PATH"
  --trust-remote-code
  --enable-prefix-caching
  --tensor-parallel-size 1
  --max-model-len "$MAX_MODEL_LEN"
  --disable-flashinfer-autotune
  --kv-cache-dtype nvfp4
  --attention-config.indexer_kv_dtype fp8
  --enable-auto-tool-choice
  --tool-call-parser qwen4
  --reasoning-parser qwen4
  # Added in both arms so that they differ only in the cache tiers.
  --block-size "$BLOCK_SIZE"
  --enable-prompt-tokens-details
)
[ "$DROP_SPEC" = "1" ] || ARGS+=(--speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}')

# Every arm connects the offloading connector with the host DRAM tier; only the
# kvcs arm adds KVCacheStore as the second tier.
KEY_PREFIX="qwen4-35b-a3b-fp8-w1-nvfp4kv-tp1-pp1-bs${BLOCK_SIZE}-mtp${DROP_SPEC}"
[ -n "$CACHE_EPOCH" ] || echo "WARNING: CACHE_EPOCH is empty, so keys of earlier runs are reused" >&2
python3 - "$HOST_TIER_GIB" "$KVCS_SOCKET" "$KEY_PREFIX${CACHE_EPOCH:+-$CACHE_EPOCH}" "$ARM" > "$OUT/kv-transfer-config.json" <<'PY'
import json, sys
gib, socket, key_prefix, arm = sys.argv[1:5]
tiers = [] if arm == "host" else [{
    "type": "kvcs",
    "efc_socket": socket,
    "key_prefix": key_prefix,
    "max_keys_per_batch": 256,
    "max_pending_jobs": 64,
}]
print(json.dumps({
    "kv_connector": "OffloadingConnector",
    "kv_role": "kv_both",
    "kv_connector_extra_config": {
        "spec_name": "KvcsTieringSpec",
        "spec_module_path": "kvcs.integrations.vllm.tiering",
        "cpu_bytes_to_use": int(gib) * 1024 ** 3,
        "secondary_tiers": tiers,
    },
}))
PY
# host arm: CPU-only. An empty tier list is expected to be accepted; if the
# server rejects it, fall back to vLLM's native CPU offloading for this arm
# and record that in the results.
ARGS+=(--kv-transfer-config "$(cat "$OUT/kv-transfer-config.json")")

# ipc=host shares /dev/shm with the host; the socket is mounted for the kvcs arm.
# The two mounts are harmless for the host arm and keep the runs identical.
docker run -d --name "$NAME" --gpus all --ipc=host -p "$PORT:$PORT" \
  -v /data:/data -v /var/run/kvcs:/var/run/kvcs -v /dev/shm:/dev/shm \
  -e VLLM_USE_RUST_FRONTEND=1 -e PYTHONHASHSEED=0 \
  "$IMAGE" "${ARGS[@]}" >/dev/null

{
  echo "arm: $ARM"
  echo "cache_epoch: $CACHE_EPOCH"
  echo "image_id: $(docker inspect --format '{{.Image}}' "$NAME")"
  echo "host_tier_gib: $HOST_TIER_GIB"
  echo "speculative_decoding: $([ "$DROP_SPEC" = "1" ] && echo off || echo mtp3)"
  echo "args: ${ARGS[*]}"
  echo "started_utc: $(utc_now)"
} > "$OUT/deploy.txt"

wait_health "$NAME" "$PORT"
docker logs "$NAME" 2>&1 | grep -E "GPU KV cache size|Available KV cache memory|Maximum concurrency" | tail -5 || true
if [ "$ARM" = "kvcs" ]; then
  docker logs "$NAME" 2>&1 | grep -F "[KvcsSecondaryTierManager]" | tail -5 \
    || echo "no KvcsSecondaryTierManager line yet; it may appear with the first stored blocks"
fi
