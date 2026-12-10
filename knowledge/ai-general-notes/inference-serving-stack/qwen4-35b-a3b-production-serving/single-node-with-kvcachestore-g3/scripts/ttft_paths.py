#!/usr/bin/env python3
"""TTFT of one long prompt on each cache path: cold, GPU hit, host memory hit, storage hit.

Reading KV back from KVCacheStore only pays off when it is faster than recomputing
the prompt. The comparison is therefore the TTFT of a storage hit against the TTFT
of a cold request of the same length on the same arm.

  ARM=kvcs python3 ttft_paths.py --lengths 8192 32768 --repeat 2 --tag kvcs \
      --restart "bash ../deployment/deploy_vllm_arm.sh --restart"
  ARM=baseline python3 ttft_paths.py --lengths 8192 32768 --repeat 2 --tag baseline
  python3 ttft_paths.py --summarize

A cold request uses a prompt never sent before. The GPU hit resends a prompt that is
still in the GPU pool. Before a host memory hit other prompts are prefilled until
the GPU pool has turned over once; before a storage hit the engine is restarted.
After every start one short unrelated request is sent first, so that one-off
initialisation work is not counted in the first measured request.
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
import urllib.request

MODEL = "/data/models/Qwen4-35B-A3B-FP8"
# About 13 tokens per line for this tokenizer; the measured length is reported.
LINES_PER_TOKEN = 1 / 13


def prompt_of(salt, tokens):
    """Text of about `tokens` tokens; a new salt gives a prompt never sent before."""
    return "\n".join(f"{salt * 1000003 + i:012d} unrelated filler record number {i}"
                     for i in range(max(4, int(tokens * LINES_PER_TOKEN))))


def request(url, prompt, max_tokens=8):
    """Stream one completion; return the time to the first text, TTFT, and the usage."""
    body = {"model": MODEL, "prompt": prompt, "temperature": 0, "max_tokens": max_tokens,
            "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(url.rstrip("/") + "/v1/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    ttft, usage = None, None
    with urllib.request.urlopen(req, timeout=900) as resp:
        for raw in resp:
            line = raw.decode().strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            usage = chunk.get("usage") or usage
            text = (chunk.get("choices") or [{}])[0].get("text")
            if ttft is None and text:
                ttft = time.perf_counter() - start
    return ttft, usage


def efc_loads(container):
    """Storage loads in the container log since the process started."""
    if not container:
        return None
    log = subprocess.run(["docker", "logs", container], capture_output=True, text=True, timeout=120)
    return len(re.findall(r"\[KvcsSecondaryTierManager\].*?\bloaded \d+/\d+", log.stdout + log.stderr))


def evict_gpu_pool(url, tokens, salt, workers=8):
    """Prefill other long prompts until the GPU pool has turned over once."""
    lock = threading.Lock()
    state = {"done": 0, "next": 0}

    def worker():
        while state["done"] < tokens:
            with lock:
                i = state["next"]
                state["next"] += 1
            # A new salt per eviction: a repeated prompt would hit the host tier
            # and would no longer be prefilled.
            _, usage = request(url, prompt_of(salt + i, 27000), 1)
            with lock:
                state["done"] += usage["prompt_tokens"]

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return state["done"]


def measure(args, path, salt, tokens, note=None):
    ttft, usage = request(args.url, prompt_of(salt, tokens))
    if ttft is None or not usage:
        sys.exit(f"no answer for path {path}, salt {salt}")
    row = {"path": path, "target_tokens": tokens, "prompt_tokens": usage["prompt_tokens"],
           "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
           "ttft_ms": round(ttft * 1000), "efc_loads_total": efc_loads(args.container), "note": note}
    print(args.tag, row, flush=True)
    return row


def run(args):
    folder = pathlib.Path(args.out) / args.tag
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    # Every start of the engine is followed by one short request that is not measured.
    measure(args, "warmup", args.salt, 32)
    for attempt in range(1, args.repeat + 1):
        for tokens in args.lengths:
            # The first send of a path prompt is a cold request; later cold
            # requests use prompts never sent before.
            salt = 10_000 + tokens if attempt == 1 else 10_000 + attempt * 100_000 + tokens
            rows.append(measure(args, "cold", salt, tokens, f"attempt {attempt}"))
    if args.repeat > 1:
        for attempt in range(2, args.repeat + 1):
            for tokens in args.lengths:
                rows.append(measure(args, "gpu", 10_000 + tokens, tokens, f"attempt {attempt}"))
    if args.evict:
        for attempt in range(1, args.repeat + 1):
            start = time.time()
            evicted = evict_gpu_pool(args.url, args.evict, 5_000_000 + args.salt * 1000 + attempt)
            note = f"attempt {attempt}; evicted {evicted} tokens in {time.time() - start:.0f}s"
            for tokens in args.lengths:
                rows.append(measure(args, "host", 10_000 + tokens, tokens, note))
    if args.restart:
        for attempt in range(1, args.repeat + 1):
            subprocess.run(args.restart, shell=True, check=True)
            measure(args, "warmup", args.salt, 32)
            for tokens in args.lengths:
                rows.append(measure(args, "storage", 10_000 + tokens, tokens, f"attempt {attempt}"))
    (folder / "results.json").write_text(json.dumps(rows, indent=2) + "\n")


def summarize(root):
    stats = {}
    for folder in sorted(pathlib.Path(root).iterdir()):
        path = folder / "results.json"
        if path.exists():
            for row in json.loads(path.read_text()):
                if row["path"] != "warmup":
                    stats.setdefault((folder.name, row["path"], row["target_tokens"]), []).append(row)
    print(f"{'tag':10s} {'path':8s} {'target':>7s} {'n':>2s} {'tokens':>7s} {'cached':>7s} "
          f"{'TTFT mean ms':>13s} {'min':>6s} {'max':>6s} {'ms/1K tokens':>12s}")
    for (tag, path, target), rows in sorted(stats.items()):
        ttfts = [r["ttft_ms"] for r in rows]
        tokens = sum(r["prompt_tokens"] for r in rows) / len(rows)
        cached = [r["cached_tokens"] or 0 for r in rows]
        print(f"{tag:10s} {path:8s} {target:7d} {len(rows):2d} {tokens:7.0f} {sum(cached) / len(cached):7.0f} "
              f"{sum(ttfts) / len(ttfts):13.0f} {min(ttfts):6d} {max(ttfts):6d} "
              f"{sum(r['ttft_ms'] / r['prompt_tokens'] * 1000 for r in rows) / len(rows):12.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--out", default="/data/kvcs-bench/ttft")
    ap.add_argument("--container", help="vLLM container name (default: qwen4-tp1-$ARM)")
    ap.add_argument("--tag")
    ap.add_argument("--lengths", type=int, nargs="+", default=[8192, 32768])
    ap.add_argument("--repeat", type=int, default=2, help="requests per path and length")
    ap.add_argument("--salt", type=int, default=2026, help="changes every prompt; use a new value for a cold run")
    ap.add_argument("--evict", type=int, default=0,
                   help="prefill this many tokens of other prompts before each host hit (GPU pool: about 3.0M)")
    ap.add_argument("--restart", help="shell command that restarts the engine, run before each storage hit")
    ap.add_argument("--summarize", action="store_true")
    a = ap.parse_args()
    a.container = a.container or (f"qwen4-tp1-{os.environ['ARM']}" if os.environ.get("ARM") else None)
    if a.summarize:
        summarize(a.out)
        sys.exit(0)
    if not a.tag:
        sys.exit(__doc__)
    run(a)
