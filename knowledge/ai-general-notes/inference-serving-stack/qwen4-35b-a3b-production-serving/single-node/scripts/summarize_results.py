#!/usr/bin/env python3
"""Summarize vLLM bench serve JSON results into one CSV. Usage: summarize_results.py <result-dir>"""
import csv
import json
import pathlib
import sys

FIELDS = ["tag", "completed", "duration_s", "output_tok_s", "total_tpm",
          "ttft_p50_ms", "ttft_p90_ms", "ttft_p95_ms", "ttft_p99_ms",
          "tpot_p50_ms", "tpot_p95_ms", "tps_p50",
          "cache_hit_tokens", "cache_query_tokens", "cache_hit_rate_pct"]


def main(result_dir):
    rows = []
    for f in sorted(pathlib.Path(result_dir).glob("*.json")):
        d = json.loads(f.read_text())
        tpot50 = d.get("median_tpot_ms")
        cache_file = f.with_suffix(".cache")
        hits = queries = 0
        if cache_file.exists():
            hits, queries = map(int, cache_file.read_text().split()[:2])
        rows.append({
            "tag": f.stem,
            "completed": d.get("completed"),
            "duration_s": round(d.get("duration", 0), 2),
            "output_tok_s": round(d.get("output_throughput", 0), 2),
            "total_tpm": round(d.get("total_token_throughput", 0) * 60, 0),
            "ttft_p50_ms": d.get("median_ttft_ms"),
            "ttft_p90_ms": d.get("p90_ttft_ms"),
            "ttft_p95_ms": d.get("p95_ttft_ms"),
            "ttft_p99_ms": d.get("p99_ttft_ms"),
            "tpot_p50_ms": tpot50,
            "tpot_p95_ms": d.get("p95_tpot_ms"),
            "tps_p50": round(1000 / tpot50, 1) if tpot50 else None,
            "cache_hit_tokens": hits,
            "cache_query_tokens": queries,
            "cache_hit_rate_pct": round(100 * hits / queries, 4) if queries else None,
        })
    out = pathlib.Path(result_dir) / "summary.csv"
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(out)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
