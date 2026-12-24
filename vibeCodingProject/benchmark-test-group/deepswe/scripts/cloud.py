#!/usr/bin/env python3
"""Provision and operate an isolated DeepSWE ECS host without exposing credentials."""
import argparse
import base64
import gzip
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

BASE_DIR = Path(__file__).resolve().parents[1]
ROOT = BASE_DIR.parents[2]
ENV_FILE = ROOT / ".env"
STATE_DIR = BASE_DIR / "results" / "cloud"
STATE_FILE = STATE_DIR / "state.json"
NAME = "deepswe-qwen4-max"
AK_NAME = "Aliyun-AccessKey-ID"
SK_NAME = "Aliyun-AccessKey-Secret"
FINISHED = {"Success", "Failed", "Cancelled", "Timeout"}


def credentials():
    values = dotenv_values(ENV_FILE)
    missing = [name for name in (AK_NAME, SK_NAME) if not values.get(name)]
    if missing:
        raise RuntimeError(f"Missing credential variables: {', '.join(missing)}")
    return values[AK_NAME], values[SK_NAME]


def mask(value, keep=4):
    value = value or ""
    return value[:keep] + "****" if len(value) > keep else "****"


def sanitize(text, secrets=()):
    for secret in secrets:
        if secret:
            text = text.replace(secret, "****")
    text = re.sub(r"(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}", r"\1.\2.x.x", text)
    text = re.sub(r"(?:llm|ws)-[A-Za-z0-9-]+\.[a-z-]+-[0-9]\.maas\.aliyuncs\.com", "<workspace-endpoint>", text)
    return text


class Aliyun:
    def __init__(self, region):
        self.region = region
        key_id, key_secret = credentials()
        self.secrets = (key_id, key_secret)
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": os.environ.get("HOME", ""),
            "ALIBABA_CLOUD_ACCESS_KEY_ID": key_id,
            "ALIBABA_CLOUD_ACCESS_KEY_SECRET": key_secret,
            "ALIBABA_CLOUD_REGION_ID": region,
        }

    def call(self, *args, timeout=120, extra_secrets=()):
        proc = subprocess.run(
            ["aliyun", *args], env=self.env, capture_output=True, text=True, timeout=timeout
        )
        text = proc.stdout if proc.returncode == 0 else proc.stderr
        text = sanitize(text, (*self.secrets, *extra_secrets))
        if proc.returncode:
            raise RuntimeError(f"Aliyun command failed ({' '.join(args[:2])}): {text[:600]}")
        return json.loads(text)


def load_state():
    return json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}


def save_state(state):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


def wait_until(label, fetch, done, timeout=600):
    deadline = time.monotonic() + timeout
    delay = 5
    while True:
        value = fetch()
        if done(value):
            return value
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out waiting for {label}: {value}")
        display = value.get("Status") if isinstance(value, dict) else value
        print(f"Waiting for {label}: {display}", flush=True)
        time.sleep(delay)
        delay = min(delay * 2, 60)


def find_image(cli):
    images = cli.call(
        "ecs", "DescribeImages", "--RegionId", cli.region,
        "--ImageOwnerAlias", "system", "--ImageName", "ubuntu_24_04_x64_20G*", "--PageSize", "20",
    )["Images"]["Image"]
    images = [item for item in images if "x64_20G_alibase" in item.get("ImageName", "")]
    if not images:
        raise RuntimeError("No Ubuntu 24.04 system image found")
    return max(images, key=lambda item: item.get("CreationDate", ""))


def price(cli, args):
    image = find_image(cli)
    result = cli.call(
        "ecs", "DescribePrice", "--RegionId", cli.region, "--ZoneId", args.zone,
        "--ResourceType", "Instance", "--InstanceType", args.instance_type,
        "--ImageId", image["ImageId"], "--PriceUnit", "Hour",
        "--InternetMaxBandwidthOut", "20", "--SystemDisk.Category", "cloud_essd",
        "--SystemDisk.Size", str(args.disk), "--SystemDisk.PerformanceLevel", "PL0",
    )["PriceInfo"]["Price"]
    print(json.dumps({
        "image_name": image.get("ImageName"), "instance_type": args.instance_type,
        "disk_gb": args.disk, "currency": result.get("Currency"),
        "original_price_per_hour": result.get("OriginalPrice"),
        "trade_price_per_hour": result.get("TradePrice"),
    }, ensure_ascii=False, indent=2))


