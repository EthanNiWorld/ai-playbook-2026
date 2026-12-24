set -euo pipefail
F=/opt/deepswe/.venv/lib/python3.14/site-packages/pier/agents/installed/mini_swe_agent.py
sed -n '630,700p' "$F"
