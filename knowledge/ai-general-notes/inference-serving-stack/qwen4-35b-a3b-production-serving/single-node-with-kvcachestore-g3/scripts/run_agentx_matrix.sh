#!/usr/bin/env bash
# Real Agent traces (AgentX, 900 s profiling, same settings as the single-node
# table) for each arm and concurrency. Every run starts a new container and a
# new CACHE_EPOCH, so an earlier run cannot serve hits to a later one.
# Usage: ARMS="baseline kvcs" CONCS="8 16 32" bash run_agentx_matrix.sh
set -euo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
D=$(cd -- "$SCRIPT_DIR/../deployment" && pwd)   # arm deployment
# shellcheck source=../deployment/lib.sh
source "$D/lib.sh"
AGENTX_DIR=$(cd -- "$SCRIPT_DIR/../../agentx" && pwd)

ARMS=${ARMS:?set ARMS, for example "baseline host kvcs"}
CONCS=${CONCS:?set CONCS, for example "8 16 32"}
MIN_FREE_GB=${MIN_FREE_GB:-150}
# run_agentx.sh defaults to the single-node environment; a node restored from
# the PD image keeps AgentX in a different one.
if [ -z "${AGENTX_BIN:-}" ] && [ ! -x /data/qwen4-env/bin/agentx ] && [ -x /data/qwen4-agentx-env/bin/agentx ]; then
  export AGENTX_BIN=/data/qwen4-agentx-env/bin/agentx
fi

for arm in $ARMS; do
  for c in $CONCS; do
    run="agentx-c${c}"
    free_gb=$(df -BG --output=avail /data | tail -1 | tr -dc '0-9')
    [ "$free_gb" -ge "$MIN_FREE_GB" ] || {
      echo "only ${free_gb}G free on /data; reclaim space with deployment/reset_g3_data.sh before $arm c$c" >&2; exit 1; }
    echo "=== $arm c$c: ${free_gb}G free on /data"
    CACHE_EPOCH="$run-$(date -u +%Y%m%d%H%M%S)" ARM="$arm" bash "$D/deploy_vllm_arm.sh"
    OBS_ROLE=single bash "$AGENTX_DIR/run_agentx.sh" "$arm-$run" "$c"
    python3 "$AGENTX_DIR/summarize_agentx.py" "/data/agentx-runs/$arm-$run/aiperf_artifacts" \
      > "$BENCH_ROOT/$arm/$run.summary.json"
    cp "$BENCH_ROOT/$arm/$run.summary.json" "/data/agentx-runs/$arm-$run/summary.json"
    docker logs --since "$(sed -n 's/^started_utc: //p' "$BENCH_ROOT/$arm/deploy.txt")" \
      "$(container_name "$arm")" > "$BENCH_ROOT/$arm/$run.vllm.log" 2>&1
    python3 "$SCRIPT_DIR/parse_kvcs_log.py" "$BENCH_ROOT/$arm/$run.vllm.log" --block-size "$BLOCK_SIZE" \
      > "$BENCH_ROOT/$arm/$run.ext.json"
  done
done

python3 "$SCRIPT_DIR/summarize_arms.py" "$BENCH_ROOT"
