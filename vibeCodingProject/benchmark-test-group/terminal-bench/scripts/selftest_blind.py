#!/usr/bin/env python3
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tb_blind_tasks import BLIND_TASKS

PY = sys.executable
ENV = {"PATH": f"{os.path.dirname(PY)}:/usr/bin:/bin:/opt/homebrew/bin", "HOME": tempfile.gettempdir(), "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8"}

REGEX_ENGINE_REF = (
    "import sys\n"
    "def parse_alt(p, i=0):\n"
    "    branches = [parse_seq(p, i)]\n"
    "    i = branches[0][1]\n"
    "    while i < len(p) and p[i] == '|':\n"
    "        s = parse_seq(p, i+1); branches.append(s); i = s[1]\n"
    "    return ('alt', [b[0] for b in branches]), i\n"
    "def parse_seq(p, i):\n"
    "    nodes = []\n"
    "    while i < len(p) and p[i] not in '|)':\n"
    "        atom, i = parse_atom(p, i)\n"
    "        if i < len(p) and p[i] in '*+?':\n"
    "            q = p[i]; i += 1\n"
    "            atom = ('rep', atom, q)\n"
    "        nodes.append(atom)\n"
    "    return ('seq', nodes), i\n"
    "def parse_atom(p, i):\n"
    "    c = p[i]\n"
    "    if c == '(':\n"
    "        node, j = parse_alt(p, i+1)\n"
    "        if j < len(p) and p[j] == ')': return node, j+1\n"
    "        raise ValueError('unclosed')\n"
    "    if c == '[':\n"
    "        j = i+1; neg = False\n"
    "        if j < len(p) and p[j] == '^': neg = True; j += 1\n"
    "        chars = set()\n"
    "        while j < len(p) and p[j] != ']':\n"
    "            if p[j] == '\\\\' and j+1 < len(p): chars.add(p[j+1]); j += 2; continue\n"
    "            if j+2 < len(p) and p[j+1] == '-' and p[j+2] != ']':\n"
    "                for ch in range(ord(p[j]), ord(p[j+2])+1): chars.add(chr(ch))\n"
    "                j += 3\n"
    "            else:\n"
    "                chars.add(p[j]); j += 1\n"
    "        return ('cls', chars, neg), j+1\n"
    "    if c == '\\\\': return ('lit', p[i+1]), i+2\n"
    "    if c == '.': return ('dot',), i+1\n"
    "    if c == '^': return ('start',), i+1\n"
    "    if c == '$': return ('end',), i+1\n"
    "    return ('lit', c), i+1\n"
    "def m(node, s, pos):\n"
    "    t = node[0]\n"
    "    if t == 'lit': return {pos+1} if pos < len(s) and s[pos] == node[1] else set()\n"
    "    if t == 'dot': return {pos+1} if pos < len(s) else set()\n"
    "    if t == 'start': return {pos} if pos == 0 else set()\n"
    "    if t == 'end': return {pos} if pos == len(s) else set()\n"
    "    if t == 'cls':\n"
    "        ok = pos < len(s) and ((s[pos] in node[1]) != node[2])\n"
    "        return {pos+1} if ok else set()\n"
    "    if t == 'alt':\n"
    "        r = set()\n"
    "        for b in node[1]: r |= m(b, s, pos)\n"
    "        return r\n"
    "    if t == 'seq':\n"
    "        ps = {pos}\n"
    "        for n in node[1]:\n"
    "            ns = set()\n"
    "            for x in ps: ns |= m(n, s, x)\n"
    "            ps = ns\n"
    "            if not ps: break\n"
    "        return ps\n"
    "    if t == 'rep' and node[2] == '?':\n"
    "        return {pos} | m(node[1], s, pos)\n"
    "    if t == 'rep':\n"
    "        out = set()\n"
    "        frontier = {pos}\n"
    "        seen = {pos}\n"
    "        if node[2] in ('*', '?'): out.add(pos)\n"
    "        while frontier:\n"
    "            nf = set()\n"
    "            for fp in frontier:\n"
    "                for np_ in m(node[1], s, fp):\n"
    "                    if np_ not in seen:\n"
    "                        seen.add(np_); nf.add(np_); out.add(np_)\n"
    "            frontier = nf\n"
    "        return out\n"
    "    return set()\n"
    "def search(pat, s):\n"
    "    ast, _ = parse_alt(pat, 0)\n"
    "    if pat.startswith('^'):\n"
    "        return bool(m(ast, s, 0))\n"
    "    for i in range(len(s)+1):\n"
    "        if m(ast, s, i): return True\n"
    "    return False\n"
)

