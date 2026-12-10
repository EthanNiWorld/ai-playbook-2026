#!/usr/bin/env bash
# AgentX replay of the full public dataset at one concurrency, with a host
# memory tier smaller than the default 44 GiB, so that the working set
# overflows to KVCacheStore. Runs the kvcs arm first on an emptied G3 data
# directory, then the host arm without KVCacheStore. A sampler records the
# data disk every second.
# Usage: HOST_TIER_GIB=16 TAG=c16-16gib CONC=16 bash run_small_tier_suite.sh
# Results: /data/kvcs-bench/<TAG>/<arm>.summary.json, suite.log, disk.csv
# This is the form of the temporary script that produced README section 5.10;
# the path handling was changed for the repository and not re-run as is.
set -uo pipefail
S=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
D=$(cd -- "$S/../deployment" && pwd)      # install, image build and arm deployment
A=$(cd -- "$S/../../agentx" && pwd)
# Set before lib.sh: the library defines ARMS with all three arms.
TAG=${TAG:-small-tier}
CONC=${CONC:-16}
HOST_TIER_GIB=${HOST_TIER_GIB:-16}
# shellcheck source=../deployment/lib.sh
source "$D/lib.sh"
ROOT=$BENCH_ROOT/$TAG
LOG=$ROOT/suite.log
export AGENTX_BIN=${AGENTX_BIN:-/data/qwen4-agentx-env/bin/agentx}
# The full public dataset, not the long-session subset.
unset DATASET_FILE
cd "$S"
mkdir -p "$ROOT"
if [ -f "$ROOT/suite.pid" ] && kill -0 "$(cat "$ROOT/suite.pid")" 2>/dev/null; then
  echo "already running (pid $(cat "$ROOT/suite.pid"))"; exit 1
fi
echo $$ > "$ROOT/suite.pid"

clean_before() {
  local a i used
  for a in host kvcs baseline; do docker rm -f "$(container_name "$a")" >/dev/null 2>&1; done
  used=unknown
  for i in $(seq 1 30); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "$used" -lt 2000 ] && break
    sleep 2
  done
  clean_offload_shm
  echo "clean check: GPU memory used ${used} MiB, offload buffers left $(find /dev/shm -maxdepth 1 -name 'vllm_offload_*' | wc -l)"
}

python3 "$S/disk_sampler.py" "$ROOT/disk.csv" &
SAMPLER=$!
echo "START $(utc_now) HOST_TIER_GIB=$HOST_TIER_GIB CONC=$CONC" >> "$LOG"
for arm in kvcs host; do
  clean_before >> "$LOG" 2>&1
  if [ "$arm" = kvcs ]; then
    CONFIRM_FS_DIR="$KVCS_ROOT/fs0" bash "$D/reset_g3_data.sh" > "$ROOT/reset_g3.log" 2>&1 \
      || { echo "G3 RESET FAILED" >> "$LOG"; continue; }
    echo "G3 data directory emptied" >> "$LOG"
  fi
  CACHE_EPOCH="ab-$TAG-$(date -u +%Y%m%d%H%M%S)" ARM=$arm bash "$D/deploy_vllm_arm.sh" \
    > "$ROOT/deploy_$arm.log" 2>&1 || { echo "DEPLOY FAILED $arm $(utc_now)" >> "$LOG"; continue; }
  echo "DEPLOYED $arm $(utc_now) host_tier_gib=$(sed -n 's/^host_tier_gib: //p' "$BENCH_ROOT/$arm/deploy.txt")" >> "$LOG"
  OBS_ROLE=single bash "$A/run_agentx.sh" "g3ab-$arm-$TAG" "$CONC" 900 > "$ROOT/agentx_$arm.log" 2>&1 \
    || echo "AGENTX FAILED $arm $(utc_now)" >> "$LOG"
  echo "AGENTX FINISHED $arm $(utc_now)" >> "$LOG"
  docker logs "$(container_name "$arm")" > "$ROOT/$arm.vllm.log" 2>&1
  python3 "$A/summarize_agentx.py" "/data/agentx-runs/g3ab-$arm-$TAG/aiperf_artifacts" \
    > "$ROOT/$arm.summary.json" 2>"$ROOT/summary_$arm.err" || echo "SUMMARY FAILED $arm" >> "$LOG"
  python3 "$S/parse_kvcs_log.py" "$ROOT/$arm.vllm.log" --block-size "$BLOCK_SIZE" \
    > "$ROOT/$arm.ext.json" 2>/dev/null || echo "EXT PARSE FAILED $arm" >> "$LOG"
  echo "DONE $arm $(utc_now)" >> "$LOG"
done
kill "$SAMPLER" 2>/dev/null
rm -f "$ROOT/suite.pid"
echo "SUITE_DONE $(utc_now)" >> "$LOG"
