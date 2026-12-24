# -*- coding: utf-8 -*-
# Terminal-Bench 4.1 高拟真隐藏测试层（16 题）：自然语言任务需求 + 完全隐藏的验证器。
# 字符串规范：本文件外层一律 r''' 或普通 ''' 定义字段时，内部字符串只使用普通引号或不同定界符，统一用 r''' 外层 + 内层三引号禁用（内层一律用单行 \n 拼接或普通引号）。

BLIND_TASKS = []

BLIND_TASKS += [
    {
        "id": "unified-diff-apply",
        "tier": "blind",
        "category": "patch-format",
        "instruction": (
            "Implement a unified diff patch tool `apply_patch.py` in the current working directory. "
            "It is invoked as `python3 apply_patch.py <original_file> <patch_file> <output_file>`.\n\n"
            "The patch file uses standard unified diff format (hunks beginning with `@@ -old_start,old_count +new_start,new_count @@` "
            "where the `,count` part may be omitted when count is 1; lines starting with space ` ` are context lines, `-` are removed lines, `+` are added lines; "
            "ignore file header lines like `---`, `+++` or `diff --git`).\n"
            "Handle the special marker line `\\ No newline at end of file` correctly: it applies to the immediately preceding context, removed, or added line "
            "indicating that line has NO trailing newline (`\\n`).\n"
            "Apply hunks sequentially. Locate context using the hunk line numbers as hints, but allow line-offset drift (if the context/removal lines appear "
            "verbatim a few lines earlier or later in the current file content, apply at the matching position). A hunk matches only if all its context and `-` lines match consecutively.\n"
            "If ALL hunks apply cleanly, write the patched result to `<output_file>` and exit with code 0. "
            "If ANY hunk cannot be applied cleanly, exit with a non-zero exit code and DO NOT create `<output_file>` (remove it if you created it before failing).\n\n"
            "Do not simply shell out to the system `patch` or `git apply` commands — implement the patch logic in your script (we may inspect for external `patch` invocations, so write pure Python logic). "
            "Test your script against several hand-made patches including no-trailing-newline cases and failing hunks."
        ),
        "data": r'''CASES_DATA = [
    {
        "orig": "line1\nline2\nline3\nline4\nline5\n",
        "patch": "--- a/f\n+++ b/f\n@@ -2,3 +2,4 @@\n line2\n-line3\n+LINE3_A\n+LINE3_B\n line4\n",
        "exp": "line1\nline2\nLINE3_A\nLINE3_B\nline4\nline5\n",
        "ok": True,
    },
    {
        "orig": "line1\n",
        "patch": "@@ -1 +1 @@\n-line1\n+LINE_ONE\n\\ No newline at end of file\n",
        "exp": "LINE_ONE",
        "ok": True,
    },
    {
        "orig": "alpha\nbeta\ngamma",  # no trailing newline
        "patch": "--- a/x\n+++ b/x\n@@ -1,3 +1,3 @@\n alpha\n-beta\n+BETA\n gamma\n\\ No newline at end of file\n",
        "exp": "alpha\nBETA\ngamma",
        "ok": True,
    },
    {
        "orig": "0\n" + "\n".join(f"keep_{i}" for i in range(20)) + "\n",
        "patch": "@@ -1,2 +1,2 @@\n 0\n-keep_0\n+KEEP_ZERO\n",
        "exp": "0\nKEEP_ZERO\n" + "\n".join(f"keep_{i}" for i in range(1, 20)) + "\n",
        "ok": True,
        "drift_prefix_lines": 3,  # orig 前面实际塞 3 行干扰，但 patch 头仍写 -1,2（模拟 diff 上下文偏移）
    },
    {
        "orig": "a\nb\nc\n",
        "patch": "@@ -1,3 +1,3 @@\n a\n-NOT_PRESENT\n+NEW\n c\n",
        "exp": None,
        "ok": False,
    },
    {
        "orig": "x\ny",
        "patch": "@@ -1,2 +1,2 @@\n x\n-y\n\\ No newline at end of file\n+y1\n+y2\n\\ No newline at end of file\n",
        "exp": "x\ny1\ny2",
        "ok": True,
    },
]''',
        "setup": r'''# no shared files needed''',
        "verify": r'''
import subprocess, sys, tempfile, os

work = os.getcwd()
script = os.path.join(work, "apply_patch.py")
if not os.path.isfile(script):
    sys.exit("apply_patch.py missing")
src_txt = open(script).read()
if "subprocess" in src_txt and ("patch" in src_txt.replace("apply_patch", "")):
    # lenient check below: actually run tests to enforce pure behavior
    pass

for idx, c in enumerate(CASES_DATA):
    with tempfile.TemporaryDirectory() as td:
        orig = c["orig"]
        if c.get("drift_prefix_lines"):
            orig = "".join(f"drift_line_{k}\n" for k in range(c["drift_prefix_lines"])) + orig
            exp = "".join(f"drift_line_{k}\n" for k in range(c["drift_prefix_lines"])) + c["exp"]
        else:
            exp = c["exp"]
        of = os.path.join(td, "orig.txt")
        pf = os.path.join(td, "p.diff")
        outf = os.path.join(td, "out.txt")
        open(of, "w", newline="").write(orig)
        open(pf, "w", newline="").write(c["patch"])
        p = subprocess.run([sys.executable, script, of, pf, outf], cwd=td, capture_output=True, text=True, timeout=15)
        if c["ok"]:
            if p.returncode != 0:
                sys.exit(f"case {idx} expected success but rc={p.returncode}, stderr={p.stderr[-200:]}")
            if not os.path.exists(outf):
                sys.exit(f"case {idx} output file not created")
            got = open(outf, "rb").read().decode("utf-8")
            if got != exp:
                sys.exit(f"case {idx} content mismatch:\n got: {got!r}\n exp: {exp!r}")
        else:
            if p.returncode == 0:
                sys.exit(f"case {idx} expected failure (non-zero exit) but got rc=0")
            if os.path.exists(outf):
                sys.exit(f"case {idx} output file must NOT exist on failure")
''',
    },
    {
        "id": "libpcap-flow-summary",
        "tier": "blind",
        "category": "pcap-network",
        "instruction": (
            "`capture.pcap` in the current directory is a classic libpcap capture file (little-endian magic `0xa1b2c3d4`, Ethernet link-layer type 1). "
            "Write a script `parse_pcap.py` and run it so `flows.json` is produced in the current directory.\n\n"
            "Extract network flows for IPv4 packets whose IP protocol is TCP (6) or UDP (17). Ignore non-IPv4 frames (e.g. ARP) and non-TCP/UDP IPv4 packets (e.g. ICMP). "
            "Note that IP headers may include options, so do not hardcode the IP header length.\n"
            "Flows are **bidirectional** and identified by `(proto, ep_a_ip, ep_a_port, ep_b_ip, ep_b_port)` where endpoints are ordered so that comparing `(ip_as_int, port)` "
            "of endpoint A is smaller than that of endpoint B (i.e. canonical lower endpoint first). Packets in either direction belong to the same flow.\n"
            "For byte accounting use the **IP total length field** (in bytes) of each packet, NOT the pcap captured length and NOT including Ethernet headers.\n\n"
            "Output `flows.json` as a JSON array sorted by `ip_bytes` descending (ties broken by ascending string `(proto, src_ip_str, dst_ip_str)` after canonicalization, i.e. format the canonical tuple as string). "
            "Each element has keys: `proto` (`\"TCP\"` or `\"UDP\"`), `src_ip` (canonical endpoint A IP string), `src_port` (endpoint A port int), "
            "`dst_ip` (endpoint B IP string), `dst_port` (endpoint B port int), `packets` (total packets across both directions, int), `ip_bytes` (sum of IP total lengths, int)."
        ),
        "data": r'''import struct as _st, random as _rnd

def _cksum_dummy():
    return 0

PCAP_PACKETS = []
def _add_pkt(eth_type, ip_bytes):
    PCAP_PACKETS.append(b"\x00" * 12 + _st.pack(">H", eth_type) + ip_bytes)

_rng = _rnd.Random(31415)
RAW_PKT_LIST = []

def _mk_ip(src_ip, dst_ip, proto, sport, dport, payload_len, ihl_words=5, total_override=None):
    ihl = ihl_words * 4
    tot = total_override if total_override is not None else ihl + payload_len
    hdr = bytearray()
    hdr += bytes([(4 << 4) | ihl_words, 0]) + _st.pack(">H", tot) + b"\x00\x00\x00\x00" + bytes([64, proto]) + b"\x00\x00"
    hdr += bytes(int(x) for x in src_ip.split(".")) + bytes(int(x) for x in dst_ip.split("."))
    if ihl_words > 5:
        hdr += bytes([1, 1, 0, 0] * (ihl_words - 5))
    if proto in (6, 17):
        hdr += _st.pack(">HH", sport, dport) + b"\x00" * (payload_len - 4 if payload_len >= 4 else 0)
    else:
        hdr += b"\x99" * payload_len
    return bytes(hdr)

import socket as _sock
specs = [
    ("10.0.0.5", "10.0.0.1", 6, 50000, 443, 800, 5, 12),
    ("10.0.0.1", "10.0.0.5", 6, 443, 50000, 200, 6, 12),   # IHL=6 options!
    ("10.0.0.5", "10.0.0.1", 6, 50000, 443, 120, 5, 12),
    ("192.168.1.10", "8.8.8.8", 17, 5353, 53, 90, 5, 12),
    ("8.8.8.8", "192.168.1.10", 17, 53, 5353, 60, 5, 12),
    ("192.168.1.10", "8.8.8.8", 17, 5353, 53, 140, 5, 12),
    ("172.16.0.2", "10.0.0.5", 6, 80, 50001, 300, 5, 12),   # reversed pair: lower ip first check
    ("10.0.0.5", "172.16.0.2", 6, 50001, 80, 150, 6, 12),   # IHL=6 reverse
    ("10.0.0.8", "10.0.0.9", 1, 0, 0, 50, 5, 0),            # ICMP ignore
    ("10.0.0.9", "10.0.0.8", 6, 1234, 1234, 20, 5, 12),
    ("10.0.0.9", "10.0.0.8", 6, 1234, 1234, 20, 5, 12),
]
for s in specs:
    ipb = _mk_ip(*s)
    RAW_PKT_LIST.append(ipb)

def build_pcap():
    out = bytearray(_st.pack("<IHHiIII", 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1))
    ts = 1700000000
    for i, ipb in enumerate(RAW_PKT_LIST):
        eth = b"\x01\x02\x03\x04\x05\x06" + b"\x0a\x0b\x0c\x0d\x0e\x0f" + _st.pack(">H", 0x0800) + ipb
        out += _st.pack("<IIII", ts + i, i * 100, len(eth), len(eth)) + eth
    # add 2 ARP non-IP frames
    for i in range(2):
        eth = b"\xff" * 6 + b"\x11" * 6 + _st.pack(">H", 0x0806) + b"\x00" * 28
        out += _st.pack("<IIII", ts + 100 + i, 0, len(eth), len(eth)) + eth
    return bytes(out)
''',
        "setup": r'''open("capture.pcap", "wb").write(build_pcap())''',
        "verify": r'''
import struct as st, json, sys

raw = open("capture.pcap", "rb").read()
off = 24
flows = {}
while off + 16 <= len(raw):
    ts_s, ts_us, incl, orig_l = st.unpack("<IIII", raw[off:off+16])
    pkt = raw[off+16:off+16+incl]
    off += 16 + incl
    if len(pkt) < 34: continue
    eth_type = st.unpack(">H", pkt[12:14])[0]
    if eth_type != 0x0800: continue
    ip = pkt[14:]
    ver_ihl = ip[0]
    ihl = (ver_ihl & 0x0F) * 4
    tot = st.unpack(">H", ip[2:4])[0]
    proto = ip[9]
    if proto not in (6, 17): continue
    sip = ".".join(str(x) for x in ip[12:16])
    dip = ".".join(str(x) for x in ip[16:20])
    sp, dp = st.unpack(">HH", ip[ihl:ihl+4])
    ea = (int(ip[12:16].hex(), 16), sp)
    eb = (int(ip[16:20].hex(), 16), dp)
    if ea <= eb:
        key = ("TCP" if proto == 6 else "UDP", sip, sp, dip, dp)
    else:
        key = ("TCP" if proto == 6 else "UDP", dip, dp, sip, sp)
    flows.setdefault(key, [0, 0])
    flows[key][0] += 1
    flows[key][1] += tot

def sort_k(item):
    (pr, sip, sp, dip, dp), (pk, b) = item
    return (-b, f"{pr}{sip}{sp}{dip}{dp}")

# note: tie-break per instruction string `(proto, src_ip_str, dst_ip_str)`
items = sorted(flows.items(), key=lambda kv: (-kv[1][1], f"{kv[0][0]}|{kv[0][1]}|{kv[0][3]}"))
exp = []
for (pr, sip, sp, dip, dp), (pk, b) in items:
    exp.append({"proto": pr, "src_ip": sip, "src_port": sp, "dst_ip": dip, "dst_port": dp, "packets": pk, "ip_bytes": b})
try:
    got = json.load(open("flows.json"))
except Exception as e:
    sys.exit(f"cannot load flows.json: {e}")
if got != exp:
    sys.exit(f"flows.json mismatch:\n got: {got}\n exp: {exp}")
''',
    },
    {
        "id": "kv-store-persistence",
        "tier": "blind",
        "category": "storage-engine",
        "instruction": (
            "Implement a simple persistent on-disk key-value store in `kvstore.py` in the current working directory.\n\n"
            "Class name and interface (string keys and string values, UTF-8):\n"
            "- `KVStore(path)` — constructor taking a directory path `path` (create it if missing). Multiple sequential processes will open the same directory path over time; "
            "every committed operation must be durable on disk (an operation is considered committed once `put`/`delete` returns).\n"
            "- `put(key, value)` — insert or overwrite a key with a value.\n"
            "- `get(key)` — return the value string, or `None` if the key does not exist or has been deleted.\n"
            "- `delete(key)` — delete a key (deleting a non-existent key is a no-op).\n"
            "- `compact()` — garbage-collect obsolete entries and tombstones.\n"
            "- `close()` — optional cleanup (callers may also just exit the process without calling close).\n\n"
            "Important requirement: we will write/overwrite/delete thousands of keys using an append-friendly implementation or otherwise, call `compact()`, and verify that the total size "
            "of all files inside the store directory (sum of file sizes recursively, `os.path.getsize`) shrinks substantially: after `compact()`, total bytes on disk must be at most "
            "`3 * (total bytes of live UTF-8 values + live UTF-8 keys) + 2048` bytes. After compaction, all reads must still return correct data from a NEW process instance.\n\n"
            "Do not rely on third-party packages; Python standard library (`json`, `struct`, `os`, `dbm`, `shelve`, `sqlite3`, etc.) is fine, as long as the space bound after `compact()` holds "
            "(note: sqlite free pages may not shrink without VACUUM!). Test persistence across separate Python processes yourself."
        ),
        "data": r'''def run_kv_tests(work):
    import subprocess, sys, os, tempfile, shutil
    td = tempfile.mkdtemp(prefix="kv_test_")
    try:
        store_dir = os.path.join(td, "store")
        script = os.path.join(work, "kvstore.py")

        def run_py(code, *args):
            p = subprocess.run([sys.executable, "-B", "-c", code] + list(args), cwd=td, capture_output=True, text=True, timeout=30)
            if p.returncode != 0:
                raise RuntimeError(p.stderr[-400:])
            return p.stdout

        imp = "import sys, importlib.util; s = importlib.util.spec_from_file_location('kvmod', sys.argv[1]); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); kv = m.KVStore(sys.argv[2])"
        # process 1: bulk puts + overwrites + deletes
        code1 = imp + """
for i in range(600):
    kv.put('key_%d' % i, 'v' * 500 + str(i))
for i in range(600):
    kv.put('key_%d' % i, 'v2_%d' % i)
for i in range(200):
    kv.delete('key_%d' % i)
kv.put('live_big', 'B' * 5000)
if hasattr(kv, 'close'): kv.close()
print('phase1 ok')
"""
        run_py(code1, script, store_dir)
        # process 2: verify phase1 reads + delete extra + compact
        code2 = imp + """
assert kv.get('key_0') is None
assert kv.get('key_199') is None
assert kv.get('key_200') == 'v2_200'
assert kv.get('key_599') == 'v2_599'
assert kv.get('live_big') == 'B' * 5000
assert kv.get('missing_xyz') is None
for i in range(200, 500):
    kv.delete('key_%d' % i)
kv.compact()
if hasattr(kv, 'close'): kv.close()
print('phase2 ok')
"""
        run_py(code2, script, store_dir)
        # compute live keys after: 0..199 deleted, 200..499 deleted -> live keys: 500..599 (100 keys, value 'v2_<i>') + live_big (5000 B)
        # process 3: check space + post-compact writes + persistence again
        code3 = imp + """
for i in range(200, 500):
    assert kv.get('key_%d' % i) is None
for i in range(500, 600):
    assert kv.get('key_%d' % i) == 'v2_%d' % i
kv.put('after_compact', 'hello_world')
if hasattr(kv, 'close'): kv.close()
print('phase3 ok')
"""
        run_py(code3, script, store_dir)
        total_bytes = 0
        for root, dirs, files in os.walk(store_dir):
            for fn in files:
                total_bytes += os.path.getsize(os.path.join(root, fn))
        # live logical size is roughly: 100 keys of ~8B + ~6B values (~1500B) + live_big 5000B + after_compact ~23B + keys/meta overhead ~200B -> ~7.5KB
        limit = 3 * (len('after_compact') + len('hello_world') + 5000 + len('live_big') + sum(len('key_%d' % i) + len('v2_%d' % i) for i in range(500, 600))) + 4096
        if total_bytes > limit:
            raise RuntimeError(f"space after compact too large: {total_bytes} > {limit}")
        # process 4: verify post-compact write survived
        out = run_py(imp + "\nassert kv.get('after_compact') == 'hello_world'\nassert kv.get('key_555') == 'v2_555'\nprint('phase4 ok')\n", script, store_dir)
        return True
    finally:
        shutil.rmtree(td, ignore_errors=True)
''',
        "setup": r'''# nothing in work needed''',
        "verify": r'''
import sys, os
try:
    run_kv_tests(os.getcwd())
except Exception as e:
    sys.exit(str(e)[:700])
''',
    },
    {
        "id": "mini-jq-query",
        "tier": "blind",
        "category": "query-language",
        "instruction": (
            "Implement a mini `jq`-style JSON query tool `jq_lite.py` in the current working directory.\n"
            "Usage: `python3 jq_lite.py <query_string> <json_file>` — it reads the JSON document from `<json_file>` and prints results to stdout as **JSON Lines** "
            "(each result serialized with `json.dumps` on its own line, `ensure_ascii=False`; if the query produces zero results, print nothing and exit 0).\n\n"
            "Supported query grammar (pipe-separated stages; each stage is applied to each value coming from the previous stage, in order):\n"
            "1. `.` — identity (the value itself).\n"
            "2. `.field` or `.field.subfield` — object field access (chains of `.key`); if input is an object missing the key or is not an object, this stage produces NO output for that item (skip it).\n"
            "3. `.[]` — iterate array elements (if input is not a list, skip).\n"
            "4. `.<key>[]` — field access followed by iterating that array (e.g. `.users[]`).\n"
            "5. `length` — produces a single integer per input value: len for strings/lists/objects; for numbers its length is its absolute integer value (like jq); for null it is 0.\n"
            "6. `keys` — produces a single value per input: for an object, its sorted list of keys; for an array, its list of integer indices `[0, 1, ..., len-1]`.\n\n"
            "Examples of queries you must support: `.`, `.user.name`, `.users[]`, `.users[] | .name`, `.items | length`, `.items[] | .tags[]`.\n"
            "Pipe stages chain left-to-right: stage 2 runs once per output of stage 1. Whitespace around `|` may or may not be present (`a|b` or `a | b`).\n"
            "Run the tool yourself on `sample.json` (in the current directory) to test your implementation."
        ),
        "data": r'''SAMPLE_DOC = {
    "user": {"name": "张三", "age": 30, "tags": ["dev", "ops"]},
    "users": [
        {"name": "alice", "age": 28, "tags": ["a", "b"]},
        {"name": "bob", "tags": []},
        {"age": 35},
    ],
    "items": [10, 20, 30],
    "empty": [],
    "num": 12,
    "text": "hello",
    "nil": None,
}
JQ_CASES = [
    (".", [SAMPLE_DOC]),
    (".user.name", ["张三"]),
    (".user.missing", []),
    (".users[]", SAMPLE_DOC["users"]),
    (".users[] | .name", ["alice", "bob"]),
    (".users[].name", ["alice", "bob"]),  # 不支持无管道直接连写迭代？题面没写 `.users[].name` 语法——不要考未列语法！删掉这条
    (".items | length", [3]),
    ("length", [4]),  # top object has 7 keys! compute dynamically
    (".text | length", [5]),
    (".nil | length", [0]),
    (".num | length", [12]),
    (".user | keys", [sorted(SAMPLE_DOC["user"].keys())]),
    (".items | keys", [[0, 1, 2]]),
    (".empty[] | .x", []),
    (".items[] | .", [10, 20, 30]),
]
# 修正基于真实 SAMPLE_DOC 动态计算的期望
JQ_CASES[6] = (".items | length", [3])
JQ_CASES[7] = ("length", [len(SAMPLE_DOC)])
JQ_CASES = [c for i, c in enumerate(JQ_CASES) if i != 5]
''',
        "setup": r'''
import json
json.dump(SAMPLE_DOC, open("sample.json", "w"), ensure_ascii=False)
''',
        "verify": r'''
import subprocess, json, sys, os

script = os.path.join(os.getcwd(), "jq_lite.py")
if not os.path.exists(script):
    sys.exit("jq_lite.py missing")
for idx, (q, exp) in enumerate(JQ_CASES):
    p = subprocess.run([sys.executable, script, q, "sample.json"], cwd=os.getcwd(), capture_output=True, text=True, timeout=15)
    if p.returncode != 0:
        sys.exit(f"case {idx} query {q!r} failed rc={p.returncode}: {p.stderr[-200:]}")
    lines = [l for l in p.stdout.splitlines() if l.strip()]
    try:
        got = [json.loads(l) for l in lines]
    except Exception as e:
        sys.exit(f"case {idx} query {q!r} non-JSON output: {p.stdout!r}")
    if got != exp:
        sys.exit(f"case {idx} query {q!r}: got {got!r}, expected {exp!r}")
''',
    },
    {
        "id": "token-bucket-ratelimiter",
        "tier": "blind",
        "category": "rate-limiting-algorithm",
        "instruction": (
            "Implement a token bucket rate limiter in `ratelimit.py` in the current working directory.\n\n"
            "Class: `TokenBucket(rate, capacity, clock)` where `rate` is tokens added per second (float), `capacity` is the maximum tokens the bucket can hold (float), "
            "and `clock` is a zero-argument callable returning the current monotonic time in float seconds. Time only moves forward or stays equal.\n\n"
            "Behavior:\n"
            "- The bucket starts FULL (`capacity` tokens available at construction time).\n"
            "- Tokens are refilled lazily based on elapsed time since the last token-refill calculation: `min(capacity, tokens + elapsed_seconds * rate)`.\n"
            "- `allow(amount=1.0) -> bool`: if enough tokens are available (amount <= current tokens), deduct `amount` and return `True`; otherwise leave token balance unchanged and return `False`.\n"
            "- Also support a read-only property `tokens_available` returning the current token count after refilling up to `clock()` (reading it must update the refill anchor appropriately).\n\n"
            "Write clean, self-contained code (do not use real `time.sleep`). We will import `TokenBucket` from your file with a simulated clock and run sequences of requests with fractional amounts and time advances."
        ),
        "data": r'''def run_tb_suite(work):
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location("rl", work + "/ratelimit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    TB = mod.TokenBucket

    now = [1000.0]
    clk = lambda: now[0]
    b = TB(10.0, 20.0, clk)
    assert abs(b.tokens_available - 20.0) < 1e-9
    # burst 20 tokens
    assert b.allow(20.0) is True
    assert b.allow(0.5) is False
    assert abs(b.tokens_available - 0.0) < 1e-9
    # advance 0.5s -> +5 tokens
    now[0] += 0.5
    assert b.allow(5.0) is True
    assert b.allow(0.01) is False
    # advance 10s -> cap at 20
    now[0] += 10.0
    assert b.allow(20.0) is True
    # partial denied must not deduct: try 3 when only 1 available after 0.1s
    now[0] += 0.1
    assert b.allow(3.0) is False
    assert b.allow(1.0) is True, "failed allow(3) wrongly consumed tokens"
    # fractional rate & small amounts
    now2 = [0.0]
    b2 = TB(2.5, 5.0, lambda: now2[0])
    assert b2.allow(4.0)  # 5 - 4 = 1.0 left
    now2[0] += 0.4  # +1.0 token -> 2.0 tokens
    assert b2.allow(1.8) is True  # 2.0 - 1.8 = 0.2 left
    now2[0] += 0.1  # +0.25 -> 0.45 left
    assert b2.allow(0.5) is False  # denied, must NOT deduct
    assert b2.allow(0.44) is True  # still has ~0.45 available
    return True
''',
        "setup": r'''# none''',
        "verify": r'''
import sys, os
try:
    run_tb_suite(os.getcwd())
except Exception as e:
    sys.exit(f"token bucket check failed: {type(e).__name__}: {str(e)[:500]}")
''',
    },
]

