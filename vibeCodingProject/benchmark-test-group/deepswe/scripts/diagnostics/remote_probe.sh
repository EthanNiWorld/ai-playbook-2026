set -euo pipefail
cd /opt/deepswe
printf 'bootstrap_ok=%s\n' "$(test -f BOOTSTRAP_OK && echo true || echo false)"
printf 'venv_python=%s\n' "$(test -x .venv/bin/python && echo true || echo false)"
printf 'dataset_repo=%s\n' "$(test -d deep-swe/.git && echo true || echo false)"
if docker info >/dev/null 2>&1; then echo docker=true; else echo docker=false; fi
ps -eo comm= | grep -E '^(apt|apt-get|dpkg|uv|pip|git|curl)$' | sort | uniq -c || true
ps -eo comm=,etimes= | grep -E '^(uv|pip|git|curl) ' || true
du -sh /root/.local/share/uv 2>/dev/null || true
