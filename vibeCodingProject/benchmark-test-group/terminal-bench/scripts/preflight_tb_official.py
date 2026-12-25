#!/usr/bin/env python3
"""Per-task preflight for an official Terminal-Bench run (executed on the Harbor host).

Each task gets one probe trial launched through run_tb_official.py, so the API key is
injected via environment exactly as in the formal run. The trial result is then sorted
into a failure category, which surfaces environment problems (network, dependency
install, unsupported agent capability) before a long multi-sample run is started.

  --mode setup (default): the agent is capped at one step, so the probe stops right after
                          environment build, agent setup and the first model request.
  --mode score:           a normal single-sample run; rewards double as a first
                          full-coverage score.

Only exception *types* and counts are reported; exception messages, command lines and
endpoint URLs are never printed. Exit code 0 when every task has a verifier result,
2 otherwise.
"""

import argparse
import json
import subprocess
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WRAPPER = Path(__file__).resolve().with_name("run_tb_official.py")

# Category -> (blocking?, hint). Anything not "ok" means the task cannot be trusted
# in a formal run until the cause is fixed.
CATEGORIES = {
    "ok": (False, "reached the model and got a verifier result"),
    "unscored": (True, "model ran but no verifier result; check verifier timeout or crash"),
    "capability_unsupported": (True, "agent rejected the task before the model started; needs an agent with the required capability"),
    "agent_setup_timeout": (True, "agent setup (dependency install) timed out; check network path / proxy for the setup commands"),
    "env_or_setup_failed": (True, "environment build or agent setup failed before the model started"),
    "agent_exit_nonzero": (True, "agent process exited abnormally; often model API or proxy connectivity"),
    "agent_timeout": (False, "model hit the agent timeout; scored from the final state"),
    "interrupted": (True, "trial was cancelled (service stop or shutdown); rerun it, never regrade it"),
    "not_started": (True, "no agent result recorded; the trial never started or was cancelled at start"),
    "unknown": (True, "unclassified result; inspect the trial directory"),
}


def classify(d: dict) -> str:
    ar = d.get("agent_result") or {}
    reward = ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    exc = (d.get("exception_info") or {}).get("exception_type") or ""
    msg = str((d.get("exception_info") or {}).get("exception_message") or "")
    ran = ar.get("n_input_tokens") is not None
    if "does not support" in msg and "capabilities" in msg:
        return "capability_unsupported"
    # Harbor's own shutdown path leaves these when a run is stopped mid-flight.
    if exc == "CancelledError" or "different Context" in msg or "event loop" in msg:
        return "interrupted"
    if reward is not None:
        return "agent_timeout" if exc == "AgentTimeoutError" else "ok"
    if exc == "CancelledError":
        return "interrupted"
    if exc == "VerifierTimeoutError" or (ran and not exc):
        return "unscored"
    if ran:
        return "agent_exit_nonzero"
    if exc == "AgentSetupTimeoutError":
        return "agent_setup_timeout"
    if exc:
        return "env_or_setup_failed"
    return "not_started"


def task_facts(task_dir: Path) -> dict:
    facts = {"cpus": None, "memory_gb": None, "skills": False}
    try:
        cfg = tomllib.loads((task_dir / "task.toml").read_text(errors="replace"))
    except Exception:
        return facts
    env = cfg.get("environment") or {}
    facts["cpus"] = env.get("cpus")
    facts["memory_gb"] = env.get("memory_gb")
    facts["skills"] = "skills_dir" in json.dumps(cfg)
    return facts


