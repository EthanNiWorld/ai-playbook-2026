#!/usr/bin/env python3
"""探测两条上游资源：能否鉴权、各有哪些模型、模型重合度、一次最小调用的用量与延迟。

会产生两次极小的模型调用。输出不含密钥值和端点地址。

用法：
    .venv/bin/python deploy/probe_upstreams.py [--model 模型名]
不传 --model 时，从两边都有的模型里挑一个名字带 flash 的。
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]  # deploy/ -> model-api-hub -> vibeCodingProject -> 仓库根

# 键名含空格和连字符，python-dotenv 解析不了，属于规则允许的手写取值例外
HANDWRITTEN_KEYS = ("token-plan-url", "token-plan-api-key")


def load_env():
    env = dict(dotenv_values(ROOT / ".env"))
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() in HANDWRITTEN_KEYS:
            env[name.strip()] = value.strip().strip('"').strip("'")
    return env


def upstreams(env):
    return [
        ("按量计费", env.get("DASHSCOPE_API_KEY_INTL_SG_TEST_URL"), env.get("DASHSCOPE_API_KEY_INTL_SG_TEST")),
        ("Token Plan", env.get("token-plan-url"), env.get("token-plan-api-key")),
    ]


def normalize_base(url):
    url = (url or "").rstrip("/")
    return url if url.endswith("/v1") else url + "/v1"


def request(base, api_key, path, payload=None, timeout=60):
    """返回 (状态码, 响应体, 耗时秒)。网络不通时状态码为 0，响应体为错误说明。"""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        base + path,
        data=data,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            return resp.status, body, time.perf_counter() - started
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8", "replace"), time.perf_counter() - started
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        return 0, str(err), time.perf_counter() - started


def show(text, api_key, limit=200):
    print("   ", text.replace(api_key, "****")[:limit])


def list_models(label, base, api_key):
    status, body, elapsed = request(base, api_key, "/models")
    if status != 200:
        print(f"{label}：获取模型列表失败，状态码 {status}")
        show(body, api_key)
        return None
    ids = sorted(item.get("id", "") for item in json.loads(body).get("data", []))
    print(f"{label}：鉴权通过，可调用模型 {len(ids)} 个（耗时 {elapsed:.2f} 秒）")
    return ids


def pick_model(shared):
    for model in shared:
        if "flash" in model:
            return model
    return shared[0] if shared else None


def main():
    parser = argparse.ArgumentParser(description="探测两条上游资源")
    parser.add_argument("--model", help="用于最小调用的模型名，默认从重合模型里挑")
    parser.add_argument("--no-call", action="store_true", help="只比较模型列表，不做模型调用")
    args = parser.parse_args()

    env = load_env()
    sources = upstreams(env)
    for label, url, _ in sources:
        if not url:
            sys.exit(f"缺少 {label} 的调用地址")

    catalogs = {}
    for label, url, api_key in sources:
        models = list_models(label, normalize_base(url), api_key)
        if models is None:
            sys.exit(1)
        catalogs[label] = set(models)

    shared = sorted(catalogs["按量计费"] & catalogs["Token Plan"])
    print(f"\n两边都能调用的模型共 {len(shared)} 个：")
    for model in shared:
        print(f"    {model}")

    plan_only = sorted(catalogs["Token Plan"] - catalogs["按量计费"])
    print(f"只有 Token Plan 能调用的模型共 {len(plan_only)} 个：")
    for model in plan_only[:40]:
        print(f"    {model}")

    payg_only = sorted(catalogs["按量计费"] - catalogs["Token Plan"])
    print(f"只有按量计费 Key 能调用的模型共 {len(payg_only)} 个：")
    for model in payg_only[:40]:
        print(f"    {model}")

    if args.no_call:
        return
    model = args.model or pick_model(shared)
    if not model:
        sys.exit("两边没有重合的模型，请用 --model 指定要测试的模型")
    print(f"\n用模型 {model} 各做一次最小调用：")

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "只回复一个字：好"}],
        "max_tokens": 16,
        "stream": False,
    }
    for label, url, api_key in sources:
        if model not in catalogs[label]:
            print(f"{label}：不在该资源的模型列表里，跳过")
            continue
        status, body, elapsed = request(normalize_base(url), api_key, "/chat/completions", payload)
        if status != 200:
            print(f"{label}：调用失败，状态码 {status}")
            show(body, api_key)
            continue
        data = json.loads(body)
        usage = data.get("usage", {})
        details = usage.get("prompt_tokens_details") or {}
        print(f"{label}：调用成功，耗时 {elapsed:.2f} 秒")
        print(f"    输入 {usage.get('prompt_tokens')}，输出 {usage.get('completion_tokens')}，"
              f"缓存命中 {details.get('cached_tokens', '字段不存在')}，"
              f"推理 Token {(usage.get('completion_tokens_details') or {}).get('reasoning_tokens', '字段不存在')}")


if __name__ == "__main__":
    main()
