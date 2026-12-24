#!/usr/bin/env python3
"""在指定地域创建一台运行平台的服务器及配套网络资源，或先只估算价格。

创建的资源：1 个专有网络、1 个交换机、1 个安全组（只放行本机公网出口的 22 端口）、
1 对 SSH 密钥（本机已有则复用）、1 台按量付费服务器。
不修改账号里已有的任何资源。已创建的资源记在 deploy/.server_state.json（不入库），重跑时跳过。

用法（在 deploy/ 目录下）：
    python3 create_server.py plan   --region cn-hongkong --zone cn-hongkong-b --ak-name <ID 变量名> --sk-name <Secret 变量名>
    python3 create_server.py create --region cn-hongkong --zone cn-hongkong-b --ak-name <ID 变量名> --sk-name <Secret 变量名>
    python3 create_server.py create ... --instance-type ecs.u1-c1m2.large
"""
import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from aliyun_cli import build_cli, mask

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]  # deploy/ -> model-api-hub -> vibeCodingProject -> 仓库根
ENV_FILE = ROOT / ".env"
STATE_FILE = HERE / ".server_state.json"
KEY_PATH = Path.home() / ".ssh" / "model-api-hub-deploy"
NAME = "model-api-hub"
# 系统盘统一 500 GiB：40 GiB 在装 Docker 与拉取镜像后余量过小，不得以更小值开机
SYSTEM_DISK_SIZE = "500"
VPC_CIDR = "192.168.0.0/16"
VSWITCH_CIDR = "192.168.1.0/24"


def load_state():
    return json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def wait_until(desc, fetch, is_done, timeout=300):
    """轮询到完成信号出现或超时为止，间隔从 5 秒起逐步加长，最长 60 秒。"""
    deadline = time.monotonic() + timeout
    delay = 5
    while True:
        value = fetch()
        if is_done(value):
            return value
        if time.monotonic() > deadline:
            sys.exit(f"等待超时：{desc}，最后的状态是 {value}")
        print(f"  等待{desc}，当前状态 {value}")
        time.sleep(delay)
        delay = min(delay * 2, 60)


def find_image(cli, region):
    images = cli.call(
        "ecs", "DescribeImages", "--RegionId", region, "--ImageOwnerAlias", "system",
        "--ImageName", "ubuntu_24_04_x64_20G*", "--PageSize", "20",
    )["Images"]["Image"]
    # ImageName 的通配匹配不准确，这里再按名字筛掉自带 GPU 驱动的镜像
    images = [item for item in images if "x64_20G_alibase" in item.get("ImageName", "")]
    if not images:
        sys.exit("没有找到 Ubuntu 24.04 的系统镜像")
    newest = max(images, key=lambda item: item.get("CreationDate", ""))
    return newest["ImageId"], newest.get("ImageName", "")


def show_price(cli, args, image_id):
    price = cli.call(
        "ecs", "DescribePrice", "--RegionId", args.region, "--ResourceType", "Instance",
        "--InstanceType", args.instance_type, "--ImageId", image_id, "--PriceUnit", "Hour",
        "--InternetMaxBandwidthOut", "95", "--SystemDisk.Category", "cloud_essd",
        "--SystemDisk.Size", SYSTEM_DISK_SIZE, "--SystemDisk.PerformanceLevel", "PL0",
    )["PriceInfo"]["Price"]
    print(f"预估费用：原价 {price.get('OriginalPrice')}，折扣价 {price.get('TradePrice')}，币种 {price.get('Currency')}")


def ensure_key_pair(cli, region):
    """指定地域已有这把密钥就直接复用，不读本地文件；否则把本机公钥导入，本机没有密钥时先生成。"""
    key_name = f"{NAME}-deploy"
    pairs = cli.call("ecs", "DescribeKeyPairs", "--RegionId", region, "--KeyPairName", key_name)["KeyPairs"]["KeyPair"]
    if key_name in [item["KeyPairName"] for item in pairs]:
        print("指定地域已有这把 SSH 公钥，直接复用")
        return key_name

    public_key = KEY_PATH.with_suffix(".pub")
    # 本机可能禁止对 ~/.ssh 做状态检查，所以用直接读取代替判断文件是否存在
    try:
        public_key_body = public_key.read_text(encoding="utf-8").strip()
    except OSError:
        public_key_body = None
    if not public_key_body:
        try:
            subprocess.run(
                ["ssh-keygen", "-t", "ed25519", "-N", "", "-C", NAME, "-f", str(KEY_PATH)],
                check=True, capture_output=True, text=True,
            )
        except subprocess.CalledProcessError as err:
            sys.exit(
                f"本机没有 SSH 密钥且自动生成失败：{err.stderr.strip()[:200]}\n"
                f"请在终端手动执行：ssh-keygen -t ed25519 -N '' -C {NAME} -f {KEY_PATH}"
            )
        public_key_body = public_key.read_text(encoding="utf-8").strip()
        print("已在本机生成 SSH 密钥对")
    cli.call(
        "ecs", "ImportKeyPair", "--RegionId", region, "--KeyPairName", key_name,
        "--PublicKeyBody", public_key_body,
    )
    print("已把 SSH 公钥导入指定地域")
    return key_name


def current_public_ip():
    for url in ("https://ifconfig.me/ip", "https://ipinfo.io/ip"):
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                address = resp.read().decode("utf-8").strip()
            if address.count(".") == 3:
                return address
        except OSError:
            continue
    sys.exit("取不到本机公网出口地址，无法设置安全组白名单")


