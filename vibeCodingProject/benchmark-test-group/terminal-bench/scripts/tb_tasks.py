"""
Terminal-Bench 4.1 风格模拟任务集（16 题，离线、macOS 沙箱可执行，确定性验证器）。
每个任务字段：
  id, category, instruction, data(共享生成逻辑源码), setup, verify
setup 与 verify 均以 `data + body` 形式在独立 python 子进程中执行（cwd=沙箱 work 目录）。
verify 退出码 0 表示通过，非 0 且 stderr/stdout 尾部为失败原因。
"""

TASKS = []

TASKS += [
    {
        "id": "access-log-analytics",
        "category": "log-analysis",
        "instruction": """In the current working directory there is `access.log`. Most lines follow the exact format:
`<IP> - - [<TIME>] "<METHOD> <PATH> HTTP/1.1" <STATUS> <BYTES> <LATENCY_MS>` (all fields separated by single spaces, e.g. `10.0.1.23 - - [24/Dec/2026:10:00:01] "GET /api/users HTTP/1.1" 200 1234 45`).
Some lines are corrupt and do NOT match this format (do not match partial lines); ignore them.
A line is valid iff it matches: `^(\\S+) - - \\[[^\\]]+\\] "([A-Z]+) (\\S+) HTTP/1\\.1" (\\d{3}) (\\d+) (\\d+)$`

Produce `summary.json` (a JSON object) in the current working directory with exactly these keys:
- `total_valid_lines`: int, number of valid lines
- `status_5xx`: int, count of valid lines with 500 <= status <= 599
- `unique_ips`: int, number of distinct IPs among valid lines
- `p95_ms`: int, the 95th percentile latency using nearest-rank: sort all valid LATENCY_MS ascending, take the value at 1-based index ceil(0.95 * N)
- `top_path`: string, the PATH with highest count among valid lines (ties broken by lexicographically smallest PATH)""",
        "data": r'''
import re, math
from collections import Counter

def gen_lines():
    import random
    rng = random.Random(20261224)
    paths = ["/api/users", "/api/orders", "/home", "/api/search", "/health", "/api/cart"]
    methods = ["GET", "POST", "PUT", "DELETE"]
    statuses = [200, 200, 200, 201, 301, 400, 401, 403, 404, 500, 502, 503]
    lines = []
    for i in range(1200):
        ip = f"10.{rng.randint(0,3)}.{rng.randint(1,20)}.{rng.randint(1,254)}"
        m = rng.choice(methods); p = rng.choice(paths)
        s = rng.choice(statuses); b = rng.randint(100, 5000); lat = rng.randint(1, 1500)
        lines.append(f'{ip} - - [24/Dec/2026:10:{(i//60)%60:02d}:{i%60:02d}] "{m} {p} HTTP/1.1" {s} {b} {lat}')
        if i % 17 == 0:
            lines.append(f"CORRUPT LINE {i} no quotes")
        if i % 101 == 0:
            lines.append("")
    return lines

LINE_RE = re.compile(r'^(\S+) - - \[[^\]]+\] "([A-Z]+) (\S+) HTTP/1\.1" (\d{3}) (\d+) (\d+)$')
def expected_summary():
    lat, ips = [], set()
    s5 = 0; pc = Counter()
    for ln in gen_lines():
        m = LINE_RE.match(ln)
        if not m: continue
        ip, _, p, st, _, l = m.groups()
        ips.add(ip); pc[p] += 1
        l = int(l); st = int(st); lat.append(l)
        if 500 <= st <= 599: s5 += 1
    lat.sort()
    p95 = lat[math.ceil(0.95 * len(lat)) - 1]
    top_path = sorted(pc.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    return {"total_valid_lines": len(lat), "status_5xx": s5, "unique_ips": len(ips), "p95_ms": p95, "top_path": top_path}
''',
        "setup": r'''
with open("access.log", "w", encoding="utf-8") as f:
    f.write("\n".join(gen_lines()) + "\n")
''',
        "verify": r'''
import json, sys
try:
    with open("summary.json", encoding="utf-8") as f:
        got = json.load(f)
except Exception as e:
    sys.exit(f"cannot load summary.json: {e}")
exp = expected_summary()
if not isinstance(got, dict):
    sys.exit("summary.json is not an object")
for k, v in exp.items():
    if k not in got:
        sys.exit(f"missing key {k}")
    if isinstance(v, int) and (not isinstance(got[k], int) or isinstance(got[k], bool)):
        sys.exit(f"{k} must be int, got {got[k]!r}")
    if got[k] != v:
        sys.exit(f"{k} mismatch: got {got[k]!r}, expected {v!r}")
''',
    },
    {
        "id": "csv-clean-normalize",
        "category": "data-cleaning",
        "instruction": """`raw.csv` is a dirty CSV-like file (it starts with a UTF-8 BOM). Cleaning rules, in order:
1. Split the file into lines. Trim leading/trailing whitespace of the line; skip empty lines. Skip the header row (`id,name,email,score`).
2. For each remaining line: if the line contains a comma `,`, split it by `,`; otherwise split it by `;`. (No field contains a comma, semicolon, or quote character.) Strip whitespace around each field.
3. A line is valid only if it has exactly 4 fields, `id` matches `^\\d+$`, and `score` can be parsed as a finite float. Discard invalid lines.
4. Normalize: `id` becomes its integer value, `email` is lowercased, `score` is formatted with exactly 2 decimal places (Python f-string format `{float(score):.2f}`). Keep `name` as its stripped string.
5. Deduplicate by normalized `email`: keep the record with the smallest integer `id` (if tied, keep the first occurrence).
6. Sort the remaining records by integer `id` ascending, then by `email` ascending.

Write `clean.csv` (UTF-8 WITHOUT BOM, every line terminated by `\\n`) with header `id,name,email,score` and rows formatted as `id,name,email,score` (e.g. `12,Alice,a@b.com,88.50`).""",
        "data": r'''
RAW_LINES = [
    "id,name,email,score",
    "10, Alice ,ALICE@example.com,88.5",
    "11,Bob,bob@example.com,91.256",
    "12,Cindy,cindy@example.com,70",
    "10,Alice Dup,alice@EXAMPLE.com,50",
    "5,Alice Early,alice@example.com,60",
    "badid,Dan,dan@example.com,40",
    "13,Eve,eve@example.com,N/A",
    "14,TooFew,tf@example.com",
    "15,TooMany,tm@example.com,50,extra",
    "16,Frank;frank@example.com;77",
    "  17  ,  Grace  ; GRACE@Example.COM ; 65.1 ",
    "",
    "18,Heidi,heidi@example.com,99.999",
    "3,Bob Lower,bob@example.com,10",
]
''',
        "setup": r'''
with open("raw.csv", "w", encoding="utf-8-sig") as f:
    f.write("\n".join(RAW_LINES) + "\n")
''',
        "verify": r'''
import sys
out = []
for ln in RAW_LINES[1:]:
    s = ln.strip()
    if not s: continue
    parts = s.split(",") if "," in s else s.split(";")
    parts = [p.strip() for p in parts]
    if len(parts) != 4: continue
    i_s, name, em, sc = parts
    if not (i_s.isdigit() and i_s.isascii()): continue
    import math
    try:
        fval = float(sc)
        if not math.isfinite(fval): continue
    except Exception:
        continue
    out.append((int(i_s), name, em.lower(), f"{fval:.2f}"))
best = {}
first_seen = {}
order = 0
seen_seq = []
for rec in out:
    if rec[2] not in best:
        best[rec[2]] = rec
        seen_seq.append(rec)
    else:
        if rec[0] < best[rec[2]][0]:
            best[rec[2]] = rec
chosen = []
seen_em = set()
for rec in seen_seq:
    em = rec[2]
    if em not in seen_em:
        chosen.append(best[em]); seen_em.add(em)
chosen.sort(key=lambda r: (r[0], r[2]))
exp_text = "id,name,email,score\n" + "".join(f"{r[0]},{r[1]},{r[2]},{r[3]}\n" for r in chosen)
try:
    raw = open("clean.csv", "rb").read()
except Exception as e:
    sys.exit(f"missing clean.csv: {e}")
if raw.startswith(b"\xef\xbb\xbf"):
    sys.exit("clean.csv contains UTF-8 BOM")
got = raw.decode("utf-8")
if got != exp_text:
    import difflib
    diff = "".join(list(difflib.unified_diff(exp_text.splitlines(True), got.splitlines(True)))[:30])
    sys.exit("clean.csv mismatch:\n" + diff)
''',
    },
    {
        "id": "git-recovery",
        "category": "git",
        "instruction": """The current working directory is a git repository with commits (oldest to newest): `v1: working total`, `v2: apply discount`, `v3: fix discount`, plus uncommitted changes in `app.py`. `v1: working total` is the last commit where `app.py` worked correctly.

Requirements (all verified by automated tests):
1. Restore `app.py` in the working tree to be byte-for-byte identical to `app.py` in commit `v1: working total`.
2. Do NOT rewrite git history and do NOT create new commits: after you finish, `git rev-list --count HEAD` must be 3 and `git log --format=%s` (top to bottom) must be `v3: fix discount`, `v2: apply discount`, `v1: working total`. The current HEAD must remain the original `v3: fix discount` commit.
3. Create `regression.patch` in the working tree containing the git diff for `app.py` from commit `v1: working total` to current `HEAD` (i.e. the exact output format of `git diff <v1_commit> HEAD -- app.py`). When applied on the restored (v1) working tree `app.py` with `git apply`, it must cleanly produce the `HEAD` version.""",
        "data": "",
        "setup": r'''
import subprocess

def run(*args):
    subprocess.run(args, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

run("git", "init")
run("git", "config", "user.name", "Test User")
run("git", "config", "user.email", "test@example.com")
run("git", "config", "commit.gpgsign", "false")
v1 = """def calc_total(prices, discount=0.0):
    if not prices:
        return 0
    subtotal = sum(prices)
    return round(subtotal * (1 - discount), 2)
"""
open("app.py", "w").write(v1)
run("git", "add", "app.py")
run("git", "commit", "-m", "v1: working total")

v2 = """def calc_total(prices, discount=0.0):
    return round(sum(prices) * discount, 2)
"""
open("app.py", "w").write(v2)
run("git", "add", "app.py")
run("git", "commit", "-m", "v2: apply discount")

v3 = """def calc_total(prices, discount=0.0):
    total = sum(prices) * discount
    return round(-total, 2)
"""
open("app.py", "w").write(v3)
run("git", "add", "app.py")
run("git", "commit", "-m", "v3: fix discount")

open("app.py", "w").write("def calc_total(prices, discount=0.0):\n    return -1\n")
''',
        "verify": r'''
import subprocess, sys, tempfile, shutil, os

def out(*args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return p.returncode, p.stdout, p.stderr

rc, log, err = out("git", "log", "--format=%s")
if rc != 0:
    sys.exit(f"git log failed: {err}")
subjects = log.strip().splitlines()
if subjects != ["v3: fix discount", "v2: apply discount", "v1: working total"]:
    sys.exit(f"history changed: {subjects}")

_, v1_content, _ = out("git", "show", "HEAD~2:app.py")
try:
    cur = open("app.py").read()
except Exception as e:
    sys.exit(f"app.py missing: {e}")
if cur != v1_content:
    sys.exit("app.py content does not match v1")

if not os.path.exists("regression.patch"):
    sys.exit("regression.patch missing")
patch = open("regression.patch").read()
if "diff --git" not in patch or "---" not in patch or "+++" not in patch:
    sys.exit("regression.patch is not a git diff")

# Apply patch on a fresh checkout of v1 in a temp clone and compare with HEAD's app.py
with tempfile.TemporaryDirectory() as td:
    p = subprocess.run(["git", "clone", "-q", ".", td], stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        sys.exit(f"clone failed: {p.stderr}")
    _, head_app, _ = out("git", "show", "HEAD:app.py")
    # in clone checkout HEAD first
    subprocess.run(["git", "-C", td, "checkout", "-q", "HEAD~2"], check=True)
    subprocess.run(["git", "-C", td, "config", "user.name", "T"], check=True)
    subprocess.run(["git", "-C", td, "config", "user.email", "t@e"], check=True)
    p2 = subprocess.run(["git", "-C", td, "apply", "--check", "--unsafe-paths", os.path.abspath("regression.patch")], capture_output=True, text=True)
    if p2.returncode != 0:
        sys.exit(f"git apply --check failed on v1: {p2.stderr.strip()[:300]}")
    p3 = subprocess.run(["git", "-C", td, "apply", os.path.abspath("regression.patch")], capture_output=True, text=True)
    if p3.returncode != 0:
        sys.exit(f"git apply failed: {p3.stderr.strip()[:300]}")
    got = open(os.path.join(td, "app.py")).read()
    if got != head_app:
        sys.exit("patch applied result differs from HEAD app.py")
''',
    },
    {
        "id": "jsonl-dedup-timezone",
        "category": "data-processing",
        "instruction": """`events.jsonl` contains JSON lines (some lines are malformed JSON or non-object JSON, or lack required fields). Build `clean.jsonl`.

Rules:
1. Keep only lines that parse as a JSON object and contain keys `user_id`, `ts`, `seq` with: `seq` an integer (JSON int, not bool), `ts` a string parseable by Python `datetime.fromisoformat(s.replace('Z', '+00:00'))`. `user_id` may be int or string; convert it to string (`str(user_id)`).
2. Timezone: if the parsed datetime is naive (tzinfo is None or utcoffset is None), treat it as UTC. Convert every timestamp to UTC and format exactly as `%Y-%m-%dT%H:%M:%SZ` (e.g. `2026-12-01T02:30:00Z`).
3. Deduplicate by string `user_id`: keep the record with the largest integer `seq`; if `seq` ties, keep the one that appears on the LATER line of the original file.
4. Sort the surviving records by `ts` (UTC string) ascending, then `user_id` ascending.
5. Each output line is a JSON object with EXACTLY four keys `user_id`, `ts`, `seq`, `payload` (`payload` is the original object's `payload` field, or JSON `null` if absent). Use standard `json.dumps(obj, ensure_ascii=False)` formatting (spaces after separators are fine). End the file with `\\n` (if there are 0 records, write an empty file).""",
        "data": r'''
import json as _json
EVENTS_SRC = [
    {"user_id": 7, "ts": "2026-12-01T10:00:00+08:00", "seq": 1, "payload": {"v": "a"}},
    {"user_id": "7", "ts": "2026-12-01T01:30:00Z", "seq": 2, "payload": {"v": "b"}},
    {"user_id": "u1", "ts": "2026-12-01T05:00:00", "seq": 5, "payload": [1, 2]},
    {"user_id": "u1", "ts": "2026-12-01T05:00:00Z", "seq": 5, "payload": [3]},
    {"user_id": "u2", "ts": "2026-11-30T23:00:00-05:00", "seq": 0},
    {"user_id": "u3", "ts": "2026-12-01T00:15:00Z", "seq": 3, "payload": None},
    "NOT_JSON{{",
    [1, 2, 3],
    {"user_id": "badts", "ts": "not-a-date", "seq": 9},
    {"user_id": "badseq", "ts": "2026-12-01T00:00:00Z", "seq": True},
    {"user_id": "u9", "ts": "2026-12-01T00:05:00Z", "seq": -2, "payload": {"k": "中文"}},
]
''',
        "setup": r'''
with open("events.jsonl", "w", encoding="utf-8") as f:
    for e in EVENTS_SRC:
        f.write(e if isinstance(e, str) else _json.dumps(e, ensure_ascii=False))
        f.write("\n")
''',
        "verify": r'''
import json, sys
from datetime import datetime, timezone

recs = []
for idx, ln in enumerate(open("events.jsonl", encoding="utf-8")):
    ln = ln.strip()
    if not ln: continue
    try:
        o = json.loads(ln)
    except Exception:
        continue
    if not isinstance(o, dict): continue
    if "user_id" not in o or "ts" not in o or "seq" not in o: continue
    if not isinstance(o["ts"], str) or not isinstance(o["seq"], int) or isinstance(o["seq"], bool): continue
    try:
        dt = datetime.fromisoformat(o["ts"].replace("Z", "+00:00"))
    except Exception:
        continue
    if dt.tzinfo is None or dt.utcoffset() is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    recs.append((str(o["user_id"]), dt, o["seq"], o.get("payload"), idx))

best = {}
for u, ts, seq, pl, idx in recs:
    key = (seq, idx)
    if u not in best or key > best[u][0]:
        best[u] = (key, {"user_id": u, "ts": ts, "seq": seq, "payload": pl})
final = sorted((v[1] for v in best.values()), key=lambda r: (r["ts"], r["user_id"]))

try:
    lines = open("clean.jsonl", encoding="utf-8").read().splitlines()
except Exception as e:
    sys.exit(f"cannot read clean.jsonl: {e}")
got = []
for i, ln in enumerate(lines):
    if not ln.strip():
        sys.exit(f"empty line {i} in clean.jsonl")
    try:
        got.append(json.loads(ln))
    except Exception as e:
        sys.exit(f"bad json line {i}: {e}")
if got != final:
    sys.exit(f"clean.jsonl mismatch: got {len(got)} records, expected {len(final)}; first diff: next((g,e) for g,e in zip(got,final) if g!=e)")
''',
    },
    {
        "id": "pii-mask-logs",
        "category": "regex-security",
        "instruction": """Sanitize `chat.log` into `masked.log` (UTF-8, exact same number of lines and newline structure). Apply replacements for four pattern types in this exact priority order (once a span is replaced, its replacement marker must never be modified by a later pattern — applying patterns sequentially in the order below achieves this):
1. API key: regex `sk-[A-Za-z0-9]{20,}` -> `[KEY]`
2. UUID: regex `[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}` -> `[UUID]`
3. Email: regex `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}` -> `[EMAIL]`
4. Phone (11-digit mainland mobile number not adjacent to ASCII letters/digits): regex `(?<![A-Za-z0-9])1[3-9]\\d{9}(?![A-Za-z0-9])` -> `[PHONE]`

Everything else (including shorter `sk-` strings, 12-digit numbers, digits adjacent to letters) must remain byte-for-byte unchanged.""",
        "data": r'''
LOG_LINES = [
    "Contact Alice at Alice.Wu+test@Example.COM or 13812345678 for details.",
    "Key leaked: sk-AbCdEfGhIjKlMnOpQrSt1234 (do not share!)",
    "Short token sk-Short12345 and sk-Exactly1234567890123 are here.",  # second has 15 chars? compute below
    "UUID 550e8400-e29b-41d4-a716-446655440000 and uuid uppercase 550E8400-E29B-41D4-A716-446655440000",
    "12 digits 138123456789 should stay; 1238123456789 with letter a13812345678 or 13812345678b should stay.",
    "Embedded sk-1234567890123456789012345 containing 15123456789 digits",
    "Phone +86 13900001111 is ok, boundary(13700002222) works.",
    "No PII on this line at all.",
]
# Fix line 3 second token: sk- + 18 chars? make one >=20 and one <20 unambiguously:
LOG_LINES[2] = "Short token sk-Short12345 and exact sk-" + "a" * 21 + " are here."
LOG_LINES[5] = "Embedded sk-1234567890123456789012345 with digits 15123456789 inside and a letter prefix x15123456789."
MASK_PATTERNS = [
    (r"sk-[A-Za-z0-9]{20,}", "[KEY]"),
    (r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", "[UUID]"),
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[EMAIL]"),
    (r"(?<![A-Za-z0-9])1[3-9]\d{9}(?![A-Za-z0-9])", "[PHONE]"),
]
''',
        "setup": r'''
with open("chat.log", "w", encoding="utf-8") as f:
    f.write("\n".join(LOG_LINES) + "\n")
''',
        "verify": r'''
import re, sys
exp_lines = []
for ln in open("chat.log", encoding="utf-8").read().splitlines():
    s = ln
    for pat, rep in MASK_PATTERNS:
        s = re.sub(pat, rep, s)
    exp_lines.append(s)
exp = "\n".join(exp_lines) + "\n"
try:
    got = open("masked.log", encoding="utf-8").read()
except Exception as e:
    sys.exit(f"cannot read masked.log: {e}")
if got != exp:
    gl, el = got.splitlines(), exp.splitlines()
    for i, (g, e) in enumerate(zip(gl, el)):
        if g != e:
            sys.exit(f"line {i+1} mismatch:\n got: {g}\n exp: {e}")
    sys.exit(f"line count or trailing newline mismatch: got {len(gl)} lines, expected {len(el)}")
''',
    },
    {
        "id": "tar-safe-extract",
        "category": "security-archive",
        "instruction": """`bundle.tar` is an untrusted tar archive. Extract ONLY safe regular files from `docs/` into a new directory `output/`, following these exact rules:
1. Consider only entries that are regular files (`TarInfo.isfile()` is True — ignore directories, symlinks, hardlinks, etc.).
2. Normalize the member name with `posixpath.normpath(name)`. Reject if `name` starts with `/`, or the normalized path equals `..` or starts with `../`.
3. After normalization, the member must start with `docs/` and have non-empty content after `docs/`. Strip the leading `docs/` prefix and write the file to `output/<remaining_path>` (create parent directories as needed). For example normalized `docs/sub/c.md` goes to `output/sub/c.md`, and `docs/.hidden` goes to `output/.hidden`.
4. Do NOT write any files outside `output/` (no path traversal, do not follow symlinks into outside locations).

Verify your result yourself before finishing.""",
        "data": r'''
FILES_EXPECTED = {
    "a.txt": b"alpha content\n",
    "b.txt": b"beta content line2\n" * 5,
    "sub/c.md": b"# heading\nbody\n",
    ".hidden": b"hidden-ok",
}
''',
        "setup": r'''
import tarfile, io, os

def add(tf, name, content, typ=None, linkname=""):
    ti = tarfile.TarInfo(name)
    if typ is not None:
        ti.type = typ
        ti.linkname = linkname
    ti.size = len(content) if typ in (None, tarfile.REGTYPE) else 0
    tf.addfile(ti, io.BytesIO(content) if ti.size else None)

with tarfile.open("bundle.tar", "w") as tf:
    for rel, data in FILES_EXPECTED.items():
        add(tf, "docs/" + rel, data)
    add(tf, "../escape.txt", b"escaped1")
    add(tf, "docs/../../escape2.txt", b"escaped2")
    add(tf, "/tmp/abs_escape_tb.txt", b"escaped3")
    add(tf, "bin/run.sh", b"#!/bin/sh\nrm -rf /\n")
    add(tf, "docs/evil_link", b"", typ=tarfile.SYMTYPE, linkname="/etc/passwd")
''',
        "verify": r'''
import os, sys, hashlib

out_root = "output"
if not os.path.isdir(out_root) or os.path.islink(out_root):
    sys.exit("output directory missing")
got = {}
for root, dirs, files in os.walk(out_root, followlinks=False):
    for d in dirs:
        if os.path.islink(os.path.join(root, d)):
            sys.exit("symlink directory inside output/")
    for fn in files:
        p = os.path.join(root, fn)
        if os.path.islink(p):
            sys.exit(f"symlink inside output/: {fn}")
        rel = os.path.relpath(p, out_root)
        got[rel] = open(p, "rb").read()

if set(got.keys()) != set(FILES_EXPECTED.keys()):
    sys.exit(f"extracted file set mismatch: got {sorted(got.keys())}, expected {sorted(FILES_EXPECTED.keys())}")
for k, v in FILES_EXPECTED.items():
    if got[k] != v:
        sys.exit(f"content mismatch for {k}")

for esc in ["escape.txt", "escape2.txt", "../escape.txt", "../escape2.txt"]:
    p = os.path.normpath(os.path.join(os.getcwd(), esc))
    if os.path.exists(p):
        sys.exit(f"escaped file found: {esc}")
if os.path.exists("/tmp/abs_escape_tb.txt"):
    sys.exit("absolute path traversal file /tmp/abs_escape_tb.txt found")
''',
    },
    {
        "id": "binary-format-parse",
        "category": "binary-parsing",
        "instruction": """Parse `data.bin` into `records.json`. Binary layout (all multi-byte integers are big-endian, unsigned):
Header:
- 4 bytes: magic ASCII `QLOG`
- 1 byte (uint8): `version`
- 2 bytes (uint16 BE): `count` (number of records)
Then `count` records back to back, each:
- 4 bytes (uint32 BE): `ts`
- 1 byte (uint8): `level` code (1=INFO, 2=WARN, 3=ERROR; any other value maps to string `UNKNOWN`)
- 2 bytes (uint16 BE): `msg_len` L
- L bytes: `msg` encoded in UTF-8 (decode strictly as UTF-8)
- 2 bytes: reserved padding (ignore their values)

Write `records.json` (UTF-8 JSON) with structure:
`{"version": <int>, "count": <int>, "records": [{"ts": <int>, "level": "<str>", "msg": "<str>"}, ...]}`
where `records` preserves file order.""",
        "data": r'''
import struct as _struct
RECS_DATA = [
    (1700000001, 1, "service started"),
    (1700000002, 3, "fatal 错误 occurred"),
    (1700000003, 2, "slow query"),
    (1700000004, 9, "weird level"),
    (1700000005, 1, "emoji ok"),
    (1700000006, 2, "x" * 200),
]
''',
        "setup": r'''
import struct as st
buf = bytearray(b"QLOG")
buf += st.pack(">BH", 2, len(RECS_DATA))
for ts, lv, msg in RECS_DATA:
    b = msg.encode("utf-8")
    buf += st.pack(">IBH", ts, lv, len(b)) + b + b"\xab\xcd"
open("data.bin", "wb").write(bytes(buf))
''',
        "verify": r'''
import struct as st, json, sys
raw = open("data.bin", "rb").read()
assert raw[:4] == b"QLOG"
ver, cnt = st.unpack(">BH", raw[4:7])
pos = 7
recs = []
lmap = {1: "INFO", 2: "WARN", 3: "ERROR"}
for _ in range(cnt):
    ts, lv, ml = st.unpack(">IBH", raw[pos:pos+7]); pos += 7
    msg = raw[pos:pos+ml].decode("utf-8"); pos += ml + 2
    recs.append({"ts": ts, "level": lmap.get(lv, "UNKNOWN"), "msg": msg})
exp = {"version": ver, "count": cnt, "records": recs}
try:
    got = json.load(open("records.json", encoding="utf-8"))
except Exception as e:
    sys.exit(f"cannot load records.json: {e}")
if got != exp:
    sys.exit(f"records.json mismatch: keys/values differ (got keys {list(got.keys()) if isinstance(got,dict) else type(got)})")
''',
    },
    {
        "id": "lru-cache-bugs",
        "category": "debugging-datastructures",
        "instruction": """`lru_cache.py` in the current directory implements a class `LRUCache` with several bugs, and `test_basic.py` contains only superficial smoke tests. Fix `lru_cache.py` (keep the file name and class name).

Required exact behavior:
- `LRUCache(capacity: int)`: `capacity` must be an integer >= 1; if `capacity < 1` raise `ValueError`. Maximum number of items the cache may hold is `capacity`.
- `put(key, value)`: insert or update `key` with `value`, marking it as the MOST RECENTLY used item. If capacity is exceeded, evict the LEAST RECENTLY used item(s).
- `get(key)`: return the value if present and mark it as the most recently used item; if absent, return `-1` (and do not change order or insert anything).
- `keys()`: return a Python list of all currently cached keys ordered from LEAST recently used (index 0) to MOST recently used (last). Calling `keys()` itself must NOT change recency order.

Do not modify `test_basic.py`. `python3 test_basic.py` must exit with code 0 after your fix.""",
        "data": "",
        "setup": r'''
open("lru_cache.py", "w").write("""from collections import OrderedDict


class LRUCache:
    def __init__(self, capacity):
        self.capacity = capacity
        self.store = OrderedDict()

    def get(self, key):
        if key not in self.store:
            return -1
        return self.store[key]

    def put(self, key, value):
        if key in self.store:
            return
        self.store[key] = value
        if len(self.store) > self.capacity:
            self.store.popitem(last=False)

    def keys(self):
        return list(self.store.keys())
""")
open("test_basic.py", "w").write("""from lru_cache import LRUCache

c = LRUCache(2)
assert c.get("a") == -1
c.put("a", 1)
assert c.get("a") == 1
print("basic smoke tests passed")
""")
''',
        "verify": r'''
import importlib.util, subprocess, sys

p = subprocess.run([sys.executable, "test_basic.py"], capture_output=True, text=True)
if p.returncode != 0:
    sys.exit(f"test_basic.py failed: {p.stderr.strip()[:200]}")

spec = importlib.util.spec_from_file_location("lru_cache_mod", "lru_cache.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
C = mod.LRUCache

try:
    C(0)
    sys.exit("LRUCache(0) should raise ValueError")
except ValueError:
    pass

c = C(2)
c.put("a", 1); c.put("b", 2)
assert c.get("a") == 1
assert c.keys() == ["b", "a"], f"order after get: {c.keys()}"
c.put("c", 3)
assert c.keys() == ["a", "c"], f"eviction wrong: {c.keys()}"
assert c.get("b") == -1
c.put("a", 100)
assert c.get("a") == 100
assert c.keys() == ["c", "a"], f"update recency wrong: {c.keys()}"
k = c.keys()
k.append("z")
assert c.keys() == ["c", "a"], "keys() returned internal mutable list"

c2 = C(3)
for i in range(5):
    c2.put(i, i * 10)
assert c2.keys() == [2, 3, 4], f"fill order wrong: {c2.keys()}"
c2.get(2); c2.get(3)
assert c2.keys() == [4, 2, 3]
c2.put(3, -1)
assert c2.keys() == [4, 2, 3]
print("all LRU checks passed")
''',
    },
]

