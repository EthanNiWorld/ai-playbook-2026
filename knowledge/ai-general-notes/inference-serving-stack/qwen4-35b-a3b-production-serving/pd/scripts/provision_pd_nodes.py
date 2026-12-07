#!/usr/bin/env python3
"""Provision two private-network PD lab nodes using the existing bench network.
Credentials remain in the aliyun CLI profile; resource identifiers stay in /tmp state."""
import base64
import datetime
import json
import os
import pathlib
import subprocess
import time

PROFILE = "qwen4test"
REGION = os.environ.get("QWEN4_PD_REGION", "cn-beijing")
ITYPE = os.environ.get("QWEN4_PD_ITYPE", "ecs.gn9gc.8xlarge")
AMOUNT = int(os.environ.get("QWEN4_PD_AMOUNT", "2"))
ROLE = os.environ.get("QWEN4_PD_ROLE", "prefill")
ERI = os.environ.get("QWEN4_PD_ERI", "1") == "1"
# Zero disables auto-release. Long benchmarks must use zero: a fixed 8-hour
# window previously expired during profiling and deleted the instances before
# artifacts could be retrieved. Persistent nodes still require manual cleanup
# after the task, so do not use this mode for unattended long-lived labs.
RELEASE_HOURS = float(os.environ.get("QWEN4_PD_RELEASE_HOURS", "8"))
BANDWIDTH_MBPS = os.environ.get("QWEN4_PD_BANDWIDTH_MBPS", "100")
IMAGE_NAME = "ubuntu_22_04_x64_100G_with_open_source_gpu_driver_and_cuda_alibase_20260909.vhd"
OLD_STATE = pathlib.Path("/tmp/qwen4_ecs_state.json")
NEW_STATE = pathlib.Path("/tmp/qwen4_pd_state.json")


def cli(*args):
    p = subprocess.run(["aliyun", *args, "--profile", PROFILE], capture_output=True, text=True)
    try:
        d = json.loads(p.stdout)
    except Exception:
        raise RuntimeError((p.stdout + p.stderr)[:600])
    if "error_code" in d or p.returncode:
        raise RuntimeError(json.dumps(d)[:600])
    return d


