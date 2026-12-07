#!/usr/bin/env python3
"""Cloud Assistant helper for the two-node PD lab; identifiers are read from /tmp state."""
import base64
import gzip
import json
import pathlib
import subprocess
import time

STATE = pathlib.Path("/tmp/qwen4_pd_state.json")


def state():
    return json.loads(STATE.read_text())


def node(role):
    return next(n for n in state()["nodes"] if n["role"] == role)


def _cli(region, *args):
    p = subprocess.run(["aliyun", *args, "--profile", "qwen4test"], capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except Exception:
        raise RuntimeError((p.stdout + p.stderr)[:600])


def run_on(instance_id, cmd, timeout=300, poll=5):
    s = state()
    wrapped = "bash <<'EOS'\n" + cmd + "\nEOS"
    r = _cli(s["region"], "ecs", "RunCommand", "--RegionId", s["region"],
             "--InstanceId.1", instance_id, "--Type", "RunShellScript",
             "--ContentEncoding", "Base64", "--CommandContent",
             base64.b64encode(wrapped.encode()).decode(), "--Timeout", str(timeout))
    inv = r["InvokeId"]
    deadline = time.time() + timeout + 120
    while time.time() < deadline:
        time.sleep(poll)
        d = _cli(s["region"], "ecs", "DescribeInvocationResults", "--RegionId", s["region"],
                 "--InvokeId", inv)
        it = d["Invocation"]["InvocationResults"]["InvocationResult"][0]
        if it["InvocationStatus"] in ("Success", "Failed", "Cancelled", "Timeout"):
            return it["InvocationStatus"], base64.b64decode(it.get("Output", "")).decode(errors="replace")
    return "LocalPollTimeout", ""


def run(role, cmd, timeout=300):
    return run_on(node(role)["instance_id"], cmd, timeout)


def push_script(role, remote_path, content):
    b64 = base64.b64encode(gzip.compress(content.encode())).decode()
    return run(role, f"echo {b64} | base64 -d | gunzip > {remote_path} && echo PUSHED", timeout=60)


if __name__ == "__main__":
    import sys
    role = sys.argv[1] if len(sys.argv) > 1 else "prefill"
    status, out = run(role, sys.argv[2], timeout=int(sys.argv[3]) if len(sys.argv) > 3 else 300)
    print(status)
    print(out[-6000:])