REF = {
    "unified-diff-apply": r'''cat > apply_patch.py <<'EOF'
import sys, os

def parse_hunks(text):
    lines = text.split('\n')
    if lines and lines[-1] == '': lines.pop()
    hunks = []; i = 0
    while i < len(lines):
        if lines[i].startswith('@@'):
            h = []; i += 1
            while i < len(lines) and not lines[i].startswith('@@'):
                ln = lines[i]
                if ln.startswith('\\ No newline'):
                    if h: h[-1] = (h[-1][0], h[-1][1], False)
                elif ln[:1] in (' ', '-', '+'):
                    h.append((ln[0], ln[1:], True))
                else:
                    break
                i += 1
            hunks.append(h)
        else:
            i += 1
    return hunks

def apply(orig, hunks):
    parts = orig.split('\n')
    if orig.endswith('\n'):
        parts = parts[:-1]
        lines = [(s, True) for s in parts]
    else:
        lines = [(s, True) for s in parts[:-1]] + ([(parts[-1], False)] if parts[-1] != '' or parts != [''] else [])
        if orig == '': lines = []
    for h in hunks:
        pat = [(txt, nl_) for tag, txt, nl_ in h if tag in (' ', '-')]
        found = None
        for start in range(0, len(lines) - len(pat) + 1):
            ok = True
            for k, (t, nl_flag) in enumerate(pat):
                cur_txt, cur_nl = lines[start + k]
                if cur_txt != t or (not nl_flag and cur_nl):
                    ok = False; break
            if ok:
                found = start; break
        if found is None:
            return None
        rep = []
        ci = 0
        for tag, txt, nl_flag in h:
            if tag in (' ', '-'):
                ci += 1
            if tag == ' ':
                rep.append(lines[found + ci - 1])
            elif tag == '+':
                rep.append((txt, nl_flag))
        del_count = sum(1 for tag, _, _ in h if tag in (' ', '-'))
        lines[found:found+del_count] = rep
    return ''.join(t + ('\n' if nl_flag else '') for t, nl_flag in lines)

if __name__ == '__main__':
    src, pf, out = sys.argv[1:4]
    hunks = parse_hunks(open(pf).read())
    res = apply(open(src).read(), hunks)
    if res is None:
        if os.path.exists(out): os.remove(out)
        sys.exit(1)
    open(out, 'w', newline='').write(res)
EOF
''',
    "libpcap-flow-summary": (
        "python3 - <<'EOF'\n"
        "import struct as st, json\n"
        "raw = open('capture.pcap','rb').read(); off = 24; flows = {}\n"
        "while off+16 <= len(raw):\n"
        "    _,_,incl,_ = st.unpack('<IIII', raw[off:off+16]); pkt = raw[off+16:off+16+incl]; off += 16+incl\n"
        "    if len(pkt)<34 or st.unpack('>H', pkt[12:14])[0] != 0x0800: continue\n"
        "    ip = pkt[14:]; ihl = (ip[0]&15)*4; tot = st.unpack('>H', ip[2:4])[0]; pr = ip[9]\n"
        "    if pr not in (6,17): continue\n"
        "    sip = '.'.join(map(str, ip[12:16])); dip = '.'.join(map(str, ip[16:20]))\n"
        "    sp, dp = st.unpack('>HH', ip[ihl:ihl+4])\n"
        "    a = (int.from_bytes(ip[12:16],'big'), sp); b = (int.from_bytes(ip[16:20],'big'), dp)\n"
        "    key = ('TCP' if pr==6 else 'UDP', sip, sp, dip, dp) if a<=b else ('TCP' if pr==6 else 'UDP', dip, dp, sip, sp)\n"
        "    f = flows.setdefault(key, [0,0]); f[0]+=1; f[1]+=tot\n"
        "res = []\n"
        "for k,(p,b) in sorted(flows.items(), key=lambda kv: (-kv[1][1], f'{kv[0][0]}|{kv[0][1]}|{kv[0][3]}')):\n"
        "    res.append({'proto':k[0],'src_ip':k[1],'src_port':k[2],'dst_ip':k[3],'dst_port':k[4],'packets':p,'ip_bytes':b})\n"
        "json.dump(res, open('flows.json','w'))\n"
        "EOF\n"
    ),
    "kv-store-persistence": (
        "cat > kvstore.py <<'EOF'\n"
        "import os, json\n"
        "class KVStore:\n"
        "    def __init__(self, path):\n"
        "        self.dir = path; os.makedirs(path, exist_ok=True)\n"
        "        self.snap = os.path.join(path, 'data.json'); self.log = os.path.join(path, 'log.jsonl')\n"
        "        self.d = json.load(open(self.snap)) if os.path.exists(self.snap) else {}\n"
        "        if os.path.exists(self.log):\n"
        "            for ln in open(self.log):\n"
        "                if ln.strip():\n"
        "                    op, k, v = json.loads(ln)\n"
        "                    if op == 'p': self.d[k] = v\n"
        "                    else: self.d.pop(k, None)\n"
        "    def _append(self, item):\n"
        "        with open(self.log, 'a') as f:\n"
        "            f.write(json.dumps(item) + '\\n'); f.flush(); os.fsync(f.fileno())\n"
        "    def put(self, k, v): self.d[k] = v; self._append(['p', k, v])\n"
        "    def get(self, k): return self.d.get(k)\n"
        "    def delete(self, k): self.d.pop(k, None); self._append(['d', k, None])\n"
        "    def compact(self):\n"
        "        open(self.snap, 'w').write(json.dumps(self.d))\n"
        "        open(self.log, 'w').close()\n"
        "    def close(self): pass\n"
        "EOF\n"
    ),
    "mini-jq-query": (
        "cat > jq_lite.py <<'EOF'\n"
        "import sys, json\n"
        "def stage(val, s):\n"
        "    s = s.strip()\n"
        "    if s == 'length':\n"
        "        if val is None: return [0]\n"
        "        if isinstance(val, bool): return []\n"
        "        if isinstance(val, (int, float)): return [abs(int(val))]\n"
        "        if isinstance(val, (str, list, dict)): return [len(val)]\n"
        "        return []\n"
        "    if s == 'keys':\n"
        "        if isinstance(val, dict): return [sorted(val.keys())]\n"
        "        if isinstance(val, list): return [list(range(len(val)))]\n"
        "        return []\n"
        "    if s == '.': return [val]\n"
        "    cur = [val]\n"
        "    # parse path like .a.b[] or .a[] or .a\n"
        "    i = 1 if s.startswith('.') else 0\n"
        "    if i == 1 and not s.startswith('.') : return []\n"
        "    while i < len(s):\n"
        "        if s[i] == '.': i += 1; continue\n"
        "        if s[i:i+2] == '[]':\n"
        "            nxt = []\n"
        "            for c in cur:\n"
        "                if isinstance(c, list): nxt.extend(c)\n"
        "            cur = nxt; i += 2; continue\n"
        "        j = i\n"
        "        while j < len(s) and s[j] not in '.[': j += 1\n"
        "        k = s[i:j]\n"
        "        cur = [c[k] for c in cur if isinstance(c, dict) and k in c]\n"
        "        i = j\n"
        "    return cur\n"
        "if __name__ == '__main__':\n"
        "    doc = json.load(open(sys.argv[2]))\n"
        "    vals = [doc]\n"
        "    for st in sys.argv[1].split('|'):\n"
        "        nxt = []\n"
        "        for v in vals: nxt.extend(stage(v, st))\n"
        "        vals = nxt\n"
        "    for v in vals: print(json.dumps(v, ensure_ascii=False))\n"
        "EOF\n"
    ),
    "token-bucket-ratelimiter": (
        "cat > ratelimit.py <<'EOF'\n"
        "class TokenBucket:\n"
        "    def __init__(self, rate, capacity, clock):\n"
        "        self.rate = float(rate); self.cap = float(capacity); self.clock = clock\n"
        "        self.toks = float(capacity); self.last = float(clock())\n"
        "    def _refill(self):\n"
        "        now = float(self.clock()); dt = max(0.0, now - self.last)\n"
        "        self.toks = min(self.cap, self.toks + dt * self.rate); self.last = now\n"
        "    @property\n"
        "    def tokens_available(self):\n"
        "        self._refill(); return self.toks\n"
        "    def allow(self, amount=1.0):\n"
        "        self._refill()\n"
        "        if self.toks >= amount:\n"
        "            self.toks -= amount; return True\n"
        "        return False\n"
        "EOF\n"
    ),
    "expr-eval-parser": "DATA_TO_FILE",
    "csv-pivot-rollup": (
        "python3 - <<'EOF'\n"
        "agg = {}\n"
        "for ln in open('sales.csv').read().splitlines()[1:]:\n"
        "    ps = ln.split(',')\n"
        "    if len(ps)<5: continue\n"
        "    r,p,q,u,v = [x.strip() for x in ps]\n"
        "    k = (r.lower().capitalize(), p); a = agg.setdefault(k, [0, 0.0, set()])\n"
        "    if u: a[0] += int(u)\n"
        "    if v: a[1] += float(v); a[2].add(q)\n"
        "out = ['region,product,total_units,total_revenue,active_quarters']\n"
        "for (r,p), a in sorted(agg.items(), key=lambda kv: (-round(kv[1][1],2), kv[0][0], kv[0][1])):\n"
        "    out.append(f'{r},{p},{a[0]},{a[1]:.2f},{len(a[2])}')\n"
        "open('pivot.csv','w').write('\\n'.join(out) + '\\n')\n"
        "EOF\n"
    ),
    "dir-snapshot-diff": (
        "python3 - <<'EOF'\n"
        "import os, json\n"
        "def scan(root):\n"
        "    res = {}; stack = ['']\n"
        "    while stack:\n"
        "        rd = stack.pop(); cur = os.path.join(root, rd) if rd else root\n"
        "        for nm in os.listdir(cur):\n"
        "            rel = f'{rd}/{nm}' if rd else nm; p = os.path.join(root, rel)\n"
        "            if os.path.islink(p): res[rel] = ('symlink', os.readlink(p))\n"
        "            elif os.path.isdir(p): res[rel] = ('dir', None); stack.append(rel)\n"
        "            elif os.path.isfile(p): res[rel] = ('file', open(p,'rb').read())\n"
        "    return res\n"
        "o, n = scan('old_tree'), scan('new_tree')\n"
        "add, rem, mod = set(), set(), set()\n"
        "fs = lambda k: k in ('file','symlink')\n"
        "for rel in set(o)|set(n):\n"
        "    ko = o.get(rel,(None,))[0]; kn = n.get(rel,(None,))[0]\n"
        "    if kn is None:\n"
        "        if fs(ko): rem.add(rel)\n"
        "    elif ko is None:\n"
        "        if fs(kn): add.add(rel)\n"
        "    elif fs(kn):\n"
        "        if not fs(ko) or o[rel] != n[rel]: mod.add(rel)\n"
        "    elif fs(ko):\n"
        "        mod.add(rel)\n"
        "json.dump({'added':sorted(add),'removed':sorted(rem),'modified':sorted(mod)}, open('changes.json','w'))\n"
        "EOF\n"
    ),
    "mini-regex-engine": (
        "cat > grep_lite.py <<'EOF'\n" + REGEX_ENGINE_REF +
        "import os\n"
        "if __name__ == '__main__':\n"
        "    pat, fp = sys.argv[1], sys.argv[2]\n"
        "    if not os.path.exists(fp): sys.exit(2)\n"
        "    lines = open(fp).read().splitlines()\n"
        "    out = [f'{i}:{l}' for i,l in enumerate(lines,1) if search(pat, l)]\n"
        "    for o in out: print(o)\n"
        "    sys.exit(0 if out else 1)\n"
        "EOF\n"
    ),
    "dep-version-resolver": "DEP_SOLVER_REF",
    "fuzzy-spell-suggest": "FUZZY_REF",
    "json-merge-patch": (
        "python3 - <<'EOF'\n"
        "mp_src = '''import json\n"
        "def apply_merge_patch(target, patch):\n"
        "    if not isinstance(patch, dict): return patch\n"
        "    base = dict(target) if isinstance(target, dict) else {}\n"
        "    for k, v in patch.items():\n"
        "        if v is None: base.pop(k, None)\n"
        "        else: base[k] = apply_merge_patch(base.get(k), v)\n"
        "    return base\n"
        "def run():\n"
        "    import copy\n"
        "    m = json.load(open('base.json'))\n"
        "    removed = []\n"
        "    def apply_logged(t, p, pref=''):\n"
        "        if not isinstance(p, dict): return p\n"
        "        b = dict(t) if isinstance(t, dict) else {}\n"
        "        for k, v in p.items():\n"
        "            path = (pref + '.' + k) if pref else k\n"
        "            if v is None:\n"
        "                if k in b: removed.append(path); del b[k]\n"
        "            else:\n"
        "                b[k] = apply_logged(b.get(k), v, path)\n"
        "        return b\n"
        "    m = apply_logged(m, json.load(open('patch1.json')))\n"
        "    m = apply_logged(m, json.load(open('patch2.json')))\n"
        "    json.dump(m, open('merged.json', 'w'))\n"
        "    json.dump(sorted(removed), open('removed_log.json', 'w'))\n"
        "if __name__ == '__main__': run()\n'''\n"
        "open('merge_patch.py', 'w').write(mp_src)\n"
        "EOF\n"
        "python3 merge_patch.py\n"
    ),
    "sliding-window-peak": (
        "cat > solve.py <<'EOF'\n"
        "import json\n"
        "xs = sorted(int(l) for l in open('events.txt') if l.strip())\n"
        "n = len(xs); r = 0; bc = -1; bt = None\n"
        "for l in range(n):\n"
        "    if r < l: r = l\n"
        "    while r < n and xs[r] < xs[l] + 60000: r += 1\n"
        "    c = r - l\n"
        "    if c > bc: bc = c; bt = xs[l]\n"
        "json.dump({'max_events': bc, 'earliest_start_ms': bt}, open('peak.json', 'w'))\n"
        "EOF\n"
        "python3 solve.py\n"
    ),
    "longest-prefix-match": (
        "cat > router_lookup.py <<'EOF'\n"
        "import json, csv\n"
        "dmap = {}; pls = set()\n"
        "for r in csv.reader(open('routes.csv')):\n"
        "    if r[0] == 'prefix': continue\n"
        "    a, pl_s = r[0].split('/'); pl = int(pl_s); pls.add(pl)\n"
        "    ip = (int(a.split('.')[0])<<24)|(int(a.split('.')[1])<<16)|(int(a.split('.')[2])<<8)|int(a.split('.')[3])\n"
        "    dmap[(pl, ip)] = r[1]\n"
        "masks = {pl: (0xFFFFFFFF << (32-pl)) & 0xFFFFFFFF for pl in pls}\n"
        "pls_sorted = sorted(pls, reverse=True)\n"
        "out = []\n"
        "for line in open('ips.txt'):\n"
        "    s = line.strip()\n"
        "    if not s: continue\n"
        "    p = [int(x) for x in s.split('.')]\n"
        "    ip = (p[0]<<24)|(p[1]<<16)|(p[2]<<8)|p[3]\n"
        "    hop = 'unmatched'\n"
        "    for pl in pls_sorted:\n"
        "        k = (pl, ip & masks[pl])\n"
        "        if k in dmap: hop = dmap[k]; break\n"
        "    out.append(hop)\n"
        "json.dump(out, open('hops.json', 'w'))\n"
        "EOF\n"
        "python3 router_lookup.py\n"
    ),
    "json-stream-recovery": (
        "cat > extract_objects.py <<'EOF'\n"
        "import json\n"
        "text = open('mixed.log', encoding='utf-8').read()\n"
        "dec = json.JSONDecoder(); out = []; i = 0; n = len(text)\n"
        "while i < n:\n"
        "    if text[i].isspace(): i += 1; continue\n"
        "    try:\n"
        "        obj, end = dec.raw_decode(text, i)\n"
        "        if isinstance(obj, dict): out.append(obj)\n"
        "        i = end\n"
        "    except ValueError:\n"
        "        i += 1\n"
        "open('objects.jsonl', 'w', encoding='utf-8').write(''.join(json.dumps(o, ensure_ascii=False, separators=(',', ':')) + '\\n' for o in out))\n"
        "EOF\n"
        "python3 extract_objects.py\n"
    ),
    "bloom-filter-persistent": (
        "cat > bloom.py <<'EOF'\n"
        "import math, hashlib, struct\n"
        "class BloomFilter:\n"
        "    def __init__(self, expected_items, fp_rate):\n"
        "        n = max(1, int(expected_items)); p = min(max(fp_rate, 1e-6), 0.5)\n"
        "        m = int(math.ceil(-n * math.log(p) / (math.log(2) ** 2)))\n"
        "        k = max(1, int(round((m / n) * math.log(2))))\n"
        "        self.m = m; self.k = k; self.bits = bytearray((m + 7) // 8)\n"
        "    def _pos(self, item):\n"
        "        d = hashlib.sha256(item.encode('utf-8')).digest()\n"
        "        h1 = int.from_bytes(d[:16], 'big'); h2 = int.from_bytes(d[16:], 'big') or 1\n"
        "        for i in range(self.k): yield ((h1 + i * h2) % self.m)\n"
        "    def add(self, item):\n"
        "        for b in self._pos(item): self.bits[b >> 3] |= (1 << (b & 7))\n"
        "    def __contains__(self, item):\n"
        "        return all((self.bits[b >> 3] >> (b & 7)) & 1 for b in self._pos(item))\n"
        "    def save(self, path):\n"
        "        with open(path, 'wb') as f:\n"
        "            f.write(struct.pack('>II', self.m, self.k)); f.write(bytes(self.bits))\n"
        "    @classmethod\n"
        "    def load(cls, path):\n"
        "        raw = open(path, 'rb').read()\n"
        "        m, k = struct.unpack('>II', raw[:8])\n"
        "        obj = cls.__new__(cls); obj.m = m; obj.k = k; obj.bits = bytearray(raw[8:])\n"
        "        return obj\n"
        "EOF\n"
    ),
}


