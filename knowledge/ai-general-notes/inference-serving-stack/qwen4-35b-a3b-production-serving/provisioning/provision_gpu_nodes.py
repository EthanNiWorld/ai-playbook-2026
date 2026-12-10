#!/usr/bin/env python3
"""Provision GPU ECS nodes for the Qwen4 serving labs from the local machine.

Covers the five provisioning rules of this project:
  a. 200GB system disk (the stock driver image ships a 100GB root disk);
  b. eRDMA through an auxiliary HighPerformance ERI (Mooncake / PD need RDMA);
  c. pay-by-traffic public bandwidth, sized so the model download is not NIC-bound;
  d. a multi-node model download plan (speed test -> split -> merge, see download_model.py);
  e. DCGM exporter on every node for AgentX bottleneck attribution.
Credentials stay in the aliyun CLI profile; resource identifiers stay in /tmp state and
never enter the repository. Nothing here releases instances: cleanup is a manual step.

Required: GPU_ZONE. Everything else has a lab default.
  GPU_PROFILE=qwen4test GPU_ZONE=<zone> python3 provision_gpu_nodes.py
  GPU_STATE=/tmp/qwen4_gpu_state.json python3 provision_gpu_nodes.py status
  GPU_AMOUNT=<n> python3 provision_gpu_nodes.py resume   # attach ERI / init on an existing state
  GPU_AMOUNT=1 GPU_ROLES=decode python3 provision_gpu_nodes.py add   # append node(s) to the state
"""
import base64
import datetime
import json
import os
import pathlib
import sys
import time

from gpu_remote import STATE, cli, push_script, run_on

PROFILE = os.environ.get("GPU_PROFILE", "qwen4test")
REGION = os.environ.get("GPU_REGION", "us-east-1")
ZONE = os.environ.get("GPU_ZONE", "")
ITYPE = os.environ.get("GPU_ITYPE", "ecs.gn9gc.8xlarge")
AMOUNT = int(os.environ.get("GPU_AMOUNT", "2"))
ROLES = [r for r in os.environ.get("GPU_ROLES", "").split(",") if r]
NAME = os.environ.get("GPU_NAME", "qwen4-gpu")
# a. System disk: the image is 100GB; 200GB leaves room for docker images and logs.
SYSTEM_DISK_GB = os.environ.get("GPU_SYSTEM_DISK_GB", "200")
SYSTEM_DISK_PL = os.environ.get("GPU_SYSTEM_DISK_PL", "PL1")
DATA_DISK_GB = os.environ.get("GPU_DATA_DISK_GB", "500")
# c. PayByTraffic only bills egress; inbound equals the purchased peak when it exceeds
# 10 Mbit/s (capped by instance type and the 5 Gbit/s regional sum for traffic billing).
# 99 is the ceiling for this account (RunInstances rejects InternetMaxBandwidthOut >= 100:
# "must be less than 100 M"; a higher peak needs a ticket). ~12 MB/s per node, so the 60GB
# FP8 checkpoint takes ~80 min on one node or ~40 min with two (download_model.py plan).
BANDWIDTH_MBPS = os.environ.get("GPU_BANDWIDTH_MBPS", "99")
# b. Verified path on gn9gc: create the instance with a Standard primary NIC, then attach a
# HighPerformance auxiliary ERI without NetworkCardIndex. Changing the primary NIC's mode
# returned API success but stayed Standard in our reproduction.
ERDMA = os.environ.get("GPU_ERDMA", "1") == "1"
ERI_PREFIX = os.environ.get("GPU_ERI_PREFIX", "24")
# Zero (default) disables auto-release: a fixed window previously deleted nodes mid-benchmark.
RELEASE_HOURS = float(os.environ.get("GPU_RELEASE_HOURS", "0"))
SPOT = os.environ.get("GPU_SPOT") == "1"
SKIP_INIT = os.environ.get("GPU_SKIP_INIT") == "1"
FORCE_INIT = os.environ.get("GPU_FORCE_INIT") == "1"
# Optional container registry mirrors for regions where Docker Hub is unreachable; comma separated.
DOCKER_MIRRORS = os.environ.get("GPU_DOCKER_MIRRORS", "")
VPC_ID = os.environ.get("GPU_VPC_ID", "")
VSWITCH_ID = os.environ.get("GPU_VSWITCH_ID", "")
SG_ID = os.environ.get("GPU_SG_ID", "")
IMAGE_NAME = os.environ.get(
    "GPU_IMAGE_NAME",
    "ubuntu_22_04_x64_100G_with_open_source_gpu_driver_and_cuda_alibase_20260909.vhd")
