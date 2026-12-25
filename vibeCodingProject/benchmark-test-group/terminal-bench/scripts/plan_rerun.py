#!/usr/bin/env python3
"""Build a rerun plan from existing Harbor job directories.

A sample counts as done only when it has a verifier reward. Everything else (never
started, interrupted, model ran but unscored) is a gap that must be rerun with the
model; interrupted trials must never be regraded because their container state is gone.

The plan is derived from the full task list, not from the failed trials, and the script
asserts that the per-task gaps add up to (k * tasks - valid samples) so nothing can be
left out by mistake.

Output: a table, a JSON file, and one line per gap size that can be pasted into a
run_tb_official.py invocation:

    K=2 TASKS=task-a,task-b
"""

import argparse
import collections
import json
import sys
from pathlib import Path

# Why a trial without a reward is missing. Only the category is reported.
def gap_reason(d: dict) -> str:
    ar = d.get("agent_result") or {}
    exc = (d.get("exception_info") or {}).get("exception_type") or "NoResult"
    if ar.get("n_input_tokens") is None:
        return "not_started_or_interrupted"
    return "interrupted" if exc == "CancelledError" else "model_ran_unscored"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks-dir", required=True, help="Directory holding every task; defines the full task list")
    ap.add_argument("--search-root", action="append", required=True,
                    help="Job directory tree to scan for <job>/<trial>/result.json (repeatable)")
    ap.add_argument("--k", type=int, default=3, help="Target samples per task")
    ap.add_argument("--exclude", action="append", default=[], help="Tasks left out on purpose, e.g. GPU tasks (repeatable)")
    ap.add_argument("--output-json")
    args = ap.parse_args()

    tasks = sorted(p.name for p in Path(args.tasks_dir).iterdir() if (p / "task.toml").exists())
    tasks = [t for t in tasks if t not in args.exclude]
    if not tasks:
        print("ERROR: no tasks found", file=sys.stderr)
        return 2

    valid = collections.Counter()
    gaps = collections.defaultdict(list)
    seen = set()
    for root in args.search_root:
        for rj in sorted(Path(root).rglob("result.json")):
            key = rj.resolve()
            if key in seen:
                continue
            seen.add(key)
            try:
                d = json.loads(rj.read_text(errors="replace"))
            except Exception:
                continue
            task = (d.get("task_name") or rj.parent.name.split("__")[0]).split("/")[-1]
            if task not in tasks:
                continue
            reward = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
            if reward is not None:
                valid[task] += 1
            else:
                gaps[task].append({"trial": rj.parent.name, "reason": gap_reason(d)})

    need = {t: max(0, args.k - valid[t]) for t in tasks}
    total_gap = sum(need.values())
    expected = args.k * len(tasks) - sum(min(v, args.k) for v in valid.values())
    assert total_gap == expected, f"gap mismatch: {total_gap} != {expected}"

    by_size = collections.defaultdict(list)
    for t, n in need.items():
        if n:
            by_size[n].append(t)

    print(f"tasks={len(tasks)} k={args.k} valid={sum(min(v, args.k) for v in valid.values())} "
          f"target={args.k * len(tasks)} gap={total_gap}")
    complete = sum(1 for t in tasks if need[t] == 0)
    print(f"complete_tasks={complete} incomplete_tasks={len(tasks) - complete}")
    print()
    print(f"{'task':40s} {'valid':>5s} {'need':>4s}  missing trials")
    for t in tasks:
        if need[t]:
            detail = "; ".join(f"{g['trial'][-6:]}={g['reason']}" for g in gaps[t]) or "no trial recorded"
            print(f"{t:40s} {min(valid[t], args.k):5d} {need[t]:4d}  {detail}")
    print()
    for n in sorted(by_size):
        print(f"K={n} TASKS={','.join(sorted(by_size[n]))}")
    over = {t: valid[t] for t in tasks if valid[t] > args.k}
    if over:
        print(f"NOTE: more than k valid samples for {sorted(over)}; the summarizer keeps all of them, cap it when reporting")

    if args.output_json:
        plan = {"k": args.k, "tasks": len(tasks), "valid": sum(min(v, args.k) for v in valid.values()),
                "gap": total_gap, "need": need,
                "groups": {str(n): sorted(v) for n, v in by_size.items()},
                "missing_trials": gaps}
        Path(args.output_json).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
