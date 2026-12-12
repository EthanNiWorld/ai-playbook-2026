#!/usr/bin/env python3
"""端点与凭证装配（本地与 ECS 共用，纯标准库）。

端点口径（2026-12-12 实测确认）：
- 北京：CN_TEST 是 sk-ws- Key，只在 DASHSCOPE_API_KEY_CN_url 对应的 workspace 域名
  与公共域名 dashscope.aliyuncs.com 上鉴权通过；DASHSCOPE_API_KEY_CN_URL 那个
  workspace 对它返回 403 Endpoint.AccessDenied。
- 美国：US_ONLY_TEST 只在 DASHSCOPE_API_KEY_US_ONLY_URL 对应的 workspace 域名
  （ws- 前缀，us-east-1）与公共域名 dashscope-us.aliyuncs.com 上鉴权通过。

.env 中的 URL 变量是 OpenAI 兼容模式地址（/compatible-mode/v1），
HappyWan 走原生 API，需换成 /api/v1。

全程不打印密钥；workspace ID 仅以掩码形式输出。
"""
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = REPO_ROOT / ".env"

SUBMIT_PATH = "/api/v1/services/aigc/video-generation/video-synthesis"
TASK_PATH = "/api/v1/tasks/"

REGIONS = {
    "cn": {
        "key_var": "DASHSCOPE_API_KEY_CN_TEST",
        "url_var": "DASHSCOPE_API_KEY_CN_url",
        "public_host": "dashscope.aliyuncs.com",
        "model": "happywan-prime",
    },
    "us": {
        "key_var": "DASHSCOPE_API_KEY_US_ONLY_TEST",
        "url_var": "DASHSCOPE_API_KEY_US_ONLY_URL",
        "public_host": "dashscope-us.aliyuncs.com",
        "model": "happywan-prime-us",
    },
    "sg": {
        "key_var": "DASHSCOPE_API_KEY_INTL_SG_TEST",
        "url_var": "DASHSCOPE_API_KEY_INTL_SG_TEST_URL",
        "public_host": "dashscope-intl.aliyuncs.com",
        # 新加坡是否在售 HappyWan 待实测确认；链路计时不依赖模型在售
        "model": "happywan-prime",
    },
}


def read_env() -> dict:
    """读 .env：常规键走 python-dotenv，含连字符/空格的键按规则例外手写取值。"""
    try:
        from dotenv import dotenv_values
        vals = {k: v for k, v in dotenv_values(ENV_PATH).items() if v}
    except ImportError:  # ECS 上可能没有 python-dotenv
        vals = {}
    for line in ENV_PATH.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if not key:
            continue
        if key not in vals or not vals[key]:
            vals[key] = val
    return vals


def mask_host(host: str) -> str:
    for prefix in ("llm-", "ws-"):
        m = re.match(r"^(%s[a-z0-9]{4})[a-z0-9]+(\..*)$" % prefix, host)
        if m:
            return "%s****%s" % (m.group(1), m.group(2))
    return host


def host_of(url_or_host: str) -> str:
    m = re.match(r"^(https?://)?([^/]+)", url_or_host.strip())
    if not m:
        raise ValueError("无法解析 host: %r" % url_or_host[:40])
    return m.group(2)


def build(region: str, use_public: bool = False, env: dict = None):
    """返回 dict(key, host, base, model, submit_url, task_url_tpl)。"""
    cfg = REGIONS[region]
    env = env or read_env()
    key = env.get(cfg["key_var"])
    if not key:
        raise SystemExit("缺少环境变量 %s" % cfg["key_var"])
    if use_public:
        host = cfg["public_host"]
    else:
        raw = env.get(cfg["url_var"])
        if not raw:
            raise SystemExit("缺少端点变量 %s（该 Key 可能只支持公共域名）" % cfg["url_var"])
        host = host_of(raw)
    base = "https://%s" % host
    return {
        "region": region,
        "key": key,
        "host": host,
        "host_masked": mask_host(host),
        "base": base,
        "model": cfg["model"],
        "submit_url": base + SUBMIT_PATH,
        "task_url_tpl": base + TASK_PATH + "%s",
    }


def auth_headers(key: str, async_task: bool = True) -> dict:
    h = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if async_task:
        h["X-DashScope-Async"] = "enable"
    return h


if __name__ == "__main__":
    env = read_env()
    for r in ("cn", "us", "sg"):
        for pub in (False, True):
            try:
                e = build(r, use_public=pub, env=env)
                print("%-3s public=%-5s host=%-46s model=%s"
                      % (r, pub, e["host_masked"], e["model"]))
            except SystemExit as ex:
                print("%-3s public=%-5s 不可用: %s" % (r, pub, ex))