SSH_PUB = pathlib.Path(os.environ.get("GPU_SSH_PUB", "/tmp/qwen4-ecs-key.pub"))
NODE_INIT = pathlib.Path(__file__).with_name("node_init.sh")
# Optional: start from a saved custom image and restore the data disk from a
# snapshot instead of creating an empty one. A restored disk is never formatted.
IMAGE_ID = os.environ.get("GPU_IMAGE_ID", "")
DATA_SNAPSHOT_ID = os.environ.get("GPU_DATA_SNAPSHOT_ID", "")
MOUNT_SCRIPT = pathlib.Path(__file__).with_name("mount_snapshot_disk.sh")


def call(*args):
    return cli(REGION, *args, profile=PROFILE)


def resolve_network():
    """Reuse given ids, otherwise the default (or only) VPC, a vswitch in ZONE and an existing SG."""
    if VPC_ID and VSWITCH_ID and SG_ID:
        return VPC_ID, VSWITCH_ID, SG_ID
    vpcs = call("vpc", "DescribeVpcs", "--RegionId", REGION, "--PageSize", "50").get("Vpcs", {}).get("Vpc", [])
    default = [v for v in vpcs if v.get("IsDefault")]
    # cn-beijing has no default VPC in this account; a single non-default VPC is unambiguous.
    pool = default or (vpcs if len(vpcs) == 1 else [])
    if not pool:
        raise SystemExit("no default/unique VPC; set GPU_VPC_ID / GPU_VSWITCH_ID / GPU_SG_ID")
    vpc = pool[0]["VpcId"]
    switches = call("vpc", "DescribeVSwitches", "--RegionId", REGION, "--VpcId", vpc,
                    "--ZoneId", ZONE).get("VSwitches", {}).get("VSwitch", [])
    if not switches:
        raise SystemExit(f"no vswitch in zone {ZONE}; create one or set GPU_VSWITCH_ID")
    groups = call("ecs", "DescribeSecurityGroups", "--RegionId", REGION, "--VpcId", vpc,
                  "--SecurityGroupType", "normal").get("SecurityGroups", {}).get("SecurityGroup", [])
    sg = groups[0]["SecurityGroupId"] if groups else call(
        "ecs", "CreateSecurityGroup", "--RegionId", REGION, "--VpcId", vpc,
        "--SecurityGroupName", f"{NAME}-lab", "--SecurityGroupType", "normal")["SecurityGroupId"]
    return vpc, switches[0]["VSwitchId"], sg


def allow_vpc_east_west(sg, vpc):
    """Lab-only: RDMA, DCGM 9400 and the model-part merge all stay inside the VPC."""
    cidr = call("vpc", "DescribeVpcs", "--RegionId", REGION, "--VpcId", vpc)["Vpcs"]["Vpc"][0]["CidrBlock"]
    for proto in ("tcp", "udp"):
        # udp covers RoCE 4791; IpProtocol=all rejected every PortRange form we tried.
        try:
            call("ecs", "AuthorizeSecurityGroup", "--RegionId", REGION, "--SecurityGroupId", sg,
                 "--IpProtocol", proto, "--PortRange", "1/65535", "--SourceCidrIp", cidr,
                 "--Policy", "accept", "--Description", "qwen4 lab private east-west")
        except RuntimeError as e:
            if "already exists" not in str(e).lower() and "Duplicate" not in str(e):
                raise