def dep_ref(data):
    return (
        "cat > resolve.py <<'EOF'\n"
        "import json, sys\n" + data.split("PACKAGES =")[0] + "\n" +
        "\n".join(l for l in data.splitlines() if l.startswith(("def _sat_ver", "    ", "def check_solution")))[:0] +
        r'''
def _sat(v, c):
    if c in ("", "*"): return True
    vt = tuple(int(x) for x in v.split("."))
    for cs in c.split(","):
        cs = cs.strip()
        for op in (">=", "<=", "==", ">", "<"):
            if cs.startswith(op):
                tv = tuple(int(x) for x in cs[len(op):].strip().split("."))
                if op == ">=" and not vt >= tv: return False
                if op == "<=" and not vt <= tv: return False
                if op == ">" and not vt > tv: return False
                if op == "<" and not vt < tv: return False
                if op == "==" and not vt == tv: return False
                break
    return True

def resolve(root_reqs, packages):
    sol = {}
    def consistent():
        for p, c in root_reqs.items():
            if p in sol and not _sat(sol[p], c): return False
        for p, v in sol.items():
            if p not in packages or v not in packages[p]: return False
            for dp, dc in packages[p][v].items():
                if dp in sol and not _sat(sol[dp], dc): return False
        return True
    def bt():
        if not consistent(): return False
        needed = set(root_reqs) | {dp for p in sol for dp in packages[p][sol[p]]}
        un = [p for p in needed if p not in sol]
        if not un: return True
        p = un[0]
        if p not in packages: return False
        for v in sorted(packages[p].keys(), reverse=True):
            sol[p] = v
            if bt(): return True
        sol.pop(p, None)
        return False
    return sol if bt() else None

if __name__ == "__main__":
    prob = json.load(open(sys.argv[1]))
    json.dump(resolve(prob["roots"], prob["packages"]), open(sys.argv[2], "w"))
EOF
'''
    )