def create(cli, args):
    state = load_state()
    region = ["--RegionId", cli.region]
    if not state.get("vpc_id"):
        state["vpc_id"] = cli.call(
            "vpc", "CreateVpc", *region, "--VpcName", f"{NAME}-vpc",
            "--CidrBlock", "192.168.0.0/16", "--ClientToken", f"{NAME}-vpc",
        )["VpcId"]
        save_state(state)
    wait_until(
        "VPC", lambda: cli.call("vpc", "DescribeVpcs", *region, "--VpcId", state["vpc_id"])["Vpcs"]["Vpc"][0]["Status"],
        lambda value: value == "Available",
    )
    if not state.get("vswitch_id"):
        state["vswitch_id"] = cli.call(
            "vpc", "CreateVSwitch", *region, "--VpcId", state["vpc_id"], "--ZoneId", args.zone,
            "--CidrBlock", "192.168.1.0/24", "--VSwitchName", f"{NAME}-vswitch",
            "--ClientToken", f"{NAME}-vswitch",
        )["VSwitchId"]
        save_state(state)
    wait_until(
        "VSwitch", lambda: cli.call("vpc", "DescribeVSwitches", *region, "--VSwitchId", state["vswitch_id"])["VSwitches"]["VSwitch"][0]["Status"],
        lambda value: value == "Available",
    )
    if not state.get("security_group_id"):
        state["security_group_id"] = cli.call(
            "ecs", "CreateSecurityGroup", *region, "--VpcId", state["vpc_id"],
            "--SecurityGroupName", f"{NAME}-sg", "--Description", "DeepSWE isolated host; no inbound rules",
        )["SecurityGroupId"]
        save_state(state)
    if not state.get("instance_id"):
        existing = cli.call("ecs", "DescribeInstances", *region, "--InstanceName", NAME)["Instances"]["Instance"]
        if existing:
            state["instance_id"] = existing[0]["InstanceId"]
        else:
            image = find_image(cli)
            created = cli.call(
                "ecs", "RunInstances", *region, "--ZoneId", args.zone,
                "--InstanceType", args.instance_type, "--ImageId", image["ImageId"],
                "--SecurityGroupId", state["security_group_id"], "--VSwitchId", state["vswitch_id"],
                "--InstanceChargeType", "PostPaid", "--InternetChargeType", "PayByTraffic",
                "--InternetMaxBandwidthOut", "95", "--SystemDisk.Category", "cloud_essd",
                "--SystemDisk.Size", str(args.disk), "--SystemDisk.PerformanceLevel", "PL0",
                "--IoOptimized", "optimized", "--InstanceName", NAME, "--HostName", NAME,
                "--Amount", "1", "--ClientToken", f"{NAME}-instance",
            )
            ids = created.get("InstanceIdSets", {}).get("InstanceIdSet", [])
            if not ids:
                raise RuntimeError("RunInstances returned no instance ID; reconcile by instance name before retrying")
            state["instance_id"] = ids[0]
            state.update(region=cli.region, zone=args.zone, instance_type=args.instance_type, disk_gb=args.disk)
        save_state(state)
    instance = wait_until(
        "ECS Running",
        lambda: cli.call("ecs", "DescribeInstances", *region, "--InstanceIds", json.dumps([state["instance_id"]]))["Instances"]["Instance"][0],
        lambda item: item.get("Status") == "Running" and bool(item.get("PublicIpAddress", {}).get("IpAddress")),
    )
    state["public_ip"] = instance["PublicIpAddress"]["IpAddress"][0]
    save_state(state)
    print(json.dumps({
        "status": instance["Status"], "instance_id": mask(state["instance_id"]),
        "public_ip": mask(state["public_ip"], 7), "instance_type": args.instance_type,
        "disk_gb": args.disk, "state_file": "results/cloud/state.json",
    }, indent=2))


