#!/usr/bin/env python3
"""Write the long sessions of the AgentX dataset as files AgentX can replay.

AgentX can drop traces above --max-context-length but has no lower bound. The
GPU pool plus the host memory tier of the test node hold about 8.5M tokens, so a
run meant to reach KVCacheStore needs sessions whose contexts add up to more
than that. Run it with the interpreter of the AgentX environment:

  /data/qwen4-agentx-env/bin/python filter_long_traces.py \
      --src <traces.jsonl> --min-peak 524288 --out <empty directory>

The peak is what AgentX itself uses for its own filter: the largest
prompt plus requested output of a trace. AgentX's weka_trace loader takes one
trace per file, so every kept row becomes <row number>.json in the directory.
Replay the directory with:

  DATASET_FILE=<directory> bash run_agentx.sh <name> <concurrency> 900
"""
import argparse
import json
import pathlib
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="traces.jsonl of the public dataset")
    ap.add_argument("--min-peak", type=int, required=True, help="keep traces whose peak context is at least this")
    ap.add_argument("--out", required=True, help="directory for the kept traces; must be empty or absent")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty; the replay would mix in other traces")

    from aiperf.dataset.loader.weka_trace import WekaTrace, _trace_peak_context_length

    out.mkdir(parents=True, exist_ok=True)
    kept, peaks = 0, []
    with open(a.src, encoding="utf-8") as src:
        for i, line in enumerate(src):
            if not line.strip():
                continue
            peak = _trace_peak_context_length(WekaTrace.model_validate(json.loads(line)))
            if peak >= a.min_peak:
                (out / f"{i:04d}.json").write_text(line, encoding="utf-8")
                kept += 1
                peaks.append(peak)
    if not kept:
        sys.exit(f"no trace has a peak of at least {a.min_peak}")
    print(json.dumps({
        "kept": kept, "min_peak": a.min_peak, "mean_peak": round(sum(peaks) / kept),
        "min_kept_peak": min(peaks), "max_kept_peak": max(peaks), "out": str(out),
    }))


if __name__ == "__main__":
    main()
