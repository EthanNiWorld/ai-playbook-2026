#!/usr/bin/env bash
# After this node's `fetch` ends, serve its files to the peers and merge the pieces they own,
# so that every node ends with the complete model and its own `.download_complete`.
# Run under nohup on each node:
#   finish_model.sh <node index> <model dir> <work dir> <peer url 0>,<peer url 1>[,...]
# Peer URLs must be in node-index order; the work dir holds m.json and plan_<i>.json.
set -euo pipefail

IDX=${1:?node index}; MODEL=${2:?model dir}; WORK=${3:?work dir}; PEERS=${4:?comma separated peer urls}
STATUS="$WORK/merge.status"

until ! pgrep -f "download_model.py fetch" >/dev/null; do sleep 15; done
if [ "$(grep -c '^FAILED' "$WORK/fetch.log")" != 0 ]; then
  echo "FAILED: fetch left $(grep -c '^FAILED' "$WORK/fetch.log") failed items" > "$STATUS"; exit 1
fi

IP=$(hostname -I | cut -d" " -f1)
pkill -f "download_model.py serve --dir $MODEL" 2>/dev/null || true
nohup python3 /root/download_model.py serve --dir "$MODEL" --bind "$IP" > "$WORK/serve.log" 2>&1 < /dev/null &
sleep 2

# A peer that is still downloading has no server yet; wait for every peer before merging.
IFS=',' read -ra URLS <<< "$PEERS"
for u in "${URLS[@]}"; do
  for _ in $(seq 240); do
    curl -sf -o /dev/null --max-time 5 "$u/" && break
    sleep 15
  done
  curl -sf -o /dev/null --max-time 5 "$u/" || { echo "FAILED: peer $u never started serving" > "$STATUS"; exit 1; }
done

cd "$WORK"
echo "RUNNING" > "$STATUS"
if python3 /root/download_model.py merge --plan "plan_$IDX.json" --manifest m.json --dir "$MODEL" \
     --peers "$PEERS" > "$WORK/merge.log" 2>&1; then
  echo "DONE $(tail -1 "$WORK/merge.log")" > "$STATUS"
else
  echo "FAILED: $(tail -3 "$WORK/merge.log" | tr '\n' ' ')" > "$STATUS"; exit 1
fi
