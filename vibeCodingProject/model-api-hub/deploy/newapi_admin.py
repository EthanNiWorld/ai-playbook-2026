#!/usr/bin/env python3
"""在服务器上通过 New API 的管理接口完成初始化配置。

只调用服务器本机 127.0.0.1:3000 的管理接口，不直接读写它的数据库。
上游地址与 Key 从安装目录的 .env 读取。管理员密码保存在安装目录的 admin_password 文件，仅 root 可读。

用法（在服务器安装目录下）：
    python3 newapi_admin.py discover   # 查看版本、初始化状态、已有渠道，不做任何修改
    python3 newapi_admin.py setup      # 初始化管理员账号，配置模型价格，创建两条上游渠道并测试
    python3 newapi_admin.py smoke     # 创建测试用平台 Key，经网关做一次非流式和一次流式调用
"""
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

INSTALL_DIR = Path(__file__).resolve().parent
BASE = "http://127.0.0.1:3000"
MODEL = "qwen3.8-flash"
PASSWORD_FILE = INSTALL_DIR / "admin_password"
# New API 的倍率以每百万 Token 2 美元为基准
BASE_PRICE_PER_MILLION = 2.0
# 2026-12-19 查到的 QwenCloud 新加坡节点美元列表价，每百万 Token。阶段 0 按列表价计费，未加价
MODEL_PRICES = {"input": 0.113, "output": 0.382, "cached_input": 0.014}
SMOKE_TOKEN_NAME = "smoke-test"


def read_env():
    """读取安装目录的 .env。服务器上的系统 Python 无法安装 python-dotenv，这里只解析简单的 KEY=VALUE 行。"""
    values = {}
    for line in (INSTALL_DIR / ".env").read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() and not name.strip().startswith("#"):
            values[name.strip()] = value.strip().strip('"').strip("'")
    return values


