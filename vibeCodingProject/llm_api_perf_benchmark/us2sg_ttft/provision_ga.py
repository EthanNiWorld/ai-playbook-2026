#!/usr/bin/env python3
"""Provision a throwaway pay-as-you-go standard GA chain for the US->SG TTFT test.

Blueprint = official "GA accelerates Bailian LLM API" doc, simplified for
testing with a TCP:443 passthrough listener:
  1. POSTPAY GA instance (CDT traffic billing)      [GA control plane: cn-hangzhou]
  2. accelerate area = us-east-1 (2 public EIPs, 100Mbps cap)
  3. TCP listener :443, no cert (SNI/Host pass through untouched)
  4. endpoint group ap-southeast-1, Domain endpoint dashscope-intl.aliyuncs.com
     (Bailian SG public endpoint)

TCP passthrough means the bench needs NO custom domain / cert / CNAME /
forwarding rules: curl --resolve pins dashscope-intl to the GA EIP, TLS
validation still succeeds against the real Bailian cert.

State -> state_ga.json (gitignored). Teardown via teardown_ga.py right after
the test: POSTPAY GA bills per hour until the instance is released.

aliyun CLI notes: GA API exists only at ga.cn-hangzhou.aliyuncs.com even for
intl accounts / intl resources. The ecsdeploy profile needs GA permissions
(e.g. AliyunGlobalAccelerationFullAccess) on the RAM user.
"""
import ipaddress
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def _arg(name, default):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


PROFILE = "ecsdeploy"
GA_REGION = "cn-hangzhou"            # GA control-plane region (only endpoint)
AREA = _arg("--area", "us-east-1")   # accelerate area = client side region
AREA_BW = _arg("--area-bandwidth", "100")
EPG_REGION = _arg("--epg-region", "ap-southeast-1")  # Bailian SG region
BACKEND = _arg("--backend", "dashscope-intl.aliyuncs.com")
STATE = os.path.join(HERE, "state_ga.json")
NAME = "ttft-ga-tmp"


def cli(*args, parse=True):
    cmd = ["aliyun", *args, "--profile", PROFILE, "--region", GA_REGION]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(f"cli failed: {' '.join(args[:3])}\n{r.stdout}\n{r.stderr}")
    if parse and r.stdout.strip():
        return json.loads(r.stdout)
    return r.stdout


def load_state():
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    return {}


def save_state(s):
    with open(STATE, "w") as f:
        json.dump(s, f, indent=2)


def dig(d, *keys):
    """Descend into Describe-response wrapper objects if present."""
    for k in keys:
        if isinstance(d, dict) and k in d:
            d = d[k]
    return d


def wait_active(desc, fn, keys, tries=60, sleep=5):
    last = {}
    for _ in range(tries):
        d = fn()
        last = dig(d, *keys)
        if not isinstance(last, dict):
            last = {}
        st = last.get("State") or last.get("Status") or ""
        if st == "active":
            return last
        time.sleep(sleep)
    raise RuntimeError(
        f"{desc} not active in time (last: {json.dumps(last)[:400]})")


def collect_ipv4(o, out):
    if isinstance(o, dict):
        for v in o.values():
            collect_ipv4(v, out)
    elif isinstance(o, list):
        for v in o:
            collect_ipv4(v, out)
    elif isinstance(o, str):
        try:
            if ipaddress.ip_address(o).version == 4:
                out.append(o)
        except ValueError:
            pass


def list_areas_hint():
    try:
        d = cli("ga", "ListAccelerateAreas")
        print("available accelerate areas (pick one covering the US client, "
              "then rerun with --area <id>):")
        print(json.dumps(d, indent=2)[:4000])
    except RuntimeError as e:
        print("ListAccelerateAreas also failed:", str(e)[:500])


