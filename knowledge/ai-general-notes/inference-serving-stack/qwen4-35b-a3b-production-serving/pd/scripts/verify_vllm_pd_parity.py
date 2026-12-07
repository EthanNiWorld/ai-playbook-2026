#!/usr/bin/env python3
"""Run deterministic prompts against one endpoint and save responses for parity comparison."""
import hashlib
import json
import pathlib
import sys
import urllib.request

URL, OUTPUT = sys.argv[1], pathlib.Path(sys.argv[2])
MODEL = "/data/models/Qwen4-35B-A3B-FP8"


def long_prompt():
    # Deterministic records make incorrect hybrid-state transfers observable while
    # keeping both endpoints on exactly the same long-context input.
    lines = []
    for i in range(600):
        digest = hashlib.sha256(f"record-{i}".encode()).hexdigest()
        lines.append(f"Record {i}: checksum {digest}")
    return (
        "Read the following records. Return only the checksums for Record 0 and "
        "Record 599, separated by one newline.\n" + "\n".join(lines)
    )


prompts = [
    "Reply with exactly OK",
    "What is 17 multiplied by 23? Return only the integer.",
    "Write a Python function that returns the nth Fibonacci number iteratively. Return only code.",
    "用一句话解释大模型推理的 Prefill 和 Decode 分离。",
    long_prompt(),
]

results = []
for index, prompt in enumerate(prompts):
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 192,
        "temperature": 0,
        "reasoning_effort": "none",
    }
    request = urllib.request.Request(
        URL + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=900) as response:
        body = json.load(response)
    choice = body["choices"][0]
    results.append({
        "case": index,
        "finish_reason": choice.get("finish_reason"),
        "content": choice["message"].get("content"),
        "reasoning": choice["message"].get("reasoning"),
        "usage": body.get("usage"),
    })
    print(json.dumps({"case": index, "usage": body.get("usage")}), flush=True)

OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(f"SAVED {OUTPUT} cases={len(results)}")