def create(args):
    cli = build_cli(ENV_FILE, args.ak_name, args.sk_name, args.region)
    state = load_state()
    region = ["--RegionId", args.region]
    image_id, image_name = find_image(cli, args.region)
    print(f"系统镜像：{image_name}")
    key_name = ensure_key_pair(cli, args.region)
    public_ip = current_public_ip()
    print(f"安全组只放行本机公网出口 {mask(public_ip, 7)} 的 22 端口")

    if not state.get("vpc_id"):
        state["vpc_id"] = cli.call(
            "vpc", "CreateVpc", *region, "--VpcName", f"{NAME}-vpc", "--CidrBlock", VPC_CIDR, "--ClientToken", f"{NAME}-vpc",
        )["VpcId"]
        save_state(state)
    wait_until(
        "专有网络就绪",
        lambda: cli.call("vpc", "DescribeVpcs", *region, "--VpcId", state["vpc_id"])["Vpcs"]["Vpc"][0]["Status"],
        lambda status: status == "Available",
    )

    if not state.get("vswitch_id"):
        state["vswitch_id"] = cli.call(
            "vpc", "CreateVSwitch", *region, "--VpcId", state["vpc_id"], "--ZoneId", args.zone,
            "--CidrBlock", VSWITCH_CIDR, "--VSwitchName", f"{NAME}-vswitch", "--ClientToken", f"{NAME}-vswitch",
        )["VSwitchId"]
        save_state(state)
    wait_until(
        "交换机就绪",
        lambda: cli.call("vpc", "DescribeVSwitches", *region, "--VSwitchId", state["vswitch_id"])["VSwitches"]["VSwitch"][0]["Status"],
        lambda status: status == "Available",
    )

    if not state.get("security_group_id"):
        state["security_group_id"] = cli.call(
            "ecs", "CreateSecurityGroup", *region, "--VpcId", state["vpc_id"],
            "--SecurityGroupName", f"{NAME}-sg", "--Description", "model-api-hub: SSH only from admin IP",
        )["SecurityGroupId"]
        cli.call(
            "ecs", "AuthorizeSecurityGroup", *region, "--SecurityGroupId", state["security_group_id"],
            "--IpProtocol", "tcp", "--PortRange", "22/22", "--SourceCidrIp", f"{public_ip}/32", "--Priority", "1",
        )
        save_state(state)
    print("安全组已就绪")

    if not state.get("instance_id"):
        # 上一次运行可能在创建成功后中断，先按名称找已创建的服务器，避免重复创建
        existing = cli.call("ecs", "DescribeInstances", *region, "--InstanceName", NAME)["Instances"]["Instance"]
        if existing:
            state["instance_id"] = existing[0]["InstanceId"]
            print("发现已创建的同名服务器，直接使用")
        else:
            show_price(cli, args, image_id)
            created = cli.call(
                "ecs", "RunInstances", *region, "--ZoneId", args.zone, "--InstanceType", args.instance_type,
                "--ImageId", image_id, "--SecurityGroupId", state["security_group_id"], "--VSwitchId", state["vswitch_id"],
                "--InstanceChargeType", "PostPaid", "--InternetChargeType", "PayByTraffic", "--InternetMaxBandwidthOut", "95",
                "--SystemDisk.Category", "cloud_essd", "--SystemDisk.Size", SYSTEM_DISK_SIZE, "--SystemDisk.PerformanceLevel", "PL0",
                "--IoOptimized", "optimized", "--KeyPairName", key_name,
                "--InstanceName", NAME, "--HostName", NAME, "--Amount", "1", "--ClientToken", f"{NAME}-instance",
            )
            id_sets = created.get("InstanceIdSets", {})
            instance_ids = id_sets.get("InstanceIdSet") or id_sets.get("InstanceId") or []
            if not instance_ids:
                sys.exit(f"创建服务器的返回结果里没有实例 ID：{json.dumps(created, ensure_ascii=False)[:300]}")
            state["instance_id"] = instance_ids[0]
            state.update(zone=args.zone, instance_type=args.instance_type, image_id=image_id)
            print("服务器已提交创建")
        save_state(state)

    instance = wait_until(
        "服务器启动",
        lambda: cli.call("ecs", "DescribeInstances", *region, "--InstanceIds", json.dumps([state["instance_id"]]))["Instances"]["Instance"][0],
        lambda item: item.get("Status") == "Running" and bool(item.get("PublicIpAddress", {}).get("IpAddress")),
        timeout=600,
    )
    state["public_ip"] = instance["PublicIpAddress"]["IpAddress"][0]
    save_state(state)
    print(f"服务器已运行：{args.instance_type}，{args.zone}，公网地址 {mask(state['public_ip'], 7)}")
    print(f"资源记录已写入 {STATE_FILE.name}（该文件不入库）")


def main():
    parser = argparse.ArgumentParser(description="创建运行平台的服务器")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("plan", "查看系统镜像并估算费用"), ("key", "把本机 SSH 公钥导入指定地域"), ("create", "创建网络资源和服务器")):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--region", required=True, help="地域 ID，如 cn-hongkong")
        sub.add_argument("--zone", required=True, help="可用区 ID，如 cn-hongkong-b")
        sub.add_argument("--ak-name", required=True, help=".env 中 AccessKey ID 的变量名")
        sub.add_argument("--sk-name", required=True, help=".env 中 AccessKey Secret 的变量名")
        sub.add_argument("--instance-type", default="ecs.u1-c1m2.large", help="实例规格，默认 2 核 4 GiB")
    args = parser.parse_args()

    if args.command == "plan":
        cli = build_cli(ENV_FILE, args.ak_name, args.sk_name, args.region)
        image_id, image_name = find_image(cli, args.region)
        print(f"系统镜像：{image_name}")
        show_price(cli, args, image_id)
    elif args.command == "key":
        cli = build_cli(ENV_FILE, args.ak_name, args.sk_name, args.region)
        ensure_key_pair(cli, args.region)
    else:
        create(args)


if __name__ == "__main__":
    main()
