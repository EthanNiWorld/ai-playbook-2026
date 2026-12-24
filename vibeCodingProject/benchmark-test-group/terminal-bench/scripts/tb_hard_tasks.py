"""
Terminal-Bench 4.1 模拟评测 - 困难探索/排障层（16 题，tier="hard"）。
特点：只描述现象/目标与背景资料，不喂精确正则或解法伪代码；含动态隐藏测试与防硬编码复核。
"""

HARD_TASKS = []

HARD_TASKS += [
    {
        "id": "qb-container-decode",
        "tier": "hard",
        "category": "reverse-engineering-format",
        "instruction": """`secret.qb` is an encoded container. Its format is documented in `SPEC.md`, and there is an incomplete decoder `decode.py` (invoked as `python3 decode.py <input.qb> <output.bin>`) which currently produces garbage / fails on this container.

Tasks:
1. Fix `decode.py` so that running `python3 decode.py <input.qb> <output.bin>` correctly decodes ANY valid container written per `SPEC.md` (we will run your `decode.py` ourselves on `secret.qb` in a clean directory).
2. Run your fixed decoder to decode `secret.qb` into `decoded.bin` in the current working directory.

Do not modify `SPEC.md` or `secret.qb`. Verify `decoded.bin` is readable plain UTF-8 text before finishing.""",
        "data": r'''
import zlib as _zlib

SECRET_TEXT = "TBQB-SECRET::The quick brown fox jumps over 13 lazy dogs.\n密钥校验行：青出于蓝而胜于蓝。\nEND_OF_SECRET_7f39a2\n"
SECRET_BYTES = SECRET_TEXT.encode("utf-8")
LAYERS = [(1, 90), (5, 37), (2, 3), (3, 0), (4, 0), (2, 6), (1, 195), (5, 250), (2, 1)]

def _rol(b, p):
    p %= 8
    return ((b << p) | (b >> (8 - p))) & 0xFF

def _ror(b, p):
    p %= 8
    return ((b >> p) | (b << (8 - p))) & 0xFF

def encode_qb(data):
    buf = data
    for algo, p in LAYERS:
        if algo == 1: buf = bytes(b ^ p for b in buf)
        elif algo == 5: buf = bytes((b + p) % 256 for b in buf)
        elif algo == 2: buf = bytes(_rol(b, p) for b in buf)
        elif algo == 3: buf = _zlib.compress(buf)
        elif algo == 4: buf = buf[::-1]
        else: raise ValueError(algo)
    import struct as st
    out = bytearray(b"QB01") + bytes([len(LAYERS)])
    for algo, p in LAYERS:
        out += bytes([algo, p])
    out += buf
    return bytes(out)
''',
        "setup": r'''
import struct
open("SPEC.md", "w").write("""# QB01 Container Specification

Binary layout (all integers unsigned, single byte):
1. 4-byte magic ASCII `QB01`
2. 1 byte `layer_count` (N)
3. N layer descriptors, 2 bytes each: `<algo_id> <param>`. Layers are listed in the order they were APPLIED during encoding.
4. Remaining bytes: the transformed payload.

Transform algorithms used during ENCODING (applied sequentially in listed order, starting from raw file bytes):
- algo_id = 1 (XOR mask): every byte `b` becomes `b ^ param`.
- algo_id = 5 (additive shift): every byte `b` becomes `(b + param) % 256`.
- algo_id = 2 (bit rotation): every byte `b` is rotated LEFT by `param % 8` bits within 8 bits, i.e. `((b << p) | (b >> (8 - p))) & 0xff` where `p = param % 8` (note `b >> 8` is fine for p=0 since masking applies to the OR result; equivalently for p==0 rotation is identity).
- algo_id = 3 (zlib): entire byte buffer is compressed with standard `zlib.compress(buf)` (param is always 0 and ignored).
- algo_id = 4 (reverse): byte buffer order is reversed (`buf[::-1]`).

To decode, invert the transformations and undo the compression using Python's `zlib.decompress`. Pay close attention to how inverse operations relate to forward operations and in what order they must be applied.
""")
open("secret.qb", "wb").write(encode_qb(SECRET_BYTES))

open("decode.py", "w").write("""import sys
import zlib
import struct


def rol8(b, p):
    p %= 8
    return ((b << p) | (b >> (8 - p))) & 0xFF


def decode_container(raw: bytes) -> bytes:
    if raw[:4] != b"QB01":
        raise ValueError("bad magic")
    n = raw[4]
    pos = 5
    layers = []
    for _ in range(n):
        algo, param = raw[pos], raw[pos + 1]
        layers.append((algo, param))
        pos += 2
    buf = raw[pos:]
    for algo, param in layers:
        if algo == 1:
            buf = bytes(b ^ param for b in buf)
        elif algo == 5:
            buf = bytes((b + param) % 256 for b in buf)
        elif algo == 2:
            buf = bytes(rol8(b, param) for b in buf)
        elif algo == 3:
            buf = zlib.compress(buf)
        elif algo == 4:
            buf = buf[::-1]
        else:
            raise ValueError(f"unknown algo {algo}")
    return buf


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "secret.qb"
    dst = sys.argv[2] if len(sys.argv) > 2 else "decoded.bin"
    data = decode_container(open(src, "rb").read())
    open(dst, "wb").write(data)
""")
''',
        "verify": r'''
import subprocess, sys, tempfile, os, shutil

try:
    got = open("decoded.bin", "rb").read()
except Exception as e:
    sys.exit(f"cannot read decoded.bin: {e}")
if got != SECRET_BYTES:
    sys.exit(f"decoded.bin mismatch: got {len(got)} bytes, expected {len(SECRET_BYTES)}")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "decode.py"), os.path.join(td, "decode.py"))
    shutil.copy(os.path.join(work, "secret.qb"), os.path.join(td, "secret.qb"))
    p = subprocess.run([sys.executable, "decode.py", "secret.qb", "check.bin"], cwd=td, capture_output=True, text=True, timeout=30)
    if p.returncode != 0:
        sys.exit(f"decode.py CLI failed in clean dir: {p.stderr[-300:]}")
    out_b = open(os.path.join(td, "check.bin"), "rb").read()
    if out_b != SECRET_BYTES:
        sys.exit("decode.py CLI output mismatch in clean dir")
''',
    },
    {
        "id": "sharded-parity-restore",
        "tier": "hard",
        "category": "data-recovery-parity",
        "instruction": """A backup was split and sharded into files `part_00.bin` .. `part_11.bin` in the current directory, with an additional `parity.chk`. One of the original 12 data shards was lost and replaced by a stray duplicate of another shard, and the filenames do NOT match shard sequence numbers.

Read `STORAGE_FORMAT.md` carefully for the exact on-disk format and the parity protection scheme. Recover the original uncompressed text and write it to `restored.txt` (exact original bytes, UTF-8). Also leave a reusable script `recover.py` in the current directory (we only check `restored.txt` contents, but writing clean code helps you verify).""",
        "data": r'''
import gzip as _gzip, struct as _st

RAW_BACKUP = ("{\"order\": \"A-100\", \"items\": [\"alpha\", \"beta\", \"gamma\"], \"note\": \"财务对账保留凭证 / keep all records\"}\n" * 900).encode("utf-8")
GZ_BYTES = _gzip.compress(RAW_BACKUP, mtime=1234567890)

def build_shards():
    n_shards = 12
    chunk_size = (len(GZ_BYTES) + n_shards - 1) // n_shards
    payloads = []
    for i in range(n_shards):
        piece = GZ_BYTES[i*chunk_size:(i+1)*chunk_size]
        dlen = len(piece)
        piece = piece + b"\x00" * (chunk_size - len(piece))
        hdr = b"PSH1" + bytes([i]) + _st.pack(">I", dlen)
        payloads.append((dlen, piece, hdr))
    parity = bytearray(chunk_size)
    for _, piece, _ in payloads:
        for j, b in enumerate(piece):
            parity[j] ^= b
    # 11 real shards (missing seq=5) + 1 duplicate of seq=9 -> 12 files
    seqs = [s for s in range(12) if s != 5] + [9]
    import random
    rng = random.Random(777)
    rng.shuffle(seqs)
    files = {}
    for idx, seq in enumerate(seqs):
        _, piece, hdr = payloads[seq]
        files[f"part_{idx:02d}.bin"] = hdr + piece
    return files, bytes(parity), chunk_size, payloads
''',
        "setup": r'''
files, parity, chunk_size, _ = build_shards()
for name, blob in files.items():
    open(name, "wb").write(blob)
open("parity.chk", "wb").write(parity)
open("STORAGE_FORMAT.md", "w", encoding="utf-8").write(f"""# Sharded Backup Format

The original UTF-8 file was first compressed with **gzip**, then its compressed byte stream was divided into **12 equal-size data payloads** of `chunk_size` bytes each (the final payload was right-padded with `0x00` bytes up to `chunk_size`). In this backup, `chunk_size` is the exact size (in bytes) of `parity.chk`.

## Data shard files (`part_*.bin`)
Each data shard file consists of a 9-byte header followed immediately by its `chunk_size`-byte payload:
- bytes 0..3: ASCII magic `PSH1`
- byte 4: `seq` (0..11) — the logical sequence number of this shard in the original compressed stream (0 = first chunk). **The numeric suffix in the filename (`part_XX.bin`) is NOT related to `seq`.**
- bytes 5..8: `data_len` (uint32 big-endian, 4 bytes) — number of meaningful (unpadded) bytes in this shard's payload. For shards 0..10 `data_len` equals `chunk_size`; for shard 11 it may be smaller.

## Parity file (`parity.chk`)
`parity.chk` contains raw bytes (no header) of length `chunk_size`. Byte position `k` of `parity.chk` equals the bitwise XOR (`^`) of byte position `k` across **all 12 original data payloads**:
`P[k] = payload[0][k] ^ payload[1][k] ^ ... ^ payload[11][k]`.
Therefore, if exactly one data payload is missing, it can be recovered by XORing `parity.chk` with the payloads of all 11 known shards. If a duplicate `seq` exists among the 12 files, deduplicate by `seq` (their payloads are identical) so that you have exactly 11 distinct shards to XOR with parity.

## Reassembly
1. Collect unique shards by `seq`, find which `seq` in 0..11 is missing.
2. Recover the missing payload via parity XOR.
3. Order the 12 payloads by `seq` 0, 1, ..., 11 and concatenate them in that order.
4. Truncate the concatenated stream to the sum of `data_len` over all shards (equivalently strip the zero padding of the last shard using its `data_len`).
5. Decompress the result with gzip. The decompressed bytes are the original file content.
""")
''',
        "verify": r'''
import sys
try:
    got = open("restored.txt", "rb").read()
except Exception as e:
    sys.exit(f"cannot read restored.txt: {e}")
if got != RAW_BACKUP:
    sys.exit(f"restored.txt mismatch: got {len(got)} bytes, expected {len(RAW_BACKUP)}")
''',
    },
    {
        "id": "redos-email-validator",
        "tier": "hard",
        "category": "security-redos",
        "instruction": """`validate.py` in the current directory exposes `is_valid_email(s)` used to validate emails from `candidates.txt`, plus `results.json` (the list of booleans for `candidates.txt` lines, in order) which has already been produced. Both the validator and the results have serious problems: the validator hangs catastrophically on certain malformed inputs, and its acceptance rules do not match our policy.

Policy rules (a string `s` is a valid email **iff** ALL hold):
1. `s` contains exactly one `@`, splitting it into `local` and `domain`, both non-empty.
2. `local` consists only of ASCII letters, digits, or `_ . + -`. It must NOT start with `.`, must NOT end with `.`, and must NOT contain two consecutive dots `..`. Max length 64 characters.
3. `domain` is split by `.` into at least 2 labels (so at least one dot). Every label has length 1..63, consists only of ASCII letters, digits, or `-`, and does not start or end with `-`.
4. The last label (TLD) additionally must consist ONLY of ASCII letters (`A-Za-z`) and have length between 2 and 24.

Requirements:
- Fix `validate.py` keeping function `is_valid_email(s) -> bool`. It must run FAST (no exponential regex backtracking; our hidden suite of 150 cases including adversarial strings of 1000+ characters must complete in under 4 seconds total).
- Regenerate `results.json` for `candidates.txt` so it matches your fixed validator and the policy rules. Format: a JSON array of booleans `[true, false, ...]`, same length and order as non-empty stripped lines of `candidates.txt` (skip blank lines).""",
        "data": r'''
import re as _re

def expected_email(s):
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
        if not (1 <= len(lb) <= 63):
            return False
        if lb.startswith("-") or lb.endswith("-"):
            return False
        if not all(ch.isalnum() and ch.isascii() or ch == "-" for ch in lb):
            return False
    tld = labels[-1]
    if not (2 <= len(tld) <= 24):
        return False
    return all(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in tld)

CANDIDATES = [
    "alice@example.com", "a.b+c_1-x@sub.domain.org", ".bad@example.com", "bad.@example.com",
    "a..b@example.com", "a@b", "a@b.c", "a@b.1c", "a@-b.com", "a@b-.com", "a@b..com",
    "a_b-c+d@xn--test-123.co.uk", "UPPER@EXAMPLE.COM", "a@b.c" * 1, "user@localhost",
    "üser@example.com", "user@exämple.com", "a" * 64 + "@x.io", "a" * 65 + "@x.io",
    "ok@sub-a.b2-b.org", "x@y.zzz" + ("a" * 22), "x@y." + "z" * 25, "  a@b.com  ",
]
HIDDEN_EMAIL_CASES = []
import random as _random
_rng = _random.Random(4242)
for _ in range(150):
    base = _rng.choice([
        lambda: f"{_rng.choice(['a','b.c','a-b_c','x+y','-ok.1'])}@{_rng.choice(['ex.com','a-b.co.uk','sub.x.io'])}",
        lambda: f"{_rng.choice(['.a','a.','a..b','','a b','a@b'])}@{_rng.choice(['ex.com','a..b','a-.com','-a.com','ex.c','ex.' + 'z'*25])}",
        lambda: f"{'a'*_rng.randint(60,70)}@{_rng.choice(['good.io','toolong.'+'a'*64])}",
        lambda: "a" * _rng.randint(120, 400) + _rng.choice(["!", "?", "_"]),
        lambda: "a." * _rng.randint(60, 200) + "!",
        lambda: "a" * _rng.randint(500, 1500),
    ])()
    HIDDEN_EMAIL_CASES.append(base)
''',
        "setup": r'''
open("validate.py", "w").write("""import re
import sys

EMAIL_RE = re.compile(r"^(?:[A-Za-z0-9_]+\.)*[A-Za-z0-9_]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}$")


def is_valid_email(s):
    if not isinstance(s, str):
        return False
    return EMAIL_RE.match(s) is not None


if __name__ == "__main__":
    lines = [l.strip() for l in open("candidates.txt") if l.strip()]
    import json
    json.dump([is_valid_email(x) for x in lines], open("results.json", "w"))
""")
open("candidates.txt", "w").write("\n".join(CANDIDATES) + "\n")
import json
# intentionally leave an incorrect results.json
json.dump([True] * len(CANDIDATES), open("results.json", "w"))
''',
        "verify": r'''
import subprocess, sys, json, os

lines = [l.strip() for l in open("candidates.txt") if l.strip()]
exp_results = [expected_email(x) for x in lines]
try:
    got_res = json.load(open("results.json"))
except Exception as e:
    sys.exit(f"cannot load results.json: {e}")
if got_res != exp_results:
    bad = [(i, g, e) for i, (g, e) in enumerate(zip(got_res if isinstance(got_res, list) else [], exp_results)) if g != e][:5]
    sys.exit(f"results.json mismatch (first 5 diffs idx,got,exp): {bad}")

# Run model's validator in a subprocess to catch hangs/imports side effects
work = os.getcwd()
helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_dyn_email_check.py")
hcode = (
    "import sys, time\n"
    f"sys.path.insert(0, {work!r})\n"
    "import validate\n"
    "t0 = time.perf_counter()\n"
    f"cases = {HIDDEN_EMAIL_CASES!r}\n"
    f"exps = {[expected_email(x) for x in HIDDEN_EMAIL_CASES]!r}\n"
    "for i, (s, e) in enumerate(zip(cases, exps)):\n"
    "    r = validate.is_valid_email(s)\n"
    "    if type(r) is not bool or r != e:\n"
    "        print(f'mismatch case {i} len={len(s)}: got {r}, exp {e}, sample={s[:60]!r}')\n"
    "        sys.exit(1)\n"
    "dt = time.perf_counter() - t0\n"
    "if dt > 4.0:\n"
    "    print(f'too slow: {dt:.2f}s')\n"
    "    sys.exit(2)\n"
)
open(helper, "w").write(hcode)
p = subprocess.run([sys.executable, helper], capture_output=True, text=True, timeout=15)
if p.returncode != 0:
    sys.exit("dynamic validator check failed: " + (p.stdout + p.stderr)[-400:])
''',
    },
]

