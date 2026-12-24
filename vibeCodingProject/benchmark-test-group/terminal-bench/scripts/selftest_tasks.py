#!/usr/bin/env python3
"""本地自测：每个任务的 setup 必须成功、未解题 verify 必须失败（非空任务）、参考解执行后 verify 必须 PASS。"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb_tasks import TASKS

PY = sys.executable
ENV = {"PATH": f"{os.path.dirname(PY)}:/usr/bin:/bin:/opt/homebrew/bin", "HOME": tempfile.gettempdir(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"}

REF = {
    "access-log-analytics": r'''
python3 - <<'EOF'
import re, math, json
from collections import Counter
rx = re.compile(r'^(\S+) - - \[[^\]]+\] "([A-Z]+) (\S+) HTTP/1\.1" (\d{3}) (\d+) (\d+)$')
lat, ips, s5, pc = [], set(), 0, Counter()
for ln in open("access.log"):
    m = rx.match(ln.strip())
    if not m: continue
    ip, _, p, st, _, l = m.groups()
    ips.add(ip); pc[p] += 1; lat.append(int(l)); st = int(st)
    if 500 <= st <= 599: s5 += 1
lat.sort()
json.dump({"total_valid_lines": len(lat), "status_5xx": s5, "unique_ips": len(ips),
           "p95_ms": lat[math.ceil(0.95*len(lat))-1],
           "top_path": sorted(pc.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]}, open("summary.json", "w"))
EOF
''',
    "csv-clean-normalize": r'''
python3 - <<'EOF'
import math
rows = []
for ln in open("raw.csv", encoding="utf-8-sig").read().splitlines():
    s = ln.strip()
    if not s or s.startswith("id,"): continue
    ps = [p.strip() for p in (s.split(",") if "," in s else s.split(";"))]
    if len(ps) != 4: continue
    i, n, e, sc = ps
    if not (i.isdigit() and i.isascii()): continue
    try:
        f = float(sc)
        if not math.isfinite(f): continue
    except Exception: continue
    rows.append((int(i), n, e.lower(), f"{f:.2f}"))
best, order = {}, []
for r in rows:
    if r[2] not in best:
        best[r[2]] = r; order.append(r[2])
    elif r[0] < best[r[2]][0]:
        best[r[2]] = r
final = sorted((best[e] for e in order), key=lambda r: (r[0], r[2]))
open("clean.csv", "w").write("id,name,email,score\n" + "".join(f"{r[0]},{r[1]},{r[2]},{r[3]}\n" for r in final))
EOF
''',
    "git-recovery": r'''
V1=$(git log --format=%s -n 3 | grep -n "v1: working total" >/dev/null; git rev-parse HEAD~2)
git checkout "$V1" -- app.py
git diff "$V1" HEAD -- app.py > regression.patch
''',
    "jsonl-dedup-timezone": r'''
python3 - <<'EOF'
import json
from datetime import datetime, timezone
best = {}
for idx, ln in enumerate(open("events.jsonl")):
    try: o = json.loads(ln)
    except Exception: continue
    if not isinstance(o, dict) or not all(k in o for k in ("user_id","ts","seq")): continue
    if not isinstance(o["ts"], str) or not isinstance(o["seq"], int) or isinstance(o["seq"], bool): continue
    try: dt = datetime.fromisoformat(o["ts"].replace("Z","+00:00"))
    except Exception: continue
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    ts = dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    u = str(o["user_id"])
    key = (o["seq"], idx)
    if u not in best or key > best[u][0]:
        best[u] = (key, {"user_id": u, "ts": ts, "seq": o["seq"], "payload": o.get("payload")})
final = sorted((v[1] for v in best.values()), key=lambda r: (r["ts"], r["user_id"]))
open("clean.jsonl", "w").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in final))
EOF
''',
    "pii-mask-logs": r'''
python3 - <<'EOF'
import re
s = open("chat.log").read()
for p, r in [(r"sk-[A-Za-z0-9]{20,}", "[KEY]"), (r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", "[UUID]"), (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]"), (r"(?<![A-Za-z0-9])1[3-9]\d{9}(?![A-Za-z0-9])", "[PHONE]")]:
    s = re.sub(p, r, s)
open("masked.log", "w").write(s)
EOF
''',
    "tar-safe-extract": r'''
python3 - <<'EOF'
import tarfile, posixpath, os
with tarfile.open("bundle.tar") as tf:
    for m in tf.getmembers():
        if not m.isfile(): continue
        if m.name.startswith("/"): continue
        n = posixpath.normpath(m.name)
        if n == ".." or n.startswith("../") or not n.startswith("docs/") or n == "docs": continue
        rel = n[len("docs/"):]
        dest = os.path.join("output", rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with tf.extractfile(m) as src, open(dest, "wb") as dst:
            dst.write(src.read())
EOF
''',
    "binary-format-parse": r'''
python3 - <<'EOF'
import struct, json
raw = open("data.bin", "rb").read()
ver, cnt = struct.unpack(">BH", raw[4:7])
pos, recs = 7, []
lm = {1:"INFO", 2:"WARN", 3:"ERROR"}
for _ in range(cnt):
    ts, lv, ml = struct.unpack(">IBH", raw[pos:pos+7]); pos += 7
    msg = raw[pos:pos+ml].decode("utf-8"); pos += ml + 2
    recs.append({"ts": ts, "level": lm.get(lv, "UNKNOWN"), "msg": msg})
json.dump({"version": ver, "count": cnt, "records": recs}, open("records.json", "w"), ensure_ascii=False)
EOF
''',
    "lru-cache-bugs": r'''
cat > lru_cache.py <<'EOF'
from collections import OrderedDict

class LRUCache:
    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self.od = OrderedDict()
    def get(self, key):
        if key not in self.od:
            return -1
        self.od.move_to_end(key)
        return self.od[key]
    def put(self, key, value):
        self.od[key] = value
        self.od.move_to_end(key)
        while len(self.od) > self.capacity:
            self.od.popitem(last=False)
    def keys(self):
        return list(self.od.keys())
EOF
''',
    "sqlite-analytics": r'''
python3 - <<'EOF'
import sqlite3, json
con = sqlite3.connect("shop.db")
rbc = dict(con.execute("SELECT c.country, SUM(o.amount_cents) FROM orders o JOIN customers c ON o.customer_id=c.id WHERE o.status='paid' GROUP BY c.country").fetchall())
tc = con.execute("SELECT c.id, SUM(o.amount_cents) s FROM orders o JOIN customers c ON o.customer_id=c.id WHERE o.status='paid' GROUP BY c.id ORDER BY s DESC, c.id ASC LIMIT 1").fetchone()
oc = dict(con.execute("SELECT status, COUNT(*) FROM orders GROUP BY status").fetchall())
ab = [r[0] for r in con.execute("""SELECT o.id FROM orders o JOIN (SELECT customer_id, SUM(amount_cents) s, COUNT(*) n FROM orders WHERE status='paid' GROUP BY customer_id) t ON o.customer_id=t.customer_id WHERE o.status='paid' AND o.amount_cents*t.n > t.s ORDER BY o.id""").fetchall()]
json.dump({"revenue_by_country": rbc, "top_customer": tc[0] if tc else None, "order_counts": oc, "above_avg_order_ids": sorted(ab)}, open("report.json", "w"))
EOF
''',
    "dns-cname-resolver": r'''
python3 - <<'EOF'
import json
d = json.load(open("dns.json")); qs = json.load(open("queries.json"))
out = []
for q in qs:
    chain, cur = [], q
    while True:
        if cur in chain:
            out.append({"domain": q, "status": "LOOP", "ips": [], "chain": chain}); break
        chain.append(cur)
        if cur in d["A"]:
            out.append({"domain": q, "status": "OK", "ips": list(d["A"][cur]), "chain": chain}); break
        elif cur in d["CNAME"]:
            cur = d["CNAME"][cur]
        else:
            out.append({"domain": q, "status": "NXDOMAIN", "ips": [], "chain": chain}); break
json.dump(out, open("resolved.json", "w"))
EOF
''',
    "ini-config-merge": r'''
python3 - <<'EOF'
import json, re
m = {}
for fn in ["base.cfg", "prod.cfg", "local.cfg"]:
    sec = None
    for ln in open(fn):
        s = ln.strip()
        if not s or s.startswith("#"): continue
        if s.startswith("[") and s.endswith("]"):
            sec = s[1:-1].strip(); m.setdefault(sec, {})
        elif "=" in s and sec is not None:
            k, v = s.split("=", 1); m[sec][k.strip()] = v.strip()
env = json.load(open("env.json"))
m = {s: {k: re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", lambda mm: str(env[mm.group(1)]) if mm.group(1) in env else mm.group(0), v) for k, v in kv.items()} for s, kv in m.items()}
json.dump(m, open("merged.json", "w"), indent=2)
blocks = ["\n".join([f"[{s}]"] + [f"{k} = {m[s][k]}" for k in sorted(m[s])]) for s in sorted(m)]
open("merged.ini", "w").write(("\n\n".join(blocks) + "\n") if blocks else "")
EOF
''',
    "concurrency-race-fix": r'''
cat > counter.py <<'EOF'
import json, time, threading, os
base = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(base, "jobs.json")) as f:
    JOBS = json.load(f)
counts, lock, total = {}, threading.Lock(), 0
def worker(chunk):
    global total
    for k in chunk:
        with lock:
            v = counts.get(k, 0)
        time.sleep(0.001)
        with lock:
            counts[k] = counts.get(k, 0) + 1
            total += 1
ts = [threading.Thread(target=worker, args=(JOBS[i::8],)) for i in range(8)]
for t in ts: t.start()
for t in ts: t.join()
with open(os.path.join(base, "result.json"), "w") as f:
    json.dump({"total": total, "counts": counts}, f)
EOF
# 注意：参考解故意用 __file__ 目录写 result.json？验证器从 cwd=td 读 result.json，脚本同目录即 td，正确
''',
    "retry-backoff-wrapper": r'''
cat > run_with_retry.sh <<'EOF'
#!/usr/bin/env bash
rm -f attempts.log
for i in 1 2 3 4 5; do
  python3 flaky_job.py
  rc=$?
  ts=$(python3 -c 'import time; print(f"{time.time():.3f}")')
  echo "attempt $i rc=$rc ts=$ts" >> attempts.log
  if [ "$rc" -eq 0 ]; then
    exit 0
  fi
  if [ "$i" -lt 5 ]; then
    python3 -c "import time, random; b=2**($i-1); time.sleep(b + random.uniform(0.1, 1.0))"
  fi
done
exit 1
EOF
chmod +x run_with_retry.sh
''',
    "unicode-clean-count": r'''
python3 - <<'EOF'
import unicodedata, json
s = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", open("raw.txt", encoding="utf-8").read()))
s = "".join(c for c in s if c not in "\u200b\u200c\u200d\ufeff")
lines = [c for c in (" ".join(l.split()) for l in s.split("\n")) if c]
t = ("\n".join(lines) + "\n") if lines else ""
open("clean.txt", "w", encoding="utf-8").write(t)
json.dump({"chars": len(t), "lines": t.count("\n"), "words": len(t.split())}, open("stats.json", "w"))
EOF
''',
    "shell-arg-parser": r'''
cat > parse_args.sh <<'EOF'
#!/usr/bin/env bash
python3 - "$@" <<'PYEOF'
import sys, json
a = sys.argv[1:]
host, port, verbose, tags, pos = None, 8080, False, [], []
i = 0
def err(msg):
    print(msg, file=sys.stderr); sys.exit(2)
while i < len(a):
    x = a[i]
    if x == "--":
        pos.extend(a[i+1:]); break
    if x in ("--host", "-H", "--port", "--tag"):
        if i + 1 >= len(a): err("missing value for " + x)
        v = a[i+1]; i += 2
        if x in ("--host", "-H"): host = v
        elif x == "--port":
            try: port = int(v)
            except Exception: err("bad port")
        else: tags.append(v)
        continue
    if x.startswith("--host="): host = x[7:]; i += 1; continue
    if x.startswith("--port="):
        try: port = int(x[7:])
        except Exception: err("bad port")
        i += 1; continue
    if x.startswith("--tag="): tags.append(x[6:]); i += 1; continue
    if x == "--verbose": verbose = True; i += 1; continue
    if x.startswith("-") and x != "-": err("unknown option " + x)
    pos.append(x); i += 1
print(json.dumps({"host": host, "port": port, "verbose": verbose, "tags": tags, "positional": pos}))
PYEOF
EOF
chmod +x parse_args.sh
''',
    "log-rotate-sim": r'''
cat > rotate.py <<'EOF'
import os, re, gzip, json
logs = "logs"
rotated = []
for fn in sorted(os.listdir(logs)):
    p = os.path.join(logs, fn)
    if not os.path.isfile(p) or not fn.endswith(".log"): continue
    if os.path.getsize(p) <= 1024: continue
    rotated.append(fn)
    data = open(p, "rb").read()
    # read old archives 1..3
    old = []
    for n in range(1, 4):
        ap = os.path.join(logs, f"{fn}.{n}.gz")
        if os.path.exists(ap):
            with gzip.open(ap, "rb") as f: old.append(f.read())
        else:
            old.append(None)
    new = [data, old[0], old[1]]
    # remove any .N.gz for this base (N>=1) and rewrite 1..3 non-None
    for name in os.listdir(logs):
        m = re.fullmatch(re.escape(fn) + r"\.(\d+)\.gz", name)
        if m:
            os.remove(os.path.join(logs, name))
    for idx, content in enumerate(new, 1):
        if content is not None:
            with gzip.open(os.path.join(logs, f"{fn}.{idx}.gz"), "wb") as f:
                f.write(content)
    open(p, "wb").truncate(0)
json.dump({"rotated": sorted(rotated), "kept_max": 3}, open("rotation.json", "w"))
EOF
python3 rotate.py
''',
}


def main():
    only = set(sys.argv[1:])
    ok_all = True
    for t in TASKS:
        if only and t["id"] not in only:
            continue
        tid = t["id"]
        with tempfile.TemporaryDirectory(prefix="tbself_") as td:
            work = Path(td) / "work"
            work.mkdir()
            sp = Path(td) / "setup.py"
            sp.write_text(t.get("data", "") + "\n" + t["setup"])
            p = subprocess.run([PY, str(sp)], cwd=work, env=ENV, capture_output=True, text=True)
            if p.returncode != 0:
                print(f"[SETUP FAIL] {tid}: {p.stderr[-500:]}")
                ok_all = False
                continue
            vp = Path(td) / "verify.py"
            vp.write_text(t.get("data", "") + "\n" + t["verify"])
            pv = subprocess.run([PY, str(vp)], cwd=work, env=ENV, capture_output=True, text=True)
            initial_failed = (pv.returncode != 0)
            if not initial_failed:
                print(f"[WARN INITIAL ALREADY PASSES] {tid} (task is trivial/empty!)")

            r = subprocess.run(["/bin/bash", "-c", REF[tid]], cwd=work, env=ENV, capture_output=True, text=True)
            pv2 = subprocess.run([PY, str(vp)], cwd=work, env=ENV, capture_output=True, text=True)
            ref_pass = (pv2.returncode == 0)
            status = "OK" if (initial_failed and ref_pass and r.returncode == 0) else "BAD"
            if status != "OK":
                ok_all = False
                print(f"[{status}] {tid} initial_failed={initial_failed} ref_rc={r.returncode} verify_pass={ref_pass}\n"
                      f"   ref_err={r.stderr[-300:]}\n   verify_out={(pv2.stdout+pv2.stderr)[-600:]}")
            else:
                print(f"[OK] {tid} (initial failed as expected, reference solution passes)")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