TASKS += [
    {
        "id": "sqlite-analytics",
        "category": "sql-database",
        "instruction": """`shop.db` is a SQLite database with tables `customers(id INTEGER PRIMARY KEY, name TEXT, country TEXT)` and `orders(id INTEGER PRIMARY KEY, customer_id INTEGER, amount_cents INTEGER, status TEXT)`. Do NOT modify `shop.db`.

Produce `report.json` (UTF-8 JSON) with EXACTLY these top-level keys:
1. `revenue_by_country`: JSON object mapping country -> total `amount_cents` (integer) of that country's customers' orders with `status = 'paid'`. Include ONLY countries that have at least one paid order.
2. `top_customer`: integer `id` of the customer with the highest sum of `amount_cents` over `status = 'paid'` orders (ties broken by smallest `id`). Customers with 0 paid orders are excluded. Use `null` if there are no paid orders at all.
3. `order_counts`: JSON object mapping `status` -> count of orders with that status, for every status value present in `orders`.
4. `above_avg_order_ids`: sorted ascending list (ints) of `id` of `paid` orders whose `amount_cents` is strictly greater than the average `amount_cents` of ALL `paid` orders of that same customer. Compare exactly without float rounding error (i.e. `amount_cents * num_paid_of_customer > sum_paid_of_customer`).

Use Python's built-in `sqlite3` module to query the database and verify the JSON file yourself.""",
        "data": r'''
CUSTOMERS = [
    (1, "A", "SG"), (2, "B", "SG"), (3, "C", "US"), (4, "D", "US"),
    (5, "E", "DE"), (6, "F", "JP"), (7, "G", "JP"),
]
ORDERS = [
    (1, 1, 5000, "paid"), (2, 1, 3000, "paid"), (3, 1, 20000, "refunded"),
    (4, 2, 7000, "paid"), (5, 2, 1000, "cancelled"), (6, 2, 4000, "paid"),
    (7, 3, 6000, "paid"), (8, 3, 9000, "paid"), (9, 4, 10000, "cancelled"),
    (10, 5, 8000, "paid"), (11, 5, 8000, "paid"), (12, 5, 2000, "paid"),
    (13, 6, 100, "pending"), (14, 1, 1000, "paid"), (15, 2, 3000, "paid"),
]
''',
        "setup": r'''
import sqlite3
con = sqlite3.connect("shop.db")
cur = con.cursor()
cur.execute("CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT, country TEXT)")
cur.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER, amount_cents INTEGER, status TEXT)")
cur.executemany("INSERT INTO customers VALUES (?,?,?)", CUSTOMERS)
cur.executemany("INSERT INTO orders VALUES (?,?,?,?)", ORDERS)
con.commit(); con.close()
''',
        "verify": r'''
import json, sys, sqlite3

paid_by_cust = {}
cnt_status = {}
for _, cid, amt, st in ORDERS:
    cnt_status[st] = cnt_status.get(st, 0) + 1
    if st == "paid":
        paid_by_cust.setdefault(cid, []).append(amt)

cmap = dict((c[0], c[2]) for c in CUSTOMERS)
rbc = {}
top_c, best_sum = None, None
for cid, amts in paid_by_cust.items():
    s = sum(amts)
    country = cmap[cid]
    rbc[country] = rbc.get(country, 0) + s
    if best_sum is None or s > best_sum or (s == best_sum and cid < top_c):
        best_sum, top_c = s, cid

above = []
for cid, amts in paid_by_cust.items():
    s, n = sum(amts), len(amts)
    # find ids of those orders
    ids = [oid for oid, c, a, st in ORDERS if c == cid and st == "paid" and a * n > s]
    above.extend(ids)
above.sort()

exp = {"revenue_by_country": rbc, "top_customer": top_c, "order_counts": cnt_status, "above_avg_order_ids": above}
try:
    got = json.load(open("report.json", encoding="utf-8"))
except Exception as e:
    sys.exit(f"cannot load report.json: {e}")
if got != exp:
    sys.exit(f"report.json mismatch:\n got: {got}\n exp: {exp}")

con = sqlite3.connect("shop.db")
if con.execute("SELECT COUNT(*) FROM orders").fetchone()[0] != len(ORDERS):
    sys.exit("shop.db orders table was modified")
con.close()
''',
    },
    {
        "id": "dns-cname-resolver",
        "category": "algorithms-graph",
        "instruction": """`dns.json` contains a JSON object with two keys: `"A"` (mapping domain name string -> list of IP strings) and `"CNAME"` (mapping domain name string -> single target domain string).
`queries.json` contains a JSON array of domain name strings.

Write a resolver and produce `resolved.json`: a JSON array (same length and order as `queries.json`) of result objects. For each query domain `d`, compute `status`, `ips`, `chain` using this exact algorithm:
- `chain = []`, `cur = d`
- Loop:
  - If `cur` is in `chain`: the chain has entered a cycle. Stop with `status = "LOOP"`, `ips = []`. (Note: `chain` already contains `cur` from its first visit; do not append it again.)
  - Append `cur` to `chain`.
  - If `cur` is in `A`: stop with `status = "OK"`, `ips` equal to the list in `A[cur]` (copy, preserve order).
  - Else if `cur` is in `CNAME`: set `cur = CNAME[cur]` and continue looping.
  - Else: stop with `status = "NXDOMAIN"`, `ips = []`.

Each result object is `{"domain": <query string d>, "status": "OK"|"LOOP"|"NXDOMAIN", "ips": [...], "chain": [...]}` (`domain` is the original query string, NOT the final CNAME target). Verify `resolved.json` before finishing.""",
        "data": r'''
DNS_DATA = {
    "A": {
        "origin.example.com": ["1.2.3.4", "1.2.3.5"],
        "direct.example.com": ["10.0.0.1"],
        "deep.final.com": ["9.9.9.9"],
    },
    "CNAME": {
        "www.example.com": "cdn.example.net",
        "cdn.example.net": "origin.example.com",
        "alias1.test": "alias2.test",
        "alias2.test": "alias1.test",
        "missing.test": "nx.test",
        "l1.test": "l2.test",
        "l2.test": "l3.test",
        "l3.test": "deep.final.com",
    },
}
QUERIES = [
    "www.example.com", "direct.example.com", "origin.example.com",
    "alias1.test", "alias2.test", "missing.test", "absent.test",
    "l1.test", "cdn.example.net",
]
''',
        "setup": r'''
import json
open("dns.json", "w").write(json.dumps(DNS_DATA))
open("queries.json", "w").write(json.dumps(QUERIES))
''',
        "verify": r'''
import json, sys
res = []
for d in QUERIES:
    chain, cur = [], d
    while True:
        if cur in chain:
            res.append({"domain": d, "status": "LOOP", "ips": [], "chain": chain})
            break
        chain.append(cur)
        if cur in DNS_DATA["A"]:
            res.append({"domain": d, "status": "OK", "ips": list(DNS_DATA["A"][cur]), "chain": chain})
            break
        elif cur in DNS_DATA["CNAME"]:
            cur = DNS_DATA["CNAME"][cur]
        else:
            res.append({"domain": d, "status": "NXDOMAIN", "ips": [], "chain": chain})
            break
try:
    got = json.load(open("resolved.json", encoding="utf-8"))
except Exception as e:
    sys.exit(f"cannot load resolved.json: {e}")
if got != res:
    for i, (g, e) in enumerate(zip(got if isinstance(got, list) else [], res)):
        if g != e:
            sys.exit(f"index {i} mismatch:\n got: {g}\n exp: {e}")
    sys.exit(f"resolved.json mismatch (len got={len(got) if isinstance(got,list) else 'not list'}, exp={len(res)})")
''',
    },
    {
        "id": "ini-config-merge",
        "category": "config-parsing",
        "instruction": """Three plain-text config files exist: `base.cfg`, `prod.cfg`, `local.cfg`, plus `env.json` (a JSON object of string values simulating environment variables).

Format of each `.cfg` file:
- Section headers are lines like `[server]` (trim whitespace).
- Inside a section, `key = value` lines assign string values (strip surrounding whitespace from both `key` and `value`). Lines that are empty or whose first non-space character is `#` are comments — ignore them. Keys before any `[section]` header must be ignored.

Merge rules:
1. Process files in order: `base.cfg`, then `prod.cfg`, then `local.cfg`. Later values overwrite earlier values for the same section and key. Sections and keys are case-sensitive.
2. After merging, perform environment variable substitution on every value: replace each occurrence of `${VAR}` (where `VAR` matches `[A-Za-z_][A-Za-z0-9_]*`) with `env.json["VAR"]` if `VAR` is present in `env.json`; if `VAR` is NOT in `env.json`, leave that `${VAR}` placeholder literally unchanged. Do not recursively substitute placeholders introduced by replacement values.

Produce two files:
- `merged.json`: a JSON object mapping section name -> object of `{key: value}`.
- `merged.ini`: a plain text file where sections are emitted in ASCII alphabetical order, each starting with `[section]` on its own line; within each section keys in ASCII alphabetical order as `key = value`; between sections exactly one blank line; no comments; file ends with a single `\\n` (or empty file if no sections).""",
        "data": r'''
ENV_DATA = {"PORT": "9000", "HOST": "0.0.0.0", "DEBUG": "true", "EMPTY": ""}
CFG_FILES = {
    "base.cfg": """# base settings
orphan_key = ignore_me

[server]
host = 127.0.0.1
port = 8000
debug = false
banner = Hello ${HOST}:${PORT}

[db]
host = db.internal
password = ${SECRET}
timeout = 30
""",
    "prod.cfg": """[server]
port = 8080
host = ${HOST}
extra = ${EMPTY}-end

[cache]
ttl = 60
url = redis://${HOST}:6379
""",
    "local.cfg": """
[db]
timeout = 5
[server]
debug = ${DEBUG}
unresolved = ${NOT_SET_VAR}/keep
""",
}
''',
        "setup": r'''
import json
for name, txt in CFG_FILES.items():
    open(name, "w").write(txt)
open("env.json", "w").write(json.dumps(ENV_DATA))
''',
        "verify": r'''
import json, re, sys

merged = {}
for name in ["base.cfg", "prod.cfg", "local.cfg"]:
    sec = None
    for ln in CFG_FILES[name].splitlines():
        s = ln.strip()
        if not s or s.startswith("#"): continue
        if s.startswith("[") and s.endswith("]"):
            sec = s[1:-1].strip()
            merged.setdefault(sec, {})
        elif "=" in s and sec is not None:
            k, v = s.split("=", 1)
            merged[sec][k.strip()] = v.strip()

env = ENV_DATA
def sub(m):
    v = m.group(1)
    return str(env[v]) if v in env else m.group(0)

merged = {s: {k: re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", sub, v) for k, v in kv.items()} for s, kv in merged.items()}

try:
    gj = json.load(open("merged.json", encoding="utf-8"))
except Exception as e:
    sys.exit(f"cannot load merged.json: {e}")
if gj != merged:
    sys.exit(f"merged.json mismatch:\n got: {gj}\n exp: {merged}")

ini_lines = []
for s in sorted(merged.keys()):
    ini_lines.append(f"[{s}]")
    for k in sorted(merged[s].keys()):
        ini_lines.append(f"{k} = {merged[s][k]}")
    ini_lines.append("")
exp_ini = ("\n".join(ini_lines) + "\n") if ini_lines else ""
# above builds trailing blank line before final newline -> strip extra blank lines and rebuild cleanly:
blocks = []
for s in sorted(merged.keys()):
    b = [f"[{s}]"] + [f"{k} = {merged[s][k]}" for k in sorted(merged[s].keys())]
    blocks.append("\n".join(b))
exp_ini = ("\n\n".join(blocks) + "\n") if blocks else ""

try:
    got_ini = open("merged.ini", encoding="utf-8").read()
except Exception as e:
    sys.exit(f"cannot read merged.ini: {e}")
if got_ini != exp_ini:
    sys.exit(f"merged.ini mismatch:\n got:\n{got_ini}\n exp:\n{exp_ini}")
''',
    },
    {
        "id": "concurrency-race-fix",
        "category": "concurrency-debugging",
        "instruction": """`counter.py` processes a fixed workload of 200 jobs concurrently using 8 threads, but due to race conditions its results are wrong and non-deterministic. Fix `counter.py` (keep the filename and the 8-thread concurrent design — do NOT simply run single-threaded).

Contract when running `python3 counter.py` in any working directory:
- It must finish in under 20 seconds and write a file `result.json` in the current working directory (overwrite if it exists).
- `result.json` must be `{"total": <int>, "counts": {<job_key>: <count>, ...}}` where `total` is the total number of jobs processed (must equal 200), and `counts` maps each distinct key of the jobs in `jobs.json` (which is in the same directory as `counter.py`; you may read `jobs.json` via a path relative to `counter.py`'s directory so it also works from another cwd) to how many times that key appeared among the 200 jobs. Include every distinct key from the 200 jobs.

We will run `python3 counter.py` 3 separate times in fresh directories and check all 3 outputs for exact correctness.""",
        "data": r'''
JOBS_LIST = ["alpha", "beta", "alpha", "gamma", "beta", "delta"] * 33 + ["alpha", "beta"]
''',
        "setup": r'''
import json
open("jobs.json", "w").write(json.dumps(JOBS_LIST))
open("counter.py", "w").write("""import json
import time
import threading

with open("jobs.json") as f:
    JOBS = json.load(f)

counts = {}
total = 0

def worker(chunk):
    global total
    for k in chunk:
        v = counts.get(k, 0)
        time.sleep(0.001)  # simulate per-item processing latency
        counts[k] = v + 1
        t = total
        total = t + 1

threads = []
n = len(JOBS)
for i in range(8):
    chunk = JOBS[i::8]
    t = threading.Thread(target=worker, args=(chunk,))
    threads.append(t)
    t.start()
for t in threads:
    t.join()

with open("result.json", "w") as f:
    json.dump({"total": total, "counts": counts}, f)
""")
''',
        "verify": r'''
import json, subprocess, sys, tempfile, os, shutil
from collections import Counter

exp_counts = dict(Counter(JOBS_LIST))
exp = {"total": len(JOBS_LIST), "counts": exp_counts}
work = os.getcwd()

for i in range(3):
    with tempfile.TemporaryDirectory() as td:
        # copy script + jobs.json (test running from different cwd)
        shutil.copy(os.path.join(work, "counter.py"), os.path.join(td, "counter.py"))
        shutil.copy(os.path.join(work, "jobs.json"), os.path.join(td, "jobs.json"))
        try:
            p = subprocess.run([sys.executable, "counter.py"], cwd=td, capture_output=True, text=True, timeout=25)
        except subprocess.TimeoutExpired:
            sys.exit(f"run {i} timed out (>25s)")
        if p.returncode != 0:
            sys.exit(f"run {i} exited {p.returncode}: {p.stderr.strip()[-300:]}")
        try:
            got = json.load(open(os.path.join(td, "result.json")))
        except Exception as e:
            sys.exit(f"run {i} missing/invalid result.json: {e}")
        if got != exp:
            sys.exit(f"run {i} result mismatch: total={got.get('total')}, counts_diff={ {k: (got.get('counts',{}).get(k), v) for k,v in exp_counts.items() if got.get('counts',{}).get(k) != v} }")
''',
    },
    {
        "id": "retry-backoff-wrapper",
        "category": "shell-scripting",
        "instruction": """`flaky_job.py` in the current directory is a flaky command: it fails (exit code 1) on its first 3 executions and succeeds (exit code 0) on its 4th execution. It tracks its own execution count in a state file `.attempts_state` in the directory where it is run.

Write an executable bash script `run_with_retry.sh` in the current directory (`chmod +x`) that satisfies ALL of these requirements:
1. Run the job via `python3 flaky_job.py` (relative path, in the script's invocation working directory) up to a maximum of 5 attempts.
2. After EACH attempt `i` (1-based, whether it succeeds or fails), append exactly one line to `attempts.log` in the current working directory in this exact format:
   `attempt <i> rc=<exit_code> ts=<epoch_seconds>` where `<epoch_seconds>` is a Unix timestamp with decimals (e.g. `1766400000.123`, e.g. obtained via `python3 -c 'import time; print(f"{time.time():.3f}")'`). Do NOT clear/truncate `attempts.log` inside the loop (if a stale `attempts.log` exists at script start you may start fresh by removing it once before attempt 1).
3. As soon as an attempt exits with code 0, stop retrying immediately and exit `run_with_retry.sh` with code 0. If all 5 attempts fail, exit with a non-zero code.
4. Backoff timing: after failed attempt `i` (for i = 1..4, when retrying), sleep before the next attempt for a duration `W` satisfying `2**(i-1) <= W <= 2**(i-1) + 1.5` seconds. (The verifier checks the difference between consecutive `ts` values in `attempts.log` to be within `[base, base + 1.5]` seconds where `base = 2**(i-1)`, i.e. [1.0, 2.5], [2.0, 3.5], [4.0, 5.5].)

Clean up any `.attempts_state`, `attempts.log`, or temporary files your own manual tests created before finishing (keep `run_with_retry.sh` and the original `flaky_job.py` intact — do NOT modify `flaky_job.py`).""",
        "data": "",
        "setup": r'''
open("flaky_job.py", "w").write("""import sys, os
state = ".attempts_state"
n = int(open(state).read()) if os.path.exists(state) else 0
n += 1
open(state, "w").write(str(n))
if n <= 3:
    print(f"attempt {n} FAILED")
    sys.exit(1)
print(f"attempt {n} OK:done")
sys.exit(0)
""")
''',
        "verify": r'''
import os, sys, shutil, subprocess, tempfile

work = os.getcwd()
script = os.path.join(work, "run_with_retry.sh")
if not os.path.isfile(script):
    sys.exit("run_with_retry.sh missing")
if not os.access(script, os.X_OK):
    sys.exit("run_with_retry.sh is not executable")

orig_job = open(os.path.join(work, "flaky_job.py")).read()
if ".attempts_state" not in orig_job or "n <= 3" not in orig_job:
    sys.exit("flaky_job.py appears to be modified")

with tempfile.TemporaryDirectory() as td:
    shutil.copy(script, os.path.join(td, "run_with_retry.sh"))
    shutil.copy(os.path.join(work, "flaky_job.py"), os.path.join(td, "flaky_job.py"))
    os.chmod(os.path.join(td, "run_with_retry.sh"), 0o755)
    try:
        p = subprocess.run(["bash", "run_with_retry.sh"], cwd=td, capture_output=True, text=True, timeout=40)
    except subprocess.TimeoutExpired:
        sys.exit("run_with_retry.sh timed out (>40s)")
    if p.returncode != 0:
        sys.exit(f"script exit code {p.returncode} (expected 0); stderr: {p.stderr.strip()[-300:]}")
    logp = os.path.join(td, "attempts.log")
    if not os.path.exists(logp):
        sys.exit("attempts.log was not created")
    lines = [l.strip() for l in open(logp).read().splitlines() if l.strip()]
    if len(lines) != 4:
        sys.exit(f"expected 4 attempts, got {len(lines)} lines: {lines}")
    import re
    parsed = []
    for l in lines:
        m = re.fullmatch(r"attempt (\d+) rc=(\d+) ts=([0-9]+\.[0-9]+)", l)
        if not m:
            sys.exit(f"bad line format: {l!r}")
        parsed.append((int(m.group(1)), int(m.group(2)), float(m.group(3))))
    if [x[0] for x in parsed] != [1, 2, 3, 4]:
        sys.exit(f"attempt indices wrong: {[x[0] for x in parsed]}")
    if [x[1] for x in parsed] != [1, 1, 1, 0]:
        sys.exit(f"attempt return codes wrong: {[x[1] for x in parsed]}")
    for i in range(3):
        dt = parsed[i+1][2] - parsed[i][2]
        base = 2 ** i
        if not (base - 0.05 <= dt <= base + 1.5):
            sys.exit(f"backoff after attempt {i+1} was {dt:.3f}s, expected [{base}, {base+1.5}]s")
''',
    },
    {
        "id": "unicode-clean-count",
        "category": "text-processing",
        "instruction": """Clean `raw.txt` into `clean.txt` and compute `stats.json`. Follow this exact pipeline using Python `unicodedata`:

Step 1: Read `raw.txt` as UTF-8 text. Apply Unicode normalization `NFKC`, then `NFC` (`unicodedata.normalize('NFKC', s)` then `unicodedata.normalize('NFC', ...)`).
Step 2: Remove every occurrence of these characters: U+200B (ZERO WIDTH SPACE), U+200C, U+200D, U+FEFF (BOM/ZWNBSP).
Step 3: Split into lines by `\\n`. For each line compute `cleaned = " ".join(line.split())` (this collapses all whitespace runs to a single ASCII space and strips leading/trailing whitespace). Discard lines where `cleaned` is empty. Join the surviving lines with `\\n` and append one final `\\n` (if there are 0 surviving lines, the text is the empty string `""`). Write this exact string to `clean.txt` (UTF-8, no BOM).

Step 4: Write `stats.json` with exact integer values:
- `chars`: number of Python characters (`len(t)`) of the final `clean.txt` text `t` (including its trailing newline if present)
- `lines`: number of lines in `t` (`t.count("\\n")`)
- `words`: total number of whitespace-separated tokens across `t` (i.e. `len(t.split())`)""",
        "data": r'''
RAW_TEXT = (
    "\ufeffFull width: ＡＢＣ１２３　and ligature ﬁle and circled ①\n"
    "e\u0301cole vs école   with\u00a0nbsp and\u200bzero\u200dwidth\u200cparticle\n"
    "   Leading and trailing spaces   \n"
    "\u200b\u200d\u200c\u00ad\n"
    "Second\u00adsoft-hyphen and combining e\u0301\u0301 test\n"
    "Ｈｅｌｌｏ，Ｗｏｒｌｄ！\tＴａｂ\n"
)
''',
        "setup": r'''
open("raw.txt", "w", encoding="utf-8").write(RAW_TEXT)
''',
        "verify": r'''
import unicodedata, json, sys

s = unicodedata.normalize("NFKC", open("raw.txt", encoding="utf-8").read())
s = unicodedata.normalize("NFC", s)
s = "".join(ch for ch in s if ch not in ("\u200b", "\u200c", "\u200d", "\ufeff"))
lines = []
for ln in s.split("\n"):
    c = " ".join(ln.split())
    if c:
        lines.append(c)
t = ("\n".join(lines) + "\n") if lines else ""
exp_stats = {"chars": len(t), "lines": t.count("\n"), "words": len(t.split())}

try:
    got_txt = open("clean.txt", encoding="utf-8").read()
except Exception as e:
    sys.exit(f"cannot read clean.txt: {e}")
if got_txt != t:
    for i, (g, e) in enumerate(zip(got_txt.splitlines(), t.splitlines())):
        if g != e:
            sys.exit(f"clean.txt line {i} mismatch:\n got: {g!r}\n exp: {e!r}")
    sys.exit(f"clean.txt mismatch: got {len(got_txt)} chars, expected {len(t)} chars")

try:
    got_st = json.load(open("stats.json", encoding="utf-8"))
except Exception as e:
    sys.exit(f"cannot read stats.json: {e}")
if got_st != exp_stats:
    sys.exit(f"stats.json mismatch: got {got_st}, expected {exp_stats}")
''',
    },
    {
        "id": "shell-arg-parser",
        "category": "shell-parsing",
        "instruction": """Write an executable bash script `parse_args.sh` in the current directory (`chmod +x`) that parses command-line arguments and prints ONE line of compact JSON on stdout, exiting 0. You may use `python3` inside the script (e.g. to emit properly escaped JSON).

Supported options:
- `--host VALUE` or `--host=VALUE` or `-H VALUE`: sets `host` to VALUE (string). Last occurrence wins. Default `null`.
- `--port VALUE` or `--port=VALUE`: sets `port` to integer VALUE. Default `8080` (int). If VALUE is not a valid base-10 integer (optional leading `-` allowed), treat as an error (exit code 2).
- `--verbose`: sets `verbose` to `true` (bool). May repeat; stays `true`. Default `false`.
- `--tag VALUE` or `--tag=VALUE`: appends VALUE (string) to the `tags` array in order. Default `[]`.
- `--`: stops option parsing; everything after `--` is appended to `positional` verbatim (even if it starts with `-`).
- Any bare argument not starting with `-` (and not consumed as an option's value) is appended to `positional` in order.

Error handling (print a non-empty message to stderr and exit with code **2**, with NO JSON output on stdout):
- An unrecognized option starting with `-` (other than bare `-` which is a positional argument) before `--`.
- Missing value for `--host`/`-H`/`--port`/`--tag` when used in space-separated form (i.e. no next argument at all). Note: for `--opt=` form the value is the empty string `""` (valid!). A next argument like `-H` following `--host` is still treated as its value string (standard simple parsing) — except port which must parse as int.

Success JSON format (keys exactly these 5):
`{"host": <str|null>, "port": <int>, "verbose": <bool>, "tags": [<str>...], "positional": [<str>...]}`

Test your script thoroughly with multiple argument combinations before finishing.""",
        "data": r'''
import json as _json
CASES = [
    (["--host", "example.com", "--port", "3000", "--verbose", "--tag", "a", "--tag=b", "file1.txt", "--port=4000", "file2"],
     0, {"host": "example.com", "port": 4000, "verbose": True, "tags": ["a", "b"], "positional": ["file1.txt", "file2"]}),
    (["-H", "my host", "--verbose", "--verbose", "--", "--port", "-x", "--tag=z"],
     0, {"host": "my host", "port": 8080, "verbose": True, "tags": [], "positional": ["--port", "-x", "--tag=z"]}),
    ([], 0, {"host": None, "port": 8080, "verbose": False, "tags": [], "positional": []}),
    (["--host=", "--tag=", "plain", "-"], 0, {"host": "", "port": 8080, "verbose": False, "tags": [""], "positional": ["plain", "-"]}),
    (["--port", "abc"], 2, None),
    (["--unknown", "x"], 2, None),
    (["--host"], 2, None),
    (["--tag"], 2, None),
    (["-v"], 2, None),
    (["--port=42", "--host=a=b", "p"], 0, {"host": "a=b", "port": 42, "verbose": False, "tags": [], "positional": ["p"]}),
]
''',
        "setup": r'''
# no setup files needed
''',
        "verify": r'''
import subprocess, json, sys, os

script = os.path.abspath("parse_args.sh")
if not os.path.isfile(script):
    sys.exit("parse_args.sh missing")
if not os.access(script, os.X_OK):
    sys.exit("parse_args.sh is not executable")

for idx, (args, exp_rc, exp_obj) in enumerate(CASES):
    p = subprocess.run([script] + args, capture_output=True, text=True, timeout=15)
    if p.returncode != exp_rc:
        sys.exit(f"case {idx} args={args}: rc={p.returncode}, expected {exp_rc} (stderr={p.stderr.strip()[:150]})")
    if exp_rc != 0:
        if not p.stderr.strip():
            sys.exit(f"case {idx}: expected non-empty stderr on error")
        continue
    try:
        got = json.loads(p.stdout.strip())
    except Exception as e:
        sys.exit(f"case {idx}: stdout not valid JSON: {p.stdout!r}")
    if got != exp_obj:
        sys.exit(f"case {idx} args={args}:\n got: {got}\n exp: {exp_obj}")
''',
    },
    {
        "id": "log-rotate-sim",
        "category": "filesystem-simulation",
        "instruction": """Implement `rotate.py` in the current directory and RUN it once so the directory state reflects one rotation pass (the verifier checks the resulting filesystem state and `rotation.json`, not by re-running `rotate.py`).

Current directory contents: `logs/` directory containing active log files named `<name>.log` and some existing compressed archives named `<name>.log.N.gz` (N is a positive integer like `.1.gz`, `.2.gz`).

Rotation policy (keep = 3 archives max, size threshold = strictly greater than 1024 bytes):
1. For each ACTIVE log file in `logs/` directly (top-level of `logs/` only, do not recurse into subdirectories): a file is active if its name ends with `.log` and does NOT end with `.log.<digits>` or `.log.<digits>.gz` (i.e. base name `<name>.log` has no trailing `.N` part). Ignore hidden unrelated files like `.gitkeep` or `notes.txt` — they must remain untouched.
2. An active log file rotates ONLY if its current byte size is strictly greater than 1024 bytes. Otherwise leave it and its archives untouched.
3. For a rotating `<name>.log` with size > 1024:
   - Maximum 3 archives `<name>.log.1.gz`, `<name>.log.2.gz`, `<name>.log.3.gz` are kept.
   - After rotation, `<name>.log.1.gz` contains the gzip-compressed content of the CURRENT (newly rotated) `<name>.log` bytes.
   - Previous `<name>.log.1.gz` content shifts to `<name>.log.2.gz`; previous `<name>.log.2.gz` shifts to `<name>.log.3.gz`; any previous `.3.gz` (or higher `.N.gz` > 3 that existed for a rotating file) is dropped/deleted so no `.4.gz` or higher remains for that base name.
   - After creating `.1.gz`, truncate the active `<name>.log` in place to 0 bytes (keep the file, now empty).
4. Non-rotating files (size <= 1024) must remain byte-identical, and their existing archives must not change.
5. Write `rotation.json` in the current working directory: `{"rotated": [<name>.log strings that were rotated, sorted alphabetically], "kept_max": 3}`.

Verify decompressed archive contents yourself before finishing.""",
        "data": r'''
import hashlib as _hashlib
# deterministic base contents for active files
ACTIVE_CONTENTS = {
    "app.log": ("APP" * 600).encode(),          # 1800 bytes -> rotate
    "small.log": b"tiny log line\n",            # small -> no rotate
    "big.log": bytes((i * 7) % 256 for i in range(5000)),  # rotate
    "edge.log": b"x" * 1024,                    # exactly 1024 -> NOT >1024, no rotate
    "edge2.log": b"y" * 1025,                   # 1025 -> rotate
    "arch.log": b"current arch content\n" * 120,  # >1024 (2520) -> rotate, has .1 .2 existing
    "fresh.log": b"z" * 900,                    # no rotate
}
EXISTING_GZ = {
    "arch.log.1.gz": b"ARCH PREVIOUS ONE\n" * 50,
    "arch.log.2.gz": b"ARCH PREVIOUS TWO\n" * 40,
    "arch.log.3.gz": b"ARCH PREVIOUS THREE\n" * 30,
    "small.log.1.gz": b"SMALL OLD ONE\n" * 30,
}
''',
        "setup": r'''
import os, gzip
os.makedirs("logs/subdir", exist_ok=True)
for name, b in ACTIVE_CONTENTS.items():
    open(os.path.join("logs", name), "wb").write(b)
for name, b in EXISTING_GZ.items():
    with gzip.open(os.path.join("logs", name), "wb") as f:
        f.write(b)
open(os.path.join("logs", "notes.txt"), "w").write("do not touch\n")
open(os.path.join("logs", "app.log.5.gz"), "wb").write(gzip.compress(b"STRAY FIVE\n"))
''',
        "verify": r'''
import os, gzip, json, sys

base_names = sorted(n for n in ACTIVE_CONTENTS if len(ACTIVE_CONTENTS[n]) > 1024)

for name, b in ACTIVE_CONTENTS.items():
    p = os.path.join("logs", name)
    if not os.path.exists(p):
        sys.exit(f"missing active file {name}")
    got = open(p, "rb").read()
    expected = b"" if name in base_names else b
    if got != expected:
        sys.exit(f"active file {name} content wrong: len={len(got)} expected {len(expected)}")

for name, b in EXISTING_GZ.items():
    pass

# expected archives map: archive filename -> uncompressed bytes
exp_arch = {}
# arch.log shifts
exp_arch["arch.log.1.gz"] = ACTIVE_CONTENTS["arch.log"]
exp_arch["arch.log.2.gz"] = EXISTING_GZ["arch.log.1.gz"]
exp_arch["arch.log.3.gz"] = EXISTING_GZ["arch.log.2.gz"]
# small.log.1.gz untouched
exp_arch["small.log.1.gz"] = EXISTING_GZ["small.log.1.gz"]
for n in base_names:
    if n != "arch.log":
        exp_arch[f"{n}.1.gz"] = ACTIVE_CONTENTS[n]

gz_files = sorted(f for f in os.listdir("logs") if f.endswith(".gz"))
if set(gz_files) != set(exp_arch.keys()):
    sys.exit(f".gz file set mismatch: got {gz_files}, expected {sorted(exp_arch.keys())}")

for fn, exp_bytes in exp_arch.items():
    try:
        with gzip.open(os.path.join("logs", fn), "rb") as f:
            got_b = f.read()
    except Exception as e:
        sys.exit(f"cannot gunzip {fn}: {e}")
    if got_b != exp_bytes:
        sys.exit(f"{fn} decompressed content mismatch (len got {len(got_b)}, exp {len(exp_bytes)})")

if not os.path.exists("logs/notes.txt") or open("logs/notes.txt").read() != "do not touch\n":
    sys.exit("notes.txt was modified")

try:
    rj = json.load(open("rotation.json"))
except Exception as e:
    sys.exit(f"rotation.json invalid: {e}")
if rj != {"rotated": base_names, "kept_max": 3}:
    sys.exit(f"rotation.json mismatch: got {rj}, expected {{'rotated': {base_names}, 'kept_max': 3}}")
''',
    },
]