def invoke(cli, instance_id, body, timeout, name, extra_secrets=()):
    content = "bash -s <<'DEEPSWE_SCRIPT'\n" + body + "\nDEEPSWE_SCRIPT\n"
    result = cli.call(
        "ecs", "RunCommand", "--RegionId", cli.region, "--InstanceId.1", instance_id,
        "--Type", "RunShellScript", "--ContentEncoding", "Base64", "--Timeout", str(timeout),
        "--Name", name, "--CommandContent", base64.b64encode(content.encode()).decode(),
        extra_secrets=extra_secrets,
    )
    return result["InvokeId"]


def run_script(cli, args):
    state = load_state()
    body = Path(args.script).read_text()
    env_lines = []
    for item in getattr(args, "env", []) or []:
        if "=" not in item:
            raise SystemExit(f"--env must be KEY=VALUE: {item}")
        key, value = item.split("=", 1)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise SystemExit(f"Invalid --env key: {key}")
        env_lines.append(f"export {key}={shlex.quote(value)}")
    if env_lines:
        body = "\n".join(env_lines) + "\n" + body
    invoke_id = invoke(cli, state["instance_id"], body, args.timeout, args.name)
    deadline = time.monotonic() + args.timeout + 120
    delay = 3
    while True:
        response = cli.call(
            "ecs", "DescribeInvocationResults", "--RegionId", cli.region,
            "--InvokeId", invoke_id, "--ContentEncoding", "PlainText",
        )
        items = response.get("Invocation", {}).get("InvocationResults", {}).get("InvocationResult", [])
        result = items[0] if items else {}
        status = result.get("InvocationStatus") or result.get("Status")
        if status in FINISHED:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Cloud Assistant wait exceeded deadline; last status={status}")
        time.sleep(delay)
        delay = min(delay * 2, 15)
    output = sanitize(result.get("Output") or "", cli.secrets)
    print(output.rstrip()[-12000:])
    print(f"Cloud Assistant status={status}; exit_code={result.get('ExitCode')}")
    if status != "Success":
        raise SystemExit(1)


def put_file(cli, args, secret=False):
    state = load_state()
    local = Path(args.local)
    body = local.read_bytes()
    encoded = base64.b64encode(body).decode()
    remote = shlex.quote(args.remote)
    mode = "600" if secret else "0644"
    command = f"mkdir -p $(dirname {remote})\nprintf '%s' {shlex.quote(encoded)} | base64 -d > {remote}\nchmod {mode} {remote}\n"
    secrets = ()
    if secret:
        secrets = (body.decode().strip().split("=", 1)[-1],)
    invoke_id = invoke(cli, state["instance_id"], command, 120, f"{NAME}-put", secrets)
    deadline = time.monotonic() + 180
    while True:
        response = cli.call(
            "ecs", "DescribeInvocationResults", "--RegionId", cli.region,
            "--InvokeId", invoke_id, "--ContentEncoding", "PlainText", extra_secrets=secrets,
        )
        items = response.get("Invocation", {}).get("InvocationResults", {}).get("InvocationResult", [])
        result = items[0] if items else {}
        status = result.get("InvocationStatus") or result.get("Status")
        if status in FINISHED:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError("File upload timed out")
        time.sleep(3)
    if status != "Success":
        raise RuntimeError(f"File upload failed with status={status}")
    print(f"Uploaded {local.name} to {args.remote}; mode={mode}")


def put_secret(cli, args):
    values = dotenv_values(ENV_FILE)
    key = values.get("DASHSCOPE_API_KEY_CN_TEST")
    if not key:
        raise RuntimeError("DASHSCOPE_API_KEY_CN_TEST is missing")
    temp = STATE_DIR / ".remote_secret"
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    temp.write_text(f"DASHSCOPE_API_KEY_CN_TEST={key}\n")
    temp.chmod(0o600)
    try:
        args.local = str(temp)
        put_file(cli, args, secret=True)
    finally:
        temp.unlink(missing_ok=True)


