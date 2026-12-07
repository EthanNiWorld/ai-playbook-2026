#!/usr/bin/env python3
"""Summarize scheduler evidence from SGLang logs without treating missing data as zero."""
import argparse
import datetime
import json
import re
import statistics


def stats(values):
    values = sorted(values)
    if not values:
        return {"count": 0}
    return {
        "count": len(values),
        "min": round(values[0], 3),
        "p50": round(statistics.median(values), 3),
        "p90": round(values[min(len(values) - 1, int(len(values) * 0.9))], 3),
        "max": round(values[-1], 3),
        "avg": round(statistics.mean(values), 3),
    }


def value(line, label):
    match = re.search(re.escape(label) + r":\s*([0-9.]+)", line)
    return float(match.group(1)) if match else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log")
    parser.add_argument("--role", choices=["prefill", "decode", "both"], required=True)
    parser.add_argument("--start")
    parser.add_argument("--end")
    args = parser.parse_args()
    start = datetime.datetime.strptime(args.start, "%Y-%m-%d %H:%M:%S") if args.start else None
    end = datetime.datetime.strptime(args.end, "%Y-%m-%d %H:%M:%S") if args.end else None
    fields = {
        "prefill": {
            "new_tokens": "#new-token",
            "cached_tokens": "#cached-token",
            "full_token_usage": "full token usage",
            "mamba_usage": "mamba usage",
            "running_requests": "#running-req",
            "queued_requests": "#queue-req",
            "pending_tokens": "#pending-token",
            "bootstrap_requests": "#bootstrap-req",
            "inflight_requests": "#inflight-req",
            "input_throughput": "input throughput (token/s)",
        },
        "decode": {
            "full_tokens": "#full token",
            "full_token_usage": "full token usage",
            "preallocated_usage": "pre-allocated usage",
            "running_requests": "#running-req",
            "preallocated_requests": "#prealloc-req",
            "transfer_requests": "#transfer-req",
            "retracted_requests": "#retracted-req",
            "queued_requests": "#queue-req",
            "generation_throughput": "gen throughput (token/s)",
        },
    }
    roles = ["prefill", "decode"] if args.role == "both" else [args.role]
    result = {"file": args.log, "start": args.start, "end": args.end}
    for role in roles:
        values = {key: [] for key in fields[role]}
        count = 0
        for line in open(args.log, errors="replace"):
            if role == "prefill" and "Prefill batch" not in line:
                continue
            if role == "decode" and "Decode batch" not in line:
                continue
            stamp = re.search(r"\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(?:[^\]]*)\]", line)
            if not stamp:
                continue
            current = datetime.datetime.strptime(stamp.group(1), "%Y-%m-%d %H:%M:%S")
            if start and current < start:
                continue
            if end and current > end:
                continue
            count += 1
            for key, label in fields[role].items():
                item = value(line, label)
                if item is not None:
                    values[key].append(item)
        result[role] = {"batch_count": count}
        for key, items in values.items():
            result[role][key] = stats(items)
        if role == "prefill":
            result[role]["cached_positive_batches"] = sum(x > 0 for x in values["cached_tokens"])
            new = sum(values["new_tokens"])
            cached = sum(values["cached_tokens"])
            result[role]["new_token_sum"] = round(new)
            result[role]["cached_token_sum"] = round(cached)
            result[role]["cached_fraction"] = round(cached / (new + cached), 4) if new + cached else None
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
