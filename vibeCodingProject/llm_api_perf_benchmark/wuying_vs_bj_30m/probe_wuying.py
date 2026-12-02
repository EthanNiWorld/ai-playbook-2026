"""探测 wuying 网关接入能力：模型列表、qwen4-max 流式可用性、usage 字段（cached_tokens）、鉴权方式。"""
import json
import os
import sys
import time

import httpx
from dotenv import load_dotenv

_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
load_dotenv(_ENV_PATH)

BASE = os.getenv("wy-API-Host", "").rstrip("/")
KEY = os.getenv("wy-API-Key", "")


def _mask(k: str) -> str:
    return f"{k[:6]}...{k[-4:]}({len(k)})" if k else "<empty>"


def try_models(headers, label):
    try:
        r = httpx.get(f"{BASE}/models", headers=headers, timeout=30)
        body = r.text[:1500]
        print(f"[{label}] GET /models -> {r.status_code}\n{body}\n")
        return r.status_code
    except Exception as e:
        print(f"[{label}] GET /models 异常: {type(e).__name__}: {e}\n")
        return None


def try_chat(headers, label, model):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "用一句话介绍你自己。"}],
        "max_tokens": 50,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    try:
        t0 = time.perf_counter()
        first = None
        usage = None
        texts = []
        with httpx.stream("POST", f"{BASE}/chat/completions", headers=headers,
                          json=payload, timeout=120) as r:
            print(f"[{label}] POST /chat/completions model={model} -> {r.status_code} "
                  f"ct={r.headers.get('content-type')}")
            if r.status_code != 200:
                print(r.read().decode("utf-8", "replace")[:1500])
                return
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    obj = json.loads(data)
                except Exception:
                    continue
                if obj.get("usage"):
                    usage = obj["usage"]
                for ch in obj.get("choices") or []:
                    d = ch.get("delta") or {}
                    if d.get("content"):
                        if first is None:
                            first = time.perf_counter()
                        texts.append(d["content"])
        print(f"  ttft={None if first is None else round(first - t0, 3)}s "
              f"total={time.perf_counter() - t0:.2f}s")
        print(f"  text={''.join(texts)[:200]!r}")
        print(f"  usage={json.dumps(usage, ensure_ascii=False)}\n")
    except Exception as e:
        print(f"[{label}] chat 异常: {type(e).__name__}: {e}\n")


if __name__ == "__main__":
    print(f"BASE={BASE}  KEY={_mask(KEY)}\n")
    variants = [
        ("Bearer", {"Authorization": f"Bearer {KEY}"}),
        ("x-api-key", {"x-api-key": KEY}),
        ("raw", {"Authorization": KEY}),
    ]
    for label, h in variants:
        code = try_models(h, label)
        if code == 200:
            break
    for label, h in variants:
        try_chat(h, label, sys.argv[1] if len(sys.argv) > 1 else "qwen4-max")
