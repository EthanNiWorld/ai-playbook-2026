#!/usr/bin/env bash
# Start Qwen4-35B-A3B-FP8 single-GPU TP1 baseline from the pip nightly vLLM venv.
# Usage: nohup bash serve_pip.sh > /data/logs/vllm-serve.log 2>&1 &
set -euo pipefail

MODEL_PATH=${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}
MAX_MODEL_LEN=${MAX_MODEL_LEN:-auto}
VENV=${VENV:-/data/venv}

export VLLM_USE_RUST_FRONTEND=1
exec "$VENV/bin/vllm" serve "$MODEL_PATH" \
  --trust-remote-code \
  --enable-prefix-caching \
  --tensor-parallel-size 1 \
  --max-model-len "$MAX_MODEL_LEN" \
  --kv-cache-dtype nvfp4 \
  --attention-config.indexer_kv_dtype fp8 \
  --enable-auto-tool-choice \
  --tool-call-parser qwen4 \
  --reasoning-parser qwen4 \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}'
