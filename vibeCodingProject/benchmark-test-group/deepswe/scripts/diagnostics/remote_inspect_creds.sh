set -euo pipefail
F=/opt/deepswe/.venv/lib/python3.14/site-packages/pier/agents/installed/mini_swe_agent.py
sed -n '880,1010p' "$F"
echo "=== grep config_yaml / api_key in pier base ==="
grep -rn "config_yaml\|_extra_env\|env\[" "$F" | head -n 60
