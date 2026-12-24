set -euo pipefail
cd /opt/deepswe
.venv/bin/python - <<'PY'
import re
from pathlib import Path
from dotenv import dotenv_values
secret = dotenv_values(".env").get("DASHSCOPE_API_KEY_CN_TEST") or ""
paths = [Path("results/runner/qwen4-max-deepswe-v1.1-smoke-v5.log")]
paths.extend(Path("results/runs/qwen4-max-deepswe-v1.1-smoke-v5").glob("*/trial.log"))
for path in paths:
    text = path.read_text(errors="replace")[-5000:]
    text = text.replace(secret, "****")
    text = re.sub(r"(?:llm|ws)-[A-Za-z0-9-]+\.[a-z-]+-[0-9]\.maas\.aliyuncs\.com", "<workspace-endpoint>", text)
    print(f"--- {path.name} ---")
    print(text)
PY
