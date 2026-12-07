#!/usr/bin/env bash
set -euo pipefail

PREFILL_HOST=${PREFILL_HOST:?set PREFILL_HOST to the prefill node's private IP}
DECODE_HOST=${DECODE_HOST:?set DECODE_HOST to the decode node's private IP}
MODEL_PATH=${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}
ROUTER_BIN=${ROUTER_BIN:-/data/sglang-env/bin/sgl-router}

# session_aware is required for real multi-turn traffic: each conversation
# must return to the same PD pair so the previous turn's cache can be reused.
# A stateless round-robin proxy is not equivalent. AgentX supplies the key in
# x-smg-routing-key; removing that header or changing its semantics invalidates
# cache-hit comparisons. --no-tokenizer avoids loading another tokenizer here;
# P and D already own tokenization. The router model-id must exactly match the
# servers' served-model-name (the checkpoint path in this deployment).
# The default 300 s upstream timeout can cancel queued long-context requests.
# Keep the router bounds above the benchmark duration; waiting time still
# counts toward TTFT. These settings do not hide latency or repair transfers.
exec "$ROUTER_BIN" \
  --model-id "$MODEL_PATH" \
  --no-tokenizer \
  --worker-urls "http://${PREFILL_HOST}:8100" "http://${DECODE_HOST}:8200" \
  --policy session_aware \
  --session-id-header x-smg-routing-key \
  --request-timeout-secs ${REQUEST_TIMEOUT_SECS:-900} \
  --stream-idle-timeout-secs ${STREAM_IDLE_TIMEOUT_SECS:-900} \
  --stale-request-timeout-secs ${STALE_REQUEST_TIMEOUT_SECS:-1800} \
  --host 0.0.0.0 --port 8000
