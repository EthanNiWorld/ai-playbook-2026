#!/usr/bin/env bash
# Direct multi-connection model download with resume and liveness timeouts.
set -euo pipefail
MODEL_DIR=${MODEL_DIR:-/data/models/Qwen4-35B-A3B-FP8}
BASE_URL=${BASE_URL:-https://modelscope.cn/models/Qwen/Qwen4-35B-A3B-FP8/resolve/master}
LIST=${LIST:-/root/model_files.txt}
PARALLEL=${PARALLEL:-12}
mkdir -p "$MODEL_DIR"
export MODEL_DIR BASE_URL

download_one() {
  f=$1
  url="$BASE_URL/$f"
  out="$MODEL_DIR/$f"
  mkdir -p "$(dirname "$out")"
  remote=$(curl -sIL --max-time 20 "$url" | awk 'tolower($1)=="content-length:" {n=$2} END {gsub("\\r", "", n); print int(n)}')
  if [ -z "$remote" ] || [ "$remote" -le 0 ]; then
    remote=$(curl -sL --max-time 20 --range 0-0 -D - -o /dev/null "$url" | awk 'tolower($1)=="content-range:" {gsub("\\r", "", $2); split($2,a,"/"); n=a[2]} END {print int(n)}')
  fi
  local_size=0
  [ -f "$out" ] && local_size=$(stat -c%s "$out")
  if [ -n "$remote" ] && [ "$remote" -gt 0 ] && [ "$local_size" = "$remote" ]; then
    echo "SKIP $f"
    return 0
  fi
  for attempt in 1 2 3 4 5; do
    if curl -L --fail --connect-timeout 10 --speed-time 30 --speed-limit 10240 \
      --retry 2 -C - -o "$out" "$url"; then
      echo "DONE $f"
      return 0
    fi
    sleep 3
  done
  for fallback in \
    https://huggingface.co/Qwen/Qwen4-35B-A3B-FP8/resolve/main \
    https://hf-mirror.com/Qwen/Qwen4-35B-A3B-FP8/resolve/main; do
    url="$fallback/$f"
    for attempt in 1 2 3; do
      if curl -L --fail --connect-timeout 10 --speed-time 30 --speed-limit 10240 \
        --retry 2 -C - -o "$out" "$url"; then
        echo "DONE_FALLBACK $f"
        return 0
      fi
      sleep 3
    done
  done
  echo "FAILED $f" >&2
  return 1
}
export -f download_one

grep -v -E '^\s*$|^#' "$LIST" | xargs -P "$PARALLEL" -I{} bash -c 'download_one "$@"' _ {}
if [ "${PARTIAL:-0}" != 1 ]; then
  test -f "$MODEL_DIR/config.json"
  test -f "$MODEL_DIR/model.safetensors.index.json"
  count=$(find "$MODEL_DIR" -maxdepth 1 -name 'model-*.safetensors' | wc -l)
  [ "$count" -eq 33 ]
  touch "$MODEL_DIR/.download_complete"
fi
du -sh "$MODEL_DIR"
