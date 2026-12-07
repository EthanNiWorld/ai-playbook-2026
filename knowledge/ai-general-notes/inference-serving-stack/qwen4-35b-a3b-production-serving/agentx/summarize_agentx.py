#!/usr/bin/env python3
"""Summarize one AgentX/AIPerf artifact directory; all latency outputs are milliseconds."""
import json
import pathlib
import sys
from collections import defaultdict

from collect_observability import diagnose, summarize_samples

PCTS = (0.5, 0.9, 0.95, 0.99)


def pct(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * q))]


def percentile_summary(values):
    return {f"p{int(q * 100)}": round(pct(values, q), 3) for q in PCTS} if values else {}


def metric_total(server_metrics, name):
    metric = server_metrics.get("metrics", {}).get(name, {})
    return sum(s.get("stats", {}).get("total", 0) for s in metric.get("series", []))


def main(artifact_dir):
    root = pathlib.Path(artifact_dir)
    acc = defaultdict(list)
    phases = defaultdict(int)
    starts, ends = [], []
    for line in (root / "profile_export.jsonl").open("rb"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        phase = r.get("metadata", {}).get("benchmark_phase", "?")
        phases[phase] += 1
        if phase != "profiling":
            continue
        metadata = r.get("metadata", {})
        for target, key in [(starts, "request_start_ns"), (ends, "request_end_ns")]:
            if isinstance(metadata.get(key), (int, float)):
                target.append(metadata[key] / 1e9)
        for key, value in (r.get("metrics") or {}).items():
            if isinstance(value, dict) and isinstance(value.get("value"), (int, float)):
                acc[key].append(value["value"])

    summary = json.loads((root / "profile_export_aiperf.json").read_text())
    # Direct SGLang runs can omit this export when no compatible vLLM metrics
    # series are available. Per-request usage below remains the cache source.
    server_path = root / "server_metrics_export.json"
    server = json.loads(server_path.read_text()) if server_path.exists() else {"metrics": {}}
    duration = (summary.get("benchmark_duration") or {}).get("avg")
    failures = sum(e.get("count", 0) for e in summary.get("error_summary") or []
                   if isinstance(e, dict))
    input_tokens = sum(acc.get("input_sequence_length", []))
    output_tokens = sum(acc.get("output_sequence_length", []))
    cache_hits = metric_total(server, "vllm:prefix_cache_hits")
    cache_queries = metric_total(server, "vllm:prefix_cache_queries")
    cache_available = cache_queries > 0
    if cache_queries == 0:
        # SGLang --enable-cache-report exposes per-request usage instead.
        cache_hit_values = acc.get("usage_prompt_cache_read_tokens", [])
        cache_hits = sum(cache_hit_values)
        cache_queries = sum(acc.get("usage_prompt_tokens", []))
        cache_available = bool(cache_hit_values)
    result = {
        "requests": phases.get("profiling", 0),
        "warmup_requests_excluded": phases.get("warmup", 0),
        "failures": failures,
        "duration_s": duration,
        "ttft_ms": percentile_summary(acc.get("time_to_first_token", [])),
        "tpot_ms": percentile_summary(acc.get("inter_token_latency", [])),
        "input_tokens_p50": pct(acc["input_sequence_length"], 0.5) if acc.get("input_sequence_length") else None,
        "output_tokens_p50": pct(acc["output_sequence_length"], 0.5) if acc.get("output_sequence_length") else None,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "input_tok_s": round(input_tokens / duration, 2) if duration else None,
        "output_tok_s": round(output_tokens / duration, 2) if duration else None,
        "cache_hit_tokens": cache_hits if cache_available else None,
        "cache_query_tokens": cache_queries if cache_available else None,
        "cache_hit_rate_pct": round(100 * cache_hits / cache_queries, 2) if cache_available and cache_queries else None,
    }
    observability = {}
    for raw_path in sorted(root.parent.glob("observability*/samples.jsonl")):
        samples = []
        for line in raw_path.open():
            try:
                samples.append(json.loads(line))
            except ValueError:
                continue
        if starts and ends:
            samples = [s for s in samples if min(starts) <= s.get("ts", 0) <= max(ends)]
        if not samples:
            continue
        role = samples[0].get("role", raw_path.parent.name)
        cropped = summarize_samples(samples, role)
        (raw_path.parent / "profiling-summary.json").write_text(json.dumps(cropped, indent=2) + "\n")
        observability[role] = cropped
        result.setdefault("diagnosis", {})[role] = diagnose(cropped, result)
    if observability:
        result["observability"] = observability
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
