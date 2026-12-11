#!/usr/bin/env python3
"""Correctness gate for the cache tiers, run before any performance round.

Qwen4-35B-A3B mixes full attention with Gated DeltaNet layers whose state is
kept per request. Whether an offloading connector restores that state
correctly has not been tested in this project.

Greedy decoding of this model is not reproducible on this vLLM build: three cold
runs without any cache tier with the same prompt gave different texts. Answers
therefore cannot be compared word by word. This script scores a lookup task
instead: the document holds 200 records with a four-digit access code each, and
every question asks for one of them. Each path is repeated several times and
the arms are compared by the share of correct codes.

  python3 check_parity.py --tag kvcs-cold --repeat 10
  python3 check_parity.py --tag host-dram --evict-tokens 4000000 --repeat 2
  python3 check_parity.py --tag kvcs-storage --restart "bash ../deployment/deploy_vllm_arm.sh --restart" --repeat 3
  python3 check_parity.py --summarize

Which tier answered: --evict-tokens prefills more tokens than the GPU pool holds,
so the document is gone from the GPU and a hit comes from host memory.
--restart empties the GPU and host memory, so a hit comes from KVCacheStore.

Long context: --pad-tokens puts filler text of about that many tokens before the
document, so that the lookup runs on a long prompt. The filler wording differs
from the eviction prompts, so the two never share a prefix.

  python3 check_parity.py --tag kvcs-dram-long --evict-tokens 3400000 --repeat 2 --pad-tokens 131072
"""
import argparse
import datetime
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import threading
import time
import urllib.request

RECORDS = 200
ASKED = (137, 42, 200)          # one record per turn, away from the start and the end
MAX_TOKENS = 24
TOKENS_PER_PADDING_LINE = 12    # estimate; the request's prompt_tokens is the measured length
PAD = ""                           # set from --pad-tokens


def padding(tokens):
    return "\n".join(f"padding entry {i:09d} carries no access code" for i in range(max(4, tokens // TOKENS_PER_PADDING_LINE)))


def document():
    rng = random.Random(20261210)
    codes = {i: f"{rng.randrange(10000):04d}" for i in range(1, RECORDS + 1)}
    text = "\n".join(f"Record {i:04d}: the access code is {codes[i]}." for i in range(1, RECORDS + 1))
    return text, codes


DOC, CODES = document()


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def completions(url, prompt, max_tokens):
    body = {"model": MODEL, "prompt": prompt, "temperature": 0, "max_tokens": max_tokens}
    req = urllib.request.Request(url.rstrip("/") + "/v1/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as resp:
        return json.loads(resp.read())


def efc_loaded_since(container, since):
    """Load records the vLLM log reports from KVCacheStore since a time."""
    if not container:
        return None
    try:
        log = subprocess.run(["docker", "logs", "--since", since, container], capture_output=True,
                             text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return len(re.findall(r"\[KvcsSecondaryTierManager\].*?\bloaded \d+/\d+", log.stdout + log.stderr))


def healthy(url):
    try:
        urllib.request.urlopen(url.rstrip("/") + "/health", timeout=10)
        return True
    except OSError:
        return False


def evict_gpu_pool(url, tokens, workers=8):
    """Prefill other long prompts in parallel until the GPU KV pool has turned over once."""
    lock = threading.Lock()
    state = {"done": 0, "next": 0}

    def worker():
        while state["done"] < tokens:
            with lock:
                i = state["next"]
                state["next"] += 1
            prompt = "\n".join(f"{i * 70000 + j:09d} unrelated filler record number {j}" for j in range(2_700))
            n = completions(url, prompt, 1)["usage"]["prompt_tokens"]
            with lock:
                state["done"] += n

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return state["done"]


def run(args, tag):
    folder = pathlib.Path(args.out) / tag
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for turn, record in enumerate(ASKED, 1):
        for attempt in range(1, args.repeat + 1):
            # The first request of an eviction run stays cold and is not scored.
            action = None
            if args.evict_tokens and (turn > 1 or attempt > 1):
                action = f"evicted {evict_gpu_pool(args.url, args.evict_tokens)} tokens"
            if args.restart:
                subprocess.run(args.restart, shell=True, check=True)
                for _ in range(180):
                    if healthy(args.url):
                        break
                    time.sleep(10)
                else:
                    sys.exit(f"server did not return after the restart command: {args.restart}")
                action = (action + "; " if action else "") + "engine restarted"
            since = utc_now()
            prompt = (PAD + "\n" if PAD else "") + DOC + f"\n\nQuestion: What is the access code of record {record:04d}?\nAnswer: The access code of record {record:04d} is "
            resp = completions(args.url, prompt, MAX_TOKENS)
            text = resp["choices"][0]["text"]
            found = re.search(r"\d{4}", text)
            usage = resp["usage"]
            rows.append({
                "turn": turn, "attempt": attempt, "record": record, "expected": CODES[record],
                "answered": found.group(0) if found else None,
                "correct": bool(found and found.group(0) == CODES[record]),
                "prompt_tokens": usage.get("prompt_tokens"),
                "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
                "efc_load_records": efc_loaded_since(args.container, since),
                "before_request": action,
            })
            print(tag, rows[-1], flush=True)
    (folder / "results.json").write_text(json.dumps(rows, indent=2) + "\n")


def summarize(root):
    print(f"{'tag':22s} {'requests':>8s} {'correct':>7s} {'rate':>6s} {'cached_tokens(avg)':>18s} {'storage loads':>13s}")
    for folder in sorted(pathlib.Path(root).iterdir()):
        path = folder / "results.json"
        if not path.exists():
            continue
        rows = json.loads(path.read_text())
        # Eviction runs: the cold first request is not part of the path under test.
        forced = [r for r in rows if r["before_request"]]
        rows = forced or rows
        cached = [r["cached_tokens"] for r in rows if r["cached_tokens"] is not None]
        loads = [r["efc_load_records"] for r in rows if r["efc_load_records"] is not None]
        print(f"{folder.name:22s} {len(rows):8d} {sum(r['correct'] for r in rows):7d} "
              f"{100 * sum(r['correct'] for r in rows) / len(rows):5.0f}% {sum(cached) / len(cached) if cached else float('nan'):18.0f} "
              f"{sum(loads) if loads else float('nan'):13.0f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--model", default="/data/models/Qwen4-35B-A3B-FP8")
    ap.add_argument("--out", default="/data/kvcs-bench/parity")
    ap.add_argument("--container", help="vLLM container name; enables the storage-load count (default: qwen4-tp1-$ARM)")
    ap.add_argument("--tag")
    ap.add_argument("--repeat", type=int, default=1, help="requests per record")
    ap.add_argument("--evict-tokens", type=int, default=0,
                    help="prefill this many tokens of other prompts before each later turn (GPU pool: about 3.0M)")
    ap.add_argument("--restart", help="shell command run before each later turn, e.g. 'bash ../deployment/deploy_vllm_arm.sh --restart'")
    ap.add_argument("--pad-tokens", type=int, default=0,
                    help="put filler text of about this many tokens before the document (long-context check)")
    ap.add_argument("--summarize", action="store_true")
    a = ap.parse_args()
    a.container = a.container or (f"qwen4-tp1-{os.environ['ARM']}" if os.environ.get("ARM") else None)
    MODEL = a.model
    PAD = padding(a.pad_tokens) if a.pad_tokens else ""
    if a.summarize:
        summarize(a.out)
        sys.exit(0)
    if not a.tag:
        sys.exit(__doc__)
    run(a, a.tag)
