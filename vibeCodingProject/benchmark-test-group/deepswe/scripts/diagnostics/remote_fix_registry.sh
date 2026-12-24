set -euo pipefail
cd /opt/deepswe
MIRROR=docker.m.daocloud.io/library/ubuntu:24.04
docker pull "$MIRROR"
.venv/bin/python - <<'PY'
from pathlib import Path
import pier.environments.agent_setup as module
path = Path(module.__file__)
text = path.read_text()
original = '"FROM ubuntu:24.04"'
replacement = '"FROM docker.m.daocloud.io/library/ubuntu:24.04"'
if original in text:
    assert text.count(original) == 1
    path.write_text(text.replace(original, replacement))
assert replacement in path.read_text()
print("PIER_PROXY_MIRROR_OK")
PY
touch PIER_PROXY_MIRROR_OK
