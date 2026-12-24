#!/usr/bin/env python3
"""Preflight qwen4-max authentication, reasoning and native bash tool calling."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

BASE_DIR = Path(__file__).resolve().parents[1]
LOCAL_ENV = BASE_DIR / ".env"
ENV_FILE = LOCAL_ENV if LOCAL_ENV.exists() else BASE_DIR.parents[2] / ".env"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def main():
    values = dotenv_values(ENV_FILE)
    api_key = values.get("DASHSCOPE_API_KEY_CN_TEST")
    if not api_key:
        raise SystemExit("DASHSCOPE_API_KEY_CN_TEST is not configured")
    client = OpenAI(api_key=api_key, base_url=BASE_URL, timeout=180, max_retries=0)
    started = time.monotonic()
    response = client.chat.completions.create(
        model="qwen4-max",
        messages=[{
            "role": "user",
            "content": "Call the bash tool exactly once with command printf 'CLEAN_ENV_OK'. Do not answer in plain text.",
        }],
        tools=[{
            "type": "function",
            "function": {
                "name": "bash",
                "description": "Run a bash command.",
                "parameters": {
                    "type": "object",
                    "properties": {"command": {"type": "string"}},
                    "required": ["command"],
                },
            },
        }],
        tool_choice="auto",
        reasoning_effort="xhigh",
        max_tokens=32768,
    )
    message = response.choices[0].message
    calls = [{
        "name": call.function.name,
        "arguments": call.function.arguments,
    } for call in (message.tool_calls or [])]
    result = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "model": response.model,
        "api_key_variable": "DASHSCOPE_API_KEY_CN_TEST",
        "base_url": BASE_URL,
        "finish_reason": response.choices[0].finish_reason,
        "tool_calls": calls,
        "usage": response.usage.model_dump() if response.usage else None,
        "wall_time_sec": time.monotonic() - started,
        "qoder_context_injected": False,
        "ok": bool(calls and calls[0]["name"] == "bash"),
    }
    output = BASE_DIR / "results" / "preflight_qwen4-max.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
