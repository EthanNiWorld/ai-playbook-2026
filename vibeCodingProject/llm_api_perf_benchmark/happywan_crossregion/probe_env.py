#!/usr/bin/env python3
"""零成本探测（不产生任务、不计费）：

1. 清点 .env 中与百炼相关的 URL 变量，输出 host（workspace ID 掩码）；
2. 用两把测试 Key 对候选 Endpoint 做 `GET /api/v1/tasks/<不存在的task_id>`，
   靠 HTTP 状态区分「鉴权通过（200/UNKNOWN）」与「Key/端点错配（401/403）」；
3. 只输出 Key 的前缀类别（sk-ws- / sk-），不打印任何密钥值。

用法：
    vibeCodingProject/llm_api_perf_benchmark/.venv/bin/python probe_env.py
"""
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = REPO_ROOT / ".env"
FAKE_TASK = "00000000-0000-0000-0000-000000000000"


def load_env() -> dict:
    vals = {k: v for k, v in dotenv_values(ENV_PATH).items() if v}
    # 键名含连字符/空格的行 python-dotenv 解析不到，按规则例外手写取值
    for line in ENV_PATH.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        key = key.strip()
        if key and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            vals.setdefault(key, val.strip().strip('"').strip("'"))
    return vals


def mask_host(host: str) -> str:
    m = re.match(r"^(llm-[a-z0-9]{4})[a-z0-9]+(\..*)$", host)
    return f"{m.group(1)}****{m.group(2)}" if m else host


def key_kind(key: str) -> str:
    for prefix in ("sk-ws-", "sk-sp-", "sk-"):
        if key.startswith(prefix):
            return prefix + "*"
    return "unknown"


def probe(base: str, key: str, timeout: int = 30) -> dict:
    url = base.rstrip("/") + "/api/v1/tasks/" + FAKE_TASK
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
            return {"http": resp.status, "sec": round(time.time() - t0, 3),
                    "body": body[:180]}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        return {"http": e.code, "sec": round(time.time() - t0, 3),
                "body": body[:180]}
    except Exception as e:  # noqa: BLE001 - 探测脚本只需记录失败类型
        return {"error": f"{type(e).__name__}: {str(e)[:120]}"}


def main() -> None:
    env = load_env()

    print("=== .env 中 URL/Host 类变量（host 掩码）===")
    for name in sorted(env):
        if not re.search(r"(url|host|endpoint)$", name, re.I):
            continue
        val = env[name]
        m = re.match(r"^(https?://)?([^/]+)", val)
        print(f"  {name:42s} -> {mask_host(m.group(2)) if m else val[:40]}")

    print("\n=== 待测 Key 前缀类别 ===")
    keys = {}
    for name in ("DASHSCOPE_API_KEY_CN_TEST", "DASHSCOPE_API_KEY_US_ONLY_TEST",
                 "DASHSCOPE_API_KEY_US", "DASHSCOPE_API_KEY_CN"):
        if env.get(name):
            keys[name] = env[name]
            print(f"  {name:34s} kind={key_kind(env[name])} len={len(env[name])}")
        else:
            print(f"  {name:34s} MISSING")

    # 从 .env 现有 URL 变量推断 workspace 主机名（仅取 host，不回显完整值）
    ws_hosts = []
    for name, val in env.items():
        if re.search(r"(url|host)$", name, re.I):
            m = re.match(r"^(https?://)?(llm-[a-z0-9]+\.[a-z0-9-]+\.maas\.aliyuncs\.com)", val)
            if m and m.group(2) not in ws_hosts:
                ws_hosts.append(m.group(2))

    candidates = {
        "cn-public": "https://dashscope.aliyuncs.com",
        "us-public": "https://dashscope-us.aliyuncs.com",
        "intl-sg-public": "https://dashscope-intl.aliyuncs.com",
    }
    for i, host in enumerate(ws_hosts):
        candidates[f"ws-host-{i}"] = "https://" + host
        # 同一 workspace ID 换到 us-east-1 试配对（大概率 401，仅用于确认端点存在）
        wid = host.split(".")[0]
        candidates[f"ws-host-{i}-us-east-1"] = f"https://{wid}.us-east-1.maas.aliyuncs.com"
        candidates[f"ws-host-{i}-cn-beijing"] = f"https://{wid}.cn-beijing.maas.aliyuncs.com"

    print("\n=== 端点鉴权探测（GET /tasks/<fake>，不计费）===")
    results = {}
    for kname, key in keys.items():
        if kname not in ("DASHSCOPE_API_KEY_CN_TEST", "DASHSCOPE_API_KEY_US_ONLY_TEST"):
            continue
        for cname, base in candidates.items():
            r = probe(base, key)
            results[f"{kname}@{cname}"] = {"base_host": mask_host(base.split("//")[1]), **r}
            print(f"  {kname:32s} {cname:26s} {json.dumps(r, ensure_ascii=False)}")

    out = Path(__file__).resolve().parent / "probe_env_result.json"
    out.write_text(json.dumps({"candidates": {k: mask_host(v.split('//')[1])
                                              for k, v in candidates.items()},
                               "results": results}, ensure_ascii=False, indent=2))
    print(f"\n结果已写入 {out.name}")


if __name__ == "__main__":
    main()
