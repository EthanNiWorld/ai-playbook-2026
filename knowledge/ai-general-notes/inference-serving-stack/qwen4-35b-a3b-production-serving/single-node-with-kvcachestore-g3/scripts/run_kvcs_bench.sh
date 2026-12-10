#!/usr/bin/env bash
# Workloads W1 (random cold requests) and W2 (repeated long prefixes) for the
# arm that is running on port 8000. Each round records the bench JSON, the
# prefix-cache counter delta, the vLLM log window and the storage-side totals.
# Usage: ARM=kvcs bash run_kvcs_bench.sh [w1|w2|all]
set -uo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=../deployment/lib.sh
source "$SCRIPT_DIR/../deployment/lib.sh"

ARM=${ARM:?set ARM=baseline|host|kvcs}
NAME=$(container_name "$ARM")
[ "$(docker inspect -f '{{.State.Running}}' "$NAME" 2>/dev/null)" = "true" ] \
  || { echo "container $NAME is not running; run deployment/deploy_vllm_arm.sh" >&2; exit 1; }
OUT="$BENCH_ROOT/$ARM"
mkdir -p "$OUT"
WHAT=${1:-all}

# W2 working set: 128 prefixes x 128K tokens = about 16.8M tokens, roughly twice
# the GPU pool plus the DRAM tier. Scale NUM_PREFIXES with the free disk space.
# Flag names of the bench client in vllm/vllm-openai:qwen4; other builds name them differently.
PREFIX_DATASET=${PREFIX_DATASET:-prefix_repetition}
NUM_PREFIXES=${NUM_PREFIXES:-128}
PREFIX_LEN=${PREFIX_LEN:-131072}
SUFFIX_LEN=${SUFFIX_LEN:-256}          # per-request tail, so no two requests are identical
OUTPUT_LEN=${OUTPUT_LEN:-64}
NUM_PROMPTS=${NUM_PROMPTS:-256}       # requests per prefix = NUM_PROMPTS / NUM_PREFIXES
W2_MAX_CONCURRENCY=${W2_MAX_CONCURRENCY:-8}

round() { # tag bench args...
  local tag=$1; shift
  local before start end rc=0
  read -r before <<< "$(cache_counters)"
  start=$(utc_now)
  vllm_bench --model "$MODEL_PATH" \
    --percentile-metrics ttft,tpot,itl,e2el --metric-percentiles 50,90,95,99 \
    --save-result --result-dir "$OUT" --result-filename "${tag}.json" \
    "$@" > "$OUT/${tag}.log" 2>&1 || rc=$?
  end=$(utc_now)
  echo "bench exit code: $rc" >> "$OUT/${tag}.log"
  cache_delta "$before" "$OUT/${tag}.cache"
  vllm_log_window "$ARM" "$start" "$end" "$OUT/${tag}.vllm.log"
  efc_snapshot "$OUT/${tag}.efc-metrics.txt"
  python3 "$SCRIPT_DIR/parse_kvcs_log.py" "$OUT/${tag}.vllm.log" --block-size "$BLOCK_SIZE" \
    > "$OUT/${tag}.ext.json"
  tail -3 "$OUT/${tag}.log"
  cat "$OUT/${tag}.cache" "$OUT/${tag}.ext.json"
}

if [ "$WHAT" = "w1" ] || [ "$WHAT" = "all" ]; then
  # Warm-up, excluded from the results, as in single-node/scripts/run_baseline_bench.sh.
  vllm_bench --model "$MODEL_PATH" --dataset-name random \
    --random-input-len 2048 --random-output-len 128 \
    --num-prompts 16 --max-concurrency 4 --seed 7 --ignore-eos > /tmp/kvcs-warmup.log 2>&1
  # Same loads and seeds as the single-node steady-state table; distinct seeds
  # per round keep the random workload cold, so 0% hit rate is the expectation
  # and the round measures the write overhead on misses.
  round w1-singlestream-i128-o512 --dataset-name random --ignore-eos \
    --random-input-len 128 --random-output-len 512 --num-prompts 8 --max-concurrency 1 --seed 42
  for c in 1 4 8 16 32; do
    np=$((c * 8)); [ "$np" -lt 64 ] && np=64
    round "w1-8k-o128-c${c}" --dataset-name random --ignore-eos \
      --random-input-len 8192 --random-output-len 128 --num-prompts "$np" --max-concurrency "$c" --seed $((100 + c))
  done
  round w1-32k-o128-c4 --dataset-name random --ignore-eos \
    --random-input-len 32768 --random-output-len 128 --num-prompts 32 --max-concurrency 4 --seed 204
  round w1-32k-o128-c8 --dataset-name random --ignore-eos \
    --random-input-len 32768 --random-output-len 128 --num-prompts 64 --max-concurrency 8 --seed 208
fi

if [ "$WHAT" = "w2" ] || [ "$WHAT" = "all" ]; then
  # Pass 1 fills the tiers, pass 2 replays the same requests. The two passes
  # are reported separately and never averaged. Pass 1 is proven cold by its
  # own record: loaded_blocks in w2-pass1.ext.json must be 0 (or null).
  for pass in 1 2; do
    round "w2-pass${pass}" --dataset-name "$PREFIX_DATASET" --ignore-eos \
      --prefix-repetition-num-prefixes "$NUM_PREFIXES" \
      --prefix-repetition-prefix-len "$PREFIX_LEN" --prefix-repetition-suffix-len "$SUFFIX_LEN" \
      --prefix-repetition-output-len "$OUTPUT_LEN" --num-prompts "$NUM_PROMPTS" \
      --max-concurrency "$W2_MAX_CONCURRENCY" --seed 300 --save-detailed
  done
fi

python3 "$SCRIPT_DIR/summarize_arms.py" "$BENCH_ROOT"
