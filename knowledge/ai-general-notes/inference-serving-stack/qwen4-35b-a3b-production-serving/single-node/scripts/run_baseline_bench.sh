#!/usr/bin/env bash
# Baseline TTFT/TPS benchmark against the single-GPU TP1 Qwen4 service on 127.0.0.1:8000.
# Runs inside the host, invokes `vllm bench serve` in the serving container.
set -euo pipefail

MODEL_PATH=${MODEL_PATH:-/data/models/Qwen4-35B-A3B-FP8}
NAME=${NAME:-qwen4-tp1}
VLLM_BIN=${VLLM_BIN:-/data/venv/bin/vllm}
OUT=${OUT:-/data/benchmark-results/qwen4-steady}
mkdir -p "$OUT"

echo "waiting for service health..."
for i in $(seq 1 180); do
  if curl -sf http://127.0.0.1:8000/health >/dev/null; then echo "healthy after ${i}0s"; break; fi
  sleep 10
  if [ "$i" = "180" ]; then echo "service not healthy"; tail -80 /data/logs/vllm-serve.log; exit 1; fi
done

cache_counters() {
  curl -s http://127.0.0.1:8000/metrics | awk '
    $1 ~ /^vllm:prefix_cache_hits_total/ {h=$2}
    $1 ~ /^vllm:prefix_cache_queries_total/ {q=$2}
    END {print int(h), int(q)}'
}

echo "warm-up (excluded from results)..."
$VLLM_BIN bench serve \
  --model "$MODEL_PATH" --dataset-name random \
  --random-input-len 2048 --random-output-len 128 \
  --num-prompts 16 --max-concurrency 4 --seed 7 --ignore-eos \
  > /tmp/qwen4-warmup.log 2>&1

bench() { # tag input output prompts concurrency seed
  local tag=$1 il=$2 ol=$3 np=$4 cc=$5 seed=$6
  local h0 q0 h1 q1
  read -r h0 q0 <<< "$(cache_counters)"
  echo "=== $tag input=$il output=$ol prompts=$np concurrency=$cc seed=$seed"
  $VLLM_BIN bench serve \
    --model "$MODEL_PATH" \
    --dataset-name random \
    --random-input-len "$il" --random-output-len "$ol" \
    --num-prompts "$np" --max-concurrency "$cc" --seed "$seed" \
    --ignore-eos \
    --percentile-metrics ttft,tpot,itl,e2el \
    --metric-percentiles 50,90,95,99 \
    --save-result --result-dir "$OUT" --result-filename "${tag}.json" \
    > "$OUT/${tag}.log" 2>&1
  tail -30 "$OUT/${tag}.log"
  read -r h1 q1 <<< "$(cache_counters)"
  echo "$((h1 - h0)) $((q1 - q0))" > "$OUT/${tag}.cache"
}

# single-stream TPS / TTFT
bench singlestream-i128-o512 128 512 8 1 42

# 8K-input concurrency sweep (each round uses a distinct seed to avoid prefix-cache reuse)
for c in 1 4 8 16 32; do
  np=$((c * 8)); if [ "$np" -lt 64 ]; then np=64; fi
  bench "sweep-8k-o128-c${c}" 8192 128 "$np" "$c" $((100 + c))
done

# long-input spot check
bench long-32k-o128-c4 32768 128 32 4 204
bench long-32k-o128-c8 32768 128 64 8 208

echo "BENCH_DONE"
ls -l "$OUT"