def main():
    old = json.loads(OLD_STATE.read_text())
    if REGION == old.get("region"):
        current = cli("ecs", "DescribeInstances", "--RegionId", REGION, "--InstanceIds",
                      json.dumps([old["instance_id"]]))["Instances"]["Instance"][0]
        vpc_id = current["VpcAttributes"]["VpcId"]
        vswitch = current["VpcAttributes"]["VSwitchId"]
        current_zone = current["ZoneId"]
        sg = current["SecurityGroupIds"]["SecurityGroupId"][0]
    else:
        vpcs = cli("vpc", "DescribeVpcs", "--RegionId", REGION).get("Vpcs", {}).get("Vpc", [])
        vpc = next((v for v in vpcs if v.get("IsDefault")), vpcs[0] if vpcs else None)
        if not vpc:
            vpc_id = cli("vpc", "CreateVpc", "--RegionId", REGION, "--CidrBlock", "192.168.0.0/16",
                         "--VpcName", "qwen4-pd-lab")["VpcId"]
            time.sleep(8)
        else:
            vpc_id = vpc["VpcId"]
        current_zone = None
        switches = cli("vpc", "DescribeVSwitches", "--RegionId", REGION, "--VpcId", vpc_id,
                       "--ZoneId", os.environ["QWEN4_PD_ZONE"]).get("VSwitches", {}).get("VSwitch", [])
        if not switches:
            vswitch = cli("vpc", "CreateVSwitch", "--RegionId", REGION,
                          "--ZoneId", os.environ["QWEN4_PD_ZONE"], "--VpcId", vpc_id,
                          "--CidrBlock", "192.168.1.0/24")["VSwitchId"]
            time.sleep(10)
        else:
            vswitch = switches[0]["VSwitchId"]
        groups = cli("ecs", "DescribeSecurityGroups", "--RegionId", REGION,
                     "--VpcId", vpc_id).get("SecurityGroups", {}).get("SecurityGroup", [])
        if not groups:
            sg = cli("ecs", "CreateSecurityGroup", "--RegionId", REGION, "--VpcId", vpc_id,
                     "--SecurityGroupName", "qwen4-pd-lab", "--SecurityGroupType", "normal",
                     )["SecurityGroupId"]
        else:
            sg = groups[0]["SecurityGroupId"]
    zone = os.environ.get("QWEN4_PD_ZONE", current_zone)
    if current_zone is not None and zone != current_zone:
        switches = cli("vpc", "DescribeVSwitches", "--RegionId", REGION, "--VpcId", vpc_id,
                       "--ZoneId", zone).get("VSwitches", {}).get("VSwitch", [])
        if switches:
            vswitch = switches[0]["VSwitchId"]
        else:
            import ipaddress
            all_vs = cli("vpc", "DescribeVSwitches", "--RegionId", REGION,
                         "--VpcId", vpc_id).get("VSwitches", {}).get("VSwitch", [])
            used = [ipaddress.ip_network(v["CidrBlock"]) for v in all_vs]
            new_cidr = next(str(c) for i in range(1, 255)
                            if not any((c := ipaddress.ip_network(f"192.168.{i}.0/24")).overlaps(u)
                                       for u in used))
            vswitch = cli("vpc", "CreateVSwitch", "--RegionId", REGION, "--ZoneId", zone,
                          "--VpcId", vpc_id, "--CidrBlock", new_cidr)["VSwitchId"]
            time.sleep(10)
    vpc = cli("vpc", "DescribeVpcs", "--RegionId", REGION, "--VpcId", vpc_id)["Vpcs"]["Vpc"][0]
    cidr = vpc["CidrBlock"]
    # Lab-only east-west traffic; no new public ingress.
    try:
        cli("ecs", "AuthorizeSecurityGroup", "--RegionId", REGION, "--SecurityGroupId", sg,
            "--IpProtocol", "tcp", "--PortRange", "1/65535", "--SourceCidrIp", cidr,
            "--Policy", "accept", "--Description", "qwen4 PD lab private east-west")
    except RuntimeError as e:
        if "already exists" not in str(e).lower():
            raise
    image = cli("ecs", "DescribeImages", "--RegionId", REGION, "--ImageOwnerAlias", "system",
                "--ImageName", IMAGE_NAME)["Images"]["Image"][0]["ImageId"]
    pub = pathlib.Path("/tmp/qwen4-ecs-key.pub").read_text().strip()
    userdata = base64.b64encode((
        "#cloud-config\nruncmd:\n"
        " - mkdir -p /root/.ssh && chmod 700 /root/.ssh\n"
        f" - echo '{pub}' >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys\n"
    ).encode()).decode()
    # Only add AutoReleaseTime when a non-zero window was explicitly requested.
    release_args = []
    if RELEASE_HOURS > 0:
        release = (datetime.datetime.now(datetime.timezone.utc)
                   + datetime.timedelta(hours=RELEASE_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        release_args = ["--AutoReleaseTime", release]
    spot_args = ["--SpotStrategy", "SpotAsPriceWithCapacityLimit"] \
        if os.environ.get("QWEN4_PD_SPOT") == "1" else []
    # For gn9gc labs prefer QWEN4_PD_ERI=0 and create a HighPerformance
    # auxiliary ERI afterwards. Modifying the primary NIC to HighPerformance
    # returned API success but remained Standard in our reproduction.
    if ERI:
        nic_args = ["--NetworkInterface.1.InstanceType", "Primary",
                   "--NetworkInterface.1.VSwitchId", vswitch,
                   "--NetworkInterface.1.SecurityGroupId", sg,
                   "--NetworkInterface.1.NetworkInterfaceTrafficMode", "HighPerformance"]
    else:
        nic_args = ["--VSwitchId", vswitch, "--SecurityGroupId", sg]
    d = cli("ecs", "RunInstances", "--RegionId", REGION, "--ZoneId", zone,
            "--InstanceType", ITYPE, "--ImageId", image, "--InstanceName", "qwen4-pd-node",
            *nic_args, "--UserData", userdata,
            "--InstanceChargeType", "PostPaid", "--InternetChargeType", "PayByTraffic",
            "--InternetMaxBandwidthOut", BANDWIDTH_MBPS, *release_args,
            "--SystemDisk.Category", "cloud_essd", "--SystemDisk.Size", "100",
            "--SystemDisk.PerformanceLevel", "PL0",
            "--DataDisk.1.Category", "cloud_essd", "--DataDisk.1.Size", "500",
            "--DataDisk.1.PerformanceLevel", "PL0", "--DataDisk.1.DeleteWithInstance", "true",
            "--Amount", str(AMOUNT), *spot_args)
    ids = d["InstanceIdSets"]["InstanceIdSet"]
    nodes = []
    for _ in range(90):
        time.sleep(10)
        xs = cli("ecs", "DescribeInstances", "--RegionId", REGION,
                 "--InstanceIds", json.dumps(ids))["Instances"]["Instance"]
        if len(xs) == AMOUNT and all(x["Status"] == "Running" for x in xs):
            xs = sorted(xs, key=lambda x: x["InstanceId"])
            roles = (ROLE,) if AMOUNT == 1 else ("prefill", "decode")
            for role, x in zip(roles, xs):
                nodes.append({"role": role, "instance_id": x["InstanceId"],
                              "private_ip": x["VpcAttributes"]["PrivateIpAddress"]["IpAddress"][0],
                              "auto_release": x.get("AutoReleaseTime")})
            break
    if len(nodes) != AMOUNT:
        raise RuntimeError("PD nodes did not become ready")
    if os.environ.get("QWEN4_PD_APPEND") == "1" and NEW_STATE.exists():
        state = json.loads(NEW_STATE.read_text())
        state["nodes"].extend(nodes)
    else:
        state = {"region": REGION, "sg_id": sg, "eri": ERI, "nodes": nodes}
    NEW_STATE.write_text(json.dumps(state))
    print("AutoReleaseTime values:", [n.get("auto_release") for n in nodes])


if __name__ == "__main__":
    main()
