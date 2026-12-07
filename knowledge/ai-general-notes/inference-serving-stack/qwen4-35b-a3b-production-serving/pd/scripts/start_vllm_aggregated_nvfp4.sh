#!/usr/bin/env bash
# Start aggregated vLLM with the same native NVFP4 KV settings as the PD nodes.
set -euo pipefail
MODEL=${MODEL:-/data/models/Qwen4-35B-A3B-FP8}
IMAGE=${IMAGE:-vllm/vllm-openai:qwen4-mooncake}

docker run --name vllm-aggregated-nvfp4 \
  --gpus all --network host --ipc host \
  --entrypoint vllm \
  -e VLLM_USE_RUST_FRONTEND=1 \
  -e VLLM_SSM_CONV_STATE_LAYOUT=DS \
  -v /data:/data \
  "$IMAGE" serve "$MODEL" \
  --host 0.0.0.0 --port 8200 \
  --served-model-name "$MODEL" \
  --trust-remote-code --enable-prefix-caching \
  --tensor-parallel-size 1 --max-model-len 1048576 \
  --kv-cache-dtype nvfp4 \
  --attention-config.indexer_kv_dtype fp8 \
  --disable-flashinfer-autotune \
  --enable-prompt-tokens-details \
  --enable-auto-tool-choice --tool-call-parser qwen4 --reasoning-parser qwen4