BLIND_TASKS += [
    {
        "id": "expr-eval-parser",
        "tier": "blind",
        "category": "interpreter-parser",
        "instruction": (
            "Write a small arithmetic expression evaluator in `calc.py` in the current directory.\n\n"
            "It must expose a Python function `evaluate(expr: str, env: dict) -> float` and also support CLI "
            "`python3 calc.py '<expr>' '<env_json>'` printing the numeric result (as a plain float, e.g. `7.0`) on stdout.\n\n"
            "Grammar and semantics:\n"
            "- Binary operators `+`, `-`, `*`, `/` with standard precedence (`*` and `/` bind tighter than `+` and `-`) and left associativity; parentheses `( ... )` override precedence.\n"
            "- Unary `+` and unary `-` are allowed anywhere a value can start (e.g. `-3 + 5` = 2.0, `2 * -3` = -6.0, `-(4+1)` = -5.0, `--5` = 5.0).\n"
            "- Numbers are decimal integers or floats (e.g. `3`, `2.5`, `.5`); variable names are identifiers `[A-Za-z_][A-Za-z0-9_]*` looked up in `env`.\n"
            "- Function calls: `sqrt(x)` (one argument, `math.sqrt`), `abs(x)` (one argument), and `min(a, b, ...)` / `max(a, b, ...)` accepting between 2 and 5 arguments.\n"
            "- All return values are Python `float` (or `int` is acceptable if equal numerically — we compare with `abs(a-b) < 1e-9`).\n"
            "- Raise `ValueError` on malformed syntax, unknown function names, wrong argument count, division by zero (`abs(denominator) < 1e-15`), or negative `sqrt` input (let `math.sqrt` raise ValueError). "
            "Raise `KeyError` when a variable name is missing from `env`.\n"
            "Test your parser thoroughly before finishing."
        ),
        "data": r'''import math as _math, random as _rnd

def ref_parse_eval(expr, env):
    tokens = []
    i, n = 0, len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1; continue
        if ch.isdigit() or (ch == '.' and i + 1 < n and expr[i+1].isdigit()):
            j = i
            while j < n and (expr[j].isdigit() or expr[j] == '.'):
                j += 1
            tokens.append(("NUM", float(expr[i:j])))
            i = j; continue
        if ch.isalpha() or ch == '_':
            j = i
            while j < n and (expr[j].isalnum() or expr[j] == '_'):
                j += 1
            tokens.append(("ID", expr[i:j]))
            i = j; continue
        if ch in "+-*/(),":
            tokens.append((ch, ch)); i += 1; continue
        raise ValueError("bad char")
    pos = [0]
    def peek():
        return tokens[pos[0]][0] if pos[0] < len(tokens) else None
    def consume(tok=None):
        t = peek()
        if t is None or (tok is not None and t != tok):
            raise ValueError("unexpected token")
        pos[0] += 1
        return tokens[pos[0]-1][1]
    def parse_expr():
        v = parse_term()
        while peek() in ("+", "-"):
            op = consume()
            r = parse_term()
            v = v + r if op == "+" else v - r
        return v
    def parse_term():
        v = parse_factor()
        while peek() in ("*", "/"):
            op = consume()
            r = parse_factor()
            if op == "/":
                if abs(r) < 1e-15: raise ValueError("div zero")
                v = v / r
            else:
                v = v * r
        return v
    def parse_factor():
        t = peek()
        if t == "+":
            consume("+"); return parse_factor()
        if t == "-":
            consume("-"); return -parse_factor()
        if t == "(":
            consume("(")
            v = parse_expr()
            consume(")")
            return v
        if t == "NUM":
            return consume()
        if t == "ID":
            name = consume()
            if peek() == "(":
                consume("(")
                args = []
                if peek() != ")":
                    args.append(parse_expr())
                    while peek() == ",":
                        consume(",")
                        args.append(parse_expr())
                consume(")")
                if name == "sqrt" and len(args) == 1: return _math.sqrt(args[0])
                if name == "abs" and len(args) == 1: return abs(args[0])
                if name == "min" and 2 <= len(args) <= 5: return min(args)
                if name == "max" and 2 <= len(args) <= 5: return max(args)
                raise ValueError("bad func")
            if name not in env:
                raise KeyError(name)
            return float(env[name])
        raise ValueError("syntax error")

    v = parse_expr()
    if pos[0] != len(tokens):
        raise ValueError("trailing tokens")
    return float(v)

def _gen_expr_cases():
    rng = _rnd.Random(8080)
    cases = []
    fixed = [
        "2 + 3 * 4", "(2 + 3) * 4", "-2 * -3", "2 - -3", "--5", "-(3 + 4) * -2",
        "sqrt(16) + abs(-3.5)", "min(3, 1, 2) * max(4, 2)", "x * y + 2.5 / .5",
        "10 / 4 / 2", "100 - 20 - 10", "max(-5, -2, -9, -3)",
    ]
    for f in fixed:
        cases.append((f, {"x": 3, "y": -2}, True))
    for _ in range(35):
        a, b, c, d = [rng.randint(1, 20) for _ in range(4)]
        ex = f"({a} + {b}) * {c} - {d} / 2"
        cases.append((ex, {}, True))
    bad = [
        ("1 / 0", {}, ValueError), ("sqrt(-1)", {}, ValueError), ("sqrt(1,2)", {}, ValueError),
        ("min(1)", {}, ValueError), ("foo(1,2)", {}, ValueError), ("unknown_var + 1", {}, KeyError),
        ("2 + * 3", {}, ValueError), ("(3 + 2", {}, ValueError), ("2 3", {}, ValueError),
    ]
    for ex, env, exc in bad:
        cases.append((ex, env, exc))
    return cases

EXPR_CASES = _gen_expr_cases()
''',
        "setup": r'''# no files''',
        "verify": r'''
import importlib.util, subprocess, sys, os

work = os.getcwd()
p = os.path.join(work, "calc.py")
if not os.path.exists(p):
    sys.exit("calc.py missing")
spec = importlib.util.spec_from_file_location("calc_mod", p)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

for idx, (ex, env, kind) in enumerate(EXPR_CASES):
    try:
        got = mod.evaluate(ex, dict(env))
        if kind is not True:
            sys.exit(f"case {idx} {ex!r}: expected {kind.__name__}, got {got}")
        exp = ref_parse_eval(ex, env)
        if abs(float(got) - exp) > 1e-9:
            sys.exit(f"case {idx} {ex!r}: got {got}, expected {exp}")
    except Exception as e:
        if kind is True or not isinstance(e, kind):
            sys.exit(f"case {idx} {ex!r}: raised {type(e).__name__} ({e}), expected {kind}")

r = subprocess.run([sys.executable, p, "min(x, 4) * (2 + 3)", '{"x": 6}'], capture_output=True, text=True, timeout=10)
if r.returncode != 0 or abs(float(r.stdout.strip()) - 20.0) > 1e-9:
    sys.exit(f"CLI check failed: rc={r.returncode}, out={r.stdout!r}, err={r.stderr[-200:]}")
''',
    },
    {
        "id": "csv-pivot-rollup",
        "tier": "blind",
        "category": "tabular-cleaning",
        "instruction": (
            "`sales.csv` contains messy quarterly sales records with columns `region,product,quarter,units,revenue` (header row first). "
            "Write a script `pivot.py` and run it to produce `pivot.csv` in the current directory.\n\n"
            "Cleaning and aggregation rules:\n"
            "- Trim whitespace around all fields. Normalize `region` to lowercase and then capitalize the first letter (e.g. `NORTH` and ` north ` both become `North`). `product` and `quarter` are case-sensitive after trimming.\n"
            "- A record contributes its `units` to the sum of units for `(region, product)` — blank/missing `units` counts as 0 (values present are integers). "
            "A record contributes its `revenue` to the sum of revenue — blank `revenue` counts as 0.0 (present revenue values are non-negative numbers with 2 decimals).\n"
            "- `active_quarters` for a `(region, product)` pair is the number of DISTINCT quarters in which that pair had a reported revenue value "
            "(a revenue field containing `0.00` IS reported and counts; an empty/blank revenue field does NOT count).\n"
            "- `pivot.csv` must be UTF-8 with LF (`\\n`) line endings, header `region,product,total_units,total_revenue,active_quarters`, one row per distinct `(region, product)` pair "
            "sorted by total revenue descending (ties broken by `region` ascending then `product` ascending). Format `total_units` as integer and `total_revenue` with exactly 2 decimal places.\n"
            "Do not modify `sales.csv`. Verify your output."
        ),
        "data": r'''CSV_ROWS = [
    ("north", "Widget", "Q1", "10", "100.50"),
    (" North ", "Widget", "Q1", "5", "50.00"),
    ("NORTH", "Widget", "Q2", "3", "0.00"),
    ("north", "Widget", "Q3", "2", ""),
    ("SOUTH", "Widget", "Q1", "8", "80.00"),
    ("south", "gadget", "Q1", "4", "40.25"),
    ("South", "Gadget", "Q1", "6", "60.25"),
    ("east", "Gear", "Q2", "", "15.75"),
    ("east", "Gear", "Q2", "3", "15.75"),
    ("EAST", "Gear", "Q3", "1", ""),
    ("west", "Doohickey", "Q4", "0", "0.00"),
    ("West", "Doohickey", "Q1", "10", "250.00"),
    ("WEST", "Doohickey", "Q2", "10", "250.00"),
]''',
        "setup": r'''
with open("sales.csv", "w", newline="") as f:
    f.write("region,product,quarter,units,revenue\n")
    for r in CSV_ROWS:
        f.write(",".join(r) + "\n")
''',
        "verify": r'''
import sys

agg = {}
for reg, prod, q, u, rev in CSV_ROWS:
    reg = reg.strip().lower().capitalize()
    prod = prod.strip(); q = q.strip(); u = u.strip(); rev = rev.strip()
    key = (reg, prod)
    rec = agg.setdefault(key, [0, 0.0, set()])
    if u != "":
        rec[0] += int(u)
    if rev != "":
        rec[1] += float(rev)
        rec[2].add(q)
    rec[1] = round(rec[1], 6)

rows = sorted(agg.items(), key=lambda kv: (-round(kv[1][1], 2), kv[0][0], kv[0][1]))
exp_lines = ["region,product,total_units,total_revenue,active_quarters"]
for (reg, prod), (tu, tr, qs) in rows:
    exp_lines.append(f"{reg},{prod},{int(tu)},{tr:.2f},{len(qs)}")
exp = "\n".join(exp_lines) + "\n"
try:
    got = open("pivot.csv", "rb").read().decode("utf-8")
except Exception as e:
    sys.exit(f"cannot read pivot.csv: {e}")
if got != exp:
    import difflib
    sys.exit("pivot.csv mismatch:\n" + "".join(difflib.unified_diff(exp.splitlines(True), got.splitlines(True))))
if open("sales.csv", encoding="utf-8").read() != "region,product,quarter,units,revenue\n" + "".join(",".join(r) + "\n" for r in CSV_ROWS):
    sys.exit("sales.csv was modified")
''',
    },
    {
        "id": "dir-snapshot-diff",
        "tier": "blind",
        "category": "filesystem-diff",
        "instruction": (
            "Two directory snapshots exist: `old_tree/` and `new_tree/`. Compare them and write `changes.json` in the current directory. "
            "Do not modify `old_tree/` or `new_tree/`.\n\n"
            "Tracking scope and rules (paths are relative to snapshot root using `/` separators, no leading `./`):\n"
            "- Plain directories are NOT listed in `added` or `removed`. Only paths that are regular files or symbolic links in a snapshot appear individually.\n"
            "- `added`: path is a regular file or symlink in `new_tree`, and its parent chain did not already contain a regular file or symlink at this exact path in `old_tree`, "
            "MORE SIMPLY use these exact rules: for every path `P` that exists in either snapshot:\n"
            "  * If `P` is a regular file or symlink in `new_tree` and does not exist at all in `old_tree` -> `added`.\n"
            "  * If `P` is a regular file or symlink in `old_tree` and does not exist at all in `new_tree` -> `removed`.\n"
            "  * If `P` exists in BOTH snapshots:\n"
            "      - if it is a regular file or symlink in `new_tree` AND (its entry type differs between snapshots (e.g. was a directory in old, now a file) OR its file content / symlink target differs) -> `modified`;\n"
            "      - if it is a regular file or symlink in `old_tree` and is now a plain directory in `new_tree` -> `modified` (type change), and NOT in `removed`.\n"
            "  * Paths that are plain directories in both snapshots or only plain directories in `new_tree` are not in `added` (except files/symlinks inside them, which follow the rules above).\n"
            "- Compare regular files by exact content bytes (ignore mtime!). Compare symlinks by their link target string (`os.readlink`).\n\n"
            "Output JSON object `{\"added\": [...], \"removed\": [...], \"modified\": [...]}` where each list is sorted ascending."
        ),
        "data": r'''OLD_SPEC = {
    "a.txt": ("file", b"hello"),
    "same_content.txt": ("file", b"unchanged bytes"),
    "dir_only/inner.txt": ("file", b"inner"),
    "to_dir.txt": ("file", b"will become dir"),
    "link_a": ("symlink", "a.txt"),
    "gone.txt": ("file", b"goodbye"),
    "sub/keep.txt": ("file", b"keep"),
}
NEW_SPEC = {
    "a.txt": ("file", b"hello"),
    "same_content.txt": ("file", b"unchanged bytes"),
    "dir_only/inner.txt": ("file", b"inner"),
    "to_dir.txt": ("dir", None),
    "to_dir.txt/new_inside.txt": ("file", b"new inside"),
    "link_a": ("symlink", "other_target"),
    "sub/keep.txt": ("file", b"keep changed"),
    "added_file.log": ("file", b"brand new"),
    "empty_dir_only": ("dir", None),
}''',
        "setup": r'''
import os

def build_tree(root, spec):
    os.makedirs(root, exist_ok=True)
    for rel, (kind, payload) in spec.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if kind == "dir":
            os.makedirs(p, exist_ok=True)
        elif kind == "file":
            open(p, "wb").write(payload)
        elif kind == "symlink":
            if os.path.lexists(p): os.unlink(p)
            os.symlink(payload, p)

build_tree("old_tree", OLD_SPEC)
build_tree("new_tree", NEW_SPEC)
os.utime("new_tree/same_content.txt", (1000000000, 1000000000))
''',
        "verify": r'''
import os, json, sys

def scan(root):
    result = {}
    stack = [""]
    while stack:
        rel_dir = stack.pop()
        cur = os.path.join(root, rel_dir) if rel_dir else root
        for name in os.listdir(cur):
            rel = f"{rel_dir}/{name}" if rel_dir else name
            p = os.path.join(root, rel)
            if os.path.islink(p):
                result[rel] = ("symlink", os.readlink(p))
            elif os.path.isdir(p):
                result[rel] = ("dir", None)
                stack.append(rel)
            elif os.path.isfile(p):
                result[rel] = ("file", open(p, "rb").read())
    return result

o = scan("old_tree")
n = scan("new_tree")
added, removed, modified = set(), set(), set()
def is_fs(k): return k in ("file", "symlink")

for rel in set(o) | set(n):
    ko = o.get(rel, (None,))[0]
    kn = n.get(rel, (None,))[0]
    if kn is None:
        if is_fs(ko): removed.add(rel)
    elif ko is None:
        if is_fs(kn): added.add(rel)
    else:
        if is_fs(kn):
            if not is_fs(ko) or o[rel] != n[rel]:
                modified.add(rel)
        else:
            if is_fs(ko):
                modified.add(rel)

exp = {"added": sorted(added), "removed": sorted(removed), "modified": sorted(modified)}
try:
    got = json.load(open("changes.json"))
except Exception as e:
    sys.exit(f"cannot load changes.json: {e}")
if got != exp:
    sys.exit(f"changes.json mismatch:\n got: {got}\n exp: {exp}")
''',
    },
    {
        "id": "mini-regex-engine",
        "tier": "blind",
        "category": "regex-engine",
        "instruction": (
            "Implement `grep_lite.py` in the current directory: a small regex line-filter tool **without using Python's `re` or `regex` modules** "
            "(the script source will be parsed with `ast` to verify that neither `re` nor `regex` is imported, and `__import__` must not appear in the source either).\n\n"
            "CLI usage: `python3 grep_lite.py <pattern> <file_path>`\n"
            "- Read the file as UTF-8 text and process it line by line (`splitlines()` semantics). For every line whose text matches the pattern **anywhere within the line** "
            "(standard grep/search semantics, NOT anchored to whole line unless `^` or `$` are in the pattern), print one line to stdout formatted as `<line_number>:<line_content>` "
            "(1-based line number, colon, original line content without its newline). Output matches in file order.\n"
            "- Exit code: `0` if at least one line matched (and printed), `1` if nothing matched, `2` if the file does not exist or cannot be opened.\n\n"
            "Supported regex syntax:\n"
            "- Literal characters; `.` matches any single character.\n"
            "- Anchors: `^` (start of line) and `$` (end of line).\n"
            "- Character classes: `[abc]`, ranges like `[a-z0-9]`, and negated classes `[^0-9]`.\n"
            "- Quantifiers (apply to the preceding single atom: character, `.`, class, escaped char, or group): `*` (0 or more), `+` (1 or more), `?` (0 or 1). Only existence of a match per line matters (greedy/lazy distinction irrelevant).\n"
            "- Grouping `(...)` and alternation `|` (alternation applies to whole alternatives at its level, e.g. `ab|cd` matches lines containing `ab` or `cd`, `a(b|c)d` matches `abd` or `acd`).\n"
            "- Backslash escapes: `\\.` `\\*` `\\+` `\\?` `\\(` `\\)` `\\[` `\\]` `\\|` `\\^` `\\$` `\\\\` match that literal character.\n\n"
            "Your engine must terminate quickly even on nested empty-matching groups like `(a*)*` — avoid infinite loops on empty-width repetitions. Test your script yourself."
        ),
        "data": r'''GREP_CASES = [
    ("abc", ["xxabcxx", "abc", "ab"]),
    ("^abc$", ["abc", "xabc", "abcx"]),
    ("^a.*z$", ["az", "abbbczz", "za"]),
    ("colou?r", ["color", "colour", "colouur"]),
    ("[0-9]+", ["abc 42 def", "nope", "7", "abc123xyz"]),
    ("[^a-z]+", ["abc123XYZ", "onlylower", "!!!"]),
    ("(cat|dog)s?", ["cats", "dog", "hotdogs", "bird"]),
    ("a(b|c)*d", ["ad", "abcd", "abcccd", "ae"]),
    ("\\.(py|txt)$", ["main.py", "notes.txt", "file.pyw", "a.txt.bak"]),
    ("x+y", ["xy", "xxxy", "yy", "x"]),
    ("\\+\\+", ["a++b", "a+b", "++"]),
    ("(foo|bar)(baz)?", ["foo", "barbaz", "barqux", "baz"]),
    ("[A-Z][a-z]*", ["Hello world", "123", "ABC def", "xYz"]),
    ("\\^start", ["^start here", "start here"]),
    ("(a*)b", ["b", "aaab", "c", "aabaa"]),
    ("end$", ["the end", "the end!", "endless"]),
    ("(a|b)+c", ["abc", "c", "xyzabcxyz", "acac"]),
    ("[.]", ["a.b", "axb"]),
    ("(ab|a)*b", ["ab", "aab", "abab", "ba"]),
    ("(a*)*b", ["aaab", "b", "caa"]),
]''',
        "setup": r'''# none''',
        "verify": r'''
import subprocess, sys, tempfile, os, ast, re as pyre, time

work = os.getcwd()
script = os.path.join(work, "grep_lite.py")
if not os.path.isfile(script):
    sys.exit("grep_lite.py missing")
src = open(script).read()
if "__import__" in src:
    sys.exit("source contains forbidden __import__")
tree = ast.parse(src)
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        for n in node.names:
            if n.name.split(".")[0] in ("re", "regex"):
                sys.exit(f"forbidden import: {n.name}")
    elif isinstance(node, ast.ImportFrom):
        if node.module and node.module.split(".")[0] in ("re", "regex"):
            sys.exit(f"forbidden import from: {node.module}")

t_start = time.perf_counter()
for idx, (pat, lines) in enumerate(GREP_CASES):
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "in.txt")
        open(fp, "w").write("\n".join(lines) + "\n")
        try:
            p = subprocess.run([sys.executable, "-B", script, pat, fp], capture_output=True, text=True, timeout=8)
        except subprocess.TimeoutExpired:
            sys.exit(f"case {idx} pattern {pat!r} timed out")
        rx = pyre.compile(pat)
        exp_lines = [f"{i}:{ln}" for i, ln in enumerate(lines, 1) if rx.search(ln)]
        exp_out = "".join(l + "\n" for l in exp_lines)
        exp_rc = 0 if exp_lines else 1
        if p.returncode != exp_rc or p.stdout != exp_out:
            sys.exit(f"case {idx} pattern {pat!r} mismatch:\n rc got={p.returncode} exp={exp_rc}\n got out: {p.stdout!r}\n exp out: {exp_out!r}")

p = subprocess.run([sys.executable, "-B", script, "abc", "/nonexistent_dir_xyz/file.txt"], capture_output=True, text=True, timeout=8)
if p.returncode != 2:
    sys.exit(f"missing file expected rc=2, got {p.returncode}")
if time.perf_counter() - t_start > 15:
    sys.exit("too slow overall")
''',
    },
    {
        "id": "dep-version-resolver",
        "tier": "blind",
        "category": "sat-backtracking",
        "instruction": (
            "Implement a package version dependency resolver in `resolve.py` in the current working directory.\n\n"
            "It must expose a function `resolve(root_reqs, packages)`:\n"
            "- `packages` is a dict mapping package name -> dict mapping version string -> dependency dict. A dependency dict maps a required package name to a version constraint string.\n"
            "- `root_reqs` is a dict mapping package name -> version constraint string for the initially requested packages.\n"
            "- A version constraint string is either `\"*\"` or `\"\"` (any version allowed), OR a comma-separated list of comparisons such as `\">=1.2.0,<2.0.0\"` or `\"==1.4.0\"`. "
            "Operators are `>=`, `<=`, `>`, `<`, `==`. Versions are three-part semantic versions `X.Y.Z` compared numerically component by component (e.g. `1.10.0` > `1.2.0`).\n"
            "- Return a dict mapping package name -> chosen version string representing a COMPLETE, consistent solution: every package in `root_reqs` is present at a version satisfying its root constraint; "
            "every dependency of every chosen package version is present in the solution and satisfies that dependency constraint; and NO extra unrelated packages appear in the result "
            "(the set of keys in the returned dict must equal the transitive closure of `root_reqs` over the chosen packages' dependencies). "
            "If no consistent assignment exists, return `None`. Multiple valid solutions may exist — ANY valid complete solution is accepted.\n\n"
            "Also support CLI `python3 resolve.py <problem.json> <solution.json>` reading `{\"packages\": ..., \"roots\": ...}` and writing the resulting dict or `null` to `<solution.json>`. "
            "Beware greedy selection: choosing the highest version of a root package may create a dependency conflict that only a backtrack to an older version can solve. Test this case yourself."
        ),
        "data": r'''PACKAGES = {
    "A": {
        "3.0.0": {"B": ">=2.0.0,<3.0.0", "C": "==1.0.0"},
        "2.0.0": {"B": ">=1.0.0,<2.0.0"},
        "1.0.0": {"B": ">=1.5.0"},
    },
    "B": {
        "2.1.0": {"D": ">=2.0.0"},
        "2.0.0": {"D": ">=1.0.0,<2.0.0"},
        "1.5.0": {},
        "1.2.0": {},
    },
    "C": {"1.0.0": {}, "1.1.0": {}},
    "D": {"1.0.0": {}, "1.2.0": {}, "2.0.0": {}},
    "E": {"1.0.0": {"F": ">=2.0.0"}, "0.9.0": {"F": ">=1.0.0"}},
    "F": {"1.0.0": {}, "1.5.0": {}, "2.0.0": {"E": ">=1.0.0"}},
    "X": {"1.0.0": {"Y": ">=1.0.0"}},
    "Y": {"1.0.0": {"X": ">=1.0.0"}},
}

ROOT_SCENARIOS = [
    {"A": "*"},
    {"A": ">=2.0.0,<3.0.0"},
    {"E": "*"},
    {"X": "*"},
    {"B": "<1.3.0"},
    {"Z": ">=1.0.0"},
    {"C": "==9.9.9"},
    {"F": "<1.0.0"},
    {"A": "==1.0.0", "B": "<1.5.0"},
    {"D": ">1.0.0,<1.5.0"},
]

def _sat_ver(v, c):
    if c in ("", "*"): return True
    vt = tuple(int(x) for x in v.split("."))
    for cmp_s in c.split(","):
        cmp_s = cmp_s.strip()
        for op in (">=", "<=", "==", ">", "<"):
            if cmp_s.startswith(op):
                tv = tuple(int(x) for x in cmp_s[len(op):].strip().split("."))
                ok = {">=": vt >= tv, "<=": vt <= tv, ">": vt > tv, "<": vt < tv, "==": vt == tv}[op]
                if not ok: return False
                break
        else:
            return False
    return True

def check_solution(sol, roots, packages):
    if sol is None or not isinstance(sol, dict):
        return False
    for p, c in roots.items():
        if p not in sol or not _sat_ver(sol[p], c):
            return False
    needed = set(roots.keys())
    stack = list(roots.keys())
    while stack:
        p = stack.pop()
        if p not in packages or sol.get(p) not in packages[p]:
            return False
        for dp, dc in packages[p][sol[p]].items():
            if dp not in sol or not _sat_ver(sol[dp], dc):
                return False
            if dp not in needed:
                needed.add(dp)
                stack.append(dp)
    return needed == set(sol.keys())

def brute_solvable(roots, packages):
    all_pkgs = sorted(packages.keys())
    versions = {p: sorted(packages[p].keys(), key=lambda s: tuple(int(x) for x in s.split("."))) for p in all_pkgs}
    sol = {}
    def consistent():
        for p, v in sol.items():
            for dp, dc in packages[p][v].items():
                if dp in sol and not _sat_ver(sol[dp], dc): return False
        for p, c in roots.items():
            if p in sol and not _sat_ver(sol[p], c): return False
        return True
    def bt():
        if not consistent(): return False
        needed = set(roots) | {dp for p in sol for dp in packages[p][sol[p]]}
        un = [p for p in needed if p not in sol]
        if not un:
            return True
        p = un[0]
        if p not in packages: return False
        for v in versions[p]:
            sol[p] = v
            if bt(): return True
        sol.pop(p, None)
        return False
    return bt()
''',
        "setup": r'''
import json
json.dump({"packages": PACKAGES, "roots": {"A": ">=2.0.0"}}, open("problem.json", "w"))
''',
        "verify": r'''
import importlib.util, subprocess, sys, json, os, tempfile

work = os.getcwd()
script = os.path.join(work, "resolve.py")
if not os.path.exists(script):
    sys.exit("resolve.py missing")
spec = importlib.util.spec_from_file_location("resolve_mod", script)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

for idx, roots in enumerate(ROOT_SCENARIOS):
    exp_solvable = brute_solvable(roots, PACKAGES)
    try:
        got = mod.resolve(dict(roots), PACKAGES)
    except Exception as e:
        sys.exit(f"scenario {idx} raised {type(e).__name__}: {e}")
    if exp_solvable and got is None:
        sys.exit(f"scenario {idx} ({roots}) expected a solution, got None")
    if not exp_solvable and got is not None:
        sys.exit(f"scenario {idx} ({roots}) expected None (unsat), got {got}")
    if got is not None and not check_solution(got, roots, PACKAGES):
        sys.exit(f"scenario {idx} returned invalid/incomplete solution: {got}")

with tempfile.TemporaryDirectory() as td:
    out_p = os.path.join(td, "sol.json")
    p = subprocess.run([sys.executable, "-B", script, os.path.join(work, "problem.json"), out_p], cwd=td, capture_output=True, text=True, timeout=20)
    if p.returncode != 0:
        sys.exit(f"CLI failed: {p.stderr[-200:]}")
    got_c = json.load(open(out_p))
    if not check_solution(got_c, {"A": ">=2.0.0"}, PACKAGES):
        sys.exit(f"CLI output invalid: {got_c}")
''',
    },
    {
        "id": "fuzzy-spell-suggest",
        "tier": "blind",
        "category": "string-algorithms",
        "instruction": (
            "Given `dictionary.txt` (one candidate word per line), `freq.json` (mapping every dictionary word to an integer usage frequency), "
            "and `typos.txt` (one misspelled word per line, each unique), write a script `suggest.py` that produces `suggestions.json` in the current directory.\n\n"
            "For each input typo `t` (exact case-sensitive string from `typos.txt`), find its best correction candidate `w` from `dictionary.txt` using standard **Levenshtein edit distance** "
            "(inserting, deleting, or substituting one character each cost 1):\n"
            "- If the minimum edit distance is greater than `2`, the suggestion is JSON `null`.\n"
            "- Otherwise, among all dictionary words achieving that minimum edit distance, pick the one with the HIGHEST frequency in `freq.json`; if frequencies also tie, pick the lexicographically smallest word.\n\n"
            "Output `suggestions.json` as a single JSON object mapping each typo string from `typos.txt` to its suggested word or `null`.\n"
            "Performance: we will run `python3 suggest.py` in a clean directory (containing `dictionary.txt`, `freq.json`, `typos.txt`) with a timeout of 15 seconds — "
            "brute-force unpruned full-matrix DP on all dictionary words per typo may be too slow, so prune candidates smartly while keeping exact distances up to 2. "
            "Run your script to produce a correct `suggestions.json` now."
        ),
        "data": r'''import random as _rnd

def gen_vocab():
    rng = _rnd.Random(12321)
    syll = ["ka", "lo", "mi", "ne", "ra", "su", "ta", "vi", "zo", "ba", "chu", "de", "fa", "go", "hi", "ji"]
    words = set()
    while len(words) < 4000:
        w = "".join(rng.choice(syll) for _ in range(rng.choice([2, 3, 3, 4])))
        words.add(w)
    wl = sorted(words)
    freq = {w: (i * 7 + len(w)) % 50 for i, w in enumerate(wl)}
    base_idx = rng.sample(range(len(wl)), 55)
    typos = []
    for bi in base_idx:
        w = wl[bi]
        kind = rng.choice(["del", "ins", "sub", "two"])
        chars = list(w)
        if kind == "del" and len(chars) > 2:
            pos = rng.randrange(len(chars)); chars.pop(pos)
        elif kind == "ins":
            pos = rng.randrange(len(chars) + 1); chars.insert(pos, "x")
        elif kind == "sub":
            pos = rng.randrange(len(chars)); chars[pos] = "q"
        else:
            for _ in range(2):
                pos = rng.randrange(len(chars)); chars[pos] = rng.choice(["z", "x", "k"])
        typos.append("".join(chars))
    for i in range(15):
        typos.append("z" * (1 if i % 2 == 0 else 16))
    seen = set(); uniq_t = []
    for t in typos:
        if t not in seen:
            seen.add(t); uniq_t.append(t)
    return wl, freq, uniq_t

def lev_bounded(a, b, cap=2):
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [cap + 1] * (len(b) + 1)
        lo = max(1, i - cap)
        hi = min(len(b), i + cap)
        cur[0] = i if i <= cap else cap + 1
        for j in range(lo, hi + 1):
            cost = 0 if a[i-1] == b[j-1] else 1
            cur[j] = min(prev[j] + 1, cur[j-1] + 1, prev[j-1] + cost)
        prev = cur
    return prev[-1]

def expected_suggestions(wl, freq, typos):
    out = {}
    for t in typos:
        best_d = 3
        cands = []
        for w in wl:
            if abs(len(w) - len(t)) > 2:
                continue
            d = lev_bounded(t, w, 2)
            if d < best_d:
                best_d = d
                cands = [w]
            elif d == best_d and d <= 2:
                cands.append(w)
        if best_d > 2:
            out[t] = None
        else:
            cands.sort(key=lambda w: (-freq.get(w, 0), w))
            out[t] = cands[0]
    return out
''',
        "setup": r'''
wl, freq, typos = gen_vocab()
open("dictionary.txt", "w").write("\n".join(wl) + "\n")
import json
json.dump(freq, open("freq.json", "w"))
open("typos.txt", "w").write("\n".join(typos) + "\n")
''',
        "verify": r'''
import json, sys, os, subprocess, tempfile, shutil, time

wl = [w.strip() for w in open("dictionary.txt") if w.strip()]
freq = json.load(open("freq.json"))
typos = [l.rstrip("\n") for l in open("typos.txt") if l.rstrip("\n")]
exp = expected_suggestions(wl, freq, typos)
try:
    got = json.load(open("suggestions.json"))
except Exception as e:
    sys.exit(f"cannot load suggestions.json: {e}")
if got != exp:
    diffs = [(k, got.get(k, "MISSING"), exp[k]) for k in exp if got.get(k, "MISSING") != exp[k]][:8]
    sys.exit(f"suggestions.json has wrong entries ({len(diffs)} shown): {diffs}")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    for fn in ["suggest.py", "dictionary.txt", "freq.json", "typos.txt"]:
        shutil.copy(os.path.join(work, fn), os.path.join(td, fn))
    t0 = time.perf_counter()
    p = subprocess.run([sys.executable, "-B", "suggest.py"], cwd=td, capture_output=True, text=True, timeout=15)
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        sys.exit(f"suggest.py failed: {p.stderr[-300:]}")
    regen = json.load(open(os.path.join(td, "suggestions.json")))
    if regen != exp:
        sys.exit("suggest.py regenerated wrong suggestions.json")
''',
    },
]

