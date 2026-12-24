set -euo pipefail
python3 - <<'PY'
import json
import socket
import time
import urllib.request
host, port = "172.17.0.1", 18081
result = {"host_bridge": host, "port": port}
try:
    connection = socket.create_connection((host, port), timeout=3)
    connection.close()
    result["listening"] = True
except OSError as exc:
    result.update(listening=False, error_type=type(exc).__name__)
    print(json.dumps(result))
    raise SystemExit(0)
try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": f"http://{host}:{port}"}))
    started = time.monotonic()
    response = opener.open("http://deb.debian.org/debian/dists/bookworm/Release", timeout=15)
    payload = response.read(1024)
    result.update(http_status=response.status, first_bytes=len(payload), wall_s=round(time.monotonic() - started, 3))
except Exception as exc:
    result.update(proxy_test=False, error_type=type(exc).__name__)
else:
    result["proxy_test"] = True
print(json.dumps(result))
PY