def run_probe(task: str, args, out_root: Path) -> dict:
    job = out_root / task
    job_name = f"preflight-{args.mode}-{task}"
    # Harbor writes <output-dir>/<job-name>/<task>__<id>/result.json.
    existing = sorted((job / job_name).glob(f"{task}__*/result.json"))
    rj = existing[-1] if existing and not args.force else None
    if rj is None:
        cmd = [
            sys.executable, str(WRAPPER),
            "--tasks-dir", args.tasks_dir, "--dotenv", args.dotenv,
            "--key-env-name", args.key_env_name, "--url-env-name", args.url_env_name,
            "--harbor-bin", args.harbor_bin,
            "--n-samples", "1", "--concurrency", "1",
            "--output-dir", str(job), "--job-name", job_name,
            "--include", task,
        ]
        if args.mode == "setup":
            cmd += ["--agent-step-limit", "1"]
        for kv in args.wrapper_arg:
            name, _, value = kv.partition("=")
            cmd += [name if name.startswith("--") else "--" + name, value]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.task_timeout)
        matches = sorted((job / job_name).glob(f"{task}__*/result.json"))
        rj = matches[-1] if matches else None
        if rj is None:
            return {"task": task, "category": "env_or_setup_failed", "exception": "NoResult",
                    "wrapper_rc": proc.returncode, "reward": None, "model_ran": False}
    d = json.loads(rj.read_text(errors="replace"))
    ar = d.get("agent_result") or {}
    return {
        "task": task,
        "category": classify(d),
        "exception": (d.get("exception_info") or {}).get("exception_type"),
        "reward": ((d.get("verifier_result") or {}).get("rewards") or {}).get("reward"),
        "model_ran": ar.get("n_input_tokens") is not None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks-dir", required=True)
    ap.add_argument("--dotenv", required=True, help="Env file read with python-dotenv by the wrapper")
    ap.add_argument("--key-env-name", default="OPENAI_API_KEY")
    ap.add_argument("--url-env-name", default="OPENAI_BASE_URL")
    ap.add_argument("--harbor-bin", default="harbor")
    ap.add_argument("--mode", choices=["setup", "score"], default="setup")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--concurrency", type=int, default=4, help="Tasks probed in parallel (each probe is a single trial)")
    ap.add_argument("--include", action="append", default=[], help="Probe only these tasks (repeatable)")
    ap.add_argument("--exclude", action="append", default=[], help="Skip these tasks (repeatable, e.g. GPU tasks)")
    ap.add_argument("--wrapper-arg", action="append", default=[], metavar="NAME=VALUE",
                    help="Forward one option to run_tb_official.py, e.g. reasoning-effort=xhigh or extra-ak=version=3.1.0")
    ap.add_argument("--task-timeout", type=int, default=3 * 3600, help="Seconds before one probe is abandoned")
    ap.add_argument("--force", action="store_true", help="Rerun probes whose result already exists")
    args = ap.parse_args()

    tasks_dir = Path(args.tasks_dir)
    names = sorted(p.name for p in tasks_dir.iterdir() if (p / "task.toml").exists())
    names = [n for n in names if (not args.include or n in args.include) and n not in args.exclude]
    if not names:
        print("ERROR: no tasks selected", file=sys.stderr)
        return 2
    out_root = Path(args.output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as ex:
        rows = list(ex.map(lambda t: run_probe(t, args, out_root), names))

    for r in rows:
        r.update({k: v for k, v in task_facts(tasks_dir / r["task"]).items() if v})
    blocking = [r for r in rows if CATEGORIES[r["category"]][0]]
    counts = {}
    for r in rows:
        counts[r["category"]] = counts.get(r["category"], 0) + 1

    print(f"mode={args.mode} tasks={len(rows)} with_verifier_result={len(rows) - len(blocking)} blocking={len(blocking)}")
    for cat, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"  {cat:24s} {n:3d}  {CATEGORIES[cat][1]}")
    print()
    print(f"{'task':40s} {'category':24s} {'exception':26s} reward")
    for r in sorted(rows, key=lambda r: (not CATEGORIES[r["category"]][0], r["category"], r["task"])):
        print(f"{r['task']:40s} {r['category']:24s} {str(r['exception']):26s} {r['reward']}")

    scored = [r for r in rows if r["reward"] is not None]
    summary = {
        "mode": args.mode,
        "tasks": len(rows),
        "counts": counts,
        "blocking_tasks": sorted(r["task"] for r in blocking),
        "scored": len(scored),
        "passed": sum(1 for r in scored if r["reward"] == 1),
        "skills_tasks": sorted(r["task"] for r in rows if r.get("skills")),
        "rows": rows,
    }
    (out_root / f"preflight-{args.mode}-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 2 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