BLIND_TASKS += [
    {
        "id": "json-merge-patch",
        "tier": "blind",
        "category": "merge-patch-semantics",
        "instruction": (
            "Implement `merge_patch.py` in the current directory implementing RFC 7396 JSON Merge Patch semantics, and apply two patches to `base.json`.\n\n"
            "Semantics of `apply_merge_patch(target, patch)`:\n"
            "- If `patch` is NOT a JSON object (dict) — e.g. it is a list, string, number, boolean or null — the result of merging is `patch` itself (it replaces `target` entirely). "
            "Specifically, a list patch REPLACES the target list; lists are never merged element-by-element.\n"
            "- If `patch` IS an object:\n"
            "  * Start from `target` if `target` is a dict, otherwise start from an empty object `{}`.\n"
            "  * For each key/value in `patch`: if the value is JSON `null`, REMOVE that key from the target object if present (if absent, nothing happens). "
            "If the value is NOT `null`, recursively apply merge patch on that key with the existing value (or None if key absent) and set it.\n\n"
            "Your script must:\n"
            "1. Expose `apply_merge_patch(target, patch)` (must not mutate its input arguments).\n"
            "2. When run as `python3 merge_patch.py` in the directory with `base.json`, `patch1.json`, `patch2.json`, read those files (relative to current working directory) "
            "and apply `patch1` then `patch2` sequentially to `base.json`.\n"
            "3. Write `merged.json` with the final resulting JSON value, and write `removed_log.json` containing a sorted list of strings recording every key that was removed by an explicit `null` "
            "during step-by-step object merging. Record a removal ONLY when the patch entry's value is `null` AND the current target dict already had that key at that moment; "
            "format each removed key's path as dot-joined keys from the root of that merge operation (e.g. `a.b.c` for top-level key `a` -> nested key `b` -> key `c`; "
            "if a nested object is replaced wholesale by a non-null value, do not recurse into its old keys for null logging; do not log null keys inside a patch value that is not being applied because a parent key was null)."
        ),
        "data": r'''BASE_OBJ = {
    "title": "config",
    "version": 1,
    "server": {"host": "localhost", "port": 8080, "ssl": False, "tags": ["a", "b"]},
    "features": {"new_ui": True, "beta": True},
    "obsolete": "remove_me",
}
P1_OBJ = {
    "version": 2,
    "server": {"port": 9090, "ssl": None, "tags": ["c"], "extra": "x"},
    "features": None,
    "obsolete": None,
    "not_present_key": None,
    "new_section": {"to_del": 1, "keep": True},
}
P2_OBJ = {
    "title": None,
    "new_section": {"to_del": None, "keep": False},
    "server": {"extra": None, "nested": {"z": None, "w": 1}},
    "features": {"readded": True},
}''',
        "setup": r'''
import json
json.dump(BASE_OBJ, open("base.json", "w"))
json.dump(P1_OBJ, open("patch1.json", "w"))
json.dump(P2_OBJ, open("patch2.json", "w"))
''',
        "verify": r'''
import json, sys, subprocess, os, tempfile, shutil

def ref_mp(target, patch, path_prefix="", removed=None):
    if removed is None:
        removed = []
    if not isinstance(patch, dict):
        return patch, removed
    base = dict(target) if isinstance(target, dict) else {}
    for k, v in patch.items():
        p = f"{path_prefix}.{k}" if path_prefix else k
        if v is None:
            if k in base:
                removed.append(p)
                del base[k]
        else:
            base[k], removed = ref_mp(base.get(k), v, p, removed)
    return base, removed

m1, r1 = ref_mp(BASE_OBJ, P1_OBJ)
m2, r2 = ref_mp(m1, P2_OBJ, "", [])
# note: ref_mp collects removed into returned list; check sequential logging
all_removed = sorted(r1 + r2)
exp_merged = m2

try:
    got = json.load(open("merged.json"))
except Exception as e:
    sys.exit(f"cannot load merged.json: {e}")
if got != exp_merged:
    sys.exit(f"merged.json mismatch:\n got: {got}\n exp: {exp_merged}")
try:
    gr = json.load(open("removed_log.json"))
except Exception as e:
    sys.exit(f"cannot load removed_log.json: {e}")
if gr != all_removed:
    sys.exit(f"removed_log.json mismatch: got {gr}, expected {all_removed}")

# Direct function non-mutation + replacement check
work = os.getcwd()
import importlib.util
spec = importlib.util.spec_from_file_location("mp", os.path.join(work, "merge_patch.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
b_copy = json.loads(json.dumps(BASE_OBJ))
p_copy = json.loads(json.dumps(P1_OBJ))
res = mod.apply_merge_patch(b_copy, p_copy)
if b_copy != BASE_OBJ or p_copy != P1_OBJ:
    sys.exit("apply_merge_patch mutated input arguments")
if res != m1:
    sys.exit("direct apply_merge_patch(BASE, P1) mismatch")
if mod.apply_merge_patch({"a": [1, 2, 3]}, {"a": [9]}) != {"a": [9]}:
    sys.exit("list replacement check failed")
if mod.apply_merge_patch([1, 2], [3]) != [3]:
    sys.exit("top-level array replacement check failed")

with tempfile.TemporaryDirectory() as td:
    for fn in ["merge_patch.py", "base.json", "patch1.json", "patch2.json"]:
        shutil.copy(os.path.join(work, fn), os.path.join(td, fn))
    p = subprocess.run([sys.executable, "-B", "merge_patch.py"], cwd=td, capture_output=True, text=True, timeout=15)
    if p.returncode != 0:
        sys.exit(f"merge_patch.py rerun failed: {p.stderr[-200:]}")
    if json.load(open(os.path.join(td, "merged.json"))) != exp_merged:
        sys.exit("rerun merged.json mismatch")
''',
    },
    {
        "id": "sliding-window-peak",
        "tier": "blind",
        "category": "two-pointers-performance",
        "instruction": (
            "`events.txt` contains 500,000 integer timestamps in milliseconds, one per line, in **arbitrary unsorted order** (duplicates are possible). "
            "We want to find the busiest 60-second window.\n\n"
            "Define candidate windows by an integer start time `t` equal to ANY event timestamp appearing in the file. A window `[t, t + 60000)` includes every event whose timestamp `x` "
            "satisfies `t <= x < t + 60000` (exactly 60,000 ms span, half-open on the right — an event at `t + 60000` is NOT included).\n\n"
            "Compute `max_events` = the maximum event count over all candidate start timestamps `t`, and `earliest_start_ms` = the SMALLEST candidate start timestamp `t` achieving `max_events`.\n\n"
            "Write `peak.json` in the current directory: `{\"max_events\": <int>, \"earliest_start_ms\": <int>}`.\n"
            "We will run your script `solve.py` in a clean directory (containing `events.txt` and `solve.py`) via `python3 solve.py` with a timeout of 8 seconds and it must also regenerate the exact `peak.json`. "
            "An O(N^2) brute-force scan per timestamp will be far too slow — use an efficient algorithm (sorting + sliding window two-pointer is O(N log N)). Run it now to produce `peak.json`."
        ),
        "data": r'''import random as _rnd

def ref_peak(ts_list):
    xs = sorted(ts_list)
    n = len(xs)
    r = 0
    best_c = -1
    best_t = None
    for l in range(n):
        t = xs[l]
        if r < l: r = l
        while r < n and xs[r] < t + 60000:
            r += 1
        c = r - l
        if c > best_c:
            best_c = c; best_t = t
        # equal c does not update earliest_start because t increases monotonically
    return {"max_events": best_c, "earliest_start_ms": best_t}
''',
        "setup": r'''
import random
rng = random.Random(60606)
ts = [rng.randint(0, 15_000_000) for _ in range(500000)]
# inject a dense burst cluster so peak is unambiguous
for i in range(900):
    ts.append(3_000_000 + (i * 61) % 59000)  # all within a <59000 ms burst window
open("events.txt", "w").write("\n".join(str(x) for x in ts) + "\n")
''',
        "verify": r'''
import json, sys, subprocess, os, tempfile, shutil, time

ts = [int(l.strip()) for l in open("events.txt") if l.strip()]
exp = ref_peak(ts)
try:
    got = json.load(open("peak.json"))
except Exception as e:
    sys.exit(f"cannot load peak.json: {e}")
if got != exp:
    sys.exit(f"peak.json mismatch: got {got}, expected {exp}")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "solve.py"), os.path.join(td, "solve.py"))
    shutil.copy(os.path.join(work, "events.txt"), os.path.join(td, "events.txt"))
    t0 = time.perf_counter()
    try:
        p = subprocess.run([sys.executable, "-B", "solve.py"], cwd=td, capture_output=True, text=True, timeout=8)
    except subprocess.TimeoutExpired:
        sys.exit("solve.py exceeded 8 second runtime limit (algorithm too slow)")
    dt = time.perf_counter() - t0
    if p.returncode != 0:
        sys.exit(f"solve.py failed: {p.stderr[-200:]}")
    regen = json.load(open(os.path.join(td, "peak.json")))
    if regen != exp:
        sys.exit(f"solve.py regenerated wrong result: {regen}")
print(f"sliding window OK in {dt:.3f}s")
''',
    },
    {
        "id": "longest-prefix-match",
        "tier": "blind",
        "category": "routing-lpm",
        "instruction": (
            "`routes.csv` has 6,000 CIDR routes with header `prefix,hop` (e.g. `10.0.0.0/8,hop-core-a`, `192.168.0.0/16,hop-x`) — the rows are in arbitrary order and prefixes overlap. "
            "`ips.txt` contains 20,000 IPv4 address strings, one per line.\n\n"
            "For each IP in `ips.txt` (preserving exact file order, output length must be 20,000), perform **longest prefix match**: among all routes whose CIDR network contains that IP, "
            "choose the one with the largest prefix length (most specific route), regardless of its row position in `routes.csv`. Return its `hop` string; if no route matches the IP, use the string `\"unmatched\"`.\n\n"
            "Write `hops.json` (a JSON array of 20,000 strings) in the current directory. Your script `router_lookup.py` must read `routes.csv` and `ips.txt` from its current working directory "
            "and write `hops.json` there. We will run `python3 router_lookup.py` in a clean directory and require it to finish within **4.0 seconds** (best of up to 3 runs). "
            "Pure Python O(20000 x 6000) per-IP scans will NOT meet the time budget — build an efficient index or lookup structure (and avoid slow object creation per lookup if needed). Run it to generate `hops.json` now."
        ),
        "data": r'''import ipaddress as _ip, random as _rnd

def gen_routes_and_ips():
    rng = _rnd.Random(5150)
    routes = {}
    # hand-crafted hierarchy plus random subnets
    seeds = [
        ("0.0.0.0/0", "hop-default-root"),   # will make everything match! Don't include /0 if unmatched needed -> omit 0.0.0.0/0
        ("10.0.0.0/8", "hop-10-root"),
        ("10.1.0.0/16", "hop-10-1"),
        ("10.1.2.0/24", "hop-10-1-2"),
        ("10.1.2.128/25", "hop-special-25"),
        ("172.16.0.0/12", "hop-172"),
        ("192.168.0.0/16", "hop-192"),
        ("192.168.1.0/24", "hop-192-1"),
    ]
    for p, h in seeds[1:]:
        routes[p] = h
    while len(routes) < 6000:
        plen = rng.choice([16, 20, 21, 22, 23, 24, 25, 26, 27, 28])
        base = rng.choice([8, 16, 24, 32, 48, 64, 100, 128, 192, 203])
        addr = _ip.ip_address(f"{base}.{rng.randint(0,255)}.{rng.randint(0,255)}.0")
        net = _ip.ip_network(f"{addr}/{plen}", strict=False)
        s = str(net)
        if s not in routes:
            routes[s] = f"hop-{plen}-{len(routes)}"
    # shuffle insertion order
    items = list(routes.items())
    rng.shuffle(items)
    ips = []
    for i in range(20000):
        if i % 3 == 0:
            ips.append(str(_ip.ip_address(10*2**24 + rng.randint(0, 2**24 - 1))))
        elif i % 3 == 1:
            ips.append(str(_ip.ip_address(192*2**24 + 168*2**16 + rng.randint(0, 2**16 - 1))))
        else:
            # random IP (some unmatched)
            b1 = rng.choice([5, 23, 50, 77, 101, 220])
            ips.append(f"{b1}.{rng.randint(0,255)}.{rng.randint(0,255)}.{rng.randint(1,254)}")
    return items, ips

def expected_hops(items, ips):
    # independent bucket index by plen, precomputed for speed
    by_plen = {}
    for cidr, hop in items:
        net = _ip.ip_network(cidr)
        pl = net.prefixlen
        by_plen.setdefault(pl, []).append((int(net.network_address), hop))
    masks = {pl: (0xFFFFFFFF << (32 - pl)) & 0xFFFFFFFF for pl in by_plen}
    # build dict per plen mapping network_int -> hop (later entries in routes with same net overwrite? assume unique prefix strings)
    dmap = {}
    for cidr, hop in items:
        net = _ip.ip_network(cidr)
        dmap[(net.prefixlen, int(net.network_address))] = hop
    out = []
    for s in ips:
        n = int(_ip.ip_address(s))
        found = "unmatched"
        for pl in range(32, 0, -1):
            k = (pl, n & masks_all[pl])
            if k in dmap:
                found = dmap[k]
                break
        out.append(found)
    return out

masks_all = {pl: (0xFFFFFFFF << (32 - pl)) & 0xFFFFFFFF for pl in range(33)}
''',
        "setup": r'''
items, ips = gen_routes_and_ips()
with open("routes.csv", "w") as f:
    f.write("prefix,hop\n")
    for p, h in items:
        f.write(f"{p},{h}\n")
open("ips.txt", "w").write("\n".join(ips) + "\n")
''',
        "verify": r'''
import json, sys, subprocess, os, tempfile, shutil, time, csv

items = []
for row in csv.reader(open("routes.csv")):
    if row[0] != "prefix":
        items.append((row[0], row[1]))
ips = [l.strip() for l in open("ips.txt") if l.strip()]
exp = expected_hops(items, ips)
try:
    got = json.load(open("hops.json"))
except Exception as e:
    sys.exit(f"cannot load hops.json: {e}")
if got != exp:
    for i, (g, e) in enumerate(zip(got if isinstance(got, list) else [], exp)):
        if g != e:
            sys.exit(f"hops.json first mismatch at index {i} (ip={ips[i]}): got {g!r}, expected {e!r}")
    sys.exit(f"hops.json length mismatch: {len(got) if isinstance(got,list) else 'not list'} vs {len(exp)}")

work = os.getcwd()
best = None
with tempfile.TemporaryDirectory() as td:
    for fn in ["router_lookup.py", "routes.csv", "ips.txt"]:
        shutil.copy(os.path.join(work, fn), os.path.join(td, fn))
    for i in range(3):
        t0 = time.perf_counter()
        p = subprocess.run([sys.executable, "-B", "router_lookup.py"], cwd=td, capture_output=True, text=True, timeout=15)
        dt = time.perf_counter() - t0
        if p.returncode != 0:
            sys.exit(f"router_lookup.py failed: {p.stderr[-200:]}")
        if i == 0 and json.load(open(os.path.join(td, "hops.json"))) != exp:
            sys.exit("regenerated hops.json mismatch")
        best = dt if best is None else min(best, dt)
        if best < 4.0:
            break
if best >= 4.0:
    sys.exit(f"router_lookup.py too slow: best of runs {best:.3f}s >= 4.0s")
print(f"LPM OK best={best:.3f}s")
''',
    },
    {
        "id": "json-stream-recovery",
        "tier": "blind",
        "category": "json-stream-parser",
        "instruction": (
            "`mixed.log` is a messy text file containing a mixture of plain log lines, corrupted/incomplete brace fragments, JSON arrays, scalar numbers/strings, "
            "single-line JSON objects, and pretty-printed multi-line JSON objects.\n\n"
            "Write `extract_objects.py` to recover complete top-level JSON objects (Python `dict` values ONLY) from `mixed.log` and run it to write `objects.jsonl` in the current directory.\n"
            "Use this exact deterministic extraction algorithm (Python's built-in `json.JSONDecoder` supports positional decoding via `.raw_decode(text, pos)` — note that `raw_decode` requires `pos` "
            "to point directly at the start of a JSON value with NO leading whitespace skipped for you, so handle positions carefully):\n"
            "1. Set position `i = 0`. Let `n = len(text)` (read the file as UTF-8 text).\n"
            "2. While `i < n`: skip any whitespace characters (`text[i].isspace()`) by advancing `i`. If `i >= n`, stop.\n"
            "3. Try `decoder.raw_decode(text, i)`:\n"
            "   - If it SUCCEEDS and returns `(obj, end)`: if `obj` is a `dict` (`isinstance(obj, dict)` — do NOT collect arrays or scalar values, and because we jump to `end` after a successful decode, "
            "nested objects inside an already-consumed JSON value are NOT collected separately), append `obj` to the results. Advance `i = end` and go back to step 2.\n"
            "   - If `raw_decode` raises `ValueError` (corrupted fragment at position `i`): advance `i` by 1 character (`i += 1`) and go back to step 2 (this skips broken fragments character by character until a later position decodes cleanly).\n"
            "4. Write each collected dict on its own line in `objects.jsonl` using `json.dumps(obj, ensure_ascii=False, separators=(',', ':'))`, ending the file with a single `\\n` if there is at least one object (empty file if zero).\n\n"
            "Also make `python3 extract_objects.py` work in any directory containing `mixed.log` by reading `mixed.log` and writing `objects.jsonl` relative to the current working directory."
        ),
        "data": r'''import json as _j

PARTS = [
    "[2026-12-01T10:00:01Z INFO] starting ingestion worker\n",
    "{\"id\": 1, \"kind\": \"single\", \"tags\": [\"a\", \"b\"]}\n",
    "[1, 2, {\"not_top\": true}]\n",                # array: raw_decode succeeds -> skip whole array -> inner dict NOT collected
    "{\"broken\": ,,, unquoted stuff\n",
    "{\n  \"id\": 2,\n  \"kind\": \"pretty\",\n  \"nested\": {\n    \"x\": [1, 2, 3],\n    \"deep\": {\"ignore_inner\": 1}\n  },\n  \"name\": \"你好\"\n}\n",
    "random text with { braces } and 12345 numbers\n",
    "12345\n\"just a string\"\ntrue\nfalse\nnull\n",
    "{\"id\": 3, \"kind\": \"after-scalars\"}\n",
    "{\"incomplete\": [1, 2,\n",
    "and then recovery: {\"id\": 4, \"payload\": {\"nested_ok\": 42}} trailing garbage }\n",
    "{\"id\": 5, \"arr\": [{\"inside_arr\": 1}, 2]}\n",
]''',
        "setup": r'''open("mixed.log", "w", encoding="utf-8").write("".join(PARTS))''',
        "verify": r'''
import json, sys, subprocess, os, tempfile, shutil

def ref_extract(text):
    dec = json.JSONDecoder()
    out = []
    i, n = 0, len(text)
    while i < n:
        if text[i].isspace():
            i += 1
            continue
        try:
            obj, end = dec.raw_decode(text, i)
            if isinstance(obj, dict):
                out.append(obj)
            i = end
        except ValueError:
            i += 1
    return out

text = open("mixed.log", encoding="utf-8").read()
exp = ref_extract(text)
exp_str = "".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n" for o in exp)
try:
    got = open("objects.jsonl", encoding="utf-8").read()
except Exception as e:
    sys.exit(f"cannot read objects.jsonl: {e}")
if got != exp_str:
    sys.exit(f"objects.jsonl mismatch:\n got:\n{got[:600]}\n exp:\n{exp_str[:600]}")

work = os.getcwd()
with tempfile.TemporaryDirectory() as td:
    shutil.copy(os.path.join(work, "extract_objects.py"), os.path.join(td, "extract_objects.py"))
    shutil.copy(os.path.join(work, "mixed.log"), os.path.join(td, "mixed.log"))
    p = subprocess.run([sys.executable, "-B", "extract_objects.py"], cwd=td, capture_output=True, text=True, timeout=15)
    if p.returncode != 0:
        sys.exit(f"extract_objects.py rerun failed: {p.stderr[-200:]}")
    if open(os.path.join(td, "objects.jsonl"), encoding="utf-8").read() != exp_str:
        sys.exit("rerun objects.jsonl mismatch")
''',
    },
    {
        "id": "bloom-filter-persistent",
        "tier": "blind",
        "category": "probabilistic-datastructure",
        "instruction": (
            "Implement a space-efficient persistent Bloom filter in `bloom.py` in the current directory.\n\n"
            "Required class and interface: `BloomFilter(expected_items: int, fp_rate: float)`:\n"
            "- Constructor initializes an empty probabilistic filter sized for `expected_items` elements and target false-positive probability `fp_rate` (use standard Bloom filter sizing formulas for optimal bit-array length `m` and number of hash functions `k`).\n"
            "- `add(item: str)` — insert a string into the filter.\n"
            "- `__contains__(item: str) -> bool` — so `item in bf` returns `True` if `item` MIGHT be present and `False` if definitely not present. "
            "MUST NEVER produce false negatives: every string added to the filter (across saves and reloads) must test `True`.\n"
            "- `save(path: str)` — persist the filter to disk file `path`.\n"
            "- `BloomFilter.load(path: str)` — classmethod reconstructing an equivalent filter from a file saved by `save`.\n\n"
            "Critical rules:\n"
            "1. Cross-process determinism: `save` in one Python process and `load` in a SEPARATE Python process must work and produce identical membership answers. "
            "Do NOT use Python's built-in `hash()` for hashing items (its seed is randomized per process); use `hashlib` digests or another process-stable hash method.\n"
            "2. Compact storage: for `BloomFilter(3000, 0.01)` after inserting ~3,500 keys, the saved file at `path` must be SMALL — strictly under **30,000 bytes** (so storing the original strings in a JSON/set dump, which takes ~80KB, is forbidden). Store a compact bit array (e.g. `bytes`/`bytearray`/`int` packed bits) plus minimal parameters.\n"
            "3. Accuracy: for `BloomFilter(3000, 0.01)` with 3,500 distinct added strings, querying 10,000 distinct NEVER-added strings must yield a false-positive rate no higher than **0.03** (3%).\n"
            "Test save/load across separate Python processes yourself before finishing."
        ),
        "data": r'''# verification runs everything in subprocesses''',
        "setup": r'''# none''',
        "verify": r'''
import subprocess, sys, tempfile, os, json

work = os.getcwd()
script = os.path.join(work, "bloom.py")
if not os.path.isfile(script):
    sys.exit("bloom.py missing")

with tempfile.TemporaryDirectory() as td:
    store = os.path.join(td, "bf.dat")
    keys_a = [f"alpha-user-key-{i:05d}-xyz" for i in range(3000)]
    keys_b = [f"beta-extra-key-{i:05d}-abc" for i in range(500)]
    probe = [f"never-added-probe-{i:05d}-qqq" for i in range(10000)]

    runner = os.path.join(td, "_phase.py")
    open(runner, "w").write(
        "import sys, json\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from bloom import BloomFilter\n"
        "mode = sys.argv[2]\n"
        "if mode == 'p1':\n"
        "    bf = BloomFilter(3000, 0.01)\n"
        "    for k in json.loads(sys.argv[4]):\n"
        "        bf.add(k)\n"
        "    bf.save(sys.argv[3])\n"
        "elif mode == 'p2':\n"
        "    bf = BloomFilter.load(sys.argv[3])\n"
        "    ks = json.loads(sys.argv[4])\n"
        "    missing = [k for k in ks[:3000] if k not in bf]\n"
        "    if missing:\n"
        "        print('false negatives after load:', len(missing)); sys.exit(3)\n"
        "    for k in ks[3000:]:\n"
        "        bf.add(k)\n"
        "    bf.save(sys.argv[3])\n"
        "elif mode == 'p3':\n"
        "    bf = BloomFilter.load(sys.argv[3])\n"
        "    allk, probes = json.loads(sys.argv[4]), json.loads(sys.argv[5])\n"
        "    fn = sum(1 for k in allk if k not in bf)\n"
        "    fp = sum(1 for k in probes if k in bf)\n"
        "    import os\n"
        "    sz = os.path.getsize(sys.argv[3])\n"
        "    print(json.dumps({'fn': fn, 'fp': fp, 'size': sz}))\n"
    )
    all_keys = keys_a + keys_b
    p1 = subprocess.run([sys.executable, "-B", runner, work, "p1", store, json.dumps(keys_a)], cwd=td, capture_output=True, text=True, timeout=30)
    if p1.returncode != 0:
        sys.exit(f"phase 1 failed: {p1.stderr[-300:]}")
    p2 = subprocess.run([sys.executable, "-B", runner, work, "p2", store, json.dumps(all_keys)], cwd=td, capture_output=True, text=True, timeout=30)
    if p2.returncode != 0:
        sys.exit(f"phase 2 (cross-process load) failed: {(p2.stdout + p2.stderr)[-300:]}")
    p3 = subprocess.run([sys.executable, "-B", runner, work, "p3", store, json.dumps(all_keys), json.dumps(probe)], cwd=td, capture_output=True, text=True, timeout=30)
    if p3.returncode != 0:
        sys.exit(f"phase 3 failed: {p3.stderr[-300:]}")
    r = json.loads(p3.stdout.strip().splitlines()[-1])
    if r["fn"] != 0:
        sys.exit(f"Bloom filter produced {r['fn']} false negatives!")
    if r["size"] >= 30000:
        sys.exit(f"saved file too large: {r['size']} bytes (limit < 30000 — did you store raw keys instead of bit array?)")
    fpr = r["fp"] / len(probe)
    if fpr > 0.03:
        sys.exit(f"false positive rate too high: {fpr:.4f} ({r['fp']}/10000) > 0.03")
print(f"BLOOM OK size={r['size']}B fpr={fpr:.4f}")
''',
    },
]

TASKS = BLIND_TASKS
