#!/usr/bin/env python3
"""Multi-node model download for the GPU lab nodes (stdlib only; runs on a fresh node).

  list      --repo Qwen/Qwen4-35B-A3B-FP8 --manifest m.json      files, sizes, sha256
  speedtest --manifest m.json                                   measured MB/s per source, picks the fastest
  plan      --manifest m.json --nodes 2                         writes plan_<i>.json
  fetch     --plan plan_0.json --base-url <fastest> --dir D     run on every node with its own plan
  serve     --dir D --bind <private ip>                         run on every node, VPC only
  merge     --plan plan_0.json --manifest m.json --dir D --peers http://ip:18080,...
                                                                run once, on the merge node

Rule: every node downloads all small files itself; large files are spread over the nodes
(whole-file assignment; byte ranges only for files above --split-bytes). The merge node
pulls the missing pieces from the peers over the VPC, then verifies size and sha256.
Per-node public bandwidth is capped by the purchased peak, so N nodes download ~N times
faster than one; the merge step uses free intranet bandwidth."""
import argparse
import hashlib
import http.server
import json
import math
import os
import pathlib
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SOURCES = {
    "modelscope": "https://modelscope.cn/models/{repo}/resolve/master",
    "huggingface": "https://huggingface.co/{repo}/resolve/main",
    "hf-mirror": "https://hf-mirror.com/{repo}/resolve/main",
}
# safetensors-only labs: skip duplicate pickle weights, exports and docs.
DEFAULT_EXCLUDE = r"(\.gitattributes$|\.bin$|\.pt$|\.pth$|^onnx/|^original/|^\.mv_cache/|\.md$|\.png$|\.jpg$)"
UA = {"User-Agent": "qwen4-lab-downloader/1.0"}
CHUNK = 4 << 20
STRICT_SHA_BYTES = 1 << 20
PRINT_LOCK = threading.Lock()


