#!/usr/bin/env bash
# Start Qwen4-35B-A3B-FP8 single-GPU TP1 baseline with the official vLLM qwen4 image.
# Env overrides: MODEL_PATH / IMAGE / MAX_MODEL_LEN / EXTRA_ARGS
set -euo pipefail

MODEL_PATH=${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}
IMAGE=${IMAGE:-vllm/vllm-openai:qwen4}
MAX_MODEL_LEN=${MAX_MODEL_LEN:-auto}
NAME=${NAME:-qwen4-tp1}

docker rm -f "$NAME" 2>/dev/null || true
# shellcheck disable=2086
docker run -d --name "$NAME" --gpus all --ipc=host -p 8000:8000 \
  -v /data:/data \
  -e VLLM_USE_RUST_FRONTEND=1 \
  "$IMAGE" "$MODEL_PATH" \
  --trust-remote-code \
  --enable-prefix-caching \
  --tensor-parallel-size 1 \
  --max-model-len "$MAX_MODEL_LEN" \
  --disable-flashinfer-autotune \
  --kv-cache-dtype nvfp4 \
  --attention-config.indexer_kv_dtype fp8 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen4 \
  --reasoning-parser qwen4 \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}' \
  ${EXTRA_ARGS:-}

echo "container $NAME started; follow logs with: docker logs -f $NAME"
