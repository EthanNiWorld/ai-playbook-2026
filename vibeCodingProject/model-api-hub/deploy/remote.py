#!/usr/bin/env python3
"""通过云助手在服务器上执行一段脚本并取回输出，不依赖 SSH。

实例 ID 从同目录的 .server_state.json 读取。脚本用 bash 执行。
输出会掩掉密钥值和 IPv4 地址，回传内容请控制在十几 KB 以内。

用法（在 deploy/ 目录下）：
    ../.venv/bin/python remote.py --region cn-hongkong --ak-name <ID 变量名> --sk-name <Secret 变量名> \
        --script <本地脚本文件> [--timeout 300]
"""
import argparse
import base64
import json
import re
import sys
import time
from pathlib import Path

from aliyun_cli import build_cli

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ENV_FILE = ROOT / ".env"
STATE_FILE = HERE / ".server_state.json"
FINISHED = {"Success", "Failed", "Cancelled", "Timeout"}


def fetch_result(cli, region, invoke_id):
    result = cli.call("ecs", "DescribeInvocationResults", "--RegionId", region, "--InvokeId", invoke_id, "--ContentEncoding", "PlainText")
    items = result.get("Invocation", {}).get("InvocationResults", {}).get("InvocationResult", [])
    return items[0] if items else {}


def main():
    parser = argparse.ArgumentParser(description="通过云助手在服务器上执行脚本")
    parser.add_argument("--region", required=True)
    parser.add_argument("--ak-name", required=True)
    parser.add_argument("--sk-name", required=True)
    parser.add_argument("--script", required=True, help="要在服务器上执行的本地脚本文件")
    parser.add_argument("--timeout", type=int, default=300, help="服务器上的执行超时秒数")
    args = parser.parse_args()

    cli = build_cli(ENV_FILE, args.ak_name, args.sk_name, args.region)
    instance_id = json.loads(STATE_FILE.read_text(encoding="utf-8"))["instance_id"]
    body = Path(args.script).read_text(encoding="utf-8")
    # 云助手默认用 sh 执行，这里强制用 bash，避免 pipefail 等特性报错
    content = "bash -s <<'MODEL_API_HUB_SCRIPT'\n" + body + "\nMODEL_API_HUB_SCRIPT\n"
    invoke_id = cli.call(
        "ecs", "RunCommand", "--RegionId", args.region, "--InstanceId.1", instance_id,
        "--Type", "RunShellScript", "--ContentEncoding", "Base64", "--Timeout", str(args.timeout),
        "--Name", "model-api-hub", "--CommandContent", base64.b64encode(content.encode("utf-8")).decode("ascii"),
    )["InvokeId"]

    deadline = time.monotonic() + args.timeout + 120
    delay = 3
    while True:
        result = fetch_result(cli, args.region, invoke_id)
        status = result.get("InvocationStatus") or result.get("Status")
        if status in FINISHED:
            break
        if time.monotonic() > deadline:
            sys.exit(f"等待云助手执行结果超时，调用 ID {invoke_id}，最后的状态是 {status}")
        time.sleep(delay)
        delay = min(delay * 2, 15)

    output = result.get("Output") or ""
    if status != "Success":
        print(f"执行未成功：状态 {status}，退出码 {result.get('ExitCode')}，错误 {result.get('ErrorInfo', '')}")
    if output:
        output = re.sub(r"(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})", r"\1.\2.x.x", output)
        print(output.rstrip()[-12000:])
    sys.exit(0 if status == "Success" else 1)


if __name__ == "__main__":
    main()
