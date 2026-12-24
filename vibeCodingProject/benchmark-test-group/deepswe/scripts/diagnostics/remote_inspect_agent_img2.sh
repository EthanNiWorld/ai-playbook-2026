set -euo pipefail
IMG=tomlkit-toml-table-converters__tsgtv46-main:latest
docker run --rm --entrypoint bash "$IMG" -lc '
BASE=/root/.local/share/uv/tools/mini-swe-agent/lib/python3.12/site-packages/minisweagent
find "$BASE" -name "*.yaml" | head -n 20
echo "=== grep MSWEA in yaml/all ==="
grep -rn "MSWEA_API_KEY\|api_key" "$BASE" --include="*.yaml" --include="*.py" | grep -v "\.pyc" | head -n 30
echo "=== mini.yaml content ==="
for f in $(find "$BASE" -name "mini.yaml"); do echo "--- $f"; cat "$f"; done
echo "=== cli config resolution ==="
grep -rn "mini.yaml\|get_config_path\|builtin" "$BASE/config"* "$BASE/run" 2>/dev/null | grep -v "\.pyc" | head -n 30
echo "=== env config ==="
sed -n "1,80p" "$BASE/run/utilities/config.py"
'