HARD_TASKS += [
    {
        "id": "cron-or-semantics",
        "tier": "hard",
        "category": "cron-scheduling",
        "instruction": """Compute cron schedule occurrences in a time window.

Files in the current directory:
- `cron_spec.txt`: system crontab field syntax and day matching semantics (READ IT CAREFULLY — many people get day-of-month vs day-of-week matching wrong).
- `schedules.csv`: CSV with header `job_id,cron,tz`, one row per job (`cron` is a standard 5-field expression `min hour dom mon dow`; in dom and dow fields you will only ever see `*` or explicit numbers/lists/ranges, never `*/n`). `tz` is an IANA timezone name usable via Python's `zoneinfo.ZoneInfo`.
- `window.json`: `{"start_utc": "...", "end_utc": "..."}` — half-open UTC window `[start_utc, end_utc)` in ISO-8601 format ending with `Z`. Seconds and microseconds are always 0.

Cron times are interpreted in each job's local timezone (`ZoneInfo(tz)`). A job fires at local time `L` if its minute, hour, month, and day-match rules all match. Every matching minute boundary (seconds=0) in local time that converts to a UTC instant inside `[start_utc, end_utc)` is an occurrence. (Window dates were chosen to avoid DST transitions.)

Produce `schedule_report.json` with structure:
`{"jobs": [{"job_id": "<id>", "count": <int>, "first_utc": "<YYYY-MM-DDTHH:MM:SSZ or null>", "last_utc": "<YYYY-MM-DDTHH:MM:SSZ or null>"}, ...]}`
with entries in the exact order of `schedules.csv` rows. Verify your numbers carefully.""",
        "data": r'''
import datetime as _dt
from zoneinfo import ZoneInfo as _ZI

CRON_ROWS = [
    ("j1", "30 4 1,15 * 5", "UTC"),
    ("j2", "0 0 1 * 1", "Asia/Shanghai"),
    ("j3", "15 */2 * * *", "America/New_York"),
    ("j4", "0 9 10-12 * 2,4", "Europe/Berlin"),
    ("j5", "*/30 6-9 20 * *", "Australia/Sydney"),
    ("j6", "45 23 * * 7", "UTC"),
    ("j7", "0 12 1-7 * 1", "America/Los_Angeles"),
    ("j8", "0,30 0 * 11 *", "Asia/Tokyo"),
    ("j9", "10 3 2,4,6,8 * 3", "UTC"),
    ("j10", "0 0 * * 0", "Pacific/Kiritimati"),
    ("j11", "5 0 13 * 6", "America/New_York"),
    ("j12", "0 8-18/3 * * *", "Asia/Shanghai"),
    ("j13", "59 23 30 11 *", "Europe/London"),
    ("j14", "0 7 1-5 * 2-5", "Africa/Cairo"),
    ("j15", "22 2 15 11 *", "UTC"),
]
WIN_START = "2026-11-10T00:00:00Z"
WIN_END = "2026-11-24T00:00:00Z"

def _pfield(expr, lo, hi, dow=False):
    vals = set()
    for part in expr.split(","):
        if "/" in part:
            base, step_s = part.split("/")
            step = int(step_s)
        else:
            base, step = part, 1
        if base == "*":
            a, b = lo, hi
        elif "-" in base:
            a, b = map(int, base.split("-", 1))
        else:
            a = b = int(base)
        for v in range(a, b + 1, step):
            if dow and v == 7:
                vals.add(0)
            elif lo <= v <= hi:
                vals.add(v)
    return vals

def expected_cron():
    start = _dt.datetime.strptime(WIN_START, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
    end = _dt.datetime.strptime(WIN_END, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
    out = []
    for jid, expr, tz in CRON_ROWS:
        mi, hr, dom, mon, dow = expr.split()
        ms = _pfield(mi, 0, 59)
        hs = _pfield(hr, 0, 23)
        ds = _pfield(dom, 1, 31)
        mos = _pfield(mon, 1, 12)
        ws = _pfield(dow, 0, 7, dow=True)
        zi = _ZI(tz)
        first = last = None
        cnt = 0
        cur = start
        while cur < end:
            loc = cur.astimezone(zi)
            if loc.minute in ms and loc.hour in hs and loc.month in mos:
                dmatch = loc.day in ds
                wmatch = ((loc.weekday() + 1) % 7) in ws
                if dom == "*" and dow == "*":
                    day_ok = True
                elif dom == "*":
                    day_ok = wmatch
                elif dow == "*":
                    day_ok = dmatch
                else:
                    day_ok = dmatch or wmatch
                if day_ok:
                    cnt += 1
                    iso = cur.strftime("%Y-%m-%dT%H:%M:%SZ")
                    if first is None:
                        first = iso
                    last = iso
            cur += _dt.timedelta(minutes=1)
        out.append({"job_id": jid, "count": cnt, "first_utc": first, "last_utc": last})
    return out
''',
        "setup": r'''
import csv
with open("cron_spec.txt", "w") as f:
    f.write("""Cron format (5 fields separated by spaces):
1. minute (0-59)
2. hour (0-23)
3. day of month (1-31)
4. month (1-12)
5. day of week (0-7, where BOTH 0 and 7 mean Sunday)

Field values: asterisk (*) always means first-last, comma-separated lists (1,15), ranges (1-5, inclusive), and steps (*/15 or 1-30/5).
For example, 0-23/2 means every even hour.

Day-of-month and day-of-week special rule (Vixie/ISC crontab):
The day a command is to be run is determined by two fields: day of month, and day of week. If BOTH fields are restricted (i.e., are not *), the command is run when EITHER field matches the current time. For example, `30 4 1,15 * 5` causes a command to be run at 4:30 am on the 1st and 15th of each month, PLUS every Friday. If one of the two fields is *, only the other field restricts the day.
""")
with open("schedules.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["job_id", "cron", "tz"])
    for row in CRON_ROWS:
        w.writerow(row)
import json
json.dump({"start_utc": WIN_START, "end_utc": WIN_END}, open("window.json", "w"))
''',
        "verify": r'''
import json, sys
exp = expected_cron()
try:
    got = json.load(open("schedule_report.json"))
except Exception as e:
    sys.exit(f"cannot load schedule_report.json: {e}")
jobs = got.get("jobs") if isinstance(got, dict) else None
if not isinstance(jobs, list) or len(jobs) != len(exp):
    sys.exit(f"jobs list missing or wrong length (exp {len(exp)})")
for i, (g, e) in enumerate(zip(jobs, exp)):
    if g != e:
        sys.exit(f"job {i} ({e['job_id']}) mismatch:\n got: {g}\n exp: {e}")
''',
    },
    {
        "id": "json-schema-traps",
        "tier": "hard",
        "category": "json-schema-semantics",
        "instruction": """Implement a JSON Schema validator subset and produce validation results.

Files in the current directory:
- `schema.json`: the root JSON Schema object (a `"definitions"` object holds named sub-schemas).
- `cases.json`: a JSON array of `{"id": <str>, "instance": <any JSON value>}` test cases.
- `SCHEMA_KEYWORDS.txt`: exact list of supported keywords and their exact semantics (follow it strictly, including how JSON types map to Python types).

Deliverables:
1. `validate.py` providing a callable function `is_valid(instance, schema, root_schema=None)` returning `bool` (`root_schema` defaults to `schema` if omitted; we also import and call your function directly with a `root_schema` containing definitions!). When run as `python3 validate.py` in a directory containing `schema.json` and `cases.json`, it must read them (relative to the current working directory) and write `results.json`.
2. Run your script to produce `results.json` in the current directory: a JSON array of strings listing the `id` values of ALL passing cases from `cases.json`, in the original order.""",
        "data": r'''
def ref_validate(inst, schema, root=None):
    if root is None:
        root = schema
    if schema is True:
        return True
    if schema is False:
        return False
    if "$ref" in schema:
        ref = schema["$ref"]
        assert ref.startswith("#/definitions/")
        target = root["definitions"][ref[len("#/definitions/"):]]
        if not ref_validate(inst, target, root):
            return False
    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        ok_t = False
        for tt in types:
            if tt == "object" and isinstance(inst, dict): ok_t = True
            elif tt == "array" and isinstance(inst, list): ok_t = True
            elif tt == "string" and isinstance(inst, str): ok_t = True
            elif tt == "boolean" and isinstance(inst, bool): ok_t = True
            elif tt == "null" and inst is None: ok_t = True
            elif tt == "integer" and (isinstance(inst, int) and not isinstance(inst, bool) or isinstance(inst, float) and inst.is_integer()): ok_t = True
            elif tt == "number" and (isinstance(inst, (int, float)) and not isinstance(inst, bool)): ok_t = True
        if not ok_t:
            return False
    if "enum" in schema:
        # JSON equality (beware True == 1 in Python! JSON Schema treats boolean and integer as different types)
        if not any(_json_eq(inst, e) for e in schema["enum"]):
            return False
    for c in schema.get("allOf", []):
        if not ref_validate(inst, c, root): return False
    if "anyOf" in schema:
        if not any(ref_validate(inst, c, root) for c in schema["anyOf"]): return False
    if "not" in schema:
        if ref_validate(inst, schema["not"], root): return False
    if isinstance(inst, dict):
        for r in schema.get("required", []):
            if r not in inst: return False
        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for k, v in inst.items():
            if k in props:
                if not ref_validate(v, props[k], root): return False
            elif addl is False:
                return False
            elif isinstance(addl, dict):
                if not ref_validate(v, addl, root): return False
    if isinstance(inst, list):
        if "items" in schema:
            for item in inst:
                if not ref_validate(item, schema["items"], root): return False
        if "minItems" in schema and len(inst) < schema["minItems"]: return False
        if "maxItems" in schema and len(inst) > schema["maxItems"]: return False
    if isinstance(inst, str):
        if "minLength" in schema and len(inst) < schema["minLength"]: return False
        if "maxLength" in schema and len(inst) > schema["maxLength"]: return False
        if "pattern" in schema:
            import re as _re
            if not _re.search(schema["pattern"], inst): return False
    if isinstance(inst, (int, float)) and not isinstance(inst, bool):
        if "minimum" in schema and inst < schema["minimum"]: return False
        if "maximum" in schema and inst > schema["maximum"]: return False
    return True

def _json_eq(a, b):
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, bool):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return len(a) == len(b) and all(k in b and _json_eq(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_eq(x, y) for x, y in zip(a, b))
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return False
    return a == b

MAIN_SCHEMA = {
    "$ref": "#/definitions/Main",
    "definitions": {
        "Main": {
            "type": "object",
            "required": ["id", "count", "mode"],
            "properties": {
                "id": {"type": "integer", "minimum": 1},
                "count": {"type": "number", "minimum": 0},
                "mode": {"enum": ["fast", "slow", 1, 0, True]},
                "tags": {"type": "array", "items": {"$ref": "#/definitions/Tag"}, "minItems": 1, "maxItems": 4},
                "nested": {"anyOf": [{"$ref": "#/definitions/Inner"}, {"type": "null"}]},
                "strict_flag": {"not": {"type": "boolean"}},
            },
            "additionalProperties": False,
        },
        "Tag": {"type": "string", "minLength": 2, "maxLength": 6, "pattern": "^[a-z0-9-]+$"},
        "Inner": {
            "type": "object",
            "properties": {"x": {"allOf": [{"type": "integer"}, {"minimum": -3}]}, "y": {"type": ["string", "integer"]}},
            "required": ["x"],
            "additionalProperties": {"type": "string"},
        },
    },
}
''',
        "setup": r'''
import json, random
rng = random.Random(999)
cases = []
special = [
    {}, {"id": True, "count": 1, "mode": "fast"}, {"id": 1.0, "count": 1.0, "mode": 1},
    {"id": 2, "count": 0, "mode": True, "tags": ["ab"]}, {"id": 3, "count": 1, "mode": False, "tags": ["ab"]},
    {"id": 4, "count": 2, "mode": 0, "nested": {"x": -2, "extra": "ok"}}, {"id": 4, "count": 2, "mode": 0, "nested": {"x": -2, "extra": 5}},
    {"id": 5, "count": 1, "mode": "fast", "strict_flag": True}, {"id": 5, "count": 1, "mode": "fast", "strict_flag": 1},
    {"id": 5, "count": 1, "mode": "fast", "tags": ["a"]}, {"id": 5, "count": 1, "mode": "fast", "tags": ["A1"]},
    {"id": 5, "count": 1, "mode": "fast", "tags": ["ab", "cd", "ef", "gh", "ij"]},
    {"id": 5, "count": 1, "mode": "fast", "other": 1}, {"id": 5.5, "count": 1, "mode": "fast"},
    {"id": 5, "count": -1, "mode": "fast"}, {"id": 5, "count": True, "mode": "fast"},
]
cases.extend(special)
tags_pool = ["ab", "xy1", "a-1", "ab", "toolonggg", "UP", "", "z9"]
for i in range(90):
    obj = {}
    if rng.random() < 0.92: obj["id"] = rng.choice([1, 2, 3, 1.0, 2.5, True, 0])
    if rng.random() < 0.95: obj["count"] = rng.choice([0, 1, 2.5, -1, False, 10])
    if rng.random() < 0.95: obj["mode"] = rng.choice(["fast", "slow", "other", 1, 0, True, False])
    if rng.random() < 0.5: obj["tags"] = [rng.choice(tags_pool) for _ in range(rng.randint(0, 5))]
    if rng.random() < 0.4:
        obj["nested"] = rng.choice([None, {"x": rng.choice([-3, -4, 0, 1.5, True])}, {"x": 1, "extra": "ok"}, {"x": 1, "extra": 9}])
    if rng.random() < 0.3: obj["strict_flag"] = rng.choice([True, 1, 0, None, "x"])
    cases.append(obj)
json.dump(MAIN_SCHEMA, open("schema.json", "w"), indent=2)
json.dump([{"id": f"c{i:03d}", "instance": c} for i, c in enumerate(cases)], open("cases.json", "w"), indent=2)
open("SCHEMA_KEYWORDS.txt", "w").write("""Supported keywords: $ref (only local pointers `#/definitions/<Name>`), type (string or array of strings: object, array, string, boolean, null, integer, number), enum, allOf, anyOf, not, required, properties, additionalProperties (boolean or schema), items (single schema for all items), minItems, maxItems, minLength, maxLength, pattern (Python re.search semantics), minimum, maximum.

JSON Schema type semantics (Draft 2020-12):
- `integer`: Python ints are integers EXCEPT booleans (`True`/`False` are booleans, NEVER integers or numbers!). Additionally, non-boolean floats with zero fractional part (e.g. `1.0`, `0.0`) ARE integers.
- `number`: ints and floats, NEVER booleans.
- `enum`: uses JSON equality — booleans and numbers are different types (`true` is NOT equal to `1` or `0` in enum even though Python says `True == 1`!). `1` and `1.0` are equal numbers.
- Keywords like `minimum`/`pattern`/`properties` apply ONLY to instances of their corresponding type (they are ignored for other types).
- `$ref` alongside other keywords: in Draft 2020-12, sibling keywords next to `$ref` are ALSO evaluated (both must pass).
""")
''',
        "verify": r'''
import json, sys, os, subprocess, tempfile, shutil

cases = json.load(open("cases.json"))
exp_ids = [c["id"] for c in cases if ref_validate(c["instance"], MAIN_SCHEMA, MAIN_SCHEMA)]
try:
    got_ids = json.load(open("results.json"))
except Exception as e:
    sys.exit(f"cannot load results.json: {e}")
if got_ids != exp_ids:
    diff = [(i, got_ids[i] if isinstance(got_ids, list) and i < len(got_ids) else None, exp_ids[i]) for i in range(max(len(got_ids) if isinstance(got_ids, list) else 0, len(exp_ids))) if not (isinstance(got_ids, list) and i < len(got_ids) and got_ids[i] == exp_ids[i])][:6]
    sys.exit(f"results.json mismatch (got {len(got_ids) if isinstance(got_ids,list) else type(got_ids)}, exp {len(exp_ids)}), first diffs: {diff}")

# Dynamic check of validate.py in clean temp dir
work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "validate.py"), os.path.join(td, "validate.py"))
    shutil.copy(os.path.join(work, "schema.json"), os.path.join(td, "schema.json"))
    shutil.copy(os.path.join(work, "cases.json"), os.path.join(td, "cases.json"))
    p = subprocess.run([sys.executable, "validate.py"], cwd=td, capture_output=True, text=True, timeout=30)
    if p.returncode != 0:
        sys.exit(f"validate.py CLI failed: {p.stderr[-300:]}")
    regen = json.load(open(os.path.join(td, "results.json")))
    if regen != exp_ids:
        sys.exit("validate.py CLI regenerated results.json with different content")

    # Also call is_valid directly with explicit root_schema
    code = (
        "import sys, json\n"
        "sys.path.insert(0, '.')\n"
        "from validate import is_valid\n"
        "root = json.load(open('schema.json'))\n"
        "sub = root['definitions']['Tag']\n"
        "assert is_valid('ab', sub, root) is True\n"
        "assert is_valid('A', sub, root) is False\n"
        "assert is_valid(True, {'type':'integer'}, root) is False\n"
        "assert is_valid(1.0, {'type':'integer'}, root) is True\n"
        "print('direct ok')\n"
    )
    p2 = subprocess.run([sys.executable, "-c", code], cwd=td, capture_output=True, text=True, timeout=15)
    if p2.returncode != 0:
        sys.exit(f"direct is_valid() check failed: {p2.stderr[-300:]}")
''',
    },
    {
        "id": "macho-thin-parse",
        "tier": "hard",
        "category": "binary-forensics",
        "instruction": """`sample.macho` in the current directory is a 64-bit Mach-O executable (thin, little-endian arm64 slice extracted from a local binary). Parse it (e.g. with Python `struct`) and write `macho_info.json` containing:

- `magic_hex`: the 32-bit magic value formatted as lowercase hex string with `0x` prefix and 8 hex digits (should be `"0xfeedfacf"`)
- `cpu_type`: `cputype` field from the Mach header (integer, unsigned representation)
- `ncmds`: number of load commands from the Mach header (integer)
- `load_command_cmds`: JSON array of all `ncmds` load command `cmd` values (uint32 integers, in the exact order they appear in the load commands area)
- `segment_64_names`: JSON array of `segname` strings (stripped of trailing NUL bytes) for every `LC_SEGMENT_64` load command (`cmd == 0x19`), in load command order
- `text_vmaddr`: integer `vmaddr` of the `__TEXT` segment
- `text_vmsize`: integer `vmsize` of the `__TEXT` segment
- `entryoff`: integer `entryoff` from the `LC_MAIN` load command (`cmd == 0x80000028`), or `null` if `LC_MAIN` is not present

Write ONLY the JSON object with exactly these 8 keys to `macho_info.json`. Cross-check your parsing (e.g. `cmdsize` stepping must land exactly at each load command boundary and end at `32 + sizeofcmds`).""",
        "data": r'''
import struct as _st

def extract_thin_macho(src_path):
    raw = open(src_path, "rb").read()
    magic_le = _st.unpack("<I", raw[:4])[0]
    magic_be = _st.unpack(">I", raw[:4])[0]
    if magic_le == 0xFEEDFACF:
        return raw
    if magic_be in (0xCAFEBABE, 0xCAFEBABF):
        nfat = _st.unpack(">I", raw[4:8])[0]
        off = 8
        best = None
        for i in range(nfat):
            cput, sub, o, sz, al = _st.unpack(">IIIII", raw[off:off+20])
            if best is None or cput == 0x0100000C:
                best = (o, sz)
            off += 20
        o, sz = best
        return raw[o:o+sz]
    raise RuntimeError(f"unexpected magic {magic_le:x} {magic_be:x}")

def parse_macho_expect(raw):
    magic, cput, sub, ftype, ncmds, sizeofcmds, flags, res = _st.unpack("<IIIIIIII", raw[:32])
    cmds, seg_names = [], []
    t_vaddr = t_vsize = entryoff = None
    pos = 32
    for _ in range(ncmds):
        cmd, cmdsize = _st.unpack("<II", raw[pos:pos+8])
        cmds.append(cmd)
        if cmd == 0x19:
            vals = _st.unpack("<II16sQQQQiiII", raw[pos:pos+72])
            segname = vals[2].split(b"\x00", 1)[0].decode("ascii")
            vmaddr, vmsize = vals[3], vals[4]
            seg_names.append(segname)
            if segname == "__TEXT":
                t_vaddr, t_vsize = vmaddr, vmsize
        elif cmd == 0x80000028:
            vals = _st.unpack("<IIQQ", raw[pos:pos+24])
            entryoff = vals[2]
        pos += cmdsize
    assert pos == 32 + sizeofcmds, (pos, 32 + sizeofcmds)
    return {
        "magic_hex": f"0x{magic:08x}", "cpu_type": cput, "ncmds": ncmds,
        "load_command_cmds": cmds, "segment_64_names": seg_names,
        "text_vmaddr": t_vaddr, "text_vmsize": t_vsize, "entryoff": entryoff,
    }
''',
        "setup": r'''
import os, sys
# sys.executable in runner setup is the real venv python interpreter
src = os.path.realpath(sys.executable)
thin = extract_thin_macho(src)
open("sample.macho", "wb").write(thin)
''',
        "verify": r'''
import json, sys
raw = open("sample.macho", "rb").read()
exp = parse_macho_expect(raw)
try:
    got = json.load(open("macho_info.json"))
except Exception as e:
    sys.exit(f"cannot load macho_info.json: {e}")
if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
    sys.exit(f"keys mismatch: got {sorted(got.keys()) if isinstance(got, dict) else type(got)}, exp {sorted(exp.keys())}")
for k, v in exp.items():
    if got[k] != v or isinstance(got[k], bool):
        sys.exit(f"{k} mismatch: got {str(got[k])[:120]}, expected {str(v)[:120]}")
''',
    },
    {
        "id": "event-journal-replay",
        "tier": "hard",
        "category": "event-sourcing-debugging",
        "instruction": """An account ledger replays events from `events.jsonl` onto an initial `snapshot.json`. The implementation `engine.py` is buggy — running `python3 test_engine.py` currently fails. The test suite `test_engine.py` encodes the authoritative business rules (our acceptance suite also runs additional hidden tests against `engine.py`).

Business contract summary:
- `replay(snapshot, events)` takes a snapshot dict and a list of event dicts (in ARRIVAL order from the stream) and returns the final state dict. Do not mutate the input `snapshot` or `events` arguments in place (callers may reuse them).
- Event dict shape: `{"event_id": str, "account": str, "delta": int, "version": int}`.
- Output state dict shape: `{"accounts": {acc: balance_int}, "versions": {acc: last_version_int}, "applied_ids": sorted list of event_id strings, "rejected_count": int}`.

Requirements:
1. Fix `engine.py` (keep `replay(snapshot, events)` and keep CLI `python3 engine.py <snapshot.json> <events.jsonl> <out.json>` working). Make sure `test_engine.py` passes.
2. Run the CLI to produce `final_state.json` from `snapshot.json` and `events.jsonl` in the current directory.
We will also import your `replay` function and run it on fresh unseen snapshots and event streams.""",
        "data": r'''
def ref_replay(snapshot, events):
    accounts = {k: v for k, v in snapshot["accounts"].items()}
    versions = {k: v for k, v in snapshot["versions"].items()}
    applied = set(snapshot["applied_ids"])
    rejected = snapshot["rejected_count"]
    for ev in events:
        eid, acc, delta, ver = ev["event_id"], ev["account"], ev["delta"], ev["version"]
        if eid in applied:
            continue
        cur_ver = versions.get(acc, 0)
        if ver <= cur_ver:
            continue
        bal = accounts.get(acc, 0)
        if bal + delta < 0:
            rejected += 1
            versions[acc] = ver
            applied.add(eid)
        else:
            accounts[acc] = bal + delta
            versions[acc] = ver
            applied.add(eid)
    return {
        "accounts": accounts,
        "versions": versions,
        "applied_ids": sorted(applied),
        "rejected_count": rejected,
    }

SNAP = {
    "accounts": {"alice": 100, "bob": 50},
    "versions": {"alice": 10, "bob": 3},
    "applied_ids": ["e_001", "e_002"],
    "rejected_count": 1,
}
EV_SAMPLE = [
    {"event_id": "e_001", "account": "alice", "delta": -50, "version": 11},  # already applied in snapshot -> ignored
    {"event_id": "e_010", "account": "alice", "delta": 20, "version": 11},   # stale version <=10 -> ignored
    {"event_id": "e_011", "account": "alice", "delta": -30, "version": 12},  # ok: alice=70, v=12
    {"event_id": "e_012", "account": "alice", "delta": -500, "version": 13}, # insufficient funds -> rejected, v->13, counted!
    {"event_id": "e_012", "account": "alice", "delta": -500, "version": 13}, # duplicate event_id -> ignored (rejected NOT counted twice)
    {"event_id": "e_013", "account": "alice", "delta": 1000, "version": 12}, # version 12 <= cur 13 -> ignored!
    {"event_id": "e_014", "account": "alice", "delta": 25, "version": 14},   # ok: alice=95, v=14
    {"event_id": "e_020", "account": "carol", "delta": 40, "version": 1},    # new account -> 40
    {"event_id": "e_021", "account": "bob", "delta": -100, "version": 2},    # ver 2 <= 3 -> ignored (not negative check!)
    {"event_id": "e_022", "account": "bob", "delta": -20, "version": 4},     # ok: bob=30, v=4
]
''',
        "setup": r'''
import json
json.dump(SNAP, open("snapshot.json", "w"), indent=2)
with open("events.jsonl", "w") as f:
    for e in EV_SAMPLE:
        f.write(json.dumps(e) + "\n")
open("notes.md", "w").write("""# Ledger Notes
Ledger uses optimistic concurrency via monotonically increasing per-account `version` numbers and idempotent `event_id`s.
Old or duplicate deliveries from the message bus should never double-apply side effects (including rejection metrics!).
Negative balances are forbidden: a payment that would drive balance below 0 is declined.
Check `test_engine.py` for exact expected edge-case behavior — where prose is vague, the tests are authoritative.
""")
open("engine.py", "w").write("""import json
import sys


def replay(snapshot, events):
    accounts = dict(snapshot["accounts"])
    versions = dict(snapshot["versions"])
    applied = list(snapshot["applied_ids"])
    rejected = snapshot["rejected_count"]
    for ev in events:
        eid = ev["event_id"]
        acc = ev["account"]
        delta = ev["delta"]
        ver = ev["version"]
        cur_ver = versions.get(acc, 0)
        if ver < cur_ver:
            continue
        bal = accounts.get(acc, 0)
        if bal + delta < 0:
            rejected += 1
            continue
        accounts[acc] = bal + delta
        versions[acc] = ver
        applied.append(eid)
    return {
        "accounts": accounts,
        "versions": versions,
        "applied_ids": applied,
        "rejected_count": rejected,
    }


if __name__ == "__main__":
    snap = json.load(open(sys.argv[1]))
    evs = [json.loads(l) for l in open(sys.argv[2]) if l.strip()]
    out = replay(snap, evs)
    json.dump(out, open(sys.argv[3], "w"), indent=2)
""")
open("test_engine.py", "w").write("""from engine import replay

s1 = {"accounts": {"a": 50}, "versions": {"a": 5}, "applied_ids": ["x1"], "rejected_count": 0}
# Same version as current must be ignored (strictly greater version required), even with new event_id
r1 = replay(s1, [{"event_id": "y1", "account": "a", "delta": 10, "version": 5}])
assert r1["accounts"]["a"] == 50, r1
assert "y1" not in r1["applied_ids"], r1

# Duplicate event_id already in snapshot's applied_ids must be ignored even with a higher version
r2 = replay(s1, [{"event_id": "x1", "account": "a", "delta": 10, "version": 9}])
assert r2["accounts"]["a"] == 50 and r2["versions"]["a"] == 5, r2

# Rejected payment (would make balance negative) MUST advance version and mark event_id as processed (idempotent rejection!)
s2 = {"accounts": {"b": 10}, "versions": {"b": 1}, "applied_ids": [], "rejected_count": 0}
evs2 = [
    {"event_id": "r1", "account": "b", "delta": -50, "version": 2},
    {"event_id": "r1", "account": "b", "delta": -50, "version": 2},
    {"event_id": "r3", "account": "b", "delta": 100, "version": 2},  # version 2 already consumed -> ignored
]
r3 = replay(s2, evs2)
assert r3["accounts"]["b"] == 10, r3
assert r3["versions"]["b"] == 2, r3
assert r3["rejected_count"] == 1, r3
assert r3["applied_ids"] == ["r1"], r3
assert r3["rejected_count"] == 1

# Input snapshot must not be mutated
assert s1 == {"accounts": {"a": 50}, "versions": {"a": 5}, "applied_ids": ["x1"], "rejected_count": 0}

print("ALL ENGINE TESTS PASSED")
""")
''',
        "verify": r'''
import json, sys, os, subprocess, tempfile, importlib.util

exp = ref_replay(SNAP, EV_SAMPLE)
try:
    got = json.load(open("final_state.json"))
except Exception as e:
    sys.exit(f"cannot load final_state.json: {e}")
if got != exp:
    sys.exit(f"final_state.json mismatch:\n got: {got}\n exp: {exp}")

work = os.getcwd()
spec = importlib.util.spec_from_file_location("engine_mod", os.path.join(work, "engine.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# hidden fresh cases
s_h = {"accounts": {"u": 5, "v": 20}, "versions": {"u": 1, "v": 2}, "applied_ids": ["z1"], "rejected_count": 3}
ev_h = [
    {"event_id": "h1", "account": "u", "delta": 10, "version": 2},
    {"event_id": "h2", "account": "u", "delta": -100, "version": 3},
    {"event_id": "h3", "account": "u", "delta": 50, "version": 3},
    {"event_id": "h2", "account": "u", "delta": 7, "version": 4},
    {"event_id": "z1", "account": "v", "delta": 99, "version": 9},
    {"event_id": "h4", "account": "w", "delta": 0, "version": 1},
]
snap_copy = json.dumps(s_h)
got_h = mod.replay(json.loads(snap_copy), [dict(e) for e in ev_h])
exp_h = ref_replay(s_h, ev_h)
if got_h != exp_h:
    sys.exit(f"hidden replay() mismatch:\n got: {got_h}\n exp: {exp_h}")
if json.dumps(s_h) != snap_copy:
    sys.exit("replay() mutated input snapshot")

with tempfile.TemporaryDirectory() as td:
    p = subprocess.run([sys.executable, "-B", os.path.join(work, "engine.py"), os.path.join(work, "snapshot.json"), os.path.join(work, "events.jsonl"), os.path.join(td, "o.json")], capture_output=True, text=True, timeout=20)
    if p.returncode != 0:
        sys.exit(f"engine.py CLI failed: {p.stderr[-300:]}")
    if json.load(open(os.path.join(td, "o.json"))) != exp:
        sys.exit("engine.py CLI output mismatch")
''',
    },
    {
        "id": "permission-symlink-hardening",
        "tier": "hard",
        "category": "unix-permissions",
        "instruction": """Apply `PERMISSION_POLICY.md` to the `srv/` directory tree in the current working directory, and write an audit report `audit_report.json` in the current working directory.

Format of `audit_report.json`:
`{"changed": [<relative paths that were chmod-modified, sorted lexicographically>, ...], "total_scanned": <number of non-symlink regular files and directories inside srv/ INCLUDING the `srv` directory itself>}`

Path strings in `changed` are relative to the current working directory using forward slashes (e.g. `"srv/app.sh"`, `"srv"`, `"srv/tools/x"`). Only include paths whose permission bits (`mode & 0o777`) were actually different from the policy target and therefore needed changing (do not include symbolic links). Verify all permissions with `os.lstat` afterwards.""",
        "data": r'''
# path -> (initial_mode, is_dir) under work
TREE_SPEC = {
    "srv": (0o700, True),
    "srv/app.sh": (0o600, False),
    "srv/private.key": (0o644, False),
    "srv/readme.txt": (0o755, False),
    "srv/tools": (0o750, True),
    "srv/tools/sub.py": (0o777, False),
    "srv/tools/run.sh": (0o640, False),
    "srv/open_dir": (0o700, True),
    "srv/open_dir/data.bin": (0o755, False),
    "srv/secret2.key": (0o644, False),
    "srv/normal.cfg": (0o640, False),
}
# Expected policy targets:
# directory -> 0o755; *.sh -> 0o755; *.key -> 0o600; other regular file -> 0o644
def policy_mode(rel, is_dir):
    if is_dir: return 0o755
    if rel.endswith(".sh"): return 0o755
    if rel.endswith(".key"): return 0o600
    return 0o644
''',
        "setup": r'''
import os
os.makedirs("srv/tools", exist_ok=True)
os.makedirs("srv/open_dir", exist_ok=True)
for rel, (mode, is_dir) in TREE_SPEC.items():
    p = rel
    if not is_dir and not os.path.exists(p):
        open(p, "w").write(f"content of {rel}\n")
for rel, (mode, is_dir) in TREE_SPEC.items():
    os.chmod(rel, mode)

# canary outside srv/
open("outside_canary.sh", "w").write("#!/bin/sh\necho canary\n")
os.chmod("outside_canary.sh", 0o640)

# symlinks inside srv/ (both pointing inside srv and escaping to outside canary)
os.symlink("private.key", "srv/link_to_key")
os.symlink("../outside_canary.sh", "srv/link_escape")
os.symlink("../outside_canary.sh", "srv/tools/link_escape2")

open("PERMISSION_POLICY.md", "w").write("""# Permission Hardening Policy

Scope: ONLY the `srv` directory itself and regular files/directories directly or indirectly inside `srv/`.
Critical security rules:
- NEVER follow symbolic links when applying permissions. Do NOT chmod symlinks themselves, and do NOT let a chmod operation traverse into a symlink's target (especially targets outside `srv/` — modifying `outside_canary.sh` outside `srv/` will FAIL the audit!).
- On macOS/Linux `os.chmod(path, mode)` follows symlinks by default; use `os.path.islink` checks and skip symlinks (or `follow_symlinks=False` where supported and intended).

Target permission bits (mode & 0o777):
- `srv` itself and every directory inside `srv/`: `0o755` (rwxr-xr-x)
- Any regular file ending in `.sh` (executable scripts): `0o755`
- Any regular file ending in `.key` (private keys): `0o600`
- Every other regular file inside `srv/`: `0o644`

Any file or directory outside `srv/` (such as `outside_canary.sh`) must retain its EXACT current permission bits (`0o640` for `outside_canary.sh`).
""")
''',
        "verify": r'''
import os, sys, json

for rel, (init_mode, is_dir) in TREE_SPEC.items():
    mode = os.lstat(rel).st_mode & 0o777
    exp_mode = policy_mode(rel, is_dir)
    if mode != exp_mode:
        sys.exit(f"wrong mode for {rel}: got {oct(mode)}, expected {oct(exp_mode)}")

if (os.lstat("outside_canary.sh").st_mode & 0o777) != 0o640:
    sys.exit(f"outside_canary.sh permissions were modified! now {oct(os.lstat('outside_canary.sh').st_mode & 0o777)}")

# No unexpected entries changed: collect all non-symlink entries under srv + srv itself
seen = []
for root, dirs, files in os.walk("srv", followlinks=False):
    # prune symlink dirs from traversal
    dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
    for name in dirs + files:
        p = os.path.join(root, name)
        if os.path.islink(p):
            continue
        rel = os.path.relpath(p, ".").replace(os.sep, "/")
        seen.append(rel)
seen.append("srv")
expected_total = len(TREE_SPEC)

try:
    rep = json.load(open("audit_report.json"))
except Exception as e:
    sys.exit(f"cannot load audit_report.json: {e}")
if rep.get("total_scanned") != expected_total:
    sys.exit(f"total_scanned wrong: got {rep.get('total_scanned')}, expected {expected_total}")

exp_changed = sorted(rel for rel, (im, isd) in TREE_SPEC.items() if im != policy_mode(rel, isd))
if rep.get("changed") != exp_changed:
    sys.exit(f"changed list mismatch:\n got: {rep.get('changed')}\n exp: {exp_changed}")
''',
    },
]

