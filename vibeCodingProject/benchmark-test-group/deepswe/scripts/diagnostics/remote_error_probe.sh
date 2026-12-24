set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY'
import json
import re
from pathlib import Path
from dotenv import dotenv_values
secret = dotenv_values(".env").get("DASHSCOPE_API_KEY_CN_TEST") or ""
root = Path("results/runs/qwen4-max-deepswe-v1.1-full-v3")
for path in sorted(root.glob("*/result.json")):
    data = json.loads(path.read_text())
    exc = data.get("exception_info")
    if not exc:
        continue
    message = exc.get("exception_message", "").replace(secret, "****")
    message = re.sub(r"(?:llm|ws)-[A-Za-z0-9-]+\.[a-z-]+-[0-9]\.maas\.aliyuncs\.com", "<workspace-endpoint>", message)
    print(json.dumps({"task": data.get("task_name"), "type": exc.get("exception_type"), "message_tail": message[-1800:]}, ensure_ascii=False))
    break
PY
