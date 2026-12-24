set -euo pipefail
C=$(docker ps --format '{{.Names}}' | grep -- '-main-1' | head -n 1)
if [ -z "$C" ]; then echo NO_CONTAINER; exit 0; fi
docker exec -i "$C" python3 - <<'PY'
import json, os
p="/logs/agent/mini-swe-agent.trajectory.json"
if not os.path.exists(p):
    print("no_trajectory"); raise SystemExit(0)
data=json.load(open(p))
msgs=data.get("messages") or []
prompt=completion=reasoning=0
steps=0
last=""
for m in msgs:
    extra=m.get("extra") or {}
    resp=extra.get("response") or {}
    usage=resp.get("usage") or m.get("usage") or {}
    if usage:
        steps += 1
        prompt += usage.get("prompt_tokens") or 0
        completion += usage.get("completion_tokens") or 0
        reasoning += (usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
    actions=extra.get("actions") or []
    for a in actions:
        last = (a.get("command") or "")[:160]
print(f"entries={len(msgs)} model_steps={steps} prompt={prompt} completion={completion} reasoning={reasoning}")
print("last_cmd=" + last.replace("\n", " "))
PY