def main():
    only = set(sys.argv[1:])
    ok_all = True
    for t in BLIND_TASKS:
        tid = t["id"]
        if only and tid not in only:
            continue
        # Cross-check fuzzy reference banded DP against brute-force full DP on first 8 typos
        if tid == "fuzzy-spell-suggest":
            ns = {}
            exec(t["data"], ns)
            wl, fq, ts = ns["gen_vocab"]()
            exp_s = ns["expected_suggestions"](wl, fq, ts[:8])
            for tp in ts[:8]:
                def full_lev(a, b):
                    dp = list(range(len(b)+1))
                    for i in range(1, len(a)+1):
                        nd = [i] + [0]*len(b)
                        for j in range(1, len(b)+1):
                            nd[j] = min(dp[j]+1, nd[j-1]+1, dp[j-1]+(a[i-1]!=b[j-1]))
                        dp = nd
                    return dp[-1]
                ds = [(full_lev(tp, w), -fq[w], w) for w in wl]
                ds.sort()
                best_d = ds[0][0]
                ref_best = None if best_d > 2 else ds[0][2]
                if exp_s[tp] != ref_best:
                    print(f"[REF MISMATCH] fuzzy {tp}: banded={exp_s[tp]} brute={ref_best}")
                    ok_all = False

        with tempfile.TemporaryDirectory(prefix="tbbs_") as td:
            work = Path(td) / "work"
            work.mkdir()
            sp = Path(td) / "setup.py"
            sp.write_text(t.get("data", "") + "\n" + t["setup"])
            p = subprocess.run([PY, str(sp)], cwd=work, env=ENV, capture_output=True, text=True, timeout=90)
            if p.returncode != 0:
                print(f"[SETUP FAIL] {tid}: {p.stderr[-600:]}")
                ok_all = False
                continue
            vp = Path(td) / "verify.py"
            vp.write_text(t.get("data", "") + "\n" + t["verify"])
            try:
                pv = subprocess.run([PY, str(vp)], cwd=work, env=ENV, capture_output=True, text=True, timeout=40)
                initial_failed = (pv.returncode != 0)
            except subprocess.TimeoutExpired:
                initial_failed = True

            code = REF[tid]
            if tid == "expr-eval-parser":
                code = "cat > calc.py <<'EOF'\n" + t["data"] + "\ndef evaluate(expr, env):\n    return ref_parse_eval(expr, env)\nimport sys as _s, json as _j\nif __name__ == '__main__':\n    print(evaluate(_s.argv[1], _j.loads(_s.argv[2])))\nEOF\n"
            elif tid == "dep-version-resolver":
                code = dep_ref(t["data"])
            elif tid == "fuzzy-spell-suggest":
                code = (
                    "cat > suggest.py <<'EOF'\n" + t["data"] +
                    "\nimport json as _j\nwl=[w.strip() for w in open('dictionary.txt') if w.strip()]\nfq=_j.load(open('freq.json'))\nts=[l.rstrip('\\n') for l in open('typos.txt') if l.rstrip('\\n')]\n_j.dump(expected_suggestions(wl,fq,ts), open('suggestions.json','w'))\nEOF\npython3 suggest.py\n"
                )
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
                      f"   ref_err={r.stderr[-300:]}\n   verify={out_v}")
            else:
                print(f"[OK] {tid}")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