def wait_invocation(cli, invoke_id, timeout, label):
    deadline = time.monotonic() + timeout + 120
    delay = 3
    while True:
        response = cli.call(
            "ecs", "DescribeInvocationResults", "--RegionId", cli.region,
            "--InvokeId", invoke_id, "--ContentEncoding", "PlainText",
        )
        items = response.get("Invocation", {}).get("InvocationResults", {}).get("InvocationResult", [])
        result = items[0] if items else {}
        status = result.get("InvocationStatus") or result.get("Status")
        if status in FINISHED:
            if status != "Success":
                raise RuntimeError(f"{label} failed with status={status}")
            return result
        if time.monotonic() >= deadline:
            raise RuntimeError(f"{label} wait exceeded deadline; last status={status}")
        time.sleep(delay)
        delay = min(delay * 2, 15)


def get_file(cli, args):
    state = load_state()
    remote = shlex.quote(args.remote)
    size_cmd = f"gzip -c {remote} | base64 -w0 | wc -c\n"
    invoke_id = invoke(cli, state["instance_id"], size_cmd, 120, f"{NAME}-get-size")
    result = wait_invocation(cli, invoke_id, 120, "File size query")
    total = int((result.get("Output") or "0").strip() or "0")
    if total <= 0:
        raise RuntimeError("Remote payload is empty or missing")
    chunk_size = 16000
    parts = []
    for start in range(1, total + 1, chunk_size):
        end = min(start + chunk_size - 1, total)
        cmd = f"gzip -c {remote} | base64 -w0 | cut -c {start}-{end}\n"
        invoke_id = invoke(cli, state["instance_id"], cmd, 120, f"{NAME}-get-chunk")
        result = wait_invocation(cli, invoke_id, 120, "File chunk query")
        chunk = (result.get("Output") or "").strip()
        expected = end - start + 1
        if len(chunk) != expected:
            raise RuntimeError(
                f"Chunk {start}-{end} truncated: got {len(chunk)} chars, expected {expected}"
            )
        parts.append(chunk)
    payload = "".join(parts)
    if len(payload) != total:
        raise RuntimeError(f"Assembled payload size mismatch: {len(payload)} vs {total}")
    try:
        content = gzip.decompress(base64.b64decode(payload, validate=True))
    except (ValueError, gzip.BadGzipFile) as exc:
        raise RuntimeError("Downloaded payload is incomplete or invalid") from exc
    local = Path(args.local)
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_bytes(content)
    print(f"Downloaded {args.remote} to {local}; bytes={len(content)}; chunks={len(parts)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", default="cn-hangzhou")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "create"):
        item = sub.add_parser(command)
        item.add_argument("--zone", default="cn-hangzhou-b")
        item.add_argument("--instance-type", default="ecs.g9i.2xlarge")
        item.add_argument("--disk", type=int, default=500)
    sub.add_parser("status")
    run = sub.add_parser("run")
    run.add_argument("--script", required=True)
    run.add_argument("--timeout", type=int, default=600)
    run.add_argument("--name", default=f"{NAME}-run")
    run.add_argument("--env", action="append", default=[], metavar="KEY=VALUE",
                     help="export non-secret environment variable before running the script")
    put = sub.add_parser("put")
    put.add_argument("--local", required=True)
    put.add_argument("--remote", required=True)
    get = sub.add_parser("get")
    get.add_argument("--local", required=True)
    get.add_argument("--remote", required=True)
    secret = sub.add_parser("put-secret")
    secret.add_argument("--remote", default="/opt/deepswe/.env")
    args = parser.parse_args()
    cli = Aliyun(args.region)
    if args.command == "plan":
        price(cli, args)
    elif args.command == "create":
        create(cli, args)
    elif args.command == "run":
        run_script(cli, args)
    elif args.command == "put":
        put_file(cli, args)
    elif args.command == "get":
        get_file(cli, args)
    elif args.command == "put-secret":
        put_secret(cli, args)
    else:
        state = load_state()
        response = cli.call(
            "ecs", "DescribeInstances", "--RegionId", cli.region,
            "--InstanceIds", json.dumps([state["instance_id"]]),
        )["Instances"]["Instance"][0]
        print(json.dumps({"status": response.get("Status"), "instance_id": mask(response.get("InstanceId")),
                          "instance_type": response.get("InstanceType")}, indent=2))


if __name__ == "__main__":
    main()
