#!/usr/bin/env python3
"""Release the throwaway GA chain: endpoint group -> listener -> accelerate
area -> accelerator (reverse create order, with retries for async states).

POSTPAY GA bills per hour until the accelerator is deleted; CDT traffic bills
settle on their own cycle after release. Run this right after the bench.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state_ga.json")
PROFILE = "ecsdeploy"
GA_REGION = "cn-hangzhou"


def cli(*args, ok_missing=False):
    r = subprocess.run(["aliyun", *args, "--profile", PROFILE,
                        "--region", GA_REGION],
                       capture_output=True, text=True, timeout=180)
    if r.returncode != 0:
        if ok_missing and "NotFound" in (r.stdout + r.stderr):
            return None
        raise RuntimeError(f"cli failed: {' '.join(args[:3])}\n{r.stderr[:400]}")
    return json.loads(r.stdout) if r.stdout.strip() else {}


def delete_with_retry(desc, *args):
    for _ in range(24):
        try:
            cli(*args, ok_missing=True)
            print(desc, "deleted")
            return True
        except RuntimeError:
            time.sleep(10)
    print(f"ERROR: {desc} NOT deleted after retries - release it in the GA "
          f"console (hourly billing continues until deleted!)")
    return False


def main():
    with open(STATE) as f:
        s = json.load(f)

    ok = True
    ok &= delete_with_retry("endpoint group", "ga", "DeleteEndpointGroup",
                            "--EndpointGroupId", s["epg_id"])
    ok &= delete_with_retry("listener", "ga", "DeleteListener",
                            "--AcceleratorId", s["ga_id"],
                            "--ListenerId", s["listener_id"])
    ok &= delete_with_retry("accelerate area", "ga", "DeleteIpSet",
                            "--AcceleratorId", s["ga_id"],
                            "--IpSetId", s["ipset_id"])
    ok &= delete_with_retry("accelerator", "ga", "DeleteAccelerator",
                            "--AcceleratorId", s["ga_id"])

    for _ in range(40):
        try:
            cli("ga", "DescribeAccelerator", "--AcceleratorId", s["ga_id"])
        except RuntimeError:
            print("accelerator confirmed released")
            print("TEARDOWN_GA_OK" if ok else "TEARDOWN_GA_DONE_WITH_ERRORS")
            return
        time.sleep(5)
    print("ERROR: accelerator still present after wait - check the console")
    sys.exit(1)


if __name__ == "__main__":
    main()
