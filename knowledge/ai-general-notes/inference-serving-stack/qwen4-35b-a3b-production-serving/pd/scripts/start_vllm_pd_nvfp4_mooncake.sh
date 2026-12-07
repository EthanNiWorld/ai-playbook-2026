#!/usr/bin/env bash
# Exercise vLLM's alternate official connector after NIXL GPU MR and host-staging failures.
# Usage: bash start_vllm_pd_nvfp4_mooncake.sh prefill|decode
set -euo pipefail

ROLE=${1:?prefill or decode}
MODEL=${MODEL:-/data/models/Qwen4-35B-A3B-FP8}
# Derived from the official image with mooncake-transfer-engine-cuda13 installed.
IMAGE=${IMAGE:-vllm/vllm-openai:qwen4-mooncake}
# TP must equal the number of GPUs this node contributes. Qwen4-35B-A3B has
# num_key_value_heads=2, so TP>2 replicates the KV cache instead of splitting it.
TP=${TP:-1}
# Restrict which GPUs the container sees, e.g. GPUS='"device=0,1"'.
GPUS=${GPUS:-all}
# --privileged exposes every /dev/nvidia* node regardless of --gpus, so the
# visible devices must be pinned explicitly as well. Without this a container
# asking for device=2,3 still starts on GPU 0,1 and OOMs against its neighbour.
CUDA_VISIBLE=${CUDA_VISIBLE_DEVICES:-}
if [ -z "$CUDA_VISIBLE" ] && [ "$GPUS" != "all" ]; then
  CUDA_VISIBLE=$(printf '%s' "$GPUS" | sed -n 's/.*device=\([0-9,]*\).*/\1/p')
fi
# Optional MTP speculative decoding. It must be set identically on both sides:
# it changes the KV layout, and Mooncake rejects a transfer between a producer
# and a consumer whose layouts differ.
MTP=${MTP:-0}
SPEC_ARGS=""
if [ "$MTP" -gt 0 ]; then
  SPEC_ARGS="--speculative-config {\"method\":\"mtp\",\"num_speculative_tokens\":$MTP}"
fi
# Per-step prefill token budget. Leave empty to use the vLLM default (8192). A
# request whose uncached tokens exceed the budget needs an extra step.
MAX_BATCHED_TOKENS=${MAX_BATCHED_TOKENS:-}
BATCH_ARGS=""
if [ -n "$MAX_BATCHED_TOKENS" ]; then
  BATCH_ARGS="--max-num-batched-tokens $MAX_BATCHED_TOKENS"
fi

if [ "$ROLE" = prefill ]; then
  PORT=8100; KV_ROLE=kv_producer
else
  PORT=8200; KV_ROLE=kv_consumer
fi

modprobe nvidia_peermem

# The default 30-second timeout interrupted multi-GB long-context transfers.
# Raising it permits completion; waiting remains part of TTFT and is not a speedup.
docker run --name "vllm-mc-pd-$ROLE" \
  --gpus "$GPUS" --network host --ipc host --privileged \
  --entrypoint vllm \
  --device /dev/infiniband --cap-add IPC_LOCK \
  --ulimit memlock=-1:-1 \
  ${CUDA_VISIBLE:+-e CUDA_VISIBLE_DEVICES="$CUDA_VISIBLE"} \
  -e VLLM_USE_RUST_FRONTEND=1 \
  -e VLLM_SSM_CONV_STATE_LAYOUT=DS \
  -e VLLM_MOONCAKE_BOOTSTRAP_PORT=8998 \
  -e MOONCAKE_PROTOCOL=rdma \
  -e MC_TRANSFER_TIMEOUT=180 \
  -e MC_TE_METRIC=1 \
  -v /usr/lib/x86_64-linux-gnu/libibverbs:/usr/lib/x86_64-linux-gnu/libibverbs:ro \
  -v /usr/lib/x86_64-linux-gnu/libibverbs.so.1:/usr/lib/x86_64-linux-gnu/libibverbs.so.1:ro \
  -v /usr/lib/x86_64-linux-gnu/libibverbs.so.1.14.56.2:/usr/lib/x86_64-linux-gnu/libibverbs.so.1.14.50.0:ro \
  -v /usr/lib/x86_64-linux-gnu/liberdma.so.1:/usr/lib/x86_64-linux-gnu/liberdma.so.1:ro \
  -v /usr/lib/x86_64-linux-gnu/liberdma.so.1.0.56.2:/usr/lib/x86_64-linux-gnu/liberdma.so.1.0.56.2:ro \
  -v /data:/data \
  "$IMAGE" serve "$MODEL" \
  --host 0.0.0.0 --port "$PORT" \
  --served-model-name "$MODEL" \
  --trust-remote-code --enable-prefix-caching \
  --tensor-parallel-size "$TP" --max-model-len 1048576 \
  --kv-cache-dtype nvfp4 \
  --attention-config.indexer_kv_dtype fp8 \
  --disable-flashinfer-autotune \
  --enable-prompt-tokens-details \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4 \
  --kv-transfer-config "{\"kv_connector\":\"MooncakeConnector\",\"kv_role\":\"$KV_ROLE\",\"kv_connector_extra_config\":{\"device_name\":\"erdma_0\",\"kv_lease_duration\":180}}" $SPEC_ARGS $BATCH_ARGS
