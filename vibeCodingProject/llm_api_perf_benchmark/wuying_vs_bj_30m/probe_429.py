"""小探针：并发 N 个 ~60K 输入请求，打印非 200 响应体（脱敏），用于识别限流类型与阈值。"""
import asyncio
import json
import os
import re
import sys
import time

import httpx
from dotenv import load_dotenv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "qwen3.8-max-100M-TPM-TEST"))
from qwen38_max_tpm_benchmark import build_context, OPENING_TASKS  # noqa: E402

_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
load_dotenv(_ENV_PATH)
ENDPOINTS = {
    "wuying": (os.getenv("wy-API-Host", "").rstrip("/"), os.getenv("wy-API-Key", "")),
    "bj_test": (os.getenv("DASHSCOPE_API_KEY_INTL_BJ_TEST_URL", "").rstrip("/"),
                os.getenv("DASHSCOPE_API_KEY_INTL_BJ_TEST", "")),
}
_URL_RE = re.compile(r"https?://\S+")


async def one(client, base, key, model, ctx, i, out):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": ctx + f"\n\n（请求 {i}）" + OPENING_TASKS[i % 4]
                      + "\n\n请给出详细、完整、可运行的分析与代码，篇幅约 600 tokens。"}],
        "max_tokens": 200, "temperature": 1.0, "stream": True,
        "stream_options": {"include_usage": True}, "enable_thinking": False,
    }
    t0 = time.perf_counter()
    try:
        async with client.stream("POST", f"{base}/chat/completions",
                                 headers={"Authorization": f"Bearer {key}"}, json=payload) as r:
            if r.status_code != 200:
                body = _URL_RE.sub("<url>", (await r.aread()).decode("utf-8", "replace"))[:500]
                out.append((i, r.status_code, body, None))
                return
            usage = None
            async for line in r.aiter_lines():
                if line.startswith("data:") and line[5:].strip() != "[DONE]":
                    try:
                        o = json.loads(line[5:])
                        if o.get("usage"):
                            usage = o["usage"]
                    except Exception:
                        pass
            out.append((i, 200, "", usage))
    except Exception as e:
        out.append((i, -1, f"{type(e).__name__}: {_URL_RE.sub('<url>', str(e))[:300]}", None))


async def main():
    profile, n = sys.argv[1], int(sys.argv[2])
    base, key = ENDPOINTS[profile]
    model = sys.argv[3] if len(sys.argv) > 3 else "qwen4-max"
    ctx = build_context(60000)
    out = []
    async with httpx.AsyncClient(timeout=600) as client:
        await asyncio.gather(*[one(client, base, key, model, ctx, i, out) for i in range(n)])
    codes = {}
    for i, code, body, usage in out:
        codes[code] = codes.get(code, 0) + 1
    print(f"[{profile}] n={n} status 分布: {codes}")
    shown = set()
    for i, code, body, usage in sorted(out, key=lambda x: x[1], reverse=True):
        if code != 200 and code not in shown:
            shown.add(code)
            print(f"  #{i} status={code} body={body}")


if __name__ == "__main__":
    asyncio.run(main())
