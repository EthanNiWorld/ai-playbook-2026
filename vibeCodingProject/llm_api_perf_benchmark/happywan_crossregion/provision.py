#!/usr/bin/env python3
"""在 us-east-1 开通一台临时按量 ECS（美国客户端），用于 HappyWan 跨境链路实测。

与 us2sg_ttft/provision.py 的差异：
- 凭证改用仓库根 .env 的 Test-Aliyun-AccessKey-ID / Secret（国际站 RAM 用户 ai_test），
  以环境变量注入 aliyun CLI，不依赖 ~/.aliyun/config.json 的 current profile；
- 资源 ID 写入同目录 state_<region>.json（已在 .gitignore 中），不硬编码进脚本。

用法：
    ../.venv/bin/python provision.py --region us-east-1
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]  # happywan_crossregion -> llm_api_perf_benchmark -> vibeCodingProject -> 仓库根
ENV_PATH = REPO_ROOT / ".env"


def _arg(name, default):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


REGION = _arg("--region", "us-east-1")
ZONE = _arg("--zone", REGION + "a")
INSTANCE_TYPE = _arg("--type", "ecs.e-c1m1.large")
BANDWIDTH = _arg("--bandwidth", "100")
STATE = HERE / ("state_%s.json" % REGION)
NAME = "happywan-xregion-%s" % REGION


def read_creds():
    vals = {}
    for line in ENV_PATH.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        vals[k.strip()] = v.strip().strip('"').strip("'")
    ak = vals.get("Test-Aliyun-AccessKey-ID")
    sk = vals.get("Test-Aliyun-AccessKey-Secret")
    if not ak or not sk:
        raise SystemExit("缺少 Test-Aliyun-AccessKey-ID / Secret")
    env = dict(os.environ)
    env["ALIBABA_CLOUD_ACCESS_KEY_ID"] = ak
    env["ALIBABA_CLOUD_ACCESS_KEY_SECRET"] = sk
    for stale in ("ALIBABA_CLOUD_PROFILE", "ALIBABA_CLOUD_CREDENTIALS_FILE"):
        env.pop(stale, None)
    return env


CLI_ENV = read_creds()


def cli(*args, parse=True, timeout=180):
    r = subprocess.run(["aliyun", *args], capture_output=True, text=True,
                       env=CLI_ENV, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("cli failed: %s\n%s" % (" ".join(args[:4]), r.stderr[:500]))
    return json.loads(r.stdout) if parse else r.stdout


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s):
    STATE.write_text(json.dumps(s, indent=2))


def main():
    s = load_state()

    # stale-state guard：状态文件里的实例若已释放，重新开始
    if "instance_id" in s:
        d = cli("ecs", "DescribeInstances", "--RegionId", REGION,
                "--InstanceIds", json.dumps([s["instance_id"]]))
        if not d["Instances"]["Instance"]:
            print("stale state detected (instance released), resetting")
            s = {}
            save_state(s)

    if "vpc_id" not in s:
        d = cli("vpc", "CreateVpc", "--RegionId", REGION,
                "--CidrBlock", "172.16.0.0/16", "--VpcName", NAME)
        s["vpc_id"] = d["VpcId"]
        save_state(s)
        print("vpc:", s["vpc_id"])
    for _ in range(30):
        d = cli("vpc", "DescribeVpcs", "--RegionId", REGION, "--VpcId", s["vpc_id"])
        vpcs = d.get("Vpcs", {}).get("Vpc", [])
        if vpcs and vpcs[0]["Status"] == "Available":
            break
        time.sleep(2)

    if "vsw_id" not in s:
        d = cli("vpc", "CreateVSwitch", "--RegionId", REGION, "--ZoneId", ZONE,
                "--VpcId", s["vpc_id"], "--CidrBlock", "172.16.0.0/24",
                "--VSwitchName", NAME)
        s["vsw_id"] = d["VSwitchId"]
        save_state(s)
        print("vswitch:", s["vsw_id"])
    time.sleep(3)

    if "sg_id" not in s:
        d = cli("ecs", "CreateSecurityGroup", "--RegionId", REGION,
                "--VpcId", s["vpc_id"], "--SecurityGroupName", NAME)
        s["sg_id"] = d["SecurityGroupId"]
        save_state(s)
        print("sg:", s["sg_id"])

    if "image_id" not in s:
        d = cli("ecs", "DescribeImages", "--RegionId", REGION,
                "--ImageOwnerAlias", "system", "--ImageName",
                "aliyun_3_x64_20G_alibase_*", "--PageSize", "10")
        imgs = d.get("Images", {}).get("Image", [])
        if not imgs:
            raise RuntimeError("no plain aliyun3 image found")
        imgs.sort(key=lambda i: i["CreationTime"], reverse=True)
        s["image_id"] = imgs[0]["ImageId"]
        save_state(s)
        print("image:", s["image_id"])

    if "instance_id" not in s:
        d = cli("ecs", "RunInstances", "--RegionId", REGION, "--ZoneId", ZONE,
                "--ImageId", s["image_id"], "--InstanceType", INSTANCE_TYPE,
                "--SecurityGroupId", s["sg_id"], "--VSwitchId", s["vsw_id"],
                "--InstanceName", NAME, "--InstanceChargeType", "PostPaid",
                "--InternetChargeType", "PayByTraffic",
                "--InternetMaxBandwidthOut", BANDWIDTH,
                "--SystemDisk.Category", "cloud_essd",
                "--SystemDisk.Size", "40",
                "--SystemDisk.PerformanceLevel", "PL0",
                "--Amount", "1")
        s["instance_id"] = d["InstanceIdSets"]["InstanceIdSet"][0]
        s["instance_type"] = INSTANCE_TYPE
        save_state(s)
        print("instance:", s["instance_id"])

    for _ in range(60):
        d = cli("ecs", "DescribeInstances", "--RegionId", REGION,
                "--InstanceIds", json.dumps([s["instance_id"]]))
        ins = d["Instances"]["Instance"]
        if ins and ins[0]["Status"] == "Running":
            ips = ins[0].get("PublicIpAddress", {}).get("IpAddress", [])
            if ips:
                s["public_ip"] = ips[0]
                s["bandwidth_out"] = ins[0].get("InternetMaxBandwidthOut")
                save_state(s)
                print("running, public ip:", s["public_ip"],
                      "| bandwidth_out:", s["bandwidth_out"])
                break
        time.sleep(5)
    else:
        raise RuntimeError("instance not Running in time")

    for _ in range(40):
        d = cli("ecs", "DescribeCloudAssistantStatus", "--RegionId", REGION,
                "--InstanceId.1", s["instance_id"])
        sts = d.get("InstanceCloudAssistantStatusSet", {}).get(
            "InstanceCloudAssistantStatus", [])
        if sts and sts[0].get("CloudAssistantStatus") == "true":
            print("cloud assistant online")
            break
        time.sleep(5)
    else:
        raise RuntimeError("cloud assistant not online in time")

    print("PROVISION_OK")


if __name__ == "__main__":
    main()
