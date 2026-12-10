#!/usr/bin/env python3
"""Sum the KvcsSecondaryTierManager log lines of one round.

Input is a vLLM container log. Output is one JSON object:
  stored_blocks / stored_total   blocks written to KVCacheStore (written / attempted)
  loaded_blocks / loaded_total   blocks read back from KVCacheStore (read / attempted)
  external_hit_tokens_est        loaded_blocks * block_size, an estimate: hybrid blocks
                                 and partial hits make this differ from cached_tokens
  external_hit_rate_pct          last value of vLLM's "External prefix cache hit rate"
  error_lines                    lines of the manager that mention an error or a timeout
A missing or unparsable file yields null fields, never zeros.

Usage: parse_kvcs_log.py <log> [--block-size 16]
"""
import json
import pathlib
import re
import sys

RE_STORED = re.compile(r"\[KvcsSecondaryTierManager\].*?\bstored\s+(\d+)/(\d+)")
RE_LOADED = re.compile(r"\[KvcsSecondaryTierManager\].*?\bloaded\s+(\d+)/(\d+)")
RE_RATE = re.compile(r"External prefix cache hit rate:\s*([\d.]+)%")
RE_ERROR = re.compile(r"\[KvcsSecondaryTierManager\].*(error|fail|timeout|exception)", re.I)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = pathlib.Path(sys.argv[1])
    block_size = int(sys.argv[sys.argv.index("--block-size") + 1]) if "--block-size" in sys.argv else 16

    result = {
        "log": path.name,
        "stored_blocks": None,
        "stored_total": None,
        "loaded_blocks": None,
        "loaded_total": None,
        "external_hit_tokens_est": None,
        "external_hit_rate_pct": None,
        "error_lines": 0,
    }
    if not path.exists() or path.stat().st_size == 0:
        print(json.dumps(result))
        return

    stored = loaded = stored_total = loaded_total = 0
    seen = False
    for line in path.read_text(errors="replace").splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line)
        m = RE_STORED.search(line)
        if m:
            seen = True
            stored += int(m.group(1))
            stored_total += int(m.group(2))
        m = RE_LOADED.search(line)
        if m:
            seen = True
            loaded += int(m.group(1))
            loaded_total += int(m.group(2))
        m = RE_RATE.search(line)
        if m:
            result["external_hit_rate_pct"] = float(m.group(1))
        if RE_ERROR.search(line):
            result["error_lines"] += 1

    if seen:
        result.update(
            stored_blocks=stored,
            stored_total=stored_total,
            loaded_blocks=loaded,
            loaded_total=loaded_total,
            external_hit_tokens_est=loaded * block_size,
        )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
