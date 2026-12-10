#!/usr/bin/env bash
# Prove that a prefix survives an engine restart through the storage tier.
# 1. Send one long prompt (cold GPU cache) and wait until the blocks are stored.
# 2. Send it again: the GPU cache answers (control).
# 3. Restart the engine and send it a third time: the GPU cache is empty.
#      kvcs arm  -> blocks are loaded from KVCacheStore, cached_tokens > 0
#      host arm  -> cached_tokens is 0; the DRAM tier died with the process
#      baseline  -> cached_tokens is 0
# Usage: ARM=kvcs bash restart_hit_check.sh
set -uo pipefail
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=../deployment/lib.sh
source "$SCRIPT_DIR/../deployment/lib.sh"

ARM=${ARM:?set ARM=baseline|host|kvcs}
NAME=$(container_name "$ARM")
OUT="$BENCH_ROOT/$ARM"
PROMPT_TOKENS=${PROMPT_TOKENS:-8192}
mkdir -p "$OUT"

send() { # label
  python3 - "$MODEL_PATH" "$PROMPT_TOKENS" <<'PY' > "$OUT/restart-$1.request.json"
import json, sys
# Deterministic filler: numbered lines of fixed words, long enough to exceed
# the storage prefetch threshold by two orders of magnitude.
line = "cache systems keep computed key and value tensors so that later requests skip the same work "
print(json.dumps({"model": sys.argv[1],
                  "prompt": "\n".join(f"{i:05d} {line}" for i in range(int(sys.argv[2]) // 24)),
                  "temperature": 0, "max_tokens": 8}))
PY
  curl -sf http://127.0.0.1:$PORT/v1/completions -H "Content-Type: application/json" \
    -d @"$OUT/restart-$1.request.json" > "$OUT/restart-$1.response.json" \
    || { echo "request $1 failed" >&2; exit 1; }
  python3 - "$OUT/restart-$1.response.json" "$1" <<'PY'
import json, sys
u = json.load(open(sys.argv[1]))["usage"]
print(sys.argv[2], "prompt_tokens", u["prompt_tokens"],
      "cached_tokens", (u.get("prompt_tokens_details") or {}).get("cached_tokens"))
PY
}

send cold
if arm_has_secondary "$ARM"; then
  for i in $(seq 1 60); do
    docker logs "$NAME" 2>&1 | grep -q "KvcsSecondaryTierManager.*stored" && break
    sleep 5
  done
  docker logs "$NAME" 2>&1 | grep -F "[KvcsSecondaryTierManager]" | tail -3
fi
send same-process
restart_at=$(utc_now)
restart_arm "$ARM"
send after-restart
docker logs --since "$restart_at" "$NAME" 2>&1 | grep -F "[KvcsSecondaryTierManager]" | tail -5 || true
