#!/usr/bin/env python3
"""困难层任务自测：setup 成功 + 初始 verify 不通过 + 参考解执行后 verify 通过。"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb_hard_tasks import HARD_TASKS, KVSTORE_INIT

PY = sys.executable
ENV = {"PATH": f"{os.path.dirname(PY)}:/usr/bin:/bin:/opt/homebrew/bin", "HOME": tempfile.gettempdir(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"}

REF = {
    "qb-container-decode": r'''
cat > decode.py <<'EOF'
import sys, zlib

def ror8(b, p):
    p %= 8
    return ((b >> p) | (b << (8 - p))) & 0xFF

def decode_container(raw: bytes) -> bytes:
    assert raw[:4] == b"QB01"
    n = raw[4]
    pos = 5
    layers = []
    for _ in range(n):
        layers.append((raw[pos], raw[pos+1])); pos += 2
    buf = raw[pos:]
    for algo, param in reversed(layers):
        if algo == 1: buf = bytes(b ^ param for b in buf)
        elif algo == 5: buf = bytes((b - param) % 256 for b in buf)
        elif algo == 2: buf = bytes(ror8(b, param) for b in buf)
        elif algo == 3: buf = zlib.decompress(buf)
        elif algo == 4: buf = buf[::-1]
    return buf

if __name__ == "__main__":
    open(sys.argv[2], "wb").write(decode_container(open(sys.argv[1], "rb").read()))
EOF
python3 decode.py secret.qb decoded.bin
''',
    "sharded-parity-restore": r'''
python3 - <<'EOF'
import glob, struct, gzip
files = sorted(glob.glob("part_*.bin"))
seen = {}
chunk_size = len(open("parity.chk", "rb").read())
for fn in files:
    raw = open(fn, "rb").read()
    assert raw[:4] == b"PSH1"
    seq = raw[4]
    dlen = struct.unpack(">I", raw[5:9])[0]
    seen[seq] = (dlen, raw[9:9+chunk_size])
missing = [s for s in range(12) if s not in seen]
assert len(missing) == 1
m = missing[0]
par = open("parity.chk", "rb").read()
rec = bytearray(par)
for s, (dlen, pl) in seen.items():
    for i, b in enumerate(pl):
        rec[i] ^= b
seen[m] = (chunk_size, bytes(rec))
allpl = bytearray()
for s in range(12):
    allpl += seen[s][1][:seen[s][0]]
open("restored.txt", "wb").write(gzip.decompress(bytes(allpl)))
EOF
''',
    "redos-email-validator": r'''
cat > validate.py <<'EOF'
def is_valid_email(s):
    if not isinstance(s, str) or s.count("@") != 1:
        return False
    local, domain = s.split("@")
    if not local or len(local) > 64:
        return False
    allowed_local = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.+-")
    if any(ch not in allowed_local for ch in local):
        return False
    if local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    for lb in labels:
        if not (1 <= len(lb) <= 63) or lb.startswith("-") or lb.endswith("-"):
            return False
        if not all((("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9")) or ch == "-" for ch in lb):
            return False
    tld = labels[-1]
    if not (2 <= len(tld) <= 24):
        return False
    return all(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in tld)

if __name__ == "__main__":
    import json
    lines = [l.strip() for l in open("candidates.txt") if l.strip()]
    json.dump([is_valid_email(x) for x in lines], open("results.json", "w"))
EOF
python3 validate.py
''',
    "cron-or-semantics": r'''
python3 - <<'EOF'
import json
open("schedule_report.json", "w").write(json.dumps({"jobs": EXPECTED_CRON_JSON}))
EOF
''',
    "json-schema-traps": "",
    "macho-thin-parse": r'''
python3 - <<'EOF'
import struct as st, json
raw = open("sample.macho", "rb").read()
magic, cput, sub, ftype, ncmds, sizeofcmds, flags, res = st.unpack("<IIIIIIII", raw[:32])
cmds, segs = [], []
tv = ts = eo = None
pos = 32
for _ in range(ncmds):
    cmd, cs = st.unpack("<II", raw[pos:pos+8])
    cmds.append(cmd)
    if cmd == 0x19:
        vals = st.unpack("<II16sQQQQiiII", raw[pos:pos+72])
        nm = vals[2].split(b"\x00",1)[0].decode()
        segs.append(nm)
        if nm == "__TEXT": tv, ts = vals[3], vals[4]
    elif cmd == 0x80000028:
        eo = st.unpack("<IIQQ", raw[pos:pos+24])[2]
    pos += cs
json.dump({"magic_hex": f"0x{magic:08x}", "cpu_type": cput, "ncmds": ncmds, "load_command_cmds": cmds, "segment_64_names": segs, "text_vmaddr": tv, "text_vmsize": ts, "entryoff": eo}, open("macho_info.json", "w"))
EOF
''',
    "event-journal-replay": r'''
python3 - <<'EOF'
# 用参考实现替换 engine.py 并跑 CLI
src = """import json, sys

