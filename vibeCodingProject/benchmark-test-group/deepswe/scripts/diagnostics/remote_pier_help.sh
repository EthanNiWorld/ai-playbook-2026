set -euo pipefail
F=/opt/deepswe/.venv/lib/python3.14/site-packages/pier/job.py
sed -n '205,360p' "$F"
