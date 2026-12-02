"""探测 Token Plan 端点：模型列表中是否有 qwen4-max、单请求可用性、是否默认思考。"""
import json
import os
import re

import httpx
from dotenv import load_dotenv

_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
load_dotenv(_ENV_PATH)
BASE = (os.getenv("token-plan-url") or "").rstrip("/")
KEY = os.getenv("token-plan-api-key") or ""
_URL_RE = re.compile(r"https?://\S+")

r = httpx.get(f"{BASE}/models", headers={"Authorization": f"Bearer {KEY}"}, timeout=30)
try:
    ids = [m["id"] for m in r.json().get("data", [])]
    print(f"/models {r.status_code} 共 {len(ids)} 个；qwen 系: {[i for i in ids if 'qwen' in i]}")
except Exception:
    print(f"/models {r.status_code} {_URL_RE.sub('<url>', r.text[:300])}")

for model in ("qwen4-max", "qwen4-max-preview"):
    payload = {"model": model, "messages": [{"role": "user", "content": "用一句话介绍你自己。"}],
               "max_tokens": 200, "stream": True, "stream_options": {"include_usage": True},
               "enable_thinking": False}
    try:
        with httpx.stream("POST", f"{BASE}/chat/completions",
                          headers={"Authorization": f"Bearer {KEY}"}, json=payload, timeout=120) as resp:
            if resp.status_code != 200:
                print(f"[{model}] -> {resp.status_code} {_URL_RE.sub('<url>', resp.read().decode('utf-8', 'replace'))[:400]}")
                continue
            usage, text = None, ""
            for line in resp.iter_lines():
                if line.startswith("data:") and line[5:].strip() != "[DONE]":
                    try:
                        o = json.loads(line[5:])
                    except Exception:
                        continue
                    usage = o.get("usage") or usage
                    for ch in o.get("choices") or []:
                        text += (ch.get("delta") or {}).get("content") or ""
            print(f"[{model}] 200 text={text[:60]!r} usage={json.dumps(usage, ensure_ascii=False)}")
    except Exception as e:
        print(f"[{model}] 异常 {type(e).__name__}: {_URL_RE.sub('<url>', str(e))[:200]}")
