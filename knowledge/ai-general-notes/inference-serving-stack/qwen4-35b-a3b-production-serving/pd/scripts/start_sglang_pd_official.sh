#!/usr/bin/env bash
set -euo pipefail

ROLE="${1:?usage: $0 prefill|decode}"
case "$ROLE" in
  prefill) PORT=8100 ;;
  decode) PORT=8200 ;;
  *) echo "ROLE must be prefill or decode" >&2; exit 2 ;;
esac

# Pin the official Qwen4 Day-0 image. Stock sglang==1.0.0 rejects
# --qsa-indexer-dtype fp8_e4m3 on SM120 and lacks the complete qwen4_moe
# config normalization; upgrading Transformers or aliasing the architecture
# is not a substitute for this image's matching model/runtime patches.
IMAGE="lmsysorg/sglang:qwen4"
MODEL="${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}"
NAME="sglang-pd-${ROLE}"

# MTP is intentionally omitted from the first PD validation. Speculative
# decoding adds another state-migration variable; enable it only after the
# non-speculative PD path passes output-parity and multi-turn tests.
#
# MOONCAKE_RDMA_HOST_ONLY=1 requests host-staged transfers. It does NOT
# guarantee that startup avoids GPU/DMA-BUF registration: on this image and
# driver combination, registration still needs the nvidia_peermem kernel
# module. Without it, startup fails with ret=-202 / Operation not supported.
# MOONCAKE_PROTOCOL=rdma requests RDMA instead of silently accepting TCP.
# Neither variable is proof of success: startup logs must say "Using RDMA
# transport" and name erdma_0, followed by an RDMA ready ACK on a real request.
#
# MC_TRANSFER_TIMEOUT is Mooncake's synchronous transfer wait. Its default
# 30 seconds is too short for the largest hybrid states in the real traces.
# Raising it avoids timing out valid transfers; it does not make RDMA faster
# or turn a failed transfer into a successful request.
# PD bootstrap and post-metadata waiting also default to 300 s. Keep both
# above the long-context benchmark window; queueing remains part of TTFT.
#
# /dev/infiniband, IPC_LOCK and unlimited memlock are required for RDMA
# device access and pinned host buffers. Host networking exposes the PD
# ports directly on the private/ERI interfaces; the -p mapping is redundant
# under host networking and is retained only to document loopback ports.
#
# --enable-cache-report only exposes cached-token accounting; it does NOT
# enable prefix caching. Keep it on when measuring cache hit rates.
# --disaggregation-ib-device selects the measured eRDMA device explicitly.
# The fixed 1M context and 0.85 memory fraction match the validated baseline.
# The served model name is the checkpoint path, so clients must send that
# same string in the request's "model" field (the router uses it as model-id).
# Fresh nodes can have the NVIDIA driver installed without this module loaded.
# Mooncake still registers DMA-BUF regions during startup even with host-staged
# transfers, so load the module before creating either PD container.
# KV_CACHE_DTYPE permits an explicit FP4 compatibility test instead of relying
# only on source inspection. Acceptance requires startup, the resolved dtype
# and capacity in the log, and a real request; auto currently selects BF16 in PD.
# Keep the official default while allowing an otherwise identical NIXL A/B.
# A backend is valid only after health, a real request and transport evidence.
modprobe nvidia_peermem
exec docker run --name "$NAME" \
  --gpus all --network host --ipc host \
  --device /dev/infiniband --cap-add IPC_LOCK \
  --ulimit memlock=-1:-1 \
  -e MOONCAKE_RDMA_HOST_ONLY=1 \
  -e MOONCAKE_PROTOCOL=rdma \
  -e MC_TRANSFER_TIMEOUT=${MC_TRANSFER_TIMEOUT:-180} \
  -e SGLANG_DISAGGREGATION_BOOTSTRAP_TIMEOUT=900 \
  -e SGLANG_DISAGGREGATION_WAITING_TIMEOUT=900 \
  -v /data:/data \
  -p "127.0.0.1:${PORT}:${PORT}" \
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
  --kv-cache-dtype ${KV_CACHE_DTYPE:-auto} \
  --enable-cache-report \
  --disaggregation-mode "$ROLE" \
  --disaggregation-transfer-backend ${TRANSFER_BACKEND:-mooncake} \
  --disaggregation-ib-device erdma_0
