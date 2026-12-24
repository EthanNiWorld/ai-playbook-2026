#!/usr/bin/env python3
"""Summarize official Terminal-Bench Harbor run results into a sanitized summary JSON.

Features:
- Merge multiple Harbor job output dirs (e.g. main run + infra-failure retry run); for each
  target task, prefer a trial that actually ran the model (agent_result tokens present)
  over an infra-only failure (exception before model execution).
- Extract rewards, CTRF subtest pass/fail counts and failed test names, phase timings,
  token usage (input / cache / uncached / output / reasoning), steps, and USD cost estimate.
- Enforce redaction & assert zero plaintext keys or workspace endpoints in output.

Usage:
    python summarize_official_run.py \
      --job-dir /path/to/job_root --job-name my-job \
      --job-dir /path/to/retry_root --job-name my-retry-job \
      --target-tasks bun-sourcemap-leak ... \
      --output-json ./summary.json
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path


def dur_sec(start, end):
    if not start or not end:
        return None
    s = start if isinstance(start, str) else None
    e = end if isinstance(end, str) else None
    if not s or not e:
        return None
    ds = datetime.fromisoformat(s.replace("Z", "+00:00"))
    de = datetime.fromisoformat(e.replace("Z", "+00:00"))
    return round((de - ds).total_seconds(), 1)


def redact(text: str) -> str:
    text = re.sub(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9._-]{8,}", "sk-***", text)
    text = re.sub(r"https?://llm-[A-Za-z0-9.-]+", "https://<endpoint>", text)
    return text


def parse_trial(rj: Path) -> dict:
    d = json.loads(rj.read_text(errors="replace"))
    tdir = rj.parent
    ar = d.get("agent_result") or {}
    reward = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    exc = (d.get("exception_info") or {}).get("exception_type")
    ctrf = None
    fails = []
    cp = tdir / "verifier" / "ctrf.json"
    if cp.exists():
        try:
            res = json.loads(cp.read_text(errors="replace")).get("results", {})
            sm = res.get("summary", {})
            ctrf = {k: sm.get(k) for k in ("tests", "passed", "failed")}
            for t in res.get("tests", []):
                if t.get("status") != "passed":
                    fails.append(redact(str(t.get("name"))))
        except Exception:
            pass
    steps = None
    reas = None
    tp = tdir / "agent" / "trajectory.json"
    if tp.exists():
        try:
            td = json.loads(tp.read_text(errors="replace"))
            fm = td.get("final_metrics", {}) or {}
            steps = fm.get("total_steps") or len(td.get("steps", []))
            reas = (fm.get("extra") or {}).get("total_reasoning_tokens")
        except Exception:
            pass
    in_tok = ar.get("n_input_tokens")
    cache_tok = ar.get("n_cache_tokens") or 0
    out_tok = ar.get("n_output_tokens")
    uncached = (in_tok - cache_tok) if in_tok is not None else None
    cost = None
    if uncached is not None and out_tok is not None:
        cost = round(uncached * 1.5 / 1e6 + cache_tok * 0.075 / 1e6 + out_tok * 4.5 / 1e6, 4)
    return {
        "task": d.get("task_name"),
        "task_dir": tdir.name.split("__")[0],
        "trial_dir_name": tdir.name,
        "model": ((d.get("agent_info") or {}).get("model_info") or {}).get("name"),
        "agent": (d.get("agent_info") or {}).get("name"),
        "started_at": d.get("started_at"),
        "finished_at": d.get("finished_at"),
        "env_setup_sec": dur_sec((d.get("environment_setup") or {}).get("started_at"), (d.get("environment_setup") or {}).get("finished_at")),
        "agent_setup_sec": dur_sec((d.get("agent_setup") or {}).get("started_at"), (d.get("agent_setup") or {}).get("finished_at")),
        "agent_exec_sec": dur_sec((d.get("agent_execution") or {}).get("started_at"), (d.get("agent_execution") or {}).get("finished_at")),
        "verifier_sec": dur_sec((d.get("verifier") or {}).get("started_at"), (d.get("verifier") or {}).get("finished_at")),
        "in_tokens": in_tok,
        "cache_tokens": cache_tok if in_tok is not None else None,
        "uncached_input_tokens": uncached,
        "out_tokens": out_tok,
        "reasoning_tokens": reas,
        "steps": steps,
        "reward": reward,
        "reward_valid": d.get("reward_valid"),
        "exception": exc,
        "ctrf_summary": ctrf,
        "failed_tests": fails,
        "estimated_api_cost_usd": cost,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-dir", action="append", required=True, help="Parent dir containing job dirs")
    ap.add_argument("--job-name", action="append", required=True, help="Job dir name(s), paired with --job-dir")
    ap.add_argument("--target-tasks", nargs="+", required=True, help="Exact task short names to include")
    ap.add_argument("--output-json", required=True)
    args = ap.parse_args()

    if len(args.job_dir) != len(args.job_name):
        raise SystemExit("--job-dir and --job-name count must match")

    best: dict[str, dict] = {}
    all_failed_infra: dict[str, list] = {}
    exec_map: dict[tuple, float] = {}
    for jd, jn in zip(args.job_dir, args.job_name):
        base = Path(jd) / jn
        for tdir in sorted(base.glob("*__*")):
            if not tdir.is_dir():
                continue
            rj = tdir / "result.json"
            if not rj.exists():
                continue
            rec = parse_trial(rj)
            short = rec["task_dir"]
            if short not in args.target_tasks:
                continue
            # regrade trials copy tokens/artifacts but reset agent_execution timing; keep real exec time map
            if rec.get("in_tokens") is not None and rec.get("agent_exec_sec") and rec["agent_exec_sec"] > 30:
                key = (short, rec["in_tokens"])
                exec_map[key] = max(exec_map.get(key, 0), rec["agent_exec_sec"])
            # prefer records with model execution; prefer valid rewards over None
            def rank(r):
                return (1 if r.get("in_tokens") is not None else 0, 1 if r.get("reward") is not None else 0)
            if rec.get("reward") is None:
                all_failed_infra.setdefault(short, []).append({"job": jn, "exc": rec["exception"], "in_tokens": rec["in_tokens"]})
            if short not in best or rank(rec) > rank(best[short]):
                best[short] = rec

    for short, rec in best.items():
        real_exec = exec_map.get((short, rec.get("in_tokens")))
        if real_exec is not None:
            rec["agent_exec_sec"] = round(real_exec, 1)

    tasks = [best[t] for t in args.target_tasks if t in best]
    missing = [t for t in args.target_tasks if t not in best]
    n = len(tasks)
    passed = sum(1 for t in tasks if t["reward"] == 1.0 or t["reward"] == 1)
    sub_pass = sum((t.get("ctrf_summary") or {}).get("passed") or 0 for t in tasks)
    sub_total = sum((t.get("ctrf_summary") or {}).get("tests") or 0 for t in tasks)
    tot_in = sum(t["in_tokens"] or 0 for t in tasks)
    tot_cache = sum(t["cache_tokens"] or 0 for t in tasks)
    tot_unc = sum(t["uncached_input_tokens"] or 0 for t in tasks)
    tot_out = sum(t["out_tokens"] or 0 for t in tasks)
    tot_reas = sum(t["reasoning_tokens"] or 0 for t in tasks)
    exec_times = [t["agent_exec_sec"] for t in tasks if t["agent_exec_sec"] is not None]
    cost_sum = sum(t["estimated_api_cost_usd"] or 0 for t in tasks)

    out = {
        "pricing_usd_per_1m_tokens_singapore": {"input_uncached": 1.5, "input_cached": 0.075, "output": 4.5},
        "target_task_count": len(args.target_tasks),
        "completed_tasks": n,
        "missing_tasks": missing,
        "official_pass_count": passed,
        "official_pass_rate": round(passed / n, 4) if n else None,
        "subtest_passed": sub_pass,
        "subtest_total": sub_total,
        "totals": {
            "in_tokens": tot_in,
            "cache_tokens": tot_cache,
            "uncached_input_tokens": tot_unc,
            "out_tokens": tot_out,
            "reasoning_tokens": tot_reas,
            "agent_exec_sec_mean": round(sum(exec_times) / len(exec_times), 1) if exec_times else None,
            "estimated_api_cost_usd": round(cost_sum, 2),
        },
        "superseded_infra_failures": all_failed_infra,
        "tasks": tasks,
    }
    s = json.dumps(out, ensure_ascii=False, indent=2)
    assert not re.search(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9._-]{8,}", s), "unredacted sk- key found in summary"
    assert "https://llm-" not in s and "http://llm-" not in s, "workspace endpoint found in summary"
    Path(args.output_json).write_text(s)
    print(f"Wrote {args.output_json}: {passed}/{n} official pass, subtests {sub_pass}/{sub_total}, est cost ${cost_sum:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
