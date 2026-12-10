#!/usr/bin/env bash
# Replay SemiAnalysis real Claude Code traces with AgentX against a local OpenAI-compatible server.
# Usage: bash run_agentx.sh RUN_NAME CONCURRENCY [DURATION_S] [CAP0]
#   DURATION_S < 900, CAP0=1 or DATASET_FILE marks the run unsafe/submission_invalid;
#   use those only for probes and internal comparisons.
#   DATASET_FILE=<file> replays a filtered trace file instead of the public dataset
#   (see filter_long_traces.py).
set -euo pipefail

NAME=${1:?run name}
CONC=${2:?concurrency}
DUR=${3:-900}
CAP0=${4:-0}
MODEL=${MODEL:-/data/models/Qwen4-35B-A3B-FP8}
URL=${URL:-http://127.0.0.1:8000}
ROOT=${ROOT:-/data/agentx-runs}
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
OBSERVE=${OBSERVE:-1}
OBS_ROLE=${OBS_ROLE:-single}
# AgentX 1.0.14 requires Python >=3.11,<3.14; keep this separate from
# Miniconda's default interpreter, which may be 3.14.
AGENTX_BIN=${AGENTX_BIN:-/data/qwen4-env/bin/agentx}
OUT=$ROOT/$NAME
mkdir -p "$OUT"
OBS_PID=""
OBS_ARGS=()
for pair in ${OBS_METRICS:-local=${METRICS_URL:-$URL/metrics}}; do
  OBS_ARGS+=(--metrics-url "$pair")
done
for pair in ${OBS_DCGM:-}; do OBS_ARGS+=(--dcgm-url "$pair"); done
if [ "${OBS_REQUIRE_DCGM:-0}" = "1" ]; then OBS_ARGS+=(--require-dcgm); fi
if [ "$OBSERVE" = "1" ]; then
  python3 "$SCRIPT_DIR/collect_observability.py" --role "$OBS_ROLE" \
    --output "$OUT/observability-$OBS_ROLE" "${OBS_ARGS[@]}" \
    > "$OUT/observability-$OBS_ROLE.log" 2>&1 &
  OBS_PID=$!
fi
cleanup() {
  if [ -n "$OBS_PID" ] && kill -0 "$OBS_PID" 2>/dev/null; then
    kill -TERM "$OBS_PID" 2>/dev/null || true
    wait "$OBS_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

EXTRA=""
if [ -n "${DATASET_FILE:-}" ]; then
  DATASET_ARGS=(--custom-dataset-type weka-trace --input-file "$DATASET_FILE")
else
  DATASET_ARGS=(--public-dataset semianalysis_cc_traces_weka_062126)
fi
# Filter unsupported traces before replay. Auto-truncation would silently
# change the workload and must not be counted as a successful full request.
# Set MAX_CONTEXT to the measured server capacity minus output headroom.
if [ "${MAX_CONTEXT:-0}" -gt 0 ]; then EXTRA="$EXTRA --max-context-length $MAX_CONTEXT"; fi
# A filtered trace file is not the pinned public corpus, so the agentx scenario
# refuses it without --unsafe-override (which stamps submission_valid=false).
if [ "$DUR" -lt 900 ] || [ "$CAP0" = "1" ] || [ -n "${DATASET_FILE:-}" ]; then EXTRA="--unsafe-override $EXTRA"; fi
if [ "$CAP0" = "1" ]; then EXTRA="$EXTRA --inter-turn-delay-cap-seconds 0"; fi

export HF_HOME=/data/traces/hf
export HF_ENDPOINT=${HF_ENDPOINT:-https://hf-mirror.com}
export AIPERF_EXPERIMENTAL_FAST=0

cd "$OUT"
# shellcheck disable=2086
"$AGENTX_BIN" profile \
  --scenario agentx $EXTRA \
  --url "$URL" \
  --model "$MODEL" \
  --tokenizer "$MODEL" --tokenizer-trust-remote-code --use-server-token-count \
  "${DATASET_ARGS[@]}" \
  --session-header x-smg-routing-key \
  --concurrency "$CONC" \
  --warmup-requests-per-lane "${WARMUP_PER_LANE:-1}" \
  --benchmark-duration "$DUR" \
  --streaming \
  --server-metrics "${METRICS_URL:-$URL/metrics}" \
  --output-artifact-dir "$OUT/aiperf_artifacts"

cleanup
OBS_PID=""
