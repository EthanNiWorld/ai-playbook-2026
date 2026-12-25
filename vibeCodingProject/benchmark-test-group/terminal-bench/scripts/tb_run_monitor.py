#!/usr/bin/env python3
"""Monitor remote Harbor shards and raise alerts instead of silently writing blanks.

Runs on the operator machine and polls each shard over SSH (or --ssh-cmd) with a fixed
read-only probe that returns counts only. Alerts:

  UNREACHABLE                 several consecutive SSH failures (often the security group
                              still allows only the old egress IP)
  STOPPED_WITHOUT_EXIT        the run service is inactive but no exit sentinel was written
                              (the service was stopped or restarted by something else)
  NEW_PRE_MODEL_FAILURES      trials failed before the model started
  NEW_UNSCORED                trials ran the model but got no verifier result

Only numbers and exception type names cross the wire. Exit code 0 when every shard wrote
its sentinel and nothing critical happened, 2 otherwise.
"""

import argparse
import json
import shlex
import subprocess
import sys
import time

# Executed remotely via `python3 -`; CFG is prepended by probe_shard. Prints one JSON line
# containing the service state, the sentinel and trial counts (never log text).
PROBE = r'''
import glob, json, os, subprocess
cfg = json.loads(CFG)
service = "unknown"
try:
    service = subprocess.run(["systemctl", "is-active", cfg["service"]], capture_output=True, text=True).stdout.strip()
except Exception:
    pass
sentinel = open(cfg["sentinel"]).read().strip() if os.path.exists(cfg["sentinel"]) else None
c = {"results": 0, "scored": 0, "pass": 0, "pre_model_fail": 0, "unscored": 0, "exc": {}}
for rj in glob.glob(cfg["jobs"] + "/*/*/result.json"):
    try:
        d = json.load(open(rj))
    except Exception:
        continue
    if "task_name" not in d:
        continue
    ar = d.get("agent_result") or {}
    rew = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    ran = ar.get("n_input_tokens") is not None
    c["results"] += 1
    if rew is not None:
        c["scored"] += 1
        c["pass"] += 1 if rew == 1 else 0
    elif ran:
        c["unscored"] += 1
    else:
        c["pre_model_fail"] += 1
        e = (d.get("exception_info") or {}).get("exception_type") or "none"
        c["exc"][e] = c["exc"].get(e, 0) + 1
print(json.dumps({"service": service, "sentinel": sentinel, "counts": c}))
'''


def probe_shard(shard: dict, args) -> dict:
    cfg = json.dumps({"jobs": shard["jobs"], "service": shard["service"], "sentinel": shard["sentinel"]})
    script = "import json\nCFG = " + repr(cfg) + "\n" + PROBE
    cmd = shlex.split(args.ssh_cmd) + [
        "-i", args.ssh_key, "-o", f"UserKnownHostsFile={args.known_hosts}",
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", shard["target"], "python3 -",
    ]
    proc = subprocess.run(cmd, input=script, capture_output=True, text=True, timeout=args.ssh_timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"probe rc={proc.returncode}")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shard", action="append", required=True, metavar="NAME=SSH_TARGET",
                    help="Shard to watch (repeatable), e.g. s1=root@host")
    ap.add_argument("--jobs-dir", required=True, help="Job directory on every shard holding <job>/<trial>/result.json")
    ap.add_argument("--service", default="tb41-run.service")
    ap.add_argument("--sentinel", default="/root/tb41_cpu63_RUN_EXIT", help="File written with the exit code when the run ends")
    ap.add_argument("--ssh-key", required=True)
    ap.add_argument("--known-hosts", required=True)
    ap.add_argument("--ssh-cmd", default="ssh", help="SSH command (use a stub script path for testing)")
    ap.add_argument("--ssh-timeout", type=int, default=60)
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--max-hours", type=float, default=12)
    ap.add_argument("--fail-threshold", type=int, default=3, help="Consecutive SSH failures before UNREACHABLE")
    ap.add_argument("--notify", action="store_true", help="Show a macOS notification on the first critical alert")
    args = ap.parse_args()

    shards = []
    for spec in args.shard:
        name, _, target = spec.partition("=")
        shards.append({"name": name, "target": target, "jobs": args.jobs_dir,
                       "service": args.service, "sentinel": args.sentinel,
                       "fails": 0, "unreachable": False, "alerted": set(), "prev": None})

    deadline = time.time() + args.max_hours * 3600
    while True:
        done = 0
        for s in shards:
            try:
                st = probe_shard(s, args)
            except Exception:
                s["fails"] += 1
                if s["fails"] >= args.fail_threshold and not s["unreachable"]:
                    s["unreachable"] = True
                    print(f"ALERT [{s['name']}] UNREACHABLE after {s['fails']} attempts "
                          f"(check the security-group rule for the current egress IP)", flush=True)
                print(f"[{time.strftime('%H:%M:%S')}] {s['name']}: ssh failed ({s['fails']})", flush=True)
                continue
            s["fails"] = 0
            s["unreachable"] = False
            c = st.get("counts", {})
            if st.get("sentinel") is not None:
                done += 1
            elif st.get("service") != "active" and "stopped" not in s["alerted"]:
                s["alerted"].add("stopped")
                print(f"ALERT [{s['name']}] STOPPED_WITHOUT_EXIT: service is {st.get('service')!r} and no sentinel; "
                      f"in-flight trials are being cancelled", flush=True)
            prev = s["prev"] or {}
            for key, label in (("pre_model_fail", "NEW_PRE_MODEL_FAILURES"), ("unscored", "NEW_UNSCORED")):
                if c.get(key, 0) > prev.get(key, 0) and "first" in prev:
                    print(f"ALERT [{s['name']}] {label}: {prev.get(key, 0)} -> {c.get(key, 0)} {c.get('exc', {}) if key == 'pre_model_fail' else ''}", flush=True)
            s["prev"] = c
            print(f"[{time.strftime('%H:%M:%S')}] {s['name']}: service={st.get('service')} exit={st.get('sentinel')} "
                  f"scored={c.get('scored')} pass={c.get('pass')} pre_model_fail={c.get('pre_model_fail')} "
                  f"unscored={c.get('unscored')}", flush=True)

        critical = any(s["unreachable"] or "stopped" in s["alerted"] for s in shards)
        if args.notify and critical:
            subprocess.run(["osascript", "-e", 'display notification "Open the terminal: an evaluation shard needs attention" with title "TB run monitor"'],
                           capture_output=True)
        if done == len(shards):
            print(f"ALL_{len(shards)}_SHARDS_FINISHED", flush=True)
            return 2 if critical else 0
        if time.time() >= deadline:
            print("DEADLINE_REACHED", flush=True)
            return 2
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