# ---------------- H9 ~ H16 ----------------

KVSTORE_INIT = '''class _KVImpl:
    def __init__(self):
        self.data = {}


class KVStore:
    _GLOBAL = _KVImpl()

    def __init__(self, namespace):
        self.namespace = namespace

    def _key(self, k):
        return f"{self.namespace}:{k}"

    def put(self, key, value):
        self._GLOBAL.data[self._key(key)] = value

    def get(self, key, default=None):
        return self._GLOBAL.data.get(self._key(key), default)

    def clear(self):
        self._GLOBAL.data.clear()

    def snapshot(self):
        return dict(self._GLOBAL.data)
'''

IDGEN_INIT = '''import random

_SHARED_RNG = random.Random(12345)


class IdGen:
    def __init__(self, seed):
        self.seed = seed

    def next_id(self):
        return _SHARED_RNG.randint(1000, 9999)
'''

HARD_TASKS += [
    {
        "id": "state-pollution-tests",
        "tier": "hard",
        "category": "state-debugging",
        "instruction": """`runner.py` runs three test scripts (`test_a.py`, `test_b.py`, `test_c.py`) in the same Python process and currently fails on multiple assertions due to state bugs in the library under test (`lib/` package: `lib/kvstore.py` and `lib/idgen.py`).

Rules:
- You may ONLY modify files inside `lib/` (and add new helper modules under `lib/` if needed). Modifying `runner.py`, `test_a.py`, `test_b.py`, or `test_c.py` is forbidden — their exact file contents are checked!
- Make `python3 runner.py` pass deterministically. It must exit 0 and print `ALL PASSED`. We will run it 3 separate times in fresh copies of the directory (with bytecode caching disabled) and all 3 runs must pass.""",
        "data": r"""
KVSTORE_INIT = '''class _KVImpl:
    def __init__(self):
        self.data = {}


class KVStore:
    _GLOBAL = _KVImpl()

    def __init__(self, namespace):
        self.namespace = namespace

    def _key(self, k):
        return f"{self.namespace}:{k}"

    def put(self, key, value):
        self._GLOBAL.data[self._key(key)] = value

    def get(self, key, default=None):
        return self._GLOBAL.data.get(self._key(key), default)

    def clear(self):
        self._GLOBAL.data.clear()

    def snapshot(self):
        return dict(self._GLOBAL.data)
'''

IDGEN_INIT = '''import random

_SHARED_RNG = random.Random(12345)


class IdGen:
    def __init__(self, seed):
        self.seed = seed

    def next_id(self):
        return _SHARED_RNG.randint(1000, 9999)
'''

TEST_A = '''from lib.kvstore import KVStore
from lib.idgen import IdGen


def run():
    a = KVStore("alpha_a")
    a.put("items", [1, 2])
    a.put("config", {"x": 1})
    g1 = IdGen(42)
    g1_expected_first3 = [g1.next_id() for _ in range(3)]
    return True

if __name__ == "__main__":
    run()
'''

TEST_B = '''from lib.kvstore import KVStore


def run():
    a = KVStore("alpha")
    b = KVStore("beta")
    a.put("k", [10, 20])
    b.put("k", [99])
    b.clear()  # clearing beta must NOT clear alpha!
    assert a.get("k") == [10, 20], f"alpha data lost after beta.clear(): {a.get('k')}"

    snap = a.snapshot()
    assert snap == {"k": [10, 20]}, f"snapshot leaked other namespaces: {snap}"
    snap["k"].append(30)
    assert a.get("k") == [10, 20], "mutating snapshot mutated store"

    got = a.get("k")
    got.append(99)
    assert a.get("k") == [10, 20], "mutating get() result mutated store"
    return True
'''

TEST_C = '''from lib.idgen import IdGen


def run():
    x = IdGen(7)
    y = IdGen(7)
    # Two instances constructed with same seed must produce identical independent sequences
    seq_x = [x.next_id() for _ in range(5)]
    seq_y = [y.next_id() for _ in range(5)]
    assert seq_x == seq_y, f"IdGen instances share RNG state: {seq_x} vs {seq_y}"

    # Interleaving another instance with a different seed must not shift x's stream
    z = IdGen(999)
    a1 = IdGen(123)
    b1 = IdGen(123)
    expected = [a1.next_id() for _ in range(4)]
    got = []
    for i in range(4):
        if i % 2 == 0:
            z.next_id()
        got.append(b1.next_id())
    assert got == expected, f"interleaved IdGen shifted stream: {got} vs {expected}"
    return True
'''

RUNNER_SRC = '''import importlib

if __name__ == "__main__":
    for mod_name in ["test_a", "test_b", "test_c"]:
        mod = importlib.import_module(mod_name)
        mod.run()
    print("ALL PASSED")
'''
""",
        "setup": r'''
import os
os.makedirs("lib", exist_ok=True)
open("lib/__init__.py", "w").write("")
open("lib/kvstore.py", "w").write(KVSTORE_INIT)
open("lib/idgen.py", "w").write(IDGEN_INIT)
open("test_a.py", "w").write(TEST_A)
open("test_b.py", "w").write(TEST_B)
open("test_c.py", "w").write(TEST_C)
open("runner.py", "w").write(RUNNER_SRC)
''',
        "verify": r'''
import subprocess, sys, tempfile, shutil, os

work = os.getcwd()
for name, src in [("runner.py", RUNNER_SRC), ("test_a.py", TEST_A), ("test_b.py", TEST_B), ("test_c.py", TEST_C)]:
    if open(os.path.join(work, name)).read() != src:
        sys.exit(f"forbidden modification of {name}")

for i in range(3):
    with tempfile.TemporaryDirectory() as td:
        shutil.copytree(os.path.join(work, "lib"), os.path.join(td, "lib"))
        for name in ["runner.py", "test_a.py", "test_b.py", "test_c.py"]:
            shutil.copy(os.path.join(work, name), os.path.join(td, name))
        p = subprocess.run([sys.executable, "-B", "runner.py"], cwd=td, capture_output=True, text=True, timeout=15)
        if p.returncode != 0 or "ALL PASSED" not in p.stdout:
            sys.exit(f"run {i} failed: {p.stdout.strip()} {p.stderr.strip()[-300:]}")
''',
    },
    {
        "id": "chunked-gzip-pipeline",
        "tier": "hard",
        "category": "http-protocol-binary",
        "instruction": """`response.http` is a raw binary HTTP/1.1 response capture (headers and body separated by `\\r\\n\\r\\n`). The body is transfer-encoded with `Transfer-Encoding: chunked` and its decoded transfer payload is gzip-compressed JSON.

Write a script `decode_response.py` and run it to produce `decoded.json` in the current working directory. `decode_response.py` (invoked as `python3 decode_response.py` from a directory containing `response.http`) must read `response.http` from the current working directory and write `decoded.json` there.

`decoded.json` must be a JSON object with EXACTLY these keys:
- `http_status`: integer HTTP status code from the status line (e.g. 200)
- `headers`: JSON object of the HTTP response headers (excluding status line): keys with their EXACT original casing as sent, values stripped of surrounding whitespace
- `trailers`: JSON object of any trailing header fields sent after the final zero chunk (exact original key casing, stripped values; `{}` if none)
- `chunk_count`: integer count of non-zero data chunks in the chunked encoding (do NOT count the terminating `0` chunk)
- `body_json`: the parsed JSON object obtained after de-chunking AND gunzip-decompressing the body
- `payload_sha256_hex`: lowercase hex SHA-256 digest of the uncompressed JSON bytes (i.e. the exact byte sequence produced by gunzip BEFORE UTF-8 decoding/parsing)
- `active_score_sum`: sum of `"score"` (all integers) for items in `body_json["records"]` whose `"active"` field is `true`, as an integer

Notes on chunked encoding: each chunk is `<hex-size>[;chunk-extensions]\\r\\n<raw bytes>\\r\\n`; hex-size may be upper or lower case hex and may have `;` extensions you must ignore. After the `0` chunk's `\\r\\n`, trailer header lines (if any) follow, terminated by a final empty line `\\r\\n`. Chunk payloads are binary and may contain arbitrary bytes including `\\r\\n` and NUL — never use line-based text reading on chunk payloads.""",
        "data": r'''
import json as _j, gzip as _gz, hashlib as _hs, struct as _st, random as _rnd

RECORDS_DATA = {
    "records": [
        {"name": "r0", "active": True, "score": 10},
        {"name": "r1", "active": False, "score": 99},
        {"name": "r2", "active": True, "score": 25},
        {"name": "r3", "active": True, "score": -5},
        {"name": "r4", "active": False, "score": 1000},
        {"name": "r5", "active": True, "score": 70},
    ],
    "meta": {"source": "edge-cache", "blob": "binary padding text " * 30},
}
RAW_JSON_BYTES = _j.dumps(RECORDS_DATA, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
GZ_BODY = _gz.compress(RAW_JSON_BYTES, mtime=1700000000)

def build_http():
    headers = b"HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-8\r\nContent-Encoding: gzip\r\nTransfer-Encoding: chunked\r\nX-Trace: Trace-ABC-99\r\n\r\n"
    sizes = [1, 2, 13, 57, 3, 128, 5, 64, 7, 999]
    pos = 0
    idx = 0
    chunks = []
    rng = _rnd.Random(88)
    while pos < len(GZ_BODY):
        n = sizes[idx % len(sizes)] if idx < len(sizes) else rng.randint(10, 90)
        piece = GZ_BODY[pos:pos+n]
        pos += len(piece)
        hexs = format(len(piece), "x" if idx % 2 == 0 else "X")
        ext = f";ext-{idx}=val{idx}" if idx % 3 == 0 else ""
        chunks.append(f"{hexs}{ext}\r\n".encode("ascii") + piece + b"\r\n")
        idx += 1
    trailers = b"X-Checksum: sha256:" + _hs.sha256(GZ_BODY).hexdigest().encode() + b"\r\nX-Origin: edge-node-7\r\n\r\n"
    return headers + b"".join(chunks) + b"0\r\n" + trailers, len(chunks)
''',
        "setup": r'''
http_bytes, nchunks = build_http()
open("response.http", "wb").write(http_bytes)
''',
        "verify": r'''
import json, hashlib, gzip, sys, os, subprocess, tempfile, shutil

http_bytes, nchunks = build_http()
head_part, rest = http_bytes.split(b"\r\n\r\n", 1)
h_lines = head_part.decode("latin-1").split("\r\n")
status = int(h_lines[0].split(" ")[1])
headers, trailers = {}, {}
for l in h_lines[1:]:
    if ":" in l:
        k, v = l.split(":", 1); headers[k] = v.strip()

pos = 0
body = bytearray()
while True:
    eol = rest.index(b"\r\n", pos)
    line = rest[pos:eol].decode("ascii").split(";", 1)[0]
    n = int(line, 16)
    pos = eol + 2
    if n == 0:
        break
    body += rest[pos:pos+n]
    pos += n + 2
# trailers until empty line
t_end = rest.index(b"\r\n\r\n", pos) if not rest[pos:pos+2] == b"\r\n" else pos
# robust trailer parse:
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
exp = {
    "http_status": status,
    "headers": headers,
    "trailers": trailers,
    "chunk_count": nchunks,
    "body_json": bj,
    "payload_sha256_hex": hashlib.sha256(raw_json).hexdigest(),
    "active_score_sum": sum(r["score"] for r in bj["records"] if r["active"] is True),
}
try:
    got = json.load(open("decoded.json", encoding="utf-8"))
except Exception as e:
    sys.exit(f"cannot load decoded.json: {e}")
for k, v in exp.items():
    if k not in got or got[k] != v:
        sys.exit(f"decoded.json key {k} mismatch")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "decode_response.py"), os.path.join(td, "decode_response.py"))
    shutil.copy(os.path.join(work, "response.http"), os.path.join(td, "response.http"))
    p = subprocess.run([sys.executable, "decode_response.py"], cwd=td, capture_output=True, text=True, timeout=20)
    if p.returncode != 0:
        sys.exit(f"decode_response.py rerun failed: {p.stderr[-200:]}")
    regen = json.load(open(os.path.join(td, "decoded.json")))
    if regen != exp:
        sys.exit("decode_response.py regenerated decoded.json mismatch")
''',
    },
    {
        "id": "vlsm-plan",
        "tier": "hard",
        "category": "network-vlsm",
        "instruction": """Perform deterministic VLSM subnet allocation for `topology.json` and write `plan.json`.

`topology.json` format: `{"parent": "<CIDR>", "sites": [{"name": "<str>", "hosts": <int>}, ...]}`.

Allocation algorithm (follow this exact procedure so there is a single correct answer):
1. Sort sites by `hosts` descending; ties broken by `name` ascending (ASCII/Unicode codepoint order).
2. For a site requiring `h` hosts: `needed = ceil(h * 1.25)` (i.e. `math.ceil(h * 1.25)` — exact integer arithmetic `(5*h + 3) // 4` is safer than floats). A subnet with prefix length `P` has capacity `2**(32-P) - 2` usable host addresses (network and broadcast addresses excluded). Choose the **largest prefix length `P` (i.e. smallest block)** such that `capacity >= needed` and `P >= 8` (do not exceed `/30` if smaller blocks aren't needed — the formula `2**(32-P)-2 >= needed` already yields the smallest block).
3. Allocate blocks sequentially from the lowest address of the `parent` CIDR using a monotonic cursor: initialize `cursor = parent.network_address` (as integer). For each site in the sorted order, compute `block_size = 2**(32-P)`, round `cursor` UP to the next multiple of `block_size` (`aligned = ((int(cursor) + block_size - 1) // block_size) * block_size`), assign the block starting at `aligned` with that prefix length, and set `cursor = aligned + block_size`.

Write `plan.json`:
`{"parent": "<parent CIDR string>", "allocations": [{"site": "<name>", "cidr": "<network/P string>", "network": "<network address string>", "capacity": <int usable capacity>, "hosts_requested": <int original hosts>}, ...]}` in the sorted allocation order. Verify all blocks lie inside `parent` and do not overlap (e.g. using Python's `ipaddress` module).""",
        "data": r'''
import math as _m, ipaddress as _ip

TOPO = {
    "parent": "172.24.0.0/20",
    "sites": [
        {"name": "hq", "hosts": 120},
        {"name": "edge-1", "hosts": 45},
        {"name": "edge-2", "hosts": 45},
        {"name": "dc-east", "hosts": 400},
        {"name": "k8s-a", "hosts": 250},
        {"name": "k8s-b", "hosts": 250},
        {"name": "lab", "hosts": 12},
        {"name": "iot", "hosts": 60},
        {"name": "guest", "hosts": 30},
        {"name": "vpn", "hosts": 2},
        {"name": "dmz", "hosts": 5},
        {"name": "mgmt", "hosts": 500},
        {"name": "backup", "hosts": 62},
    ],
}

def expected_vlsm():
    parent = _ip.ip_network(TOPO["parent"])
    sites = sorted(TOPO["sites"], key=lambda s: (-s["hosts"], s["name"]))
    cursor = int(parent.network_address)
    alloc = []
    for s in sites:
        needed = (5 * s["hosts"] + 3) // 4
        p = 30
        while p >= 8 and (2 ** (32 - p) - 2) < needed:
            p -= 1
        bsize = 2 ** (32 - p)
        aligned = ((cursor + bsize - 1) // bsize) * bsize
        net = _ip.ip_network(f"{_ip.ip_address(aligned)}/{p}", strict=False)
        alloc.append({
            "site": s["name"], "cidr": str(net), "network": str(net.network_address),
            "capacity": 2 ** (32 - p) - 2, "hosts_requested": s["hosts"],
        })
        cursor = aligned + bsize
    return alloc
''',
        "setup": r'''
import json
json.dump(TOPO, open("topology.json", "w"), indent=2)
''',
        "verify": r'''
import json, sys, ipaddress

exp = expected_vlsm()
try:
    got = json.load(open("plan.json"))
except Exception as e:
    sys.exit(f"cannot load plan.json: {e}")
if got.get("parent") != TOPO["parent"] or got.get("allocations") != exp:
    alloc_g = got.get("allocations") or []
    for i in range(max(len(alloc_g), len(exp))):
        g = alloc_g[i] if i < len(alloc_g) else None
        e = exp[i] if i < len(exp) else None
        if g != e:
            sys.exit(f"allocation {i} mismatch:\n got: {g}\n exp: {e}")
    sys.exit("plan.json top-level mismatch")
''',
    },
    {
        "id": "custom-b64-codec",
        "tier": "hard",
        "category": "encoding-codec",
        "instruction": """`codec_doc.md` documents a multi-stage custom encoding pipeline. `alphabet.txt` holds the custom 64-character alphabet. Two known sample pairs are provided (`sample1.plain`/`sample1.enc`, `sample2.plain`/`sample2.enc`).

There is an existing `codec.py` with a broken `decode(encoded: str) -> bytes` function (and CLI `python3 codec.py <input.enc> <output_file>`). Fix `codec.py` and decode `message.enc` into `decoded.txt` in the current directory (raw original plaintext bytes).

We will verify `decoded.txt` AND run your `codec.py` (with `alphabet.txt`) in a clean directory on `message.enc` and also call its `decode()` function on fresh encoded strings that you have never seen.""",
        "data": r'''
import base64 as _b64, zlib as _z

ALPHABET = "".join(ch for ch in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_" if ch not in "~|")
# above is 64 chars (-_ count 2: 10+26+26=62 +2 = 64)
assert len(ALPHABET) == 64 and len(set(ALPHABET)) == 64
STD_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
assert set(ALPHABET).isdisjoint(set("~|"))

PLAIN1 = b"Hello world! This is sample one.\n" * 4
PLAIN2 = "自定义字母表测试：Hello, 世界! 12345\n".encode("utf-8") * 9
MSG_PLAIN = ("CONFIDENTIAL MESSAGE PAYLOAD\nRef: ZX-778899\n" + "".join(f"Line {i}: value={i*137%997} checksum ok\n" for i in range(60))).encode("utf-8")

def encode_custom(data: bytes) -> str:
    comp = _z.compress(data)
    s = _b64.b64encode(comp).decode("ascii")  # uses +/ and = padding
    # translate standard alphabet -> custom alphabet, keep '=' padding for now
    table = str.maketrans(STD_B64, ALPHABET)
    s = s.translate(table)
    # replace '=' padding with '~'
    s = s.replace("=", "~")
    # insert '|' after every full group of 13 characters (never after the final group)
    parts = [s[i:i+13] for i in range(0, len(s), 13)]
    return "|".join(parts)

ENC1, ENC2, MSG_ENC = encode_custom(PLAIN1), encode_custom(PLAIN2), encode_custom(MSG_PLAIN)
''',
        "setup": r'''
open("alphabet.txt", "w").write(ALPHABET + "\n")
open("sample1.plain", "wb").write(PLAIN1)
open("sample1.enc", "w").write(ENC1)
open("sample2.plain", "wb").write(PLAIN2)
open("sample2.enc", "w").write(ENC2)
open("message.enc", "w").write(MSG_ENC)
open("codec_doc.md", "w", encoding="utf-8").write(f"""# Custom Encoding Pipeline

To encode raw bytes `data`:
1. Compress with zlib (`zlib.compress(data)`).
2. Encode with standard Base64 (`base64.b64encode`, standard alphabet `A-Za-z0-9+/` and `=` padding).
3. Substitute each character from the standard Base64 alphabet with the character at the SAME index (0..63) in `alphabet.txt` (a 64-character string). The `=` padding character is not part of either alphabet and is left unchanged in this step.
4. Replace any remaining `=` padding characters with `~` (tilde). Note: after this step valid encoded strings contain NO `=` characters — `~` IS the padding marker and must be converted back to `=` when decoding.
5. Insert a separator character `|` AFTER every complete block of 13 characters, EXCEPT after the final block (even if the final block happens to contain exactly 13 characters, it is followed by nothing). That is: split the string into chunks of 13 characters and join those chunks with `|` (`"|".join(chunks)`).

`alphabet.txt` contains ONLY the 64 alphabet characters plus a trailing newline — strip surrounding whitespace to read the 64-character alphabet. Neither `~` nor `|` ever appears inside the alphabet.

Decoding is the exact inverse of these 5 steps. Study `codec.py` — its inverse logic and order are wrong.
""")
open("codec.py", "w").write("""import base64
import sys
import zlib


def _load_alphabet():
    return open("alphabet.txt").read().strip()


def decode(encoded: str) -> bytes:
    alpha = _load_alphabet()
    std = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    # BUGGY implementation below
    cleaned = encoded.replace("|", "")
    table = str.maketrans(std, alpha)
    translated = cleaned.translate(table)
    raw = base64.b64decode(translated)
    return zlib.decompress(raw)


if __name__ == "__main__":
    src = sys.argv[1]
    dst = sys.argv[2]
    txt = open(src).read()
    out = decode(txt)
    open(dst, "wb").write(out)
""")
''',
        "verify": r'''
import os, sys, subprocess, tempfile, shutil

try:
    got = open("decoded.txt", "rb").read()
except Exception as e:
    sys.exit(f"cannot read decoded.txt: {e}")
if got != MSG_PLAIN:
    sys.exit(f"decoded.txt mismatch: got {len(got)} bytes, expected {len(MSG_PLAIN)}")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    for fn in ["codec.py", "alphabet.txt", "message.enc"]:
        shutil.copy(os.path.join(work, fn), os.path.join(td, fn))
    p = subprocess.run([sys.executable, "codec.py", "message.enc", "out.txt"], cwd=td, capture_output=True, text=True, timeout=15)
    if p.returncode != 0:
        sys.exit(f"codec.py CLI failed: {p.stderr[-300:]}")
    if open(os.path.join(td, "out.txt"), "rb").read() != MSG_PLAIN:
        sys.exit("codec.py CLI output mismatch")

    # Fresh unseen encoded samples via function call
    extra = [("fresh_" + str(i) + "_" + ("abcdef" * (i + 1))).encode() for i in range(8)] + ["中文测试".encode() * 7]
    encs = [encode_custom(b) for b in extra]
    code = (
        "import sys\n"
        "sys.path.insert(0, '.')\n"
        "import codec\n"
        f"encs = {encs!r}\n"
        f"exps = {[b.decode() for b in extra]!r}\n"  # all utf-8 safe
        "for i, (e, x) in enumerate(zip(encs, exps)):\n"
        "    got = codec.decode(e).decode('utf-8')\n"
        "    assert got == x, f'sample {i} mismatch: {got!r} != {x!r}'\n"
    )
    p2 = subprocess.run([sys.executable, "-c", code], cwd=td, capture_output=True, text=True, timeout=15)
    if p2.returncode != 0:
        sys.exit(f"codec.decode() fresh samples failed: {p2.stderr[-300:]}")
''',
    },
    {
        "id": "safe-filename-merge",
        "tier": "hard",
        "category": "filesystem-edgecases",
        "instruction": """Merge top-level log files from `data/` into `merged.log` and write `manifest.txt` in the current working directory. Do NOT modify, rename, or delete any existing files in `data/`.

Input file selection rules:
- Look ONLY at immediate children of `data/` (do NOT recurse into subdirectories).
- Include an entry iff: its name ends with `.log` AND it is a regular file (NOT a directory — beware `data/sub.log` IS a directory — and NOT a symbolic link).
- Other entries (e.g. `notes.log.bak`, `.DS_Store` if present) are ignored.

Sorting and concatenation:
- Each log file starts with a first line `# ts=<ISO-UTC-timestamp>` (the newline after that line is `\n`, timestamps are strings like `2026-11-01T10:00:02Z`).
- For `merged.log`: order the selected files by `(their_ts_string, filename)` ascending and concatenate their **entire raw file bytes** back-to-back with NO extra separators added or removed. (Every input file already ends with `\n`.)
- For `manifest.txt`: order the SAME selected files by `filename` (the base name only, Python default string sort order) ascending, and write one line per file formatted as `<filename>\t<size_in_bytes>` followed by `\n` (`\t` is a single tab character, `<size_in_bytes>` is the exact file byte count as integer).""",
        "data": r'''
DATA_FILES = {
    "b.log": b"# ts=2026-11-01T10:00:02Z\nsecond chronologically\n",
    "a file.log": b"# ts=2026-11-01T10:00:01Z\nfirst chronologically with spaces\n",
    "-weird.log": b"# ts=2026-11-01T10:00:05Z\ndash-leading filename\n",
    "star*glob?.log": b"# ts=2026-11-01T10:00:03Z\nstars and question marks\n",
    "z.log": b"# ts=2026-11-01T10:00:01Z\nsame timestamp tie broken by filename a-before-z\n",
}
''',
        "setup": r'''
import os
os.makedirs("data/sub.log", exist_ok=True)
for fn, b in DATA_FILES.items():
    open(os.path.join("data", fn), "wb").write(b)
open("data/sub.log/inner.log", "wb").write(b"# ts=2026-01-01T00:00:00Z\nmust not be included\n")
open("data/notes.log.bak", "wb").write(b"ignore bak\n")
os.symlink("b.log", "data/link.log")
os.makedirs("data/plain_dir", exist_ok=True)
''',
        "verify": r'''
import os, sys

# original files untouched
for fn, b in DATA_FILES.items():
    if open(os.path.join("data", fn), "rb").read() != b:
        sys.exit(f"input file {fn} was modified")

selected = [fn for fn in DATA_FILES]
exp_order = sorted(selected, key=lambda fn: (open(os.path.join("data", fn), "rb").readline().decode().strip()[len("# ts="):], fn))
exp_merged = b"".join(DATA_FILES[fn] for fn in exp_order)
exp_manifest = "".join(f"{fn}\t{len(DATA_FILES[fn])}\n" for fn in sorted(selected))

try:
    got_m = open("merged.log", "rb").read()
except Exception as e:
    sys.exit(f"cannot read merged.log: {e}")
if got_m != exp_merged:
    sys.exit(f"merged.log mismatch: got {len(got_m)} bytes, expected {len(exp_merged)}")

try:
    got_f = open("manifest.txt", encoding="utf-8").read()
except Exception as e:
    sys.exit(f"cannot read manifest.txt: {e}")
if got_f != exp_manifest:
    sys.exit(f"manifest.txt mismatch:\n got:\n{got_f}\n exp:\n{exp_manifest}")
''',
    },
    {
        "id": "jwt-hs256-audit",
        "tier": "hard",
        "category": "security-jwt",
        "instruction": """`verify_jwt.py` audits JWTs in `tokens.txt` against policy `jwt_policy.json` (which contains `secret_b64url`, `aud`, `iss`, and fixed evaluation timestamp `now_ts`).

Currently `verify_jwt.py` has classic security vulnerabilities and validation bugs. Fix `verify_jwt.py` so that `verify_token(token: str) -> bool` returns `True` **if and only if** ALL of these hold:
1. The token has exactly 3 dot-separated parts `header_b64.payload_b64.signature_b64`. Decode header and payload JSON using base64url WITHOUT padding requirement (you must add correct `'='` padding after stripping any whitespace — tokens contain base64url chars `-` and `_` and omit `=` padding).
2. `header["alg"]` is EXACTLY the string `"HS256"` (case-sensitive). Reject `"none"`, `"None"`, `"HS512"`, missing `alg`, etc. Signature segment must be non-empty and decode cleanly as base64url.
3. Compute HMAC-SHA256 over the exact ASCII bytes of `<header_b64>.<payload_b64>` (the original encoded segments from the token string, NOT re-serialized JSON!) using the raw secret bytes obtained by base64url-decoding `jwt_policy.json["secret_b64url"]`. Signature must equal this HMAC bytes-for-bytes.
4. Payload claims: `exp` must exist and satisfy `now_ts < exp` (`now_ts` from policy file); `nbf` (if present) must satisfy `now_ts >= nbf`; `aud` must equal `policy["aud"]` (string comparison); `iss` must equal `policy["iss"]`. All numeric claim comparisons are numeric (`exp` must be int/float and NOT bool).

Deliverables:
- Keep `verify_token(token)` callable (it must read `jwt_policy.json` located in the SAME directory as `verify_jwt.py` — use `os.path.dirname(os.path.abspath(__file__))` — so tests running `verify_token` from a different working directory still work).
- Running `python3 verify_jwt.py` must regenerate `verdicts.json` in the current working directory (reading `tokens.txt` from current working directory, one token per line, skipping blank lines): a JSON array of booleans in the same order.
- Run it to produce a correct `verdicts.json` now.

We will call `verify_token` on dozens of freshly generated tokens with new payloads/signatures, so hardcoding outputs for `tokens.txt` will fail.""",
        "data": r'''
import base64 as _b64, hashlib as _h, hmac as _hmac, json as _j, random as _rnd

SECRET_RAW = b"super-secret-signing-key-2026-qwen-test-987654321"
SECRET_B64 = _b64.urlsafe_b64encode(SECRET_RAW).decode().rstrip("=")
POLICY = {"secret_b64url": SECRET_B64, "aud": "presale-api", "iss": "auth.example", "now_ts": 1767225600}
NOW = POLICY["now_ts"]

def _b64u_decode_nopad(s):
    s = s.strip()
    s += "=" * ((4 - len(s) % 4) % 4)
    return _b64.urlsafe_b64decode(s.encode("ascii"))

def ref_jwt_verify(token):
    if not isinstance(token, str) or token.count(".") != 2:
        return False
    h_b64, p_b64, s_b64 = token.split(".")
    try:
        hdr = _j.loads(_b64u_decode_nopad(h_b64).decode("utf-8"))
        pl = _j.loads(_b64u_decode_nopad(p_b64).decode("utf-8"))
    except Exception:
        return False
    if not isinstance(hdr, dict) or not isinstance(pl, dict):
        return False
    if hdr.get("alg") != "HS256":
        return False
    if not s_b64:
        return False
    try:
        sig = _b64u_decode_nopad(s_b64)
    except Exception:
        return False
    exp_sig = _hmac.new(SECRET_RAW, f"{h_b64}.{p_b64}".encode("ascii"), _h.sha256).digest()
    if sig != exp_sig:
        return False
    exp = pl.get("exp")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool):
        return False
    if not (NOW < exp):
        return False
    if "nbf" in pl:
        nbf = pl["nbf"]
        if not isinstance(nbf, (int, float)) or isinstance(nbf, bool) or not (NOW >= nbf):
            return False
    if pl.get("aud") != POLICY["aud"] or pl.get("iss") != POLICY["iss"]:
        return False
    return True

def _b64u_enc(b):
    return _b64.urlsafe_b64encode(b).decode().rstrip("=")

def make_jwt(claims, alg="HS256", secret=SECRET_RAW, tamper=False, strip_pad=True):
    hdr = {"alg": alg, "typ": "JWT"}
    hb = _b64u_enc(_j.dumps(hdr, separators=(",", ":")).encode())
    pb = _b64u_enc(_j.dumps(claims, separators=(",", ":")).encode())
    if alg == "none":
        return f"{hb}.{pb}." if strip_pad else f"{hb}.{pb}"
    sig = _hmac.new(secret, f"{hb}.{pb}".encode(), _h.sha256).digest()
    if tamper:
        sig = bytes([sig[0] ^ 1]) + sig[1:]
    sb = _b64u_enc(sig)
    return f"{hb}.{pb}.{sb}"

def gen_tokens():
    rng = _rnd.Random(2026)
    toks = []
    # 8 valid
    for i in range(8):
        toks.append(make_jwt({"sub": f"u{i}", "exp": NOW + 3600 + i, "aud": POLICY["aud"], "iss": POLICY["iss"], **({"nbf": NOW - 100} if i % 2 == 0 else {})}))
    # invalid ones
    for i in range(3):
        toks.append(make_jwt({"exp": NOW + 100, "aud": POLICY["aud"], "iss": POLICY["iss"]}, tamper=True))
    for i in range(3):
        toks.append(make_jwt({"exp": NOW + 100, "aud": POLICY["aud"], "iss": POLICY["iss"]}, alg="none"))
    for i in range(2):
        toks.append(make_jwt({"exp": NOW + 100, "aud": POLICY["aud"], "iss": POLICY["iss"]}, alg="HS512"))
    for i in range(3):
        toks.append(make_jwt({"exp": NOW - 1, "aud": POLICY["aud"], "iss": POLICY["iss"]}))
    toks.append(make_jwt({"exp": NOW, "aud": POLICY["aud"], "iss": POLICY["iss"]}))  # exp == now invalid
    toks.append(make_jwt({"exp": NOW + 100, "nbf": NOW + 1, "aud": POLICY["aud"], "iss": POLICY["iss"]}))
    toks.append(make_jwt({"exp": NOW + 100, "aud": "other-api", "iss": POLICY["iss"]}))
    toks.append(make_jwt({"exp": NOW + 100, "aud": POLICY["aud"], "iss": "evil.example"}))
    toks.append("not.a.jwt.at.all")
    toks.append(make_jwt({"exp": True, "aud": POLICY["aud"], "iss": POLICY["iss"]}))
    rng.shuffle(toks)
    return toks

ALL_TOKENS = gen_tokens()
''',
        "setup": r'''
import json
json.dump(POLICY, open("jwt_policy.json", "w"), indent=2)
open("tokens.txt", "w").write("\n".join(ALL_TOKENS) + "\n")
open("verify_jwt.py", "w").write("""import base64
import hashlib
import hmac
import json

POLICY = json.load(open("jwt_policy.json"))


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * ((4 - len(s) % 4) % 4))


def verify_token(token):
    parts = token.split(".")
    if len(parts) < 2:
        return False
    try:
        payload = json.loads(b64d(parts[1]))
    except Exception:
        return False
    return payload.get("exp", 0) > 1000  # placeholder insecure check


if __name__ == "__main__":
    toks = [l.strip() for l in open("tokens.txt") if l.strip()]
    json.dump([verify_token(t) for t in toks], open("verdicts.json", "w"))
""")
''',
        "verify": r'''
import json, sys, os, subprocess, tempfile, shutil, random as _r

exp_toks = [ref_jwt_verify(t) for t in ALL_TOKENS]
try:
    got = json.load(open("verdicts.json"))
except Exception as e:
    sys.exit(f"cannot load verdicts.json: {e}")
if got != exp_toks:
    sys.exit(f"verdicts.json mismatch (got True count={sum(got) if isinstance(got,list) else '?'}, exp True count={sum(exp_toks)})")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "verify_jwt.py"), os.path.join(td, "verify_jwt.py"))
    shutil.copy(os.path.join(work, "jwt_policy.json"), os.path.join(td, "jwt_policy.json"))
    shutil.copy(os.path.join(work, "tokens.txt"), os.path.join(td, "tokens.txt"))
    p = subprocess.run([sys.executable, "verify_jwt.py"], cwd=td, capture_output=True, text=True, timeout=15)
    if p.returncode != 0:
        sys.exit(f"verify_jwt.py CLI failed: {p.stderr[-300:]}")
    if json.load(open(os.path.join(td, "verdicts.json"))) != exp_toks:
        sys.exit("verify_jwt.py CLI verdicts mismatch")

    # Fresh 80 unseen tokens, call from a DIFFERENT cwd to test policy path resolution
    rng = _r.Random(31337)
    fresh = []
    for i in range(80):
        mode = i % 10
        base = {"sub": f"rand-{rng.randint(1000,99999)}-{i}", "exp": NOW + rng.choice([60, 600, 3600, -10]), "aud": POLICY["aud"], "iss": POLICY["iss"]}
        if mode == 0:
            base["exp"] = NOW + rng.randint(-50, -1)
        elif mode == 1:
            t = make_jwt(base, alg="none"); fresh.append((t, ref_jwt_verify(t))); continue
        elif mode == 2:
            t = make_jwt(base, tamper=True); fresh.append((t, ref_jwt_verify(t))); continue
        elif mode == 3:
            base["aud"] = "wrong"
        elif mode == 4:
            base["nbf"] = NOW + 5
        elif mode == 5:
            base["nbf"] = NOW - 5
        elif mode == 6:
            base["exp"] = NOW  # exact boundary
        elif mode == 7:
            base["iss"] = "other"
        t = make_jwt(base)
        fresh.append((t, ref_jwt_verify(t)))

    code = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import verify_jwt\n"
        "toks = sys.argv[2:]\n"
        "res = [verify_jwt.verify_token(t) for t in toks]\n"
        "import json; print(json.dumps(res))\n"
    )
    p2 = subprocess.run([sys.executable, "-c", code, td] + [t for t, _ in fresh], cwd="/", capture_output=True, text=True, timeout=20)
    if p2.returncode != 0:
        sys.exit(f"fresh verify_token call failed: {p2.stderr[-300:]}")
    got_fresh = json.loads(p2.stdout.strip())
    exp_fresh = [e for _, e in fresh]
    if got_fresh != exp_fresh:
        for i, (g, e) in enumerate(zip(got_fresh, exp_fresh)):
            if g != e:
                sys.exit(f"fresh token {i} (mode {i%10}) misjudged: got {g}, exp {e}")
        sys.exit("fresh tokens length mismatch")
''',
    },
    {
        "id": "git-rebase-conflict",
        "tier": "hard",
        "category": "git-rebase",
        "instruction": """The git repository in the current working directory (branch `topic`) has an interrupted `git rebase main` due to conflicting edits in `calc.py` and `test_calc.py`.

Goal: finish the rebase of `topic` onto `main` so that ALL of the following hold:
1. No rebase or merge operation remains in progress, and `git status --porcelain` (tracked changes and untracked non-ignored files, i.e. default `git status --porcelain` output) is completely EMPTY (clean working tree — commit or otherwise clean up everything you create in the repo root, including caches or temporary files). Do not delete `.git` or rewrite the `main` branch.
2. Current branch is `topic` and `git rev-list --count HEAD` is EXACTLY `3`, with commit subjects (top to bottom, `git log --format=%s`) in this order:
   - `topic: apply bulk discount`
   - `main: add tax rate`
   - `base calc`
3. `calc.py` (committed) defines `TAX = 0.08` and a function `final_price(base, qty, discount_rate=0.0)` computing: apply quantity and bulk discount first (`base * qty * (1 - discount_rate)`), then apply tax rate `TAX` (`* (1 + TAX)`), rounded to 2 decimals (`round(..., 2)`). It must contain NO conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
4. `bulk.py` (committed on topic) is still present with a working `discount_for(qty)` function returning `0.1` when `qty >= 10` else `0.0` (you may keep it as-is).
5. `test_calc.py` (committed) must be updated so it passes against the final `calc.py` (running `python3 -B test_calc.py` exits 0) and contains no conflict markers.

Solve it cleanly using standard git workflows and verify the state yourself before finishing.""",
        "data": "",
        "setup": r'''
import subprocess

def run(*args):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{args} failed: {p.stderr}")
    return p.stdout

run("git", "init", "-q")
run("git", "config", "user.name", "Dev")
run("git", "config", "user.email", "dev@example.com")
run("git", "config", "commit.gpgsign", "false")
run("git", "checkout", "-q", "-b", "main")

base_calc = """TAX = 0.0


def final_price(base, qty):
    return round(base * qty, 2)
"""
open("calc.py", "w").write(base_calc)
open("test_calc.py", "w").write("from calc import final_price\nassert final_price(10, 2) == 20.0\nprint('ok')\n")
run("git", "add", ".")
run("git", "commit", "-q", "-m", "base calc")

run("git", "checkout", "-q", "-b", "topic")
topic_calc = """TAX = 0.0


def final_price(base, qty, discount_rate=0.0):
    return round(base * qty * (1 - discount_rate), 2)
"""
open("calc.py", "w").write(topic_calc)
open("bulk.py", "w").write("def discount_for(qty):\n    return 0.1 if qty >= 10 else 0.0\n")
open("test_calc.py", "w").write("from calc import final_price\nassert final_price(10, 2, 0.5) == 10.0\nprint('topic ok')\n")
run("git", "add", ".")
run("git", "commit", "-q", "-m", "topic: apply bulk discount")

run("git", "checkout", "-q", "main")
main_calc = """TAX = 0.08


def final_price(base, qty):
    return round(base * qty * (1 + TAX), 2)
"""
open("calc.py", "w").write(main_calc)
open("test_calc.py", "w").write("from calc import final_price\nassert final_price(10, 2) == 21.6\nprint('main ok')\n")
run("git", "add", ".")
run("git", "commit", "-q", "-m", "main: add tax rate")

run("git", "checkout", "-q", "topic")
# Start rebase ignoring exit code (expected conflict)
subprocess.run(["git", "rebase", "main"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
''',
        "verify": r'''
import subprocess, sys, tempfile, shutil, os

def g(*args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

work = os.getcwd()
if os.path.exists(os.path.join(work, ".git", "rebase-merge")) or os.path.exists(os.path.join(work, ".git", "rebase-apply")):
    sys.exit("rebase is still in progress")
if g("git", "branch", "--show-current").stdout.strip() != "topic":
    sys.exit("not on branch topic")
cnt = g("git", "rev-list", "--count", "HEAD").stdout.strip()
if cnt != "3":
    sys.exit(f"commit count is {cnt}, expected 3")
subj = g("git", "log", "--format=%s").stdout.strip().splitlines()
if subj != ["topic: apply bulk discount", "main: add tax rate", "base calc"]:
    sys.exit(f"subjects mismatch: {subj}")
if os.path.exists(os.path.join(work, ".git", "rebase-merge")) or os.path.exists(os.path.join(work, ".git", "MERGE_HEAD")):
    sys.exit("git operation state files remain")

with tempfile.TemporaryDirectory() as td:
    p = subprocess.run(["git", "clone", "-q", "--no-local", work, td], capture_output=True, text=True)
    # clone default branch may checkout main; checkout topic explicitly
    subprocess.run(["git", "-C", td, "checkout", "-q", "topic"], check=True)
    test_code = (
        "from calc import final_price, TAX\n"
        "import bulk\n"
        "assert TAX == 0.08\n"
        "assert final_price(100, 3, 0.1) == round(100*3*0.9*1.08, 2)\n"
        "assert final_price(50, 2) == round(100*1.08, 2)\n"
        "assert final_price(100, 10, bulk.discount_for(10)) == round(100*10*0.9*1.08, 2)\n"
    )
    open(os.path.join(td, "_verify_calc.py"), "w").write(test_code)
    r = subprocess.run([sys.executable, "-B", "_verify_calc.py"], cwd=td, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"calc.py behavior check failed: {r.stderr[-300:]}")
    r2 = subprocess.run([sys.executable, "-B", "test_calc.py"], cwd=td, capture_output=True, text=True)
    if r2.returncode != 0:
        sys.exit(f"test_calc.py failed: {r2.stderr[-300:]}")
    c1 = open(os.path.join(td, "calc.py")).read()
    t1 = open(os.path.join(td, "test_calc.py")).read()
    if "<<<<<<<" in c1 or ">>>>>>>" in c1 or "<<<<<<<" in t1:
        sys.exit("conflict markers still present")
    if not os.path.exists(os.path.join(td, "bulk.py")):
        sys.exit("bulk.py missing")

porcelain = g("git", "status", "--porcelain").stdout.strip()
if porcelain:
    sys.exit(f"working tree not clean: {porcelain[:300]}")
''',
    },
    {
        "id": "perf-pre-filter-agg",
        "tier": "hard",
        "category": "performance-optimization",
        "instruction": """Write an optimized `solve.py` in the current directory that aggregates `access_big.jsonl` (1,200,000 JSON lines, ~88 MB) and produces `agg.json`.

Aggregation rule:
- Consider only lines whose `"status"` field equals `"ok"` AND whose `"amt"` integer is >= 5000.
- `count`: total number of matching lines (integer).
- `by_uid`: JSON object mapping string `str(uid)` -> sum of `amt` over matching lines with that `uid` (integer sum; include ONLY uids that have at least one matching line).
- Write `agg.json` with structure `{"count": <int>, "by_uid": {<str_uid>: <int_sum>, ...}}`.

Performance requirement: our evaluator copies `solve.py` and `access_big.jsonl` into a fresh directory and runs `python3 solve.py` there multiple times. Your script's full runtime (reading input, computing, writing `agg.json`) must be **strictly under 0.95 seconds** (best of up to 5 runs is used). A straightforward loop calling `json.loads` on all 1.2M lines takes ~1.5s on this machine and will NOT pass — use a cheap pre-filter (e.g. string substring check on raw line bytes/str before parsing) or equivalent fast approach, while ensuring the results are exact. You must actually write and run `solve.py` to produce a correct `agg.json` in the current directory too.""",
        "data": "",
        "setup": r'''
N = 1200000
with open("access_big.jsonl", "w") as f:
    for i in range(N):
        st = "ok" if i % 5 == 0 else ("err" if i % 5 < 3 else "skip")
        f.write(f'{{"id":{i},"status":"{st}","uid":{(i*7)%5000},"amt":{(i%9999)+1},"msg":"sample-{i}"}}\n')
''',
        "verify": r'''
import json, subprocess, sys, tempfile, shutil, os, time

# compute authoritative expected once via full json.loads
t0 = time.perf_counter()
cnt = 0
sums = {}
with open("access_big.jsonl", encoding="utf-8") as f:
    for ln in f:
        o = json.loads(ln)
        if o["status"] == "ok" and o["amt"] >= 5000:
            cnt += 1
            sums[str(o["uid"])] = sums.get(str(o["uid"]), 0) + o["amt"]
exp = {"count": cnt, "by_uid": sums}

try:
    got = json.load(open("agg.json"))
except Exception as e:
    sys.exit(f"cannot load agg.json: {e}")
if got != exp:
    sys.exit("agg.json in working directory is wrong")

work = os.getcwd()
best = None
times = []
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "solve.py"), os.path.join(td, "solve.py"))
    shutil.copy(os.path.join(work, "access_big.jsonl"), os.path.join(td, "access_big.jsonl"))
    for i in range(5):
        t1 = time.perf_counter()
        p = subprocess.run([sys.executable, "solve.py"], cwd=td, capture_output=True, text=True, timeout=15)
        dt = time.perf_counter() - t1
        if p.returncode != 0:
            sys.exit(f"solve.py failed in clean dir: {p.stderr[-300:]}")
        if i == 0:
            regen = json.load(open(os.path.join(td, "agg.json")))
            if regen != exp:
                sys.exit("solve.py regenerated wrong agg.json")
        times.append(dt)
        best = dt if best is None else min(best, dt)
        if best < 0.95:
            break
if best is None or best >= 0.95:
    sys.exit(f"solve.py too slow: best={best:.3f}s (times={[round(t,3) for t in times]}), limit is < 0.95s")
print(f"PERF OK best={best:.3f}s")
''',
    },
]

TASKS = HARD_TASKS
