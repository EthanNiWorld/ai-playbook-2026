#!/usr/bin/env bash
set -euo pipefail

# Non-PD control for the Mooncake 1P1D benchmark. Keep the image, model flags,
# cache reporting and context capacity identical so the comparison does not
# conflate a runtime upgrade with the value of disaggregation itself.
IMAGE="lmsysorg/sglang:qwen4"
MODEL="${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}"
PORT="${PORT:-8100}"
NAME="sglang-aggregated"

# The PD comparison deliberately omits MTP until hybrid-state parity passes.
# This control must do the same; otherwise decode speed would not be comparable.
exec docker run --name "$NAME" \
  --gpus all --network host --ipc host \
  -v /data:/data \
  "$IMAGE" \
  python3 -m sglang.launch_server \
  --model-path "$MODEL" --served-model-name "$MODEL" \
  --trust-remote-code --tp 1 \
  --qsa-indexer-dtype fp8_e4m3 \
  --linear-attn-prefill-backend flashinfer \
  --linear-attn-decode-backend flashinfer \
  --mamba-ssm-dtype bfloat16 \
  --reasoning-parser auto --tool-call-parser auto \
  --host 0.0.0.0 --port "$PORT" \
  --context-length 1048576 --mem-fraction-static 0.85 \
  --enable-cache-report
