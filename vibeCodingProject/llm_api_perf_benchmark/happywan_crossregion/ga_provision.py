#!/usr/bin/env python3
"""创建 GA（全球加速）用于实测「美国 ECS → 北京 DashScope」的 T1 改善幅度。

拓扑：客户端（us-east-1 ECS）→ GA 美国接入点 → 阿里骨干 → 北京终端节点
终端节点类型为「自定义域名」dashscope.aliyuncs.com（GA 侧回源到该域名）。

产物：state_ga.json（含 accelerator/listener/endpointgroup/EIP，**不入库**）
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state_ga.json")
DOMAIN = "dashscope.aliyuncs.com"  # 旧值（北京公共域名），实际后端域名在 main() 内按地域动态读取
REGION = "ap-southeast-1"     # 终端节点所在地域（新加坡；避开中国大陆跨境资质）
CLIENT_REGION = "cn-hangzhou"  # GA OpenAPI 只有 cn-hangzhou 端点（与接入点地域无关）


def env_with_creds(profile=None):
    """profile 给定时走 ~/.aliyun/config.json 的具名 profile（该账号 GA 已开通）；
    否则用仓库 .env 的 Test-Aliyun-*（实测其 GA 按量服务为 NotOpened）。"""
    env = dict(os.environ)
    env.pop("ALIBABA_CLOUD_PROFILE", None)
    env.pop("ALIBABA_CLOUD_CREDENTIALS_FILE", None)
    if profile:
        env["ALIBABA_CLOUD_PROFILE"] = profile
        return env
    from endpoints import read_env
    vals = read_env()
    env["ALIBABA_CLOUD_ACCESS_KEY_ID"] = vals["Test-Aliyun-AccessKey-ID"]
    env["ALIBABA_CLOUD_ACCESS_KEY_SECRET"] = vals["Test-Aliyun-AccessKey-Secret"]
    return env


ENV = env_with_creds(os.environ.get("GA_PROFILE") or None)


def cli(*args):
    cmd = ["aliyun", "ga"] + list(args)
    p = subprocess.run(cmd, capture_output=True, text=True, env=ENV)
    if p.returncode != 0:
        print("CMD FAILED:", " ".join(args))
        print(p.stderr[:800])
        return None
    try:
        return json.loads(p.stdout)
    except Exception:
        print(p.stdout[:800])
        return None


def wait_active(acc, want="active", timeout=600):
    """轮询实例状态，GA 资源创建后需数十秒才 active。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = cli("DescribeAccelerator", "--RegionId", CLIENT_REGION,
                "--AcceleratorId", acc)
        st = (r or {}).get("State")
        if st == want:
            return st
        print("  state=%s, wait..." % st)
        time.sleep(15)
    return None


def main():
    state = {}
    if os.path.exists(STATE):
        state = json.load(open(STATE))

    # 1. 加速实例（Anycast：全球固定 IP，免逐地域配置）
    # 按量 + CDT 按流量计费，避免预付费；Anycast 模式 Bandwidth 必填（200~5000）
    if not state.get("accelerator_id"):
        r = cli("CreateAccelerator", "--RegionId", CLIENT_REGION,
                "--Name", "hw-xregion-ga",
                "--InstanceChargeType", "POSTPAY",
                "--BandwidthBillingType", "CDT",
                "--Bandwidth", "200",
                "--IpSetConfig.AccessMode", "Anycast", "--force")
        if not r:
            sys.exit(1)
        state["accelerator_id"] = r["AcceleratorId"]
        state["ip_set_id"] = r.get("IpSetId")
        json.dump(state, open(STATE, "w"), indent=2)
        print("accelerator:", state["accelerator_id"])
        time.sleep(20)

    acc = state["accelerator_id"]
    if not wait_active(acc):
        sys.exit("GA 实例未在超时内变为 active")

    # 2. 监听：TCP 443
    if not state.get("listener_id"):
        r = cli("CreateListener", "--RegionId", CLIENT_REGION,
                "--AcceleratorId", acc, "--Name", "hw-tcp443",
                "--Protocol", "TCP", "--PortRanges.1.FromPort", "443",
                "--PortRanges.1.ToPort", "443")
        if not r:
            sys.exit(1)
        state["listener_id"] = r["ListenerId"]
        json.dump(state, open(STATE, "w"), indent=2)
        print("listener:", state["listener_id"])
        time.sleep(10)

    # 3. 终端节点组：域名类型，地域=新加坡（后端 DashScope 所在）
    # 境外↔境外不需要跨境资质；后端指向 cn-beijing 会撞 NotOpen.CrossBorderStatus
    from endpoints import read_env, host_of
    domain = host_of(read_env()["DASHSCOPE_API_KEY_INTL_SG_TEST_URL"])
    if not state.get("endpoint_group_id"):
        r = cli("CreateEndpointGroup", "--RegionId", CLIENT_REGION,
                "--AcceleratorId", acc, "--ListenerId", state["listener_id"],
                "--Name", "hw-sg-domain",
                "--EndpointGroupRegion", REGION,
                "--EndpointConfigurations.1.Type", "Domain",
                "--EndpointConfigurations.1.Endpoint", domain,
                "--EndpointConfigurations.1.Weight", "100",
                "--TrafficPercentage", "100")
        if not r:
            sys.exit(1)
        state["endpoint_group_id"] = r["EndpointGroupId"]
        state["backend_domain"] = domain
        json.dump(state, open(STATE, "w"), indent=2)
        print("endpoint_group:", state["endpoint_group_id"])

    # 4. 取 Anycast EIP
    r = cli("ListIpSets", "--RegionId", CLIENT_REGION, "--AcceleratorId", acc)
    if r:
        for ips in r.get("IpSets", []):
            if ips.get("IpSetId") == state.get("ip_set_id") or not state.get("ip_set_id"):
                state["ip_set_id"] = ips.get("IpSetId")
                addrs = ips.get("IpAddressList", [])
                # IpAddressList 可能是字符串数组或对象数组，两种都兼容
                state["eips"] = [a.get("IpAddress") if isinstance(a, dict) else a
                                 for a in addrs]
                break
    json.dump(state, open(STATE, "w"), indent=2)

    print("GA_READY")
    print("eips count:", len(state.get("eips") or []))
    # 只打印掩码，不回显完整 EIP（账号资源标识）
    for ip in (state.get("eips") or [])[:2]:
        parts = ip.split(".")
        print("eip(masked): %s.%s.***.***" % (parts[0], parts[1]))


if __name__ == "__main__":
    main()
