#!/usr/bin/env python3
"""Verify that the second turn of one PD conversation reuses cached tokens."""
import json
import os
import time
import urllib.request
import uuid

URL = os.getenv("URL", "http://127.0.0.1:8000")
MODEL = os.getenv("MODEL_PATH", "/data/models/Qwen4-35B-A3B-FP8")
OUTPUT = os.getenv("OUTPUT", "/data/logs/pd-multiturn-smoke.json")
# A long, unique prompt avoids two false negatives: global prefix-cache hits
# from another run and sub-block prompts that cannot produce a measurable hit.
SESSION = "pd-smoke-" + uuid.uuid4().hex
CONTEXT = "\n".join(
    f"Record {i:04d}: retain this line for the multi-turn cache test {SESSION}"
    for i in range(160)
)


def request(messages):
    body = {
        "model": MODEL,
        "messages": messages,
        "max_tokens": 32,
        "temperature": 0,
        "chat_template_kwargs": {"reasoning_effort": "none"},
    }
    req = urllib.request.Request(
        URL + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            # The same routing key on both requests is essential: it connects
            # turn two with turn one instead of creating an unrelated session.
            "x-smg-routing-key": SESSION,
        },
        method="POST",
    )
    started = time.monotonic()
    with urllib.request.urlopen(req, timeout=600) as response:
        payload = json.load(response)
    content = payload["choices"][0]["message"].get("content")
    usage = payload["usage"]
    return {
        "content": content,
        "prompt_tokens": usage["prompt_tokens"],
        "completion_tokens": usage["completion_tokens"],
        "cached_tokens": usage.get("prompt_tokens_details", {}).get("cached_tokens", 0),
        "total_request_s": round(time.monotonic() - started, 3),
    }, content


first_messages = [
    {
        "role": "user",
        "content": CONTEXT + "\nReply with exactly OK.",
    }
]
first, first_content = request(first_messages)
second_messages = first_messages + [
    {"role": "assistant", "content": first_content},
    {"role": "user", "content": "Using the same context, reply with exactly OK2."},
]
second, _ = request(second_messages)
reuse_ratio = second["cached_tokens"] / first["prompt_tokens"] if first["prompt_tokens"] else 0
result = {
    "first_turn": first,
    "second_turn": second,
    "cached_tokens_over_first_prompt_pct": round(100 * reuse_ratio, 2),
    # A non-zero hit alone can be weak evidence; require most of turn one's
    # prompt to be reused, with a small allowance for cache-block alignment.
    "passed": second["cached_tokens"] > 0 and reuse_ratio >= 0.8,
}
os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
with open(OUTPUT, "w", encoding="utf-8") as output:
    json.dump(result, output, ensure_ascii=False, indent=2)
print(json.dumps(result, ensure_ascii=False, indent=2))
if not result["passed"]:
    raise SystemExit("PD multi-turn cache reuse did not meet the >=80% threshold")
