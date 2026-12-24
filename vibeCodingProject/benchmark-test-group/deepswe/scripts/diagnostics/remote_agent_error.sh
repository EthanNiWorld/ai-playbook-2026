set -euo pipefail
cd /opt/deepswe
TRIAL=$(ls -d results/runs/qwen4-max-deepswe-v1.1-smoke-v5/tomlkit-* | head -n 1)
echo "=== trial tree ==="
find "$TRIAL" -maxdepth 3 -printf '%P %y %s\n' | head -n 60
echo "=== exception size ==="
wc -c "$TRIAL/exception.txt"
echo "=== exception head 1200 ==="
head -c 1200 "$TRIAL/exception.txt" || true
echo
echo "=== exception grep Traceback ==="
grep -n "Traceback\|Error\|Exception\|error:" "$TRIAL/exception.txt" | head -n 40 || true
echo "=== agent dir files ==="
for f in "$TRIAL"/agent/*; do
  [ -f "$f" ] || continue
  echo "--- $f ($(stat -c %s "$f")) ---"
  tail -c 3000 "$f"
  echo
done
echo "=== config.json keys ==="
.venv/bin/python - "$TRIAL/config.json" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
def walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if any(s in k.lower() for s in ("key", "token", "secret")):
                print(f"{prefix}{k}=<redacted len={len(str(v))}>")
            elif isinstance(v, (dict, list)):
                walk(v, prefix + k + ".")
            else:
                print(f"{prefix}{k}={v}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, str) and len(item) > 200:
                print(f"{prefix}[{i}]=<str len={len(item)}>")
            else:
                walk(item, prefix + f"[{i}].")
walk(data)
PY