def run_instances(vswitch, sg):
    if IMAGE_ID:
        image = IMAGE_ID
    else:
        image = call("ecs", "DescribeImages", "--RegionId", REGION, "--ImageOwnerAlias", "system",
                     "--ImageName", IMAGE_NAME)["Images"]["Image"][0]["ImageId"]
    args = ["ecs", "RunInstances", "--RegionId", REGION, "--ZoneId", ZONE,
            "--InstanceType", ITYPE, "--ImageId", image, "--InstanceName", NAME,
            "--VSwitchId", vswitch, "--SecurityGroupId", sg,
            "--InstanceChargeType", "PostPaid",
            # c. PayByTraffic: no idle bandwidth fee, the peak is only an upper bound.
            "--InternetChargeType", "PayByTraffic", "--InternetMaxBandwidthOut", BANDWIDTH_MBPS,
            # a. 200GB system disk.
            "--SystemDisk.Category", "cloud_essd", "--SystemDisk.Size", SYSTEM_DISK_GB,
            "--SystemDisk.PerformanceLevel", SYSTEM_DISK_PL,
            "--Amount", str(AMOUNT)]
    if not DATA_SNAPSHOT_ID:
        args += ["--DataDisk.1.Category", "cloud_essd", "--DataDisk.1.Size", DATA_DISK_GB,
                 "--DataDisk.1.PerformanceLevel", "PL0", "--DataDisk.1.DeleteWithInstance", "true"]
    # Optional SSH key; Cloud Assistant is the primary channel so this may be absent.
    if SSH_PUB.exists():
        pub = SSH_PUB.read_text().strip()
        args += ["--UserData", base64.b64encode((
            "#cloud-config\nruncmd:\n"
            " - mkdir -p /root/.ssh && chmod 700 /root/.ssh\n"
            f" - echo '{pub}' >> /root/.ssh/authorized_keys && chmod 600 /root/.ssh/authorized_keys\n"
        ).encode()).decode()]
    if RELEASE_HOURS > 0:
        release = (datetime.datetime.now(datetime.timezone.utc)
                   + datetime.timedelta(hours=RELEASE_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        args += ["--AutoReleaseTime", release]
    if SPOT:
        args += ["--SpotStrategy", "SpotAsPriceWithCapacityLimit"]
    return call(*args)["InstanceIdSets"]["InstanceIdSet"]


def describe(ids):
    xs = call("ecs", "DescribeInstances", "--RegionId", REGION, "--InstanceIds", json.dumps(ids))["Instances"]["Instance"]
    return sorted(xs, key=lambda x: x["InstanceId"])


def wait_running(ids):
    for _ in range(90):
        time.sleep(10)
        xs = describe(ids)
        if len(xs) == len(ids) and all(x["Status"] == "Running" for x in xs):
            return xs
    raise SystemExit("instances did not reach Running within 15 minutes")


def attach_eri(node, vswitch, sg):
    """b. Create a HighPerformance auxiliary ERI and hot-attach it; index must be omitted."""
    # CreateNetworkInterface is an ECS API (the CLI's vpc product has no such call).
    # Reuse a same-named ENI so an interrupted run does not stack auxiliary NICs on the node
    # (ecs.gn9gc.8xlarge accepts one ERI per instance: EniPerInstanceLimitExceeded on a second one).
    # Filter by name here; the API's own name filter returned nothing in our run.
    name = f"{NAME}-eri-{node['index']}"
    found = [n for n in call("ecs", "DescribeNetworkInterfaces", "--RegionId", REGION,
                             "--VSwitchId", vswitch, "--PageSize", "50")
             .get("NetworkInterfaceSets", {}).get("NetworkInterfaceSet", [])
             if n.get("NetworkInterfaceName") == name]
    eni = found[0]["NetworkInterfaceId"] if found else call(
        "ecs", "CreateNetworkInterface", "--RegionId", REGION, "--VSwitchId", vswitch,
        "--SecurityGroupId", sg, "--NetworkInterfaceName", name,
        "--NetworkInterfaceTrafficMode", "HighPerformance",
        "--Description", "qwen4 eRDMA auxiliary NIC")["NetworkInterfaceId"]

    def describe_eni():
        d = call("ecs", "DescribeNetworkInterfaces", "--RegionId", REGION, "--NetworkInterfaceId", eni)
        return d["NetworkInterfaceSets"]["NetworkInterfaceSet"][0]

    for _ in range(12):
        time.sleep(3)
        if describe_eni()["Status"] in ("Available", "InUse"):
            break
    n = describe_eni()
    if n["Status"] != "InUse" or n.get("InstanceId") != node["instance_id"]:
        call("ecs", "AttachNetworkInterface", "--RegionId", REGION, "--InstanceId", node["instance_id"],
             "--NetworkInterfaceId", eni)
    for _ in range(12):
        time.sleep(3)
        n = describe_eni()
        if n["Status"] == "InUse":
            # The instance never configures this address by itself; node_init.sh does.
            node["eni_id"] = eni
            # The response gives a bare IPv4 string here; tolerate the list form too.
            ip = n.get("PrivateIpAddress")
            node["eri_ip"] = ip["IpAddress"][0] if isinstance(ip, dict) else ip
            # Trust the read-back, not the create request: a Standard NIC would never enumerate erdma_0.
            node["eri_traffic_mode"] = n.get("NetworkInterfaceTrafficMode")
            return
    raise SystemExit(f"ERI {eni} for {node['instance_id']} did not reach InUse")


def attach_snapshot_disk(node):
    """Create the data disk from the snapshot and attach it; never formats anything."""
    name = f"{NAME}-data-{node['index']}"

    def find():
        disks = call("ecs", "DescribeDisks", "--RegionId", REGION, "--ZoneId", ZONE, "--PageSize", "100")
        return [d for d in disks.get("Disks", {}).get("Disk", []) if d.get("DiskName") == name]

    found = find()
    disk = found[0]["DiskId"] if found else call(
        "ecs", "CreateDisk", "--RegionId", REGION, "--ZoneId", ZONE, "--SnapshotId", DATA_SNAPSHOT_ID,
        "--DiskName", name, "--DiskCategory", "cloud_essd")["DiskId"]
    for _ in range(60):
        d = call("ecs", "DescribeDisks", "--RegionId", REGION, "--DiskIds", json.dumps([disk]))
        d = d["Disks"]["Disk"][0]
        # The API reports "In_use" for an attached disk.
        if d["Status"].lower() in ("available", "in_use"):
            break
        time.sleep(5)
    if d["Status"].lower() == "available":
        call("ecs", "AttachDisk", "--RegionId", REGION, "--InstanceId", node["instance_id"], "--DiskId", disk)
    for _ in range(60):
        time.sleep(5)
        d = call("ecs", "DescribeDisks", "--RegionId", REGION, "--DiskIds", json.dumps([disk]))
        d = d["Disks"]["Disk"][0]
        if d["Status"].lower() == "in_use":
            # DeleteWithInstance is not a CreateDisk parameter; set it once attached.
            call("ecs", "ModifyDiskAttribute", "--RegionId", REGION, "--DiskId", disk,
                 "--DeleteWithInstance", "true")
            node["data_disk_id"] = disk
            return
    raise SystemExit(f"data disk {disk} did not attach to {node['instance_id']}")


def mount_snapshot_disk(state, node):
    """Mount the restored data disk by UUID before node_init.sh, which formats an unmounted disk."""
    push_script(state["region"], node["instance_id"], "/root/mount_snapshot_disk.sh", MOUNT_SCRIPT.read_text())
    status, out = run_on(state["region"], node["instance_id"],
                         f"SIZE_G={DATA_DISK_GB} MNT=/data bash /root/mount_snapshot_disk.sh", timeout=300)
    print(f"--- node {node['index']} data disk mount: {status}")
    print("\n".join(out.strip().splitlines()[-15:]))
    if status != "Success":
        raise SystemExit("data disk not mounted; stopping before node_init.sh")
    node["data_mounted"] = True


def init_nodes(state):
    script = NODE_INIT.read_text()
    for n in state["nodes"]:
        if n.get("inited") and not FORCE_INIT:
            continue
        push_script(state["region"], n["instance_id"], "/root/node_init.sh", script)
        env = (f"ERI_IP={n.get('eri_ip', '')} ERI_PREFIX={ERI_PREFIX} DATA_DISK_GB={DATA_DISK_GB} "
               f"SYSTEM_DISK_GB={SYSTEM_DISK_GB} DOCKER_REGISTRY_MIRRORS={DOCKER_MIRRORS}")
        if DATA_SNAPSHOT_ID:
            env += " DATA_DISK_KEEP=1"
        status, out = run_on(state["region"], n["instance_id"],
                             f"{env} bash /root/node_init.sh", timeout=900)
        n["inited"] = status == "Success"
        STATE.write_text(json.dumps(state, indent=2))
        print(f"--- node {n['index']} ({n.get('role')}) init: {status}")
        print("\n".join(out.strip().splitlines()[-25:]))


def provision():
    if not ZONE and not VSWITCH_ID:
        raise SystemExit("GPU_ZONE (or GPU_VSWITCH_ID) is required")
    vpc, vswitch, sg = resolve_network()
    allow_vpc_east_west(sg, vpc)
    ids = run_instances(vswitch, sg)
    print("created:", ids)
    # Record ids before waiting so an interrupted run can always be resumed or cleaned up.
    state = {"profile": PROFILE, "region": REGION, "zone": ZONE, "vpc_id": vpc, "vswitch_id": vswitch,
             "sg_id": sg, "eri": ERDMA, "nodes": []}
    STATE.write_text(json.dumps(state, indent=2))
    add_nodes(state, ids, ROLES or (["single"] if AMOUNT == 1 else ["prefill", "decode"] + [f"node{i}" for i in range(2, AMOUNT)]))


def add_nodes(state, ids, roles):
    xs = wait_running(ids)
    first = len(state["nodes"])
    roles = roles or [f"node{first + i}" for i in range(len(xs))]
    # A short GPU_ROLES list must never drop nodes from the state (they would be untracked).
    roles += [f"node{first + i}" for i in range(len(roles), len(xs))]
    for i, (role, x) in enumerate(zip(roles, xs)):
        state["nodes"].append({
            "index": first + i, "role": role, "instance_id": x["InstanceId"], "instance_type": x["InstanceType"],
            "private_ip": x["VpcAttributes"]["PrivateIpAddress"]["IpAddress"][0],
            "public_ip": (x.get("PublicIpAddress") or {}).get("IpAddress", [""])[0],
            "auto_release": x.get("AutoReleaseTime")})
    STATE.write_text(json.dumps(state, indent=2))
    finish(state)


def add():
    """Append GPU_AMOUNT nodes to the existing state (e.g. a decode node next to a single node)."""
    state = json.loads(STATE.read_text())
    ids = run_instances(state["vswitch_id"], state["sg_id"])
    print("created:", ids)
    add_nodes(state, ids, ROLES)


def finish(state):
    """Attach missing ERIs and initialize nodes; safe to re-run on an existing state file."""
    if ERDMA:
        for n in state["nodes"]:
            if not n.get("eri_ip"):
                attach_eri(n, state["vswitch_id"], state["sg_id"])
                STATE.write_text(json.dumps(state, indent=2))
    if DATA_SNAPSHOT_ID:
        for n in state["nodes"]:
            if not n.get("data_mounted"):
                attach_snapshot_disk(n)
                STATE.write_text(json.dumps(state, indent=2))
                mount_snapshot_disk(state, n)
                STATE.write_text(json.dumps(state, indent=2))
        if not all(n.get("data_mounted") for n in state["nodes"]):
            raise SystemExit("data disk not mounted; node_init.sh must not run: it formats an unmounted data disk")
    if not SKIP_INIT:
        init_nodes(state)
    print(json.dumps(state, indent=2))
    if not state["nodes"][0].get("auto_release"):
        print("NOTE: auto-release is disabled; release these instances manually after the task.")


def resume():
    state = json.loads(STATE.read_text())
    if len(state["nodes"]) != AMOUNT:
        raise SystemExit(f"state holds {len(state['nodes'])} nodes but GPU_AMOUNT={AMOUNT}; unset GPU_AMOUNT to match")
    finish(state)


def status():
    s = json.loads(STATE.read_text())
    xs = cli(s["region"], "ecs", "DescribeInstances", "--RegionId", s["region"], "--InstanceIds",
             json.dumps([n["instance_id"] for n in s["nodes"]]), profile=s.get("profile"))["Instances"]["Instance"]
    for x in xs:
        print(x["InstanceId"], x["Status"], x["InstanceType"],
              x["VpcAttributes"]["PrivateIpAddress"]["IpAddress"][0], x.get("AutoReleaseTime") or "no auto-release")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "status":
        status()
    elif cmd == "resume":
        resume()
    elif cmd == "add":
        add()
    else:
        provision()
