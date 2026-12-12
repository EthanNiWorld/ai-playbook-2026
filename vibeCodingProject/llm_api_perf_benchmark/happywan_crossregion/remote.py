#!/usr/bin/env python3
"""通过云助手在临时 ECS 上执行命令（免 SSH，不改安全组）。

实现要点（均为本仓库历史踩坑的固化）：
- 实例参数必须写成 `--InstanceId.1`（裸写会让 API 返回非 JSON）；
- DescribeInvocationResults 的层级是 `Invocation.InvocationResults.InvocationResult[]`；
- Output 字段是 base64，必须解码后再读；
- 大文件用 gzip+base64 落盘，避免单条 CommandContent 超长；
- 实例 ID 从 state 文件或命令行读取，绝不硬编码进脚本。

用法：
    ../.venv/bin/python remote.py env
    ../.venv/bin/python remote.py push --files a.py b.py --remote-dir /root/hw
    ../.venv/bin/python remote.py run --script /path/to/local.sh
    ../.venv/bin/python remote.py run --cmd "tail -5 /root/hw/run.log"
"""
import argparse
import base64
import gzip
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
ENV_PATH = REPO_ROOT / ".env"


def read_creds():
    vals = {}
    for line in ENV_PATH.read_text().splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, _, v = s.partition("=")
        vals[k.strip()] = v.strip().strip('"').strip("'")
    ak, sk = vals.get("Test-Aliyun-AccessKey-ID"), vals.get("Test-Aliyun-AccessKey-Secret")
    if not ak or not sk:
        raise SystemExit("缺少 Test-Aliyun-AccessKey-ID / Secret")
    env = dict(os.environ)
    env["ALIBABA_CLOUD_ACCESS_KEY_ID"] = ak
    env["ALIBABA_CLOUD_ACCESS_KEY_SECRET"] = sk
    for stale in ("ALIBABA_CLOUD_PROFILE", "ALIBABA_CLOUD_CREDENTIALS_FILE"):
        env.pop(stale, None)
    return env


CLI_ENV = read_creds()


