#!/usr/bin/env bash
# vLLM Mooncake 1P1D for nodes opened by provisioning/. Unlike
# start_vllm_pd_nvfp4_mooncake.sh, the host eRDMA libraries are mounted by detecting
# what this node has, instead of driver-specific versioned paths.
# Usage: bash start_vllm_pd_mooncake_autodetect.sh prefill|decode
# Optional: IMAGE, BASE_IMAGE, MC_VERSION, PIP_INDEX_URL (container package index).
set -euo pipefail

ROLE=${1:?prefill or decode}
MODEL=${MODEL:-/data/models/Qwen4-35B-A3B-FP8}
BASE_IMAGE=${BASE_IMAGE:-vllm/vllm-openai:qwen4}
IMAGE=${IMAGE:-vllm/vllm-openai:qwen4-mooncake}
MC_VERSION=${MC_VERSION:-0.3.14}
PIP_INDEX_URL=${PIP_INDEX_URL:-https://pypi.org/simple}
if [ "$ROLE" = prefill ]; then
  PORT=8100; KV_ROLE=kv_producer
else
  PORT=8200; KV_ROLE=kv_consumer
fi

[ -f "$MODEL/.download_complete" ] || { echo "model incomplete: $MODEL/.download_complete missing"; exit 1; }
docker image inspect "$BASE_IMAGE" >/dev/null 2>&1 || { echo "base image missing: $BASE_IMAGE"; exit 1; }

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  # Same derived image as setup_vllm_mooncake.sh; the proxy and server run from it.
  docker rm -f qwen4-mooncake-build >/dev/null 2>&1 || true
  docker run --name qwen4-mooncake-build --entrypoint /bin/sh -e PIP_INDEX_URL="$PIP_INDEX_URL" \
    "$BASE_IMAGE" -c "uv pip install --system 'mooncake-transfer-engine-cuda13==$MC_VERSION'"
  docker commit qwen4-mooncake-build "$IMAGE"
  docker rm qwen4-mooncake-build
fi

# Mooncake registers GPU/DMA-BUF regions at startup; without peermem that fails with ret=-202.
modprobe nvidia_peermem

LIBD=/usr/lib/x86_64-linux-gnu
MOUNTS=(-v "$LIBD/libibverbs:$LIBD/libibverbs:ro")
for lib in libibverbs liberdma librdmacm; do
  for f in "$LIBD/$lib.so.1" "$LIBD/$lib".so.1.*; do
    [ -f "$f" ] && MOUNTS+=(-v "$f:$f:ro")
  done
done
# The container's libibverbs.so.1 is a symlink to a version the host may not have.
HOST_REAL=$(readlink -f "$LIBD/libibverbs.so.1")
CT_TARGET=$(docker run --rm --entrypoint /bin/sh "$IMAGE" -c "readlink $LIBD/libibverbs.so.1 || true")
case "$CT_TARGET" in
  "") ;;
  /*) [ "$CT_TARGET" != "$HOST_REAL" ] && MOUNTS+=(-v "$HOST_REAL:$CT_TARGET:ro") ;;
  *)  [ "$LIBD/$CT_TARGET" != "$HOST_REAL" ] && MOUNTS+=(-v "$HOST_REAL:$LIBD/$CT_TARGET:ro") ;;
esac
printf 'mounts:\n'; printf '  %s\n' "${MOUNTS[@]}"

docker rm -f "vllm-mc-pd-$ROLE" >/dev/null 2>&1 || true
# MC_TRANSFER_TIMEOUT default 30s interrupted multi-GB transfers; waiting is still part of TTFT.
docker run -d --name "vllm-mc-pd-$ROLE" \
  --gpus all --network host --ipc host --privileged \
  --entrypoint vllm \
  --device /dev/infiniband --cap-add IPC_LOCK \
  --ulimit memlock=-1:-1 \
  -e VLLM_USE_RUST_FRONTEND=1 \
  -e VLLM_SSM_CONV_STATE_LAYOUT=DS \
  -e VLLM_MOONCAKE_BOOTSTRAP_PORT=8998 \
  -e MOONCAKE_PROTOCOL=rdma \
  -e MC_TRANSFER_TIMEOUT=180 \
  -e MC_TE_METRIC=1 \
  "${MOUNTS[@]}" \
  -v /data:/data \
  "$IMAGE" serve "$MODEL" \
  --host 0.0.0.0 --port "$PORT" \
  --served-model-name "$MODEL" \
  --trust-remote-code --enable-prefix-caching \
  --tensor-parallel-size 1 --max-model-len 1048576 \
  --kv-cache-dtype nvfp4 \
  --attention-config.indexer_kv_dtype fp8 \
  --disable-flashinfer-autotune \
  --enable-prompt-tokens-details \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
  --kv-transfer-config "{\"kv_connector\":\"MooncakeConnector\",\"kv_role\":\"$KV_ROLE\",\"kv_connector_extra_config\":{\"device_name\":\"erdma_0\",\"kv_lease_duration\":180}}"