def say(msg):
    with PRINT_LOCK:
        print(msg, flush=True)


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def list_files(repo, source):
    if source in ("modelscope", "auto"):
        try:
            data = get_json(f"https://modelscope.cn/api/v1/models/{repo}/repo/files?Revision=master&Recursive=true")
            files = [{"path": f["Path"], "size": int(f.get("Size") or 0), "sha256": f.get("Sha256") or None}
                     for f in data["Data"]["Files"] if f.get("Type") != "tree"]
            return files, "modelscope"
        except (OSError, ValueError, KeyError) as e:
            if source != "auto":
                raise
            say(f"modelscope listing failed ({e}); falling back to huggingface")
    data = get_json(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true")
    files = [{"path": f["path"], "size": int(f.get("size") or (f.get("lfs") or {}).get("size") or 0),
              "sha256": (f.get("lfs") or {}).get("oid")} for f in data if f.get("type") == "file"]
    return files, "huggingface"


def cmd_list(args):
    files, source = list_files(args.repo, args.source)
    exclude = re.compile(args.exclude)
    files = [f for f in files if not exclude.search(f["path"])]
    manifest = {"repo": args.repo, "source": source, "base_url": SOURCES[source].format(repo=args.repo), "files": files}
    pathlib.Path(args.manifest).write_text(json.dumps(manifest, indent=1))
    total = sum(f["size"] for f in files)
    print(json.dumps({"source": source, "files": len(files), "total_gb": round(total / 1e9, 2),
                      "largest": sorted(files, key=lambda f: -f["size"])[:3]}, indent=1))


def probe(base_url, path, nbytes):
    """Single-stream timed download of nbytes; mirrors the per-instance bandwidth cap."""
    url = f"{base_url}/{urllib.parse.quote(path)}"
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes=0-{nbytes - 1}"})
    t0, got, first = time.time(), 0, None
    with urllib.request.urlopen(req, timeout=60) as r:
        if r.status != 206:
            say(f"  {base_url}: server ignored Range (HTTP {r.status}); measuring a partial read")
        while got < nbytes:
            chunk = r.read(min(CHUNK, nbytes - got))
            if not chunk:
                break
            if first is None:
                first = time.time()
            got += len(chunk)
    elapsed = max(time.time() - t0, 1e-6)
    return {"base_url": base_url, "bytes": got, "seconds": round(elapsed, 2),
            "mbps": round(got / 1e6 / elapsed, 2), "ttfb_s": round((first or t0) - t0, 2)}


def cmd_speedtest(args):
    m = json.loads(pathlib.Path(args.manifest).read_text())
    target = next((f for f in m["files"] if f["path"] == args.file), None) \
        or max(m["files"], key=lambda f: f["size"])
    results = []
    for name, template in SOURCES.items():
        base = template.format(repo=m["repo"])
        try:
            r = probe(base, target["path"], args.bytes)
        except OSError as e:
            r = {"base_url": base, "error": str(e)[:120]}
        r["source"] = name
        say(json.dumps(r))
        results.append(r)
    ok = sorted((r for r in results if "mbps" in r), key=lambda r: -r["mbps"])
    if not ok:
        sys.exit("no source reachable")
    best = ok[0]
    eta = {r["source"]: round(sum(f["size"] for f in m["files"]) / 1e6 / r["mbps"] / 60, 1) for r in ok}
    print(json.dumps({"fastest": best["source"], "base_url": best["base_url"],
                      "single_node_minutes": eta, "probe_file": target["path"]}, indent=1))


def cmd_plan(args):
    m = json.loads(pathlib.Path(args.manifest).read_text())
    large = [f for f in m["files"] if f["size"] >= args.large_bytes]
    small = [f for f in m["files"] if f["size"] < args.large_bytes]
    nodes = [{"node": i, "nodes": args.nodes, "large": [], "small": small} for i in range(args.nodes)]
    load = [0] * args.nodes
    for f in sorted(large, key=lambda f: -f["size"]):
        if f["size"] <= args.split_bytes or args.nodes == 1:
            i = load.index(min(load))
            nodes[i]["large"].append({**f, "ranges": [[0, 0, f["size"] - 1]], "whole": True})
            load[i] += f["size"]
        else:
            step = math.ceil(f["size"] / args.nodes)
            for i in range(args.nodes):
                lo, hi = i * step, min(f["size"] - 1, (i + 1) * step - 1)
                if lo <= hi:
                    nodes[i]["large"].append({**f, "ranges": [[i, lo, hi]]})
                    load[i] += hi - lo + 1
    small_bytes = sum(f["size"] for f in small)
    for n in nodes:
        pathlib.Path(f"{args.out_prefix}_{n['node']}.json").write_text(json.dumps(n, indent=1))
        per_node = load[n["node"]] + small_bytes
        eta = f", ~{per_node / 1e6 / (args.bandwidth_mbps / 8) / 60:.1f} min at {args.bandwidth_mbps} Mbit/s" if args.bandwidth_mbps else ""
        say(f"plan_{n['node']}.json: {len(n['large'])} large items {load[n['node']] / 1e9:.2f}GB + "
            f"{len(small)} small files {small_bytes / 1e6:.1f}MB{eta}")


def download(url, dest, lo, hi, sha256=None, retries=5, partial=False):
    """Stream bytes lo..hi into dest with resume; verify the exact range length."""
    want = hi - lo + 1
    for attempt in range(retries):
        try:
            have = os.path.getsize(dest) if os.path.exists(dest) else 0
            if have > want:
                os.remove(dest)
                have = 0
            if have == want:
                break
            headers = {**UA}
            if lo + have > 0:
                headers["Range"] = f"bytes={lo + have}-{hi}"
            else:
                headers["Range"] = f"bytes={lo}-{hi}"
            digest, t0 = None, time.time()
            if sha256 and have == 0 and lo == 0:
                digest = hashlib.sha256()
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                if r.status != 206 and (partial or have):
                    raise OSError(f"server ignored the Range request (HTTP {r.status})")
                mode = "ab" if have else "wb"
                with open(dest, mode) as out:
                    got = have
                    while True:
                        chunk = r.read(CHUNK)
                        if not chunk:
                            break
                        out.write(chunk)
                        if digest:
                            digest.update(chunk)
                        got += len(chunk)
            if os.path.getsize(dest) == want and digest and sha256 and digest.hexdigest() != sha256:
                os.remove(dest)
                raise OSError(f"sha256 mismatch for {dest}")
            if os.path.getsize(dest) == want:
                return round(want / 1e6 / max(time.time() - t0, 1e-6), 1)
            raise OSError(f"short read {os.path.getsize(dest)}/{want}")
        except OSError as e:
            if attempt == retries - 1:
                raise
            time.sleep(3 * (attempt + 1))
    return 0.0


def fetch_item(base_url, item, directory, part=None):
    path = item["path"]
    url = f"{base_url}/{urllib.parse.quote(path)}"
    if part is None:
        dest = str(pathlib.Path(directory, path))
        pathlib.Path(dest).parent.mkdir(parents=True, exist_ok=True)
        if os.path.exists(dest) and os.path.getsize(dest) == item["size"]:
            return f"SKIP {path}"
        # Only LFS weights carry a hash that is identical across ModelScope and Hugging Face;
        # small text files differ (line endings), so their sha256 is not enforced.
        sha = item.get("sha256") if item["size"] >= STRICT_SHA_BYTES else None
        mbps = download(url, dest, 0, item["size"] - 1, sha)
        note = "" if sha or not item.get("sha256") else " sha256-not-enforced"
    else:
        idx, lo, hi = item["ranges"][0]
        dest = str(pathlib.Path(directory, path)) + f".part{idx}"
        pathlib.Path(dest).parent.mkdir(parents=True, exist_ok=True)
        mbps = download(url, dest, lo, hi, partial=True)
    return f"DONE {path}{'#' + str(part) if part is not None else ''} {item['size'] / 1e9:.2f}GB {mbps}MB/s{note if part is None else ''}"


def cmd_fetch(args):
    plan = json.loads(pathlib.Path(args.plan).read_text())
    base_url = args.base_url.rstrip("/")
    if "modelscope.cn" in base_url and "resolve/master" not in base_url:
        sys.exit("--base-url must end with /resolve/master (ModelScope) or /resolve/main (HF)")
    jobs = [(item, None) for item in plan["small"]]
    for item in plan["large"]:
        if item.get("whole"):
            jobs.append((item, None))
            continue
        for r in item["ranges"]:
            jobs.append(({**item, "ranges": [r]}, r[0]))
    failed = 0
    with ThreadPoolExecutor(args.parallel) as pool:
        futures = [pool.submit(fetch_item, base_url, item, args.dir, part) for item, part in jobs]
        for future, (item, part) in zip(futures, jobs):
            try:
                say(future.result())
            except OSError as e:
                failed += 1
                say(f"FAILED {item['path']}#{part}: {e}")
    status = {"node": plan["node"], "jobs": len(jobs), "failed": failed}
    pathlib.Path(args.plan).with_suffix(".done.json").write_text(json.dumps(status))
    print(json.dumps(status))
    sys.exit(1 if failed else 0)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def cmd_serve(args):
    if args.bind in ("0.0.0.0", ""):
        sys.exit("refusing to serve on all interfaces; pass the node's private IP as --bind")
    handler = lambda *a, **k: QuietHandler(*a, directory=args.dir, **k)
    with http.server.ThreadingHTTPServer((args.bind, args.port), handler) as httpd:
        say(f"serving {args.dir} on http://{args.bind}:{args.port} (Ctrl-C to stop)")
        httpd.serve_forever()


def local_or_peer(url, dest, size):
    """Copy a finished piece from a peer into dest, then check the exact size."""
    if os.path.exists(dest) and os.path.getsize(dest) == size:
        return
    with urllib.request.urlopen(url, timeout=120) as r, open(dest, "wb") as out:
        while True:
            chunk = r.read(CHUNK)
            if not chunk:
                break
            out.write(chunk)
    if os.path.getsize(dest) != size:
        raise OSError(f"size mismatch {dest}: {os.path.getsize(dest)}/{size}")


def cmd_merge(args):
    plan = json.loads(pathlib.Path(args.plan).read_text())
    m = json.loads(pathlib.Path(args.manifest).read_text())
    peers = [p.rstrip("/") for p in args.peers.split(",")]
    if len(peers) != plan["nodes"]:
        sys.exit(f"--peers needs {plan['nodes']} URLs in node-index order")
    # Whole-file ownership comes from the per-node plans; run `plan` on this node so they are local.
    plans = []
    for j in range(plan["nodes"]):
        p = pathlib.Path(f"{args.out_prefix}_{j}.json")
        if not p.exists():
            sys.exit(f"{p} missing; run `plan --nodes {plan['nodes']} --out-prefix {args.out_prefix}` here")
        plans.append(json.loads(p.read_text()))
    me = plan["node"]
    owner = {i["path"]: j for j, pl in enumerate(plans) for i in pl["large"] if i.get("whole")}
    split_paths = {f["path"] for f in m["files"] if f["size"] > args.split_bytes and plan["nodes"] > 1}
    failed = []

    def check(f):
        p = pathlib.Path(args.dir, f["path"])
        if not p.exists() or p.stat().st_size != f["size"]:
            return False
        return verify(p, f.get("sha256")) if f.get("sha256") and f["size"] >= STRICT_SHA_BYTES else True

    for f in m["files"]:
        path = f["path"]
        if path in split_paths:
            parts = []
            step = math.ceil(f["size"] / plan["nodes"])
            for j in range(plan["nodes"]):
                lo, hi = j * step, min(f["size"] - 1, (j + 1) * step - 1)
                if lo > hi:
                    continue
                part = str(pathlib.Path(args.dir, path)) + f".part{j}"
                if j != me:
                    local_or_peer(f"{peers[j]}/{urllib.parse.quote(path)}.part{j}", part, hi - lo + 1)
                parts.append(part)
            digest = hashlib.sha256()
            tmp = str(pathlib.Path(args.dir, path)) + ".tmp"
            with open(tmp, "wb") as out:
                for part in parts:
                    with open(part, "rb") as src:
                        while True:
                            chunk = src.read(CHUNK)
                            if not chunk:
                                break
                            digest.update(chunk)
                            out.write(chunk)
            if f.get("sha256") and digest.hexdigest() != f["sha256"]:
                failed.append(path)
                say(f"FAILED {path}: sha256 mismatch after merge")
                continue
            os.replace(tmp, str(pathlib.Path(args.dir, path)))
            for part in parts:
                os.remove(part)
            say(f"MERGED {path} from {len(parts)} parts")
        elif path in owner and owner[path] != me:
            j = owner[path]
            dest = str(pathlib.Path(args.dir, path))
            tmp = dest + ".tmp"
            local_or_peer(f"{peers[j]}/{urllib.parse.quote(path)}", tmp, f["size"])
            if f.get("sha256") and not verify(pathlib.Path(tmp), f["sha256"]):
                failed.append(path)
                say(f"FAILED {path}: sha256 mismatch from node {j}")
                continue
            os.replace(tmp, dest)
            say(f"COPIED {path} from node {j}")
        elif not check(f):
            failed.append(path)
            say(f"FAILED {path}: missing or wrong size locally")
    if not failed:
        pathlib.Path(args.dir, ".download_complete").write_text(json.dumps({"repo": m["repo"], "files": len(m["files"])}))
    print(json.dumps({"files": len(m["files"]), "failed": failed}))
    sys.exit(1 if failed else 0)


def verify(path, sha256):
    digest = hashlib.sha256()
    with open(path, "rb") as src:
        while True:
            chunk = src.read(CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest() == sha256


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list"); s.add_argument("--repo", required=True); s.add_argument("--manifest", required=True)
    s.add_argument("--source", default="auto", choices=["auto", "modelscope", "huggingface"])
    s.add_argument("--exclude", default=DEFAULT_EXCLUDE)
    s = sub.add_parser("speedtest"); s.add_argument("--manifest", required=True)
    s.add_argument("--file"); s.add_argument("--bytes", type=int, default=64 << 20)
    s = sub.add_parser("plan"); s.add_argument("--manifest", required=True); s.add_argument("--nodes", type=int, required=True)
    s.add_argument("--out-prefix", default="plan"); s.add_argument("--large-bytes", type=int, default=64 << 20)
    s.add_argument("--split-bytes", type=int, default=8 << 30); s.add_argument("--bandwidth-mbps", type=float, default=200)
    s = sub.add_parser("fetch"); s.add_argument("--plan", required=True); s.add_argument("--base-url", required=True)
    s.add_argument("--dir", required=True); s.add_argument("--parallel", type=int, default=8)
    s = sub.add_parser("serve"); s.add_argument("--dir", required=True); s.add_argument("--bind", required=True)
    s.add_argument("--port", type=int, default=18080)
    s = sub.add_parser("merge"); s.add_argument("--plan", required=True); s.add_argument("--manifest", required=True)
    s.add_argument("--dir", required=True); s.add_argument("--peers", required=True)
    s.add_argument("--out-prefix", default="plan"); s.add_argument("--split-bytes", type=int, default=8 << 30)
    args = p.parse_args()
    {"list": cmd_list, "speedtest": cmd_speedtest, "plan": cmd_plan, "fetch": cmd_fetch,
     "serve": cmd_serve, "merge": cmd_merge}[args.cmd](args)


if __name__ == "__main__":
    main()