def cli(*args, timeout=180):
    r = subprocess.run(["aliyun", *args], capture_output=True, text=True,
                       env=CLI_ENV, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("cli failed: %s\n%s" % (" ".join(args[:4]), r.stderr[:600]))
    return json.loads(r.stdout)


def state(region):
    p = HERE / ("state_%s.json" % region)
    if not p.exists():
        raise SystemExit("缺少状态文件 %s，请先运行 provision.py" % p.name)
    return json.loads(p.read_text())


def run_cmd(script, region, instance_id, timeout=600, username="root"):
    b64 = base64.b64encode(script.encode()).decode()
    d = cli("ecs", "RunCommand", "--RegionId", region, "--Type", "RunShellScript",
            "--ContentEncoding", "Base64", "--CommandContent", b64,
            "--InstanceId.1", instance_id, "--Timeout", str(timeout),
            "--Username", username)
    invoke_id = d["InvokeId"]
    deadline = time.time() + timeout + 60
    while time.time() < deadline:
        time.sleep(3)
        r = cli("ecs", "DescribeInvocationResults", "--RegionId", region,
                "--InvokeId", invoke_id)
        results = (r.get("Invocation", {}).get("InvocationResults", {})
                   .get("InvocationResult", []))
        if not results:
            continue
        res = results[0]
        st = res.get("InvokeRecordStatus")
        if st in ("Finished", "Failed", "Stopped", "PartialFailed"):
            out = base64.b64decode(res.get("Output", "") or "").decode("utf-8", "replace")
            return st, res.get("ExitCode"), out
    raise RuntimeError("invocation timeout (invoke_id=%s)" % invoke_id)


def mask(text):
    """回显前脱敏：公网 IP 与 workspace 端点。"""
    import re
    text = re.sub(r"\b(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}\b",
                  lambda m: "%s.%s.***.***" % (m.group(1), m.group(2)), text)
    text = re.sub(r"((?:llm|ws)-[a-z0-9]{4})[a-z0-9]+(\.[a-z0-9-]+\.maas\.aliyuncs\.com)",
                  r"\1****\2", text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["env", "push", "run", "bench", "gabench", "gadiag", "gatask", "ossbench", "task"])
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--instance-id", default=None)
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--remote-dir", default="/root/hw")
    ap.add_argument("--script", default=None)
    ap.add_argument("--cmd", default=None)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--bench-args", default="", help="透传给 bench_submit.py 的参数")
    ap.add_argument("--bench-out", default="/root/hw/results/submit.jsonl")
    ap.add_argument("--raw", action="store_true", help="不做脱敏（仅在确需核对时使用）")
    args = ap.parse_args()

    s = state(args.region)
    iid = args.instance_id or s["instance_id"]

    if args.action == "env":
        script = ("bash <<'EOF'\n"
                  "echo '--- os ---'; cat /etc/os-release | head -3\n"
                  "echo '--- python ---'; python3 --version 2>&1\n"
                  "echo '--- curl ---'; curl --version | head -1\n"
                  "echo '--- tools ---'; for t in ffmpeg ossutil dig mtr traceroute; do "
                  "printf '%s: ' $t; command -v $t || echo missing; done\n"
                  "echo '--- egress ip ---'; curl -s -m 10 https://ipinfo.io/ip; echo\n"
                  "echo '--- nic ---'; ip -br addr | head -5\n"
                  "EOF")
        st, code, out = run_cmd(script, args.region, iid, 120)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "push":
        parts = ["mkdir -p %s" % args.remote_dir]
        for f in args.files:
            p = Path(f)
            blob = base64.b64encode(gzip.compress(p.read_bytes(), 9)).decode()
            remote = "%s/%s" % (args.remote_dir, p.name)
            parts.append("echo '%s' | base64 -d | gunzip > %s" % (blob, remote))
        parts.append("ls -la %s" % args.remote_dir)
        parts.append("python3 -c \"import ast,sys;[ast.parse(open('%s/'+f).read()) for f in "
                     "sys.argv[1:] if f.endswith('.py')]\" %s"
                     % (args.remote_dir, " ".join(Path(f).name for f in args.files
                                                   if f.endswith(".py"))))
        script = "bash <<'EOF'\nset -e\n" + "\n".join(parts) + "\nEOF"
        st, code, out = run_cmd(script, args.region, iid, 300)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "bench":
        import endpoints
        env_vals = endpoints.read_env()
        cn = endpoints.build("cn", env=env_vals)
        us = endpoints.build("us", env=env_vals)
        sg = endpoints.build("sg", env=env_vals)
        # Key 只出现在云助手 CommandContent（base64）中，不落盘、不回显
        script = (
            "bash <<'EOF'\n"
            "mkdir -p /root/hw/results && cd /root/hw && "
            "nohup env HW_CN_KEY='%s' HW_CN_HOST='%s' HW_CN_PUBLIC_HOST='%s' "
            "HW_US_KEY='%s' HW_US_HOST='%s' HW_US_PUBLIC_HOST='%s' "
            "HW_SG_KEY='%s' HW_SG_HOST='%s' HW_SG_PUBLIC_HOST='%s' "
            "python3 bench_submit.py --out %s %s > /root/hw/run.log 2>&1 & "
            "echo LAUNCHED_PID $!\n"
            "EOF"
        ) % (cn["key"], cn["host"], endpoints.REGIONS["cn"]["public_host"],
             us["key"], us["host"], endpoints.REGIONS["us"]["public_host"],
             sg["key"], sg["host"], endpoints.REGIONS["sg"]["public_host"],
             args.bench_out, args.bench_args)
        st, code, out = run_cmd(script, args.region, iid, 120)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "gadiag":
        # 诊断 GA 是否真的生效：对比到 Anycast EIP 与直连新加坡域名的握手耗时
        import endpoints
        import json as _json
        ga_state = _json.load(open(os.path.join(os.path.dirname(
            os.path.abspath(__file__)), "state_ga.json")))
        eip = (ga_state.get("eips") or [None])[0]
        if not eip:
            raise SystemExit("state_ga.json 里没有 EIP")
        sg = endpoints.build("sg", env=endpoints.read_env())
        script = ("cd /root/hw && HW_RESOLVE_IP='%s' HW_SG_HOST='%s' "
                  "python3 ga_diag.py") % (eip, sg["host"])
        st, code, out = run_cmd(script, args.region, iid, 180)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "gatask":
        # 真实任务走 GA：submit 与轮询都固定解析到 Anycast EIP
        import endpoints
        import json as _json
        ga_state = _json.load(open(os.path.join(os.path.dirname(
            os.path.abspath(__file__)), "state_ga.json")))
        eip = (ga_state.get("eips") or [None])[0]
        if not eip:
            raise SystemExit("state_ga.json 里没有 EIP")
        env_vals = endpoints.read_env()
        sg = endpoints.build("sg", env=env_vals)
        script = (
            "bash <<'EOF'\n"
            "mkdir -p /root/hw/results /root/hw/dl && cd /root/hw && "
            "nohup env HW_SG_KEY='%s' HW_SG_HOST='%s' HW_SG_PUBLIC_HOST='%s' "
            "HW_RESOLVE_IP='%s' HW_URLS=/root/hw/urls.json python3 bench_task.py %s "
            "> /root/hw/gatask.log 2>&1 & echo LAUNCHED_PID $!\n"
            "EOF"
        ) % (sg["key"], sg["host"], endpoints.REGIONS["sg"]["public_host"],
             eip, args.bench_args)
        st, code, out = run_cmd(script, args.region, iid, 120)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "gabench":
        # GA 对照组：把 host 固定解析到 Anycast EIP，EIP 只注入 ECS 环境变量，不回显
        import endpoints
        import json as _json
        ga_state = _json.load(open(os.path.join(os.path.dirname(
            os.path.abspath(__file__)), "state_ga.json")))
        eip = (ga_state.get("eips") or [None])[0]
        if not eip:
            raise SystemExit("state_ga.json 里没有 EIP，先跑 ga_provision.py")
        env_vals = endpoints.read_env()
        sg = endpoints.build("sg", env=env_vals)
        script = (
            "bash <<'EOF'\n"
            "mkdir -p /root/hw/results && cd /root/hw && "
            "nohup env HW_SG_KEY='%s' HW_SG_HOST='%s' HW_SG_PUBLIC_HOST='%s' "
            "HW_RESOLVE_IP='%s' python3 bench_submit.py --out %s %s "
            "> /root/hw/ga.log 2>&1 & echo LAUNCHED_PID $!\n"
            "EOF"
        ) % (sg["key"], sg["host"], endpoints.REGIONS["sg"]["public_host"],
             eip, args.bench_out, args.bench_args)
        st, code, out = run_cmd(script, args.region, iid, 120)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "ossbench":
        import ossx
        env_vals = ossx.read_env()
        ak = env_vals.get("Test-Aliyun-AccessKey-ID")
        sk = env_vals.get("Test-Aliyun-AccessKey-Secret")
        if not ak or not sk:
            raise SystemExit("缺少 OSS 凭证")
        script = (
            "bash <<'EOF'\n"
            "mkdir -p /root/hw/results && cd /root/hw && "
            "nohup env OSS_AK='%s' OSS_SK='%s' python3 bench_oss.py %s "
            "> /root/hw/oss.log 2>&1 & echo LAUNCHED_PID $!\n"
            "EOF"
        ) % (ak, sk, args.bench_args)
        st, code, out = run_cmd(script, args.region, iid, 120)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "task":
        import endpoints
        env_vals = endpoints.read_env()
        cn = endpoints.build("cn", env=env_vals)
        us = endpoints.build("us", env=env_vals)
        sg = endpoints.build("sg", env=env_vals)
        script = (
            "bash <<'EOF'\n"
            "mkdir -p /root/hw/results /root/hw/dl && cd /root/hw && "
            "nohup env HW_CN_KEY='%s' HW_CN_PUBLIC_HOST='%s' "
            "HW_US_KEY='%s' HW_US_HOST='%s' HW_US_PUBLIC_HOST='%s' "
            "HW_SG_KEY='%s' HW_SG_HOST='%s' HW_SG_PUBLIC_HOST='%s' "
            "HW_URLS=/root/hw/urls.json python3 bench_task.py %s "
            "> /root/hw/task.log 2>&1 & echo LAUNCHED_PID $!\n"
            "EOF"
        ) % (cn["key"], endpoints.REGIONS["cn"]["public_host"],
             us["key"], us["host"], endpoints.REGIONS["us"]["public_host"],
             sg["key"], sg["host"], endpoints.REGIONS["sg"]["public_host"],
             args.bench_args)
        st, code, out = run_cmd(script, args.region, iid, 120)
        print(st, code)
        print(out if args.raw else mask(out))
        return

    if args.action == "run":
        if args.script:
            script = Path(args.script).read_text()
        elif args.cmd:
            script = "bash <<'EOF'\n%s\nEOF" % args.cmd
        else:
            raise SystemExit("需要 --script 或 --cmd")
        st, code, out = run_cmd(script, args.region, iid, args.timeout)
        print(st, code)
        print(out if args.raw else mask(out))


if __name__ == "__main__":
    main()
