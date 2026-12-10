#!/usr/bin/env python3
"""Merge all rounds of all arms into one CSV. Usage: summarize_arms.py <bench-root>

Round files written by run_kvcs_bench.sh under <bench-root>/<arm>/:
  <tag>.json        vLLM bench serve result
  <tag>.cache       prefix-cache counter delta: "<hits> <queries>"
  <tag>.ext.json    totals parsed from the KvcsSecondaryTierManager log lines
AgentX runs are added from <arm>/agentx-c<c>.summary.json.

Empty cells mean "not recorded", never zero.
"""
import csv
import json
import pathlib
import sys

FIELDS = ["workload", "arm", "completed", "output_tok_s", "total_tpm",
          "ttft_p50_ms", "ttft_p90_ms", "ttft_p99_ms", "tpot_p50_ms",
          "cache_hit_rate_pct", "stored_blocks", "loaded_blocks",
          "external_hit_tokens_est", "external_hit_rate_pct", "manager_error_lines"]


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def bench_rows(folder, arm):
    for f in sorted(folder.glob("*.json")):
        if f.name.endswith(".ext.json") or f.name in ("kv-transfer-config.json",):
            continue
        d = load(f)
        if not isinstance(d, dict) or "completed" not in d:
            continue
        cache_file = f.with_suffix(".cache")
        hits, queries = map(int, cache_file.read_text().split()[:2]) if cache_file.exists() else (0, 0)
        ext = load(f.with_suffix(".ext.json"))
        yield {
            "workload": f.stem,
            "arm": arm,
            "completed": d.get("completed"),
            "output_tok_s": round(d.get("output_throughput", 0), 2),
            "total_tpm": round(d.get("total_token_throughput", 0) * 60, 0),
            "ttft_p50_ms": d.get("median_ttft_ms"),
            "ttft_p90_ms": d.get("p90_ttft_ms"),
            "ttft_p99_ms": d.get("p99_ttft_ms"),
            "tpot_p50_ms": d.get("median_tpot_ms"),
            "cache_hit_rate_pct": round(100 * hits / queries, 2) if queries else None,
            "stored_blocks": ext.get("stored_blocks"),
            "loaded_blocks": ext.get("loaded_blocks"),
            "external_hit_tokens_est": ext.get("external_hit_tokens_est"),
            "external_hit_rate_pct": ext.get("external_hit_rate_pct"),
            "manager_error_lines": ext.get("error_lines"),
        }


def agentx_rows(folder, arm):
    for f in sorted(folder.glob("agentx-*.summary.json")):
        d = load(f)
        ttft, tpot = d.get("ttft_ms") or {}, d.get("tpot_ms") or {}
        ext = load(f.with_name(f.name.replace(".summary.json", ".ext.json")))
        yield {
            "workload": f.name.replace(".summary.json", ""),
            "arm": arm,
            "completed": d.get("requests"),
            "output_tok_s": d.get("output_tok_s"),
            "total_tpm": None,
            "ttft_p50_ms": ttft.get("p50"),
            "ttft_p90_ms": ttft.get("p90"),
            "ttft_p99_ms": ttft.get("p99"),
            "tpot_p50_ms": tpot.get("p50"),
            "cache_hit_rate_pct": d.get("cache_hit_rate_pct"),
            "stored_blocks": ext.get("stored_blocks"),
            "loaded_blocks": ext.get("loaded_blocks"),
            "external_hit_tokens_est": ext.get("external_hit_tokens_est"),
            "external_hit_rate_pct": ext.get("external_hit_rate_pct"),
            "manager_error_lines": ext.get("error_lines"),
        }


def main(root):
    root = pathlib.Path(root)
    rows = []
    for arm in ("baseline", "host", "kvcs"):
        folder = root / arm
        if folder.is_dir():
            rows += list(bench_rows(folder, arm)) + list(agentx_rows(folder, arm))
    out = root / "comparison.csv"
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(out)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/data/kvcs-bench")
