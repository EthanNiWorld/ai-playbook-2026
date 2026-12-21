"""aliyun CLI 的轻量封装：显式注入指定凭证，输出不回显密钥值。"""
import json
import os
import subprocess
import sys
from pathlib import Path


def load_named_keys(env_path, names):
    """从 .env 中只取指定的键。

    仓库 .env 的凭证键名含空格或连字符，python-dotenv 解析不了，属于规则允许的手写取值例外。
    """
    keys = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() in names:
            keys[name.strip()] = value.strip().strip('"').strip("'")
    return keys


def build_cli(env_path, ak_name, sk_name, region=None):
    """用 .env 中指定的一对 AccessKey 建立调用器，变量缺失时直接报错退出。"""
    keys = load_named_keys(Path(env_path), {ak_name, sk_name})
    missing = [name for name in (ak_name, sk_name) if not keys.get(name)]
    if missing:
        sys.exit(f".env 中缺少变量：{', '.join(missing)}")
    cli = Cli(keys[ak_name], keys[sk_name])
    if region:
        cli.env["ALIBABA_CLOUD_REGION_ID"] = region
    return cli


class Cli:
    def __init__(self, access_key_id, access_key_secret):
        self.env = dict(os.environ)
        self.env.pop("ALIBABA_CLOUD_PROFILE", None)
        self.env.pop("ALIBABA_CLOUD_CREDENTIALS_FILE", None)
        self.env["ALIBABA_CLOUD_ACCESS_KEY_ID"] = access_key_id
        self.env["ALIBABA_CLOUD_ACCESS_KEY_SECRET"] = access_key_secret
        self._secrets = (access_key_id, access_key_secret)

    def call(self, *args):
        """执行一条 CLI 命令并返回解析后的 JSON；失败时带掩码后的错误信息退出。"""
        proc = subprocess.run(["aliyun", *args], env=self.env, capture_output=True, text=True)
        text = proc.stdout if proc.returncode == 0 else proc.stderr
        for secret in self._secrets:
            text = text.replace(secret, "****")
        if proc.returncode != 0:
            sys.exit(f"命令失败：{' '.join(args[:2])}\n{text[:400]}")
        return json.loads(text)


def mask(value, keep=4):
    """只保留开头几位，用于账号、IP 等标识的掩码显示。"""
    value = value or ""
    return value[:keep] + "****" if len(value) > keep else "****"