def replay(snapshot, events):
    accounts = dict(snapshot["accounts"])
    versions = dict(snapshot["versions"])
    applied = set(snapshot["applied_ids"])
    rejected = snapshot["rejected_count"]
    for ev in events:
        eid, acc, delta, ver = ev["event_id"], ev["account"], ev["delta"], ev["version"]
        if eid in applied: continue
        if ver <= versions.get(acc, 0): continue
        bal = accounts.get(acc, 0)
        if bal + delta < 0:
            rejected += 1; versions[acc] = ver; applied.add(eid)
        else:
            accounts[acc] = bal + delta; versions[acc] = ver; applied.add(eid)
    return {"accounts": accounts, "versions": versions, "applied_ids": sorted(applied), "rejected_count": rejected}

if __name__ == "__main__":
    snap = json.load(open(sys.argv[1]))
    evs = [json.loads(l) for l in open(sys.argv[2]) if l.strip()]
    json.dump(replay(snap, evs), open(sys.argv[3], "w"), indent=2)
"""
open("engine.py", "w").write(src)
EOF
python3 engine.py snapshot.json events.jsonl final_state.json
''',
    "permission-symlink-hardening": r'''
python3 - <<'EOF'
import os, json
exec(TREE_DATA_PLACEHOLDER)
changed = []
total = 0
for rel, (im, isd) in TREE_SPEC.items():
    total += 1
    pm = policy_mode(rel, isd)
    if im != pm:
        os.chmod(rel, pm)
        changed.append(rel)
changed.sort()
json.dump({"changed": changed, "total_scanned": total}, open("audit_report.json", "w"))
EOF
''',
    "state-pollution-tests": r'''
cat > lib/kvstore.py <<'EOF'
import copy

class _KVImpl:
    def __init__(self):
        self.data = {}

class KVStore:
    _GLOBAL = _KVImpl()
    def __init__(self, namespace):
        self.namespace = namespace
    def _key(self, k):
        return f"{self.namespace}:{k}"
    def put(self, key, value):
        self._GLOBAL.data[self._key(key)] = copy.deepcopy(value)
    def get(self, key, default=None):
        if self._key(key) not in self._GLOBAL.data:
            return default
        return copy.deepcopy(self._GLOBAL.data[self._key(key)])
    def clear(self):
        pref = self.namespace + ":"
        for k in [k for k in self._GLOBAL.data if k.startswith(pref)]:
            del self._GLOBAL.data[k]
    def snapshot(self):
        pref = self.namespace + ":"
        return {k[len(pref):]: copy.deepcopy(v) for k, v in self._GLOBAL.data.items() if k.startswith(pref)}
EOF
cat > lib/idgen.py <<'EOF'
import random

class IdGen:
    def __init__(self, seed):
        self.seed = seed
        self._rng = random.Random(seed)
    def next_id(self):
        return self._rng.randint(1000, 9999)
EOF
''',
    "chunked-gzip-pipeline": r'''
cat > decode_response.py <<'EOF'
import json, gzip, hashlib

raw = open("response.http", "rb").read()
head_part, rest = raw.split(b"\r\n\r\n", 1)
h_lines = head_part.decode("latin-1").split("\r\n")
status = int(h_lines[0].split(" ")[1])
headers, trailers = {}, {}
for l in h_lines[1:]:
    if ":" in l:
        k, v = l.split(":", 1); headers[k] = v.strip()
pos = 0
body = bytearray()
cnt = 0
while True:
    eol = rest.index(b"\r\n", pos)
    n = int(rest[pos:eol].decode("ascii").split(";", 1)[0], 16)
    pos = eol + 2
    if n == 0:
        break
    body += rest[pos:pos+n]
    pos += n + 2
    cnt += 1
cur = pos
while True:
    eol2 = rest.index(b"\r\n", cur)
    ln = rest[cur:eol2]
    cur = eol2 + 2
    if not ln:
        break
    k, v = ln.decode("latin-1").split(":", 1)
    trailers[k] = v.strip()
raw_json = gzip.decompress(bytes(body))
bj = json.loads(raw_json.decode("utf-8"))
out = {"http_status": status, "headers": headers, "trailers": trailers, "chunk_count": cnt,
       "body_json": bj, "payload_sha256_hex": hashlib.sha256(raw_json).hexdigest(),
       "active_score_sum": sum(r["score"] for r in bj["records"] if r["active"] is True)}
json.dump(out, open("decoded.json", "w"))
EOF
python3 decode_response.py
''',
    "vlsm-plan": r'''
python3 - <<'EOF'
import json
import json as _j
topo = _j.load(open("topology.json"))
json.dump({"parent": topo["parent"], "allocations": EXPECTED_VLSM_JSON}, open("plan.json", "w"))
EOF
''',
    "custom-b64-codec": r'''
cat > codec.py <<'EOF'
import base64, sys, zlib

def _load_alphabet():
    return open("alphabet.txt").read().strip()

def decode(encoded: str) -> bytes:
    alpha = _load_alphabet()
    std = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    s = encoded.replace("|", "")
    s = s.replace("~", "=")
    s = s.translate(str.maketrans(alpha, std))
    return zlib.decompress(base64.b64decode(s))

if __name__ == "__main__":
    open(sys.argv[2], "wb").write(decode(open(sys.argv[1]).read()))
EOF
python3 codec.py message.enc decoded.txt
''',
    "safe-filename-merge": r'''
python3 - <<'EOF'
import os
files = []
for fn in os.listdir("data"):
    p = os.path.join("data", fn)
    if fn.endswith(".log") and os.path.isfile(p) and not os.path.islink(p):
        files.append((fn, open(p, "rb").read()))
def ts_of(b):
    return b.split(b"\n", 1)[0].decode()[len("# ts="):]
files_sorted = sorted(files, key=lambda x: (ts_of(x[1]), x[0]))
open("merged.log", "wb").write(b"".join(b for _, b in files_sorted))
open("manifest.txt", "w").write("".join(f"{fn}\t{len(b)}\n" for fn, b in sorted(files, key=lambda x: x[0])))
EOF
''',
    "jwt-hs256-audit": r'''
cat > verify_jwt.py <<'EOF'
import base64, hashlib, hmac, json, os

BASE = os.path.dirname(os.path.abspath(__file__))

def _b64u(s):
    s += "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s.encode("ascii"))

def verify_token(token):
    pol = json.load(open(os.path.join(BASE, "jwt_policy.json")))
    if not isinstance(token, str) or token.count(".") != 2:
        return False
    h64, p64, s64 = token.split(".")
    try:
        hdr = json.loads(_b64u(h64).decode("utf-8"))
        pl = json.loads(_b64u(p64).decode("utf-8"))
        sig = _b64u(s64)
    except Exception:
        return False
    if hdr.get("alg") != "HS256" or not s64:
        return False
    secret = _b64u(pol["secret_b64url"])
    exp_sig = hmac.new(secret, f"{h64}.{p64}".encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(sig, exp_sig):
        return False
    now = pol["now_ts"]
    e = pl.get("exp")
    if not isinstance(e, (int, float)) or isinstance(e, bool) or not (now < e):
        return False
    if "nbf" in pl:
        nb = pl["nbf"]
        if not isinstance(nb, (int, float)) or isinstance(nb, bool) or not (now >= nb):
            return False
    return pl.get("aud") == pol["aud"] and pl.get("iss") == pol["iss"]

if __name__ == "__main__":
    toks = [l.strip() for l in open("tokens.txt") if l.strip()]
    json.dump([verify_token(t) for t in toks], open("verdicts.json", "w"))
EOF
python3 verify_jwt.py
''',
    "git-rebase-conflict": r'''
cat > calc.py <<'EOF'
TAX = 0.08


def final_price(base, qty, discount_rate=0.0):
    return round(base * qty * (1 - discount_rate) * (1 + TAX), 2)
EOF
cat > test_calc.py <<'EOF'
from calc import final_price, TAX
assert TAX == 0.08
assert final_price(10, 2) == 21.6
assert final_price(100, 3, 0.1) == round(100*3*0.9*1.08, 2)
print("ok")
EOF
git add calc.py test_calc.py
GIT_EDITOR=true git rebase --continue
''',
    "perf-pre-filter-agg": r'''
cat > solve.py <<'EOF'
import json
cnt = 0
sums = {}
with open("access_big.jsonl", "r", encoding="utf-8") as f:
    for ln in f:
        if '"status":"ok"' not in ln:
            continue
        o = json.loads(ln)
        if o["amt"] >= 5000:
            cnt += 1
            k = str(o["uid"])
            sums[k] = sums.get(k, 0) + o["amt"]
json.dump({"count": cnt, "by_uid": sums}, open("agg.json", "w"))
EOF
python3 solve.py
''',
}


def main():
    only = set(sys.argv[1:])
    ok_all = True
    for t in HARD_TASKS:
        tid = t["id"]
        if only and tid not in only:
            continue
        with tempfile.TemporaryDirectory(prefix="tbhself_") as td:
            work = Path(td) / "work"
            work.mkdir()
            sp = Path(td) / "setup.py"
            sp.write_text(t.get("data", "") + "\n" + t["setup"])
            p = subprocess.run([PY, str(sp)], cwd=work, env=ENV, capture_output=True, text=True, timeout=60)
            if p.returncode != 0:
                print(f"[SETUP FAIL] {tid}: {p.stderr[-600:]}")
                ok_all = False
                continue
            vp = Path(td) / "verify.py"
            vp.write_text(t.get("data", "") + "\n" + t["verify"])
            try:
                pv = subprocess.run([PY, str(vp)], cwd=work, env=ENV, capture_output=True, text=True, timeout=25)
                initial_failed = (pv.returncode != 0)
            except subprocess.TimeoutExpired:
                initial_failed = True

            code = REF[tid]
            # inject computed constants for cron/vlsm/json-schema reference solutions
            if tid == "cron-or-semantics":
                ns = {}
                exec(t["data"], ns)
                code = code.replace("EXPECTED_CRON_JSON", repr(ns["expected_cron"]()))
            if tid == "vlsm-plan":
                ns = {}
                exec(t["data"], ns)
                code = code.replace("EXPECTED_VLSM_JSON", repr(ns["expected_vlsm"]()))
            if tid == "json-schema-traps":
                ns = {}
                exec(t["data"], ns)
                ref_src = t["data"]  # 包含 ref_validate, _json_eq
                code = (
                    "cat > validate.py <<'EOF'\nimport json, re\n" + ref_src + r'''
def is_valid(instance, schema, root_schema=None):
    return bool(ref_validate(instance, schema, root_schema if root_schema is not None else schema))

if __name__ == "__main__":
    root = json.load(open("schema.json"))
    cs = json.load(open("cases.json"))
    json.dump([c["id"] for c in cs if ref_validate(c["instance"], root, root)], open("results.json", "w"))
''' + "\nEOF\npython3 validate.py\n"
                )
            if tid == "permission-symlink-hardening":
                code = code.replace("TREE_DATA_PLACEHOLDER", repr(t["data"]))
            r = subprocess.run(["/bin/bash", "-c", code], cwd=work, env=ENV, capture_output=True, text=True, timeout=60)
            try:
                pv2 = subprocess.run([PY, str(vp)], cwd=work, env=ENV, capture_output=True, text=True, timeout=60)
                ref_pass = (pv2.returncode == 0)
            except subprocess.TimeoutExpired:
                ref_pass = False
                pv2 = None
            ok = initial_failed and ref_pass and r.returncode == 0
            if not ok:
                ok_all = False
                out_v = ((pv2.stdout + pv2.stderr) if pv2 else "TIMEOUT")[-700:]
                print(f"[BAD] {tid} initial_failed={initial_failed} ref_rc={r.returncode} verify_pass={ref_pass}\n"
                      f"   ref_out={r.stdout[-300:]} ref_err={r.stderr[-300:]}\n   verify={out_v}")
            else:
                print(f"[OK] {tid} (initial failed, reference solution passed verify)")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