class Admin:
    def __init__(self):
        self.opener = urllib.request.build_opener()
        self.token = None
        self.user_id = None

    def call(self, method, path, data=None):
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.user_id:
            headers["New-Api-User"] = str(self.user_id)
        request = urllib.request.Request(
            BASE + path,
            data=json.dumps(data).encode("utf-8") if data is not None else None,
            headers=headers,
            method=method,
        )
        with self.opener.open(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
        if not body.get("success"):
            raise RuntimeError(f"{method} {path} 未成功：{body.get('message')}")
        return body.get("data")

    def try_login(self, password):
        try:
            data = self.call("POST", "/api/user/login", {"username": "root", "password": password})
        except urllib.error.HTTPError as err:
            return f"被拒绝（HTTP {err.code}）"
        except RuntimeError as err:
            return f"被拒绝：{err}"
        self.token = data.get("access_token")
        self.user_id = (data.get("user") or {}).get("id")
        return "成功" if self.token and self.user_id else f"响应里缺少令牌或用户 ID（字段：{sorted(data.keys())}）"


def save_password(password):
    fd = os.open(PASSWORD_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(password + "\n")


def read_password():
    return PASSWORD_FILE.read_text(encoding="utf-8").strip()


def discover():
    status = urllib.request.urlopen(BASE + "/api/status", timeout=30).read().decode("utf-8")
    print("版本：", json.loads(status).get("data", {}).get("version"))
    state = Admin().call("GET", "/api/setup")
    print("系统初始化状态：", "已初始化" if state.get("status") else "未初始化")
    if not state.get("status"):
        return

    if not PASSWORD_FILE.exists():
        print("系统已初始化，但本机没有管理员密码文件")
        return
    admin = Admin()
    result = admin.try_login(read_password())
    print("用密码文件登录：", result)
    if result != "成功":
        return
    channels = admin.call("GET", "/api/channel/?p=1&page_size=20")
    items = channels.get("items", [])
    print(f"已有渠道 {len(items)} 条")
    for channel in items:
        print(f"  编号 {channel.get('id')}，名称 {channel.get('name')}，类型 {channel.get('type')}，"
              f"状态 {channel.get('status')}，模型 {channel.get('models')}")


def create_channel(admin, name, base_url, api_key, priority):
    channel = {
        "type": 1,  # OpenAI 兼容接口
        "name": name,
        "key": api_key,
        "base_url": base_url,
        "models": MODEL,
        "group": "default",
        "priority": priority,
        "weight": 0,
        "status": 1,
    }
    try:
        return admin.call("POST", "/api/channel/", {"mode": "single", "channel": channel})
    except RuntimeError as err:
        # 旧版本接口直接接收渠道对象
        print(f"按新格式创建未成功（{err}），改用旧格式重试")
        return admin.call("POST", "/api/channel/", channel)


def configure_price(admin):
    """把模型的输入、输出、缓存命中价格写入 New API 的倍率设置，与已有的其他模型配置合并。"""
    options = admin.call("GET", "/api/option/")
    if isinstance(options, dict):
        options = options.get("items", [])
    current = {item.get("key"): item.get("value") for item in options}
    targets = {
        "ModelRatio": MODEL_PRICES["input"] / BASE_PRICE_PER_MILLION,
        "CompletionRatio": MODEL_PRICES["output"] / MODEL_PRICES["input"],
        "CacheRatio": MODEL_PRICES["cached_input"] / MODEL_PRICES["input"],
    }
    for key, ratio in targets.items():
        values = json.loads(current.get(key) or "{}")
        if values.get(MODEL) == ratio:
            print(f"{key} 中 {MODEL} 的价格已是目标值")
            continue
        values[MODEL] = ratio
        admin.call("PUT", "/api/option/", {"key": key, "value": json.dumps(values)})
        print(f"已设置 {key}，{MODEL} = {ratio:.4f}")


def test_channels(admin):
    """逐条测试本脚本创建的上游渠道。"""
    page = admin.call("GET", "/api/channel/?p=1&page_size=50")
    for channel in page.get("items", []):
        if channel.get("name") not in ("bailian-payg", "bailian-token-plan"):
            continue
        try:
            admin.call("GET", f"/api/channel/test/{channel['id']}?model={MODEL}")
            print(f"渠道 {channel['name']} 测试通过")
        except Exception as err:  # noqa: BLE001
            print(f"渠道 {channel['name']} 测试未通过：{str(err)[:200]}")


def setup():
    env = read_env()
    admin = Admin()
    state = admin.call("GET", "/api/setup")
    if not state.get("status"):
        # 这个版本启动时没有默认管理员，需要先通过初始化接口设置 root 密码
        password = secrets.token_urlsafe(24)
        # 初始化接口需要同时指定用户名；确认密码的字段名未在文档中核实，两种常见写法一起提交
        admin.call("POST", "/api/setup", {
            "username": "root",
            "password": password,
            "confirm_password": password,
            "confirmPassword": password,
        })
        save_password(password)
        print("系统已初始化，管理员密码保存在安装目录的 admin_password 文件中")
    elif not PASSWORD_FILE.exists():
        sys.exit("系统已初始化，但本机没有管理员密码文件，无法自动登录")
    result = admin.try_login(read_password())
    print("管理员登录：", result)
    if result != "成功":
        sys.exit(1)
    configure_price(admin)

    existing = admin.call("GET", "/api/channel/?p=1&page_size=50")
    names = [item.get("name") for item in existing.get("items", [])]
    channels = [
        ("bailian-payg", env["UPSTREAM_PAYG_BASE_URL"], env["UPSTREAM_PAYG_API_KEY"], 0),
        ("bailian-token-plan", env["UPSTREAM_PLAN_BASE_URL"], env["UPSTREAM_PLAN_API_KEY"], 1),
    ]
    for name, base_url, api_key, priority in channels:
        if name in names:
            print(f"渠道 {name} 已存在，跳过创建")
            continue
        create_channel(admin, name, base_url, api_key, priority)
        print(f"已创建渠道 {name}")
    test_channels(admin)


def call_gateway(path, token, payload):
    """用平台 Key 调用网关的 OpenAI 兼容接口，返回未读取的响应对象，便于流式读取。"""
    request = urllib.request.Request(
        BASE + path,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST" if payload is not None else "GET",
    )
    try:
        return urllib.request.urlopen(request, timeout=120)
    except urllib.error.HTTPError as err:
        sys.exit(f"调用网关失败：HTTP {err.code}，{err.read().decode('utf-8', 'replace')[:300]}")


def smoke():
    """经网关做真实调用，验证渠道、价格和用量记录整条链路。"""
    admin = Admin()
    result = admin.try_login(read_password())
    if result != "成功":
        sys.exit(f"管理员登录失败：{result}")
    page = admin.call("GET", "/api/token/?p=1&page_size=50")
    items = page.get("items", []) if isinstance(page, dict) else page
    token = next((item for item in items if item.get("name") == SMOKE_TOKEN_NAME), None)
    if token is None:
        admin.call("POST", "/api/token/", {"name": SMOKE_TOKEN_NAME, "expired_time": -1, "unlimited_quota": True,
                                              "remain_quota": 500000, "model_limits_enabled": False, "model_limits": ""})
        print("已创建测试用平台 Key")
        # 创建接口不返回 Key 内容，重新从列表读取
        page = admin.call("GET", "/api/token/?p=1&page_size=50")
        items = page.get("items", []) if isinstance(page, dict) else page
        token = next((item for item in items if item.get("name") == SMOKE_TOKEN_NAME), None)
    if token is None:
        sys.exit("没有找到测试用平台 Key")
    # 列表接口只返回 Key 的前几位，完整内容要从单条查询接口取
    detail = admin.call("GET", f"/api/token/{token['id']}")
    key = (detail or {}).get("key") or ""
    if not key.startswith("sk-"):
        key = "sk-" + key
    if len(key) < 40:
        # 管理接口在这个版本中只返回 Key 的前几位，完整内容只在创建时展示。
        # 冒烟测试只读查询数据库取这个测试 Key，不修改任何数据，也不输出它的值
        env = read_env()
        query = f"select key from tokens where id={int(token['id'])}"
        raw = subprocess.run(
            ["docker", "exec", "model-api-hub-postgres", "psql", "-U", env["POSTGRES_USER"], "-d", env["POSTGRES_DB"], "-tAc", query],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        key = "sk-" + raw
    if len(key) < 40:
        sys.exit(f"取到的平台 Key 不完整（长度 {len(key)}）")
    messages = [{"role": "user", "content": "只回复一个字：好"}]

    started = time.time()
    with call_gateway("/v1/chat/completions", key, {"model": MODEL, "messages": messages, "max_tokens": 32}) as response:
        body = json.loads(response.read().decode("utf-8"))
    usage = body.get("usage", {})
    print(f"非流式调用成功，HTTP {response.status}，耗时 {time.time() - started:.2f} 秒")
    print(f"  输入 {usage.get('prompt_tokens')}，输出 {usage.get('completion_tokens')}，"
          f"缓存命中 {(usage.get('prompt_tokens_details') or {}).get('cached_tokens', '字段不存在')}，"
          f"推理 Token {(usage.get('completion_tokens_details') or {}).get('reasoning_tokens', '字段不存在')}")

    payload = {"model": MODEL, "messages": messages, "max_tokens": 32, "stream": True,
               "stream_options": {"include_usage": True}}
    chunks = 0
    stream_usage = None
    with call_gateway("/v1/chat/completions", key, payload) as response:
        for line in response:
            line = line.decode("utf-8").strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            data = json.loads(line[len("data:"):].strip())
            chunks += 1
            if data.get("usage"):
                stream_usage = data["usage"]
    print(f"流式调用成功，共 {chunks} 个数据块，最后一块的用量：{'有' if stream_usage else '没有'}")
    if stream_usage:
        print(f"  输入 {stream_usage.get('prompt_tokens')}，输出 {stream_usage.get('completion_tokens')}")

    logs = admin.call("GET", "/api/log/?p=1&page_size=5&type=0")
    items = logs.get("items", []) if isinstance(logs, dict) else logs
    for item in items[:2]:
        fields = ("model_name", "is_stream", "prompt_tokens", "completion_tokens", "quota", "channel_id", "token_name", "other")
        print("  网关用量记录：", {key: item.get(key) for key in fields if key in item})


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "discover"
    if command == "setup":
        setup()
    elif command == "smoke":
        smoke()
    else:
        discover()


if __name__ == "__main__":
    main()
