set -euo pipefail
IMG=tomlkit-toml-table-converters__tsgtv46-main:latest
docker run --rm --entrypoint bash "$IMG" -lc '
P=/root/.local/share/uv/tools/mini-swe-agent/lib/python3.12/site-packages/minisweagent/models/litellm_model.py
sed -n "1,130p" "$P"
echo "=== grep api_key ==="
grep -rn "MSWEA_API_KEY\|api_key\|OPENAI_API_KEY" /root/.local/share/uv/tools/mini-swe-agent/lib/python3.12/site-packages/minisweagent/ | grep -v ".pyc" | head -n 40
'
