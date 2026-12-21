#!/usr/bin/env python3
"""只读盘点指定地域的阿里云资源，用于部署前确认凭证和规格。

只做查询，不创建、不修改任何资源。
输出不包含密钥值、账号 UID 和实例 ID。

用法：
    python3 check_account.py --region cn-hongkong \
        --ak-name <.env 中 AccessKey ID 的变量名> --sk-name <.env 中 Secret 的变量名>
    python3 check_account.py ... --types ecs.u1-c1m2.large,ecs.u1-c1m2.xlarge   # 查候选规格在各可用区的库存
"""
import argparse
import sys
from pathlib import Path

from aliyun_cli import Cli, load_named_keys, mask

ROOT = Path(__file__).resolve().parents[3]  # deploy/ -> model-api-hub -> vibeCodingProject -> 仓库根


def main():
    parser = argparse.ArgumentParser(description="只读盘点指定地域的阿里云资源")
    parser.add_argument("--region", required=True, help="地域 ID，如 cn-hongkong")
    parser.add_argument("--ak-name", required=True, help=".env 中 AccessKey ID 的变量名")
    parser.add_argument("--sk-name", required=True, help=".env 中 AccessKey Secret 的变量名")
    parser.add_argument("--types", help="用逗号分隔的候选规格，查它们在各可用区的可购状态")
    args = parser.parse_args()

    keys = load_named_keys(ROOT / ".env", {args.ak_name, args.sk_name})
    missing = [name for name in (args.ak_name, args.sk_name) if not keys.get(name)]
    if missing:
        sys.exit(f".env 中缺少变量：{', '.join(missing)}")

    cli = Cli(keys[args.ak_name], keys[args.sk_name])
    cli.env["ALIBABA_CLOUD_REGION_ID"] = args.region
    region = ["--RegionId", args.region]

    identity = cli.call("sts", "GetCallerIdentity")
    print(f"凭证类型：{identity.get('IdentityType')}，账号：{mask(identity.get('AccountId', ''))}")

    zones = [z["ZoneId"] for z in cli.call("ecs", "DescribeZones", *region)["Zones"]["Zone"]]
    print(f"可用区：{', '.join(zones)}")

    instances = cli.call("ecs", "DescribeInstances", *region)["Instances"]["Instance"]
    print(f"该地域已有云服务器：{len(instances)} 台")
    for index, inst in enumerate(instances, 1):
        print(f"  {index}. {inst.get('InstanceType')}，{inst.get('Status')}，创建于 {inst.get('CreationTime', '')[:10]}")

    vpcs = cli.call("vpc", "DescribeVpcs", *region)["Vpcs"]["Vpc"]
    print(f"该地域已有专有网络：{len(vpcs)} 个")

    if args.types:
        candidates = [name.strip() for name in args.types.split(",") if name.strip()]
        for zone in zones:
            buyable = []
            for instance_type in candidates:
                result = cli.call(
                    "ecs", "DescribeAvailableResource", *region,
                    "--DestinationResource", "InstanceType",
                    "--InstanceChargeType", "PostPaid",
                    "--ZoneId", zone,
                    "--InstanceType", instance_type,
                )
                status = None
                for az in result["AvailableZones"]["AvailableZone"]:
                    for group in az.get("AvailableResources", {}).get("AvailableResource", []):
                        for item in group.get("SupportedResources", {}).get("SupportedResource", []):
                            status = item.get("StatusCategory")
                if status == "WithStock":
                    buyable.append(instance_type)
            print(f"{zone} 可按量付费购买：{', '.join(buyable) or '无'}")
    else:
        types = cli.call("ecs", "DescribeInstanceTypes", *region)["InstanceTypes"]["InstanceType"]
        families = sorted({t["InstanceTypeFamily"] for t in types if t["CpuCoreCount"] in (2, 4)})
        print(f"2 核或 4 核的实例族共 {len(families)} 个，具体规格用 --types 查库存")


if __name__ == "__main__":
    main()
