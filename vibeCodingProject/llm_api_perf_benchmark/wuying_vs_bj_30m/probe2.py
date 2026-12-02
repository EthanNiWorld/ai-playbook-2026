"""探测两端点在 qwen4-max 上的行为差异：思考模式开关、缓存字段、长上下文、限流响应形态。"""
import json
import os
import sys
import time

import httpx
from dotenv import load_dotenv

_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
load_dotenv(_ENV_PATH)

ENDPOINTS = {
    "wuying": (os.getenv("wy-API-Host", "").rstrip("/"), os.getenv("wy-API-Key", "")),
    "bj_test": (os.getenv("DASHSCOPE_API_KEY_INTL_BJ_TEST_URL", "").rstrip("/"),
                os.getenv("DASHSCOPE_API_KEY_INTL_BJ_TEST", "")),
}


def chat(label, base, key, messages, max_tokens=200, extra=None, stream=True):
    payload = {"model": "qwen4-max", "messages": messages, "max_tokens": max_tokens,
               "stream": stream}
    if stream:
        payload["stream_options"] = {"include_usage": True}
    if extra:
        payload.update(extra)
    t0 = time.perf_counter()
    first = None
    usage = None
    texts = []
    reasoning = 0
    try:
        with httpx.stream("POST", f"{base}/chat/completions",
                          headers={"Authorization": f"Bearer {key}"},
                          json=payload, timeout=300) as r:
            if r.status_code != 200:
                print(f"[{label}] -> {r.status_code} {r.read().decode('utf-8', 'replace')[:600]}")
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
                    if d.get("reasoning_content"):
                        reasoning += 1
                    if d.get("content") or d.get("reasoning_content"):
                        if first is None:
                            first = time.perf_counter()
                    if d.get("content"):
                        texts.append(d["content"])
        print(f"[{label}] ttft={None if first is None else round(first - t0, 3)}s "
              f"total={time.perf_counter() - t0:.2f}s reasoning_chunks={reasoning} "
              f"text={(''.join(texts))[:80]!r}")
        print(f"        usage={json.dumps(usage, ensure_ascii=False)}")
    except Exception as e:
        print(f"[{label}] 异常: {type(e).__name__}: {e}")


def models(label, base, key):
    r = httpx.get(f"{base}/models", headers={"Authorization": f"Bearer {key}"}, timeout=30)
    try:
        ids = [m["id"] for m in r.json().get("data", [])]
        print(f"[{label}] /models {r.status_code} 共 {len(ids)} 个；qwen 系: "
              f"{[i for i in ids if 'qwen' in i and 'image' not in i and 'vl' not in i]}")
    except Exception:
        print(f"[{label}] /models {r.status_code} {r.text[:300]}")


if __name__ == "__main__":
    long_ctx = ("以下是一段技术文档，请阅读后回答问题。\n"
                + "".join(f"第{i}节：订单服务模块 {i} 负责处理租户 {i % 17} 的请求，"
                          f"使用连接池大小 {8 + i % 20}，重试 {i % 4} 次，超时 {3000 + i} ms。\n"
                          for i in range(400))
                + "\n问题：用两句话总结上述文档。")
    for label, (base, key) in ENDPOINTS.items():
        print(f"\n===== {label} =====")
        models(label, base, key)
        chat(f"{label} 默认", base, key,
             [{"role": "user", "content": "用一句话介绍你自己。"}], 200)
        chat(f"{label} enable_thinking=false", base, key,
             [{"role": "user", "content": "用一句话介绍你自己。"}], 200,
             extra={"enable_thinking": False})
        chat(f"{label} thinking=disabled(openai风格)", base, key,
             [{"role": "user", "content": "用一句话介绍你自己。"}], 200,
             extra={"reasoning_effort": "none"})
        msgs = [{"role": "user", "content": long_ctx}]
        chat(f"{label} 长上下文#1(冷)", base, key, msgs, 100, extra={"enable_thinking": False})
        chat(f"{label} 长上下文#2(同前缀)", base, key, msgs, 100, extra={"enable_thinking": False})
