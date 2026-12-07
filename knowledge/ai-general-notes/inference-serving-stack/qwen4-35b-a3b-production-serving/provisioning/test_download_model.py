#!/usr/bin/env python3
"""Loopback self-test for download_model.py: fake repo -> plan -> fetch x2 -> merge.

Run:  python3 -B test_download_model.py
No network: the "model host" is an in-process Range-capable server, the two "nodes" are
two sub-directories of a temporary directory. Verifies sizes and sha256 after the merge."""
import hashlib
import http.server
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

SCRIPT = pathlib.Path(__file__).with_name("download_model.py")


class RangeHandler(http.server.BaseHTTPRequestHandler):
    root = "."

    def do_GET(self):
        path = os.path.join(self.root, self.path.lstrip("/"))
        if not os.path.isfile(path):
            self.send_error(404)
            return
        size = os.path.getsize(path)
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        lo, hi = (int(m.group(1)), int(m.group(2) or size - 1)) if m else (0, size - 1)
        hi = min(hi, size - 1)
        self.send_response(206 if m else 200)
        self.send_header("Content-Length", str(hi - lo + 1))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(lo)
            remaining = hi - lo + 1
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def log_message(self, *args):
        pass


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def run(*args):
    r = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(f"{args} failed:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dlm_selftest_"))
    try:
        repo, node0, node1 = tmp / "repo", tmp / "node0", tmp / "node1"
        for d in (repo, node0, node1):
            d.mkdir()
        files = {"config.json": b"{}" * 50, "tokenizer.json": os.urandom(20_000),
                 "shard-a.bin": os.urandom(150_000), "shard-b.bin": os.urandom(90_000),
                 "huge.bin": os.urandom(400_000)}
        for name, blob in files.items():
            (repo / name).write_bytes(blob)
        manifest = {"repo": "fake/model", "source": "modelscope", "base_url": "",
                    "files": [{"path": n, "size": len(b), "sha256": sha256(repo / n)} for n, b in files.items()]}
        (tmp / "m.json").write_text(json.dumps(manifest))
        RangeHandler.root = str(repo)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        run("plan", "--manifest", tmp / "m.json", "--nodes", 2, "--out-prefix", tmp / "plan",
            "--large-bytes", 50_000, "--split-bytes", 300_000)
        plans = [json.loads((tmp / f"plan_{i}.json").read_text()) for i in range(2)]
        split = {i["path"] for i in plans[0]["large"] if not i.get("whole")}
        assert split == {"huge.bin"}, split
        owners = {i["path"]: n["node"] for n in plans for i in n["large"] if i["path"] not in split}
        assert set(owners) == {"shard-a.bin", "shard-b.bin"} and set(owners.values()) == {0, 1}, owners
        assert all(len(n["small"]) == 2 for n in plans), plans
        run("fetch", "--plan", tmp / "plan_0.json", "--base-url", base, "--dir", node0, "--parallel", 4)
        run("fetch", "--plan", tmp / "plan_1.json", "--base-url", base, "--dir", node1, "--parallel", 4)
        assert (node0 / "huge.bin.part0").stat().st_size + (node1 / "huge.bin.part1").stat().st_size == 400_000

        serve = [subprocess.Popen([sys.executable, "-B", str(SCRIPT), "serve", "--dir", str(d),
                                   "--bind", "127.0.0.1", "--port", str(port)], stdout=subprocess.DEVNULL)
                 for d, port in ((node1, 18181), (node0, 18180))]
        try:
            for port in (18180, 18181):
                for _ in range(50):
                    try:
                        urllib.request.urlopen(f"http://127.0.0.1:{port}/config.json", timeout=1).close()
                        break
                    except OSError:
                        time.sleep(0.1)
            peers = "http://127.0.0.1:18180,http://127.0.0.1:18181"
            run("merge", "--plan", tmp / "plan_0.json", "--manifest", tmp / "m.json", "--dir", node0,
                "--peers", peers, "--out-prefix", tmp / "plan", "--split-bytes", 300_000)
        finally:
            for p in serve:
                p.terminate()
        for name, blob in files.items():
            assert sha256(node0 / name) == sha256(repo / name), name
        assert not list(node0.glob("*.part*")) and (node0 / ".download_complete").exists()
        print("SELFTEST OK:", sorted(files), "split=huge.bin whole=shard-a.bin,shard-b.bin")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    main()
