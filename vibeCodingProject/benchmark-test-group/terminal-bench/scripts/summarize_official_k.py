#!/usr/bin/env python3
"""Summarize official Terminal-Bench runs with n_samples = k (pass@1 mean over k samples).

- Merges main Harbor job dirs and regrade output dirs (regrade only re-runs the official
  verifier on an already-finished model run; model tokens are inherited unchanged).
- Deduplicates records that belong to the same model run by (task_short, in_tokens, out_tokens).
  Multiple regrades of the same model run collapse to ONE trial; a trial is only chosen as
  scored when reward is not None. Never picks best-of-k: every distinct model run counts.
- Infra failures before model execution (in_tokens is None) are listed separately as
  infra_failures and do not enter pass-rate numerator/denominator; model runs that executed
  the model but got reward=0 are always counted as failures in the denominator.
- Pricing (Singapore list USD): uncached input $1.5/M, cached input $0.075/M, output $4.5/M.
- Redacts secrets/workspace URLs in text fields and asserts none remain in output JSON.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

SK_RE = re.compile(r"(?<![A-Za-z0-9])sk-[A-Za-z0-9._-]{8,}")
WS_RE = re.compile(r"https?://llm-[A-Za-z0-9.-]+")


def redact(text: str) -> str:
    text = SK_RE.sub("sk-***", text)
    text = WS_RE.sub("https://<endpoint>", text)
    return text


def dur_sec(start, end):
    if not start or not end or not isinstance(start, str) or not isinstance(end, str):
        return None
    ds = datetime.fromisoformat(start.replace("Z", "+00:00"))
    de = datetime.fromisoformat(end.replace("Z", "+00:00"))
    return round((de - ds).total_seconds(), 1)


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
    short = (d.get("task_name") or tdir.name.split("__")[0]).split("/")[-1]
    exec_sec = dur_sec((d.get("agent_execution") or {}).get("started_at"), (d.get("agent_execution") or {}).get("finished_at"))
    is_regrade = ("regrade" in str(tdir)) or ("regrade" in str(d.get("job_name") or ""))
    return {
        "task_short": short,
        "task_name": d.get("task_name"),
        "trial_dir_name": tdir.name,
        "path": str(rj),
        "model": ((d.get("agent_info") or {}).get("model_info") or {}).get("name"),
        "agent": (d.get("agent_info") or {}).get("name"),
        "started_at": d.get("started_at"),
        "finished_at": d.get("finished_at"),
        "env_setup_sec": dur_sec((d.get("environment_setup") or {}).get("started_at"), (d.get("environment_setup") or {}).get("finished_at")),
        "agent_setup_sec": dur_sec((d.get("agent_setup") or {}).get("started_at"), (d.get("agent_setup") or {}).get("finished_at")),
        "agent_exec_sec": exec_sec,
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
        "via_regrade": bool(is_regrade),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--search-root", action="append", required=True, help="Directory tree containing trial result.json files (repeatable)")
    ap.add_argument("--target-tasks", nargs="+", required=True)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--output-json", required=True)
    args = ap.parse_args()

    raw = []
    seen_paths = set()
    for root in args.search_root:
        rp = Path(root)
        if not rp.exists():
            continue
        for rj in rp.rglob("result.json"):
            key = str(rj.resolve())
            if key in seen_paths:
                continue
            seen_paths.add(key)
            try:
                raw.append(parse_trial(rj))
            except Exception:
                continue

    # Link regrade records back to their exact source trial directory so tokens/cost
    # are inherited from the real model run and never double-counted or misclassified.
    by_tdir_name = {r["trial_dir_name"]: r for r in raw if not r["via_regrade"]}
    for r in raw:
        if not r["via_regrade"]:
            continue
        orig_name = r["trial_dir_name"][:-len("__regrade")] if r["trial_dir_name"].endswith("__regrade") else None
        src = by_tdir_name.get(orig_name) if orig_name else None
        if src is not None:
            for field in (
                "in_tokens", "out_tokens", "cache_tokens", "uncached_input_tokens",
                "reasoning_tokens", "steps", "agent_exec_sec", "estimated_api_cost_usd",
            ):
                r[field] = src[field]

    exec_map = {}
    groups: dict[tuple, list[dict]] = {}
    infra_fails = []
    for rec in raw:
        if rec["in_tokens"] is not None and rec["agent_exec_sec"] and rec["agent_exec_sec"] > 30:
            k0 = (rec["task_short"], rec["in_tokens"], rec["out_tokens"])
            exec_map[k0] = max(exec_map.get(k0, 0.0), rec["agent_exec_sec"])
        if rec["in_tokens"] is None:
            infra_fails.append(rec)
            continue
        k0 = (rec["task_short"], rec["in_tokens"], rec["out_tokens"])
        groups.setdefault(k0, []).append(rec)

    # pick one representative per distinct model run: prefer scored record
    model_runs = []
    for k0, cands in groups.items():
        cands_sorted = sorted(cands, key=lambda r: (r["reward"] is not None, r.get("finished_at") or ""))
        chosen = dict(cands_sorted[-1])
        real_exec = exec_map.get(k0)
        if real_exec is not None:
            chosen["agent_exec_sec"] = round(real_exec, 1)
        model_runs.append(chosen)

    by_task = {t: [] for t in args.target_tasks}
    for rec in model_runs:
        if rec["task_short"] in by_task:
            by_task[rec["task_short"]].append(rec)
    for t in by_task:
        by_task[t].sort(key=lambda r: (r["started_at"] or "", r["in_tokens"]))

    per_task = {}
    for t, runs in by_task.items():
        scored = [r for r in runs if r["reward"] is not None]
        rews = [float(r["reward"]) for r in scored]
        ctrf_p = sum((r["ctrf_summary"] or {}).get("passed") or 0 for r in scored)
        ctrf_t = sum((r["ctrf_summary"] or {}).get("tests") or 0 for r in scored)
        per_task[t] = {
            "model_runs": len(runs),
            "scored_runs": len(scored),
            "reward_sum": round(sum(rews), 4),
            "mean_reward": round(sum(rews) / len(rews), 4) if rews else None,
            "ctrf_passed": ctrf_p,
            "ctrf_tests": ctrf_t,
            "via_regrade_count": sum(1 for r in scored if r["via_regrade"]),
            "unscored_model_runs": [r["trial_dir_name"] for r in runs if r["reward"] is None],
        }

    all_valid_trials = [r for runs in by_task.values() for r in runs if r["reward"] is not None]
    tot_rew = sum(float(r["reward"]) for r in all_valid_trials)
    micro = round(tot_rew / len(all_valid_trials), 6) if all_valid_trials else None
    task_means = [v["mean_reward"] for v in per_task.values() if v["mean_reward"] is not None]
    macro = round(sum(task_means) / len(task_means), 6) if task_means else None

    cost_all_runs = round(sum(r["estimated_api_cost_usd"] or 0 for r in model_runs), 4)
    in_all = sum(r["in_tokens"] or 0 for r in model_runs)
    cache_all = sum(r["cache_tokens"] or 0 for r in model_runs)
    out_all = sum(r["out_tokens"] or 0 for r in model_runs)
    reas_all = sum(r["reasoning_tokens"] or 0 for r in model_runs)
    exec_vals = [r["agent_exec_sec"] for r in model_runs if r["agent_exec_sec"] is not None]
    steps_vals = [r["steps"] for r in model_runs if r["steps"] is not None]

    out = {
        "k_target": args.k,
        "target_task_count": len(args.target_tasks),
        "distinct_model_runs": len(model_runs),
        "total_valid_scored_trials": len(all_valid_trials),
        "micro_mean_reward": micro,
        "macro_mean_of_task_means": macro,
        "overall_pass_rate_percent": round(micro * 100, 2) if micro is not None else None,
        "infra_failures_count": len(infra_fails),
        "infra_failures_summary": [{"task_short": r["task_short"], "exception": r["exception"], "trial": r["trial_dir_name"]} for r in infra_fails],
        "token_usage": {
            "input_total": in_all,
            "cache_total": cache_all,
            "uncached_input_total": in_all - cache_all,
            "cache_hit_rate_pct": round(cache_all * 100 / in_all, 2) if in_all else None,
            "output_total": out_all,
            "reasoning_total": reas_all,
        },
        "agent_exec_sec_mean": round(sum(exec_vals) / len(exec_vals), 1) if exec_vals else None,
        "steps_mean": round(sum(steps_vals) / len(steps_vals), 1) if steps_vals else None,
        "estimated_api_cost_usd_all_runs": cost_all_runs,
        "per_task": per_task,
        "trials": model_runs,
    }
    s = json.dumps(out, ensure_ascii=False, indent=2)
    s = redact(s)
    assert not SK_RE.search(s), "unredacted sk- key found"
    assert not WS_RE.search(s), "unredacted workspace endpoint found"
    Path(args.output_json).write_text(s, encoding="utf-8")
    print(f"tasks={out['target_task_count']} model_runs={out['distinct_model_runs']} scored_trials={out['total_valid_scored_trials']} micro_pass={out['overall_pass_rate_percent']}% cost=${cost_all_runs}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
