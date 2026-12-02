"""Token Plan 限流定性探针：区分「并发上限」与「TPM 上限」。
A 组：短请求（~30 tok）高并发持续 30s —— 若为并发限制则大量 429；若为 TPM 限制则短请求可高 RPM 通过。
B 组：长请求（~62K tok）按 2/4/8/16 并发各发一波 —— 观察开始被拒的并发点。"""
import asyncio
import json
import os
import re
import sys
import time

import httpx
from dotenv import load_dotenv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "qwen3.8-max-100M-TPM-TEST"))
from qwen38_max_tpm_benchmark import build_context  # noqa: E402

_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
load_dotenv(_ENV_PATH)
BASE = (os.getenv("token-plan-url") or "").rstrip("/")
KEY = os.getenv("token-plan-api-key") or ""
HEADERS = {"Authorization": f"Bearer {KEY}"}
_URL_RE = re.compile(r"https?://\S+")
BODIES = {}


async def one(client, model, content, max_tokens, out, tag):
    payload = {"model": model, "messages": [{"role": "user", "content": content}],
               "max_tokens": max_tokens, "stream": True, "enable_thinking": False}
    t0 = time.perf_counter()
    try:
        async with client.stream("POST", f"{BASE}/chat/completions", headers=HEADERS,
                                 json=payload) as r:
            if r.status_code != 200:
                body = _URL_RE.sub("<url>", (await r.aread()).decode("utf-8", "replace"))[:400]
                BODIES.setdefault((tag, r.status_code), body)
                out.append((tag, r.status_code, time.perf_counter() - t0))
                return
            async for _ in r.aiter_lines():
                pass
            out.append((tag, 200, time.perf_counter() - t0))
    except Exception as e:
        out.append((tag, -1, time.perf_counter() - t0))
        BODIES.setdefault((tag, -1), f"{type(e).__name__}: {_URL_RE.sub('<url>', str(e))[:200]}")


def summarize(out, tag):
    rs = [x for x in out if x[0] == tag]
    codes = {}
    for _, c, _ in rs:
        codes[c] = codes.get(c, 0) + 1
    lat = sorted(x[2] for x in rs if x[1] == 200)
    p50 = lat[len(lat) // 2] if lat else 0
    print(f"  [{tag}] n={len(rs)} status={codes} 成功延迟p50={p50:.2f}s")
    for (t, c), b in BODIES.items():
        if t == tag:
            print(f"      status={c} body={b}")


async def main():
    model = sys.argv[1] if len(sys.argv) > 1 else "qwen4-max"
    out = []
    async with httpx.AsyncClient(timeout=300) as client:
        print(f"== A 组：短请求 并发20，持续 30s（{model}）==")
        end = time.perf_counter() + 30
        tasks = []
        while time.perf_counter() < end:
            tasks.append(asyncio.create_task(one(client, model, "你好，请回复“收到”。", 20, out, "A-short")))
            await asyncio.sleep(0.25)
        await asyncio.gather(*tasks)
        summarize(out, "A-short")
        ok = [x for x in out if x[0] == "A-short" and x[1] == 200]
        span = max(x[2] for x in out if x[0] == "A-short") if ok else 1
        print(f"      短请求完成速率 ≈ {len(ok) / 30 * 60:.0f} RPM（30s 内成功 {len(ok)}）")

        ctx = build_context(60000)
        for n in (2, 4, 8, 16):
            print(f"== B 组：长请求（~62K tok）并发 {n} ==")
            out.clear()
            BODIES.clear()
            t0 = time.perf_counter()
            await asyncio.gather(*[one(client, model, ctx + f"\n\n（请求 {i}）请用一句话总结。", 50, out, f"B-long-{n}")
                                   for i in range(n)])
            summarize(out, f"B-long-{n}")
            print(f"      本波耗时 {time.perf_counter() - t0:.1f}s")
            await asyncio.sleep(10)


if __name__ == "__main__":
    asyncio.run(main())