def main():
    s = load_state()

    # 1. accelerator (POSTPAY + CDT; POSTPAY takes no Spec param).
    #    If the POSTPAY service is not opened, open it once and retry with
    #    backoff (the open action propagates with a delay).
    if "ga_id" not in s:
        d = None
        for attempt in range(6):
            try:
                d = cli("ga", "CreateAccelerator",
                        "--InstanceChargeType", "POSTPAY",
                        "--BandwidthBillingType", "CDT",
                        "--Name", NAME)
                break
            except RuntimeError as e:
                msg = str(e)
                if "AcceleratorPostPayService" not in msg:
                    raise
                if attempt == 0:
                    print("GA POSTPAY service not opened, opening ...")
                    try:
                        cli("ga", "OpenAcceleratorService")
                    except RuntimeError:
                        pass  # "already opened" also lands here
                time.sleep(10)
        if d is None:
            raise RuntimeError("CreateAccelerator still failing on the "
                               "POSTPAY service gate after retries")
        s["ga_id"] = d["AcceleratorId"]
        save_state(s)
        print("ga instance:", s["ga_id"])
    wait_active("accelerator",
                lambda: cli("ga", "DescribeAccelerator",
                            "--AcceleratorId", s["ga_id"]),
                ("Accelerator",))
    print("accelerator active")

    # 2. accelerate area (client side). Official doc: each area gets 2 EIPs;
    #    bandwidth cap too low -> rate limit / drops, so default 100Mbps.
    if "ipset_id" not in s:
        try:
            d = cli("ga", "CreateIpSets",
                    "--AcceleratorId", s["ga_id"],
                    "--AccelerateRegion.1.AccelerateRegionId", AREA,
                    "--AccelerateRegion.1.Bandwidth", str(AREA_BW),
                    "--AccelerateRegion.1.IspType", "BGP")
        except RuntimeError as e:
            if "Region" in str(e) or "region" in str(e):
                list_areas_hint()
                raise SystemExit(f"accelerate area '{AREA}' rejected - "
                                 "rerun with --area <id from list above>")
            raise
        s["ipset_id"] = d["IpSets"][0]["IpSetId"]
        save_state(s)
        print("accelerate area:", s["ipset_id"], f"({AREA}, {AREA_BW}Mbps)")
    d = wait_active("ipset",
                    lambda: cli("ga", "DescribeIpSet", "--IpSetId", s["ipset_id"]),
                    ("IpSet",))
    ips = []
    collect_ipv4(d, ips)
    s["ga_ips"] = sorted(set(ips))
    save_state(s)
    print("accelerate IPs:", s["ga_ips"])
    if not s["ga_ips"]:
        print("WARN: no EIP parsed from DescribeIpSet - check the GA console "
              "for the accelerate IPs and put one into state_ga.json")

    # 3. TCP listener :443 (passthrough, no cert, no forwarding rules needed)
    if "listener_id" not in s:
        d = cli("ga", "CreateListener",
                "--AcceleratorId", s["ga_id"],
                "--Name", NAME,
                "--Protocol", "tcp",
                "--PortRanges.1.FromPort", "443",
                "--PortRanges.1.ToPort", "443")
        s["listener_id"] = d["ListenerId"]
        save_state(s)
        print("listener:", s["listener_id"])
    wait_active("listener",
                lambda: cli("ga", "DescribeListener",
                            "--ListenerId", s["listener_id"]),
                ("Listener",))
    print("listener active")

    # 4. endpoint group in Bailian SG region, Domain endpoint (GA resolves
    #    the Bailian domain locally in ap-southeast-1, no hardcoded IP)
    if "epg_id" not in s:
        d = cli("ga", "CreateEndpointGroup",
                "--AcceleratorId", s["ga_id"],
                "--ListenerId", s["listener_id"],
                "--EndpointGroupRegion", EPG_REGION,
                "--Name", NAME,
                "--EndpointConfigurations.1.Type", "Domain",
                "--EndpointConfigurations.1.Endpoint", BACKEND,
                "--EndpointConfigurations.1.Weight", "100")
        s["epg_id"] = d["EndpointGroupId"]
        save_state(s)
        print("endpoint group:", s["epg_id"])
    wait_active("endpoint group",
                lambda: cli("ga", "DescribeEndpointGroup",
                            "--EndpointGroupId", s["epg_id"]),
                ("EndpointGroup",))
    print("endpoint group active")

    print("PROVISION_GA_OK", json.dumps(s))
    if s.get("ga_ips"):
        print(f"next: python3 run_remote.py launch --ga-ip {s['ga_ips'][0]}")


if __name__ == "__main__":
    main()
