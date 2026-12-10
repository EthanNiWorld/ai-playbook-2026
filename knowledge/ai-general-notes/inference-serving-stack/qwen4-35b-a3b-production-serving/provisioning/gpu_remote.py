#!/usr/bin/env python3
"""Cloud Assistant channel for the provisioned GPU nodes; identifiers are read from /tmp state.

CLI:  python3 gpu_remote.py <index|role|instance-id> '<shell command>' [timeout]
Credentials stay in the aliyun CLI profile recorded by provision_gpu_nodes.py."""
import base64
import gzip
import json
import os
import pathlib
import subprocess
import sys
import time

STATE = pathlib.Path(os.environ.get("GPU_STATE", "/tmp/qwen4_gpu_state.json"))


def state_path():
    return STATE


def state():
    if not STATE.exists():
        raise SystemExit(f"state file {STATE} missing; run provision_gpu_nodes.py first")
    return json.loads(STATE.read_text())


def node(key):
    nodes = state()["nodes"]
    for n in nodes:
        if str(key) in (str(n["index"]), n.get("role"), n["instance_id"]):
            return n
    raise SystemExit(f"node {key!r} not in {STATE}; known: "
                     + ", ".join(f"{n['index']}/{n.get('role')}" for n in nodes))


def cli(region, *args, profile=None):
    """One OpenAPI call; transport errors (cross-border resets) are retried, API errors are not."""
    profile = profile or state().get("profile")
    cmd = ["aliyun", *args, "--profile", profile] if profile else ["aliyun", *args]
    for attempt in range(4):
        p = subprocess.run(cmd, capture_output=True, text=True)
        try:
            d = json.loads(p.stdout)
        except Exception:
            err = (p.stdout + p.stderr)[:600]
            transient = any(k in err.lower() for k in ("connection reset", "timeout", "failed:", "eof"))
            # Never replay a create call: a timed-out request may already have made the resource.
            replayable = not any(a in ("RunInstances", "CreateNetworkInterface", "CreateDisk") for a in args)
            if transient and replayable and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(err)
        if "error_code" in d or p.returncode:
            raise RuntimeError(json.dumps(d)[:600])
        return d


def run_on(region, instance_id, cmd, timeout=300, poll=5):
    """Run a shell command via Cloud Assistant, return (status, decoded output)."""
    wrapped = "bash <<'EOS'\n" + cmd + "\nEOS"
    r = cli(region, "ecs", "RunCommand", "--RegionId", region, "--InstanceId.1", instance_id,
            "--Type", "RunShellScript", "--ContentEncoding", "Base64",
            "--CommandContent", base64.b64encode(wrapped.encode()).decode(),
            "--Timeout", str(timeout))
    deadline = time.time() + timeout + 120
    while time.time() < deadline:
        time.sleep(poll)
        d = cli(region, "ecs", "DescribeInvocationResults", "--RegionId", region,
                "--InvokeId", r["InvokeId"])
        it = d["Invocation"]["InvocationResults"]["InvocationResult"][0]
        if it["InvocationStatus"] in ("Success", "Failed", "Cancelled", "Timeout"):
            return it["InvocationStatus"], base64.b64decode(it.get("Output", "")).decode(errors="replace")
    return "LocalPollTimeout", ""


def push_script(region, instance_id, remote_path, content):
    """Push a local script text to the node through the same channel (no SSH needed)."""
    b64 = base64.b64encode(gzip.compress(content.encode())).decode()
    return run_on(region, instance_id,
                  f"echo {b64} | base64 -d | gunzip > {remote_path} && echo PUSHED {remote_path}",
                  timeout=60)


def run(key, cmd, timeout=300):
    n = node(key)
    return run_on(state()["region"], n["instance_id"], cmd, timeout)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    status, out = run(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 300)
    print(status)
    print(out[-6000:])
