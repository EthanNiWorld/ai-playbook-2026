set -euo pipefail
C=$(docker ps --format '{{.Names}}' | grep -- '-main-1' | head -n 1)
echo "container=$C"
docker exec "$C" bash -lc '
ls -la /logs/agent/ 2>/dev/null || true
echo "=== trajectory tail summary ==="
python3 - <<PY
import json, os
p="/logs/agent/mini-swe-agent.trajectory.json"
if os.path.exists(p):
    data=json.load(open(p))
    traj=data.get("trajectory") or data.get("messages") or []
    print("entries", len(traj))
    print("keys", list(data.keys())[:10])
else:
    print("trajectory not yet written")
PY
echo "=== agent log size/tail ==="
f=/logs/agent/mini-swe-agent.txt
if [ -f "$f" ]; then wc -c "$f"; tail -c 600 "$f"; fi
' || true
