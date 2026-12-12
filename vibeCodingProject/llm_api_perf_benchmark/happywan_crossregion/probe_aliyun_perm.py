#!/usr/bin/env python3
"""零成本探测 Test-Aliyun 凭证（国际站 RAM 用户）的身份与 ECS 写权限。

- 凭证从仓库根 .env 的 `Test-Aliyun-AccessKey-ID` / `Test-Aliyun-AccessKey-Secret` 读取
  （键名含连字符，python-dotenv 读不到，按规则例外手写取值）；
- 以环境变量方式注入 aliyun CLI，并清掉 PROFILE / CREDENTIALS_FILE，避免走 ~/.aliyun/config.json；
- 全程不回显密钥；账号 UID 与实例标识只做掩码输出。

用法：
    vibeCodingProject/llm_api_perf_benchmark/.venv/bin/python probe_aliyun_perm.py
"""
import json
import os
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = REPO_ROOT / ".env"


def read_raw_env() -> dict:
    vals = {}
    for line in ENV_PATH.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        key, _, val = s.partition("=")
        vals[key.strip()] = val.strip().strip('"').strip("'")
    return vals


def mask_uid(text: str) -> str:
    return re.sub(r"(\d{4})\d{6,}(\d{3})", r"\1******\2", text)


def cli(args, env, timeout=90):
    r = subprocess.run(["aliyun", *args], capture_output=True, text=True,
                       env=env, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def main() -> None:
    raw = read_raw_env()
    ak = raw.get("Test-Aliyun-AccessKey-ID")
    sk = raw.get("Test-Aliyun-AccessKey-Secret")
    if not ak or not sk:
        raise SystemExit("缺少 Test-Aliyun-AccessKey-ID / Secret")

    env = dict(os.environ)
    env["ALIBABA_CLOUD_ACCESS_KEY_ID"] = ak
    env["ALIBABA_CLOUD_ACCESS_KEY_SECRET"] = sk
    for stale in ("ALIBABA_CLOUD_PROFILE", "ALIBABA_CLOUD_CREDENTIALS_FILE",
                  "ALIBABA_CLOUD_ROLE_ARN", "ALIBABA_CLOUD_ECS_METADATA"):
        env.pop(stale, None)

    print("=== 1. sts GetCallerIdentity ===")
    rc, out, err = cli(["sts", "GetCallerIdentity"], env)
    print("rc=", rc)
    print(mask_uid((out or err)[:600]))

    print("\n=== 2. ecs DescribeRegions（是否含 us-east-1）===")
    rc, out, err = cli(["ecs", "DescribeRegions"], env)
    if rc == 0:
        regions = [r["RegionId"] for r in json.loads(out)["Regions"]["Region"]]
        print("region 总数:", len(regions), "| us-east-1:", "us-east-1" in regions)
    else:
        print("rc=", rc, mask_uid(err[:300]))

    print("\n=== 3. ram ListPoliciesForUser（判断是否具备 ECS 写权限）===")
    rc, out, err = cli(["ram", "ListPoliciesForUser", "--UserName", "ai_test"], env)
    if rc == 0:
        d = json.loads(out)
        pols = d.get("Policies", {}).get("Policy", [])
        print("attached policies:", len(pols))
        for p in pols:
            print("  -", p.get("PolicyName"), "|", p.get("PolicyType"),
                  "|", p.get("AttachDate"))
    else:
        print("rc=", rc, mask_uid(err[:300]))

    print("\n=== 4. ecs DescribeAvailableResource（us-east-1 可售实例规格抽查）===")
    rc, out, err = cli(["ecs", "DescribeAvailableResource", "--RegionId", "us-east-1",
                        "--DestinationResource", "InstanceType",
                        "--InstanceChargeType", "PostPaid"], env)
    if rc == 0:
        d = json.loads(out)
        zones = d.get("AvailableZones", {}).get("AvailableZone", [])
        print("zones:", [z.get("ZoneId") for z in zones][:6])
    else:
        print("rc=", rc, mask_uid(err[:300]))

    print("\n=== 5. ecs RunInstances --DryRun（写权限判定，不产生资源）===")
    rc, out, err = cli(["ecs", "RunInstances", "--RegionId", "us-east-1",
                        "--ZoneId", "us-east-1a", "--ImageId", "aliyun_3_x64_20G_alibase_20240528.vhd",
                        "--InstanceType", "ecs.e-c1m1.large",
                        "--InstanceChargeType", "PostPaid",
                        "--InternetChargeType", "PayByTraffic",
                        "--InternetMaxBandwidthOut", "100",
                        "--Amount", "1", "--DryRun", "true"], env)
    print("rc=", rc)
    print(mask_uid((out or err)[:800]))


if __name__ == "__main__":
    main()
