set -euo pipefail
cd /opt/deepswe
.venv/bin/python scripts/prefetch_images.py --workers "${PREFETCH_WORKERS:-6}"
