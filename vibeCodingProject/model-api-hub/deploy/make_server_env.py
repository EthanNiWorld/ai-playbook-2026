#!/usr/bin/env python3
"""生成服务器用的 .env.server：随机生成数据库和会话密钥，并从仓库根 .env 取两条上游的地址与 Key。

文件权限 600，已列入 .gitignore。上传到服务器后应删除本地副本。
已存在时不覆盖，避免密钥轮换后与服务器上的数据库不一致；确需重新生成请加 --force。

用法（在 model-api-hub/ 目录下）：
    .venv/bin/python deploy/make_server_env.py
"""
import os
import secrets
import sys
from pathlib import Path

from probe_upstreams import load_env, normalize_base, upstreams

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / ".env.server"
VERSION = "v1.0.0-rc.53"


def main():
    if OUTPUT.exists() and "--force" not in sys.argv:
        sys.exit(f"{OUTPUT.name} 已存在，未覆盖；确需重新生成请加 --force")
    env = load_env()
    sources = upstreams(env)
    for label, url, api_key in sources:
        if not url or not api_key:
            sys.exit(f"{label} 的地址或 Key 缺失")

    lines = [
        f"NEW_API_VERSION={VERSION}",
        "POSTGRES_USER=newapi",
        "POSTGRES_DB=newapi",
        f"POSTGRES_PASSWORD={secrets.token_hex(16)}",
        f"REDIS_PASSWORD={secrets.token_hex(16)}",
        f"SESSION_SECRET={secrets.token_hex(32)}",
        f"CRYPTO_SECRET={secrets.token_hex(32)}",
        # New API 的 OpenAI 类型渠道会在地址后拼接 /v1/...，所以这里去掉末尾的 /v1
        f"UPSTREAM_PAYG_BASE_URL={normalize_base(sources[0][1])[:-len('/v1')]}",
        f"UPSTREAM_PAYG_API_KEY={sources[0][2]}",
        f"UPSTREAM_PLAN_BASE_URL={normalize_base(sources[1][1])[:-len('/v1')]}",
        f"UPSTREAM_PLAN_API_KEY={sources[1][2]}",
    ]
    fd = os.open(OUTPUT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    print(f"已生成 {OUTPUT.name}，共 {len(lines)} 项，权限 600")


if __name__ == "__main__":
    main()
