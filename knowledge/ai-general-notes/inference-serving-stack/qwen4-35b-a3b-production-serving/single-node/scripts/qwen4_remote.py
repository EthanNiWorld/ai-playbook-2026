#!/usr/bin/env python3
"""Temporary Cloud Assistant channel helper for the Qwen4 bench instance.
Credentials stay in the aliyun CLI profile; instance identifiers live in /tmp state."""
import base64
import json
import pathlib
import subprocess
import time

STATE = pathlib.Path("/tmp/qwen4_ecs_state.json")


def _cli(*args):
    s = json.loads(STATE.read_text())
    p = subprocess.run(["aliyun", *args, "--profile", "qwen4test"], capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except Exception:
        raise RuntimeError((p.stdout + p.stderr)[:600])


def run(cmd, timeout=300, poll=5):
    """Run a shell command via Cloud Assistant, return (status, decoded output)."""
    s = json.loads(STATE.read_text())
    wrapped = "bash <<'EOS'\n" + cmd + "\nEOS"
    r = _cli("ecs", "RunCommand", "--RegionId", s["region"], "--InstanceId.1", s["instance_id"],
             "--Type", "RunShellScript", "--ContentEncoding", "Base64",
             "--CommandContent", base64.b64encode(wrapped.encode()).decode(),
             "--Timeout", str(timeout))
    inv = r["InvokeId"]
    deadline = time.time() + timeout + 120
    while time.time() < deadline:
        time.sleep(poll)
        d = _cli("ecs", "DescribeInvocationResults", "--RegionId", s["region"], "--InvokeId", inv)
        it = d["Invocation"]["InvocationResults"]["InvocationResult"][0]
        if it["InvocationStatus"] in ("Success", "Failed", "Cancelled", "Timeout"):
            return it["InvocationStatus"], base64.b64decode(it.get("Output", "")).decode(errors="replace")
    return "LocalPollTimeout", ""


def push_script(remote_path, content):
    b64 = base64.b64encode(content.encode()).decode()
    return run(f"echo {b64} | base64 -d > {remote_path} && echo PUSHED {remote_path}", timeout=60)


if __name__ == "__main__":
    import sys
    status, out = run(sys.argv[1], timeout=int(sys.argv[2]) if len(sys.argv) > 2 else 300)
    print(status)
    print(out[-6000:])
