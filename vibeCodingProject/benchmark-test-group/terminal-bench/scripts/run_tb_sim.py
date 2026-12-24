#!/usr/bin/env python3
"""
qwen4-max 模拟 Terminal-Bench 4.1 评测 harness（干净隔离环境，无 Qoder 记忆/上下文）。

用法：
  python run_tb_sim.py [--module tb_tasks] [--ids id1,id2] [--workers 6] [--max-steps 30] [--model qwen4-max]
"""
import argparse
import importlib
import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

ENV_PATH = None
for p in SCRIPT_DIR.parents:
    if (p / ".env").is_file():
        ENV_PATH = p / ".env"
        break
if ENV_PATH:
    load_dotenv(ENV_PATH, override=False)

KEY_ENV = "DASHSCOPE_API_KEY_INTL_SG_TEST"
URL_ENV = "DASHSCOPE_API_KEY_INTL_SG_TEST_URL"
BASE_URL = os.environ.get(URL_ENV) or "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
API_KEY = os.environ.get(KEY_ENV)
if not API_KEY:
    sys.exit(f"Missing environment variable {KEY_ENV}")

SYSTEM_PROMPT = """You are a terminal agent solving one task in an isolated sandbox.
Environment: macOS (Darwin) with /bin/bash, python3 (Python 3.14 standard library, includes sqlite3, gzip, tarfile, unicodedata, zoneinfo, tomllib, ipaddress), git, and standard Unix tools on PATH. Your current working directory is an isolated task directory containing the task's input files.
Isolation rules: Work only inside your current working directory (except explicit absolute output paths requested by the task). Do NOT read or search files outside the task working directory (no searching the whole filesystem or user home directories).
Interaction protocol (strict):
- Each reply must contain EITHER exactly ONE ```bash code block with shell commands to run, OR the token TASK_COMPLETE (and no bash code block) when the task is fully done and you have verified your own outputs.
- If you output multiple bash code blocks, only the FIRST one is executed.
- After executing a bash block, you receive its exit code and combined stdout/stderr.
- Commands run non-interactively with a 60-second timeout. Use non-interactive options (e.g., local git config instead of interactive prompts).
- Never ask questions to the user; finish everything autonomously.
"""

BASH_RE = re.compile(r"```(?:bash|sh)\s*\n(.*?)```", re.S)


def run_cmd_group(argv, cwd, env, timeout):
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        argv, cwd=str(cwd), env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace",
        start_new_session=True,
    )
    try:
        out, _ = proc.communicate(timeout=timeout)
        rc, timed_out = proc.returncode, False
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            proc.kill()
        out, _ = proc.communicate()
        rc = -9
    dt = time.perf_counter() - t0
    return rc, out or "", timed_out, dt


def truncate_out(text, limit=12000):
    if len(text) <= limit:
        return text
    return f"{text[:8000]}\n...[TRUNCATED {len(text) - 11500} chars]...\n{text[-3500:]}"


def make_client():
    return OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=300)


def _call_llm(client, model, messages):
    resp, last_err = None, None
    model_dt, backoff_sum, n_retries = 0.0, 0.0, 0
    for attempt in range(9):
        t0 = time.perf_counter()
        try:
            resp = client.chat.completions.create(
                model=model, messages=messages, max_tokens=32768,
                extra_body={"preserve_thinking": False},
            )
            model_dt += time.perf_counter() - t0
            break
        except Exception as e:
            model_dt += time.perf_counter() - t0
            last_err = e
            n_retries += 1
            if attempt == 8:
                break
            b = random.uniform(0, min(45.0, 3.0 * (2 ** attempt)))
            backoff_sum += b
            time.sleep(b)
    err_str = f"{type(last_err).__name__}: {str(last_err)[:300]}" if last_err and resp is None else None
    return resp, err_str, model_dt, backoff_sum, n_retries


def run_task(task, out_root, sandbox_root, max_steps, model):
    tid = task["id"]
    t_dir = Path(sandbox_root) / tid
    work, home, tmp, shim = t_dir / "work", t_dir / "home", t_dir / "tmp", t_dir / "shim"
    for d in (work, home, tmp, shim):
        d.mkdir(parents=True, exist_ok=True)
    py_link = shim / "python3"
    if not py_link.exists():
        os.symlink(sys.executable, str(py_link))

    env = {
        "PATH": f"{shim}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
        "HOME": str(home), "TMPDIR": str(tmp),
        "LANG": "en_US.UTF-8", "LC_ALL": "en_US.UTF-8",
    }

    setup_py = t_dir / "_setup.py"
    setup_py.write_text(task.get("data", "") + "\n" + task["setup"], encoding="utf-8")
    s_rc, s_out, _, _ = run_cmd_group([sys.executable, str(setup_py)], work, env, 90)
    if s_rc != 0:
        return {
            "id": tid, "category": task.get("category", "unknown"), "tier": task.get("tier", "base"),
            "passed": False, "error": f"setup failed rc={s_rc}: {s_out[-400:]}",
            "steps": 0, "wall_s": 0.0, "tokens": {},
        }

    client = make_client()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": task["instruction"]}]
    stats = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0, "cached_tokens": 0, "api_calls": 0}
    model_time_s = retry_wait_s = exec_time_s = 0.0
    retries = steps = 0
    finished_by_agent = False
    no_cmd_streak = 0
    trace = []

    t_start = time.perf_counter()
    for step in range(1, max_steps + 1):
        steps = step
        try:
            resp, err_str, m_dt, b_dt, n_r = _call_llm(client, model, messages)
            model_time_s += m_dt
            retry_wait_s += b_dt
            retries += n_r
            if resp is None:
                trace.append({"type": "fatal_api_error", "step": step, "error": err_str})
                break
            u = resp.usage
            if u:
                stats["api_calls"] += 1
                stats["prompt_tokens"] += u.prompt_tokens or 0
                stats["completion_tokens"] += u.completion_tokens or 0
                stats["total_tokens"] += u.total_tokens or 0
                details = getattr(u, "completion_tokens_details", None)
                if details is not None and getattr(details, "reasoning_tokens", None):
                    stats["reasoning_tokens"] += details.reasoning_tokens or 0
                pd = getattr(u, "prompt_tokens_details", None)
                if pd is not None and getattr(pd, "cached_tokens", None):
                    stats["cached_tokens"] += pd.cached_tokens or 0
            content = resp.choices[0].message.content or ""
            messages.append({"role": "assistant", "content": content})
            blocks = BASH_RE.findall(content)
            if blocks:
                no_cmd_streak = 0
                code = blocks[0]
                extra_note = "" if len(blocks) == 1 else f"\n[Note: {len(blocks)} bash blocks detected; only the first was executed.]"
                rc, out, timed_out, dt = run_cmd_group(["/bin/bash", "-c", code], work, env, 60)
                exec_time_s += dt
                status_line = f"exit_code={rc}" + (" (TIMEOUT after 60s)" if timed_out else "")
                feedback = f"{status_line}\n{truncate_out(out) if out else '(no output)'}{extra_note}"
                trace.append({"step": step, "cmd": code, "rc": rc, "time_s": round(dt, 3), "out_tail": out[-800:]})
                messages.append({"role": "user", "content": feedback})
            else:
                trace.append({"step": step, "assistant_tail": content[-500:]})
                if "TASK_COMPLETE" in content:
                    finished_by_agent = True
                    break
                no_cmd_streak += 1
                messages.append({"role": "user", "content": "Protocol reminder: output exactly ONE ```bash code block to execute a command, or TASK_COMPLETE when done."})
                if no_cmd_streak >= 5:
                    break
        except Exception as step_exc:
            trace.append({"step": step, "harness_error": f"{type(step_exc).__name__}: {str(step_exc)[:300]}"})
            messages.append({"role": "user", "content": "An internal error occurred while handling your command output. Inspect the current directory state and continue with simpler commands."})

    agent_wall_s = time.perf_counter() - t_start

    verify_py = t_dir / "_verify.py"
    verify_py.write_text(task.get("data", "") + "\n" + task["verify"], encoding="utf-8")
    try:
        v_rc, v_out, _, verify_s = run_cmd_group([sys.executable, str(verify_py)], work, env, 120)
        passed = (v_rc == 0)
        failure_reason = "" if passed else truncate_out(v_out.strip(), 700)
    except Exception as ve:
        verify_s, passed, failure_reason = 0.0, False, f"verify runner error: {type(ve).__name__}: {ve}"
    wall_s = time.perf_counter() - t_start

    out_root = Path(out_root)
    rec = {
        "id": tid, "category": task.get("category", "unknown"), "tier": task.get("tier", "base"),
        "passed": passed, "failure_reason": failure_reason,
        "finished_by_agent": finished_by_agent, "steps": steps,
        "wall_s": round(wall_s, 3), "agent_wall_s": round(agent_wall_s, 3), "verify_s": round(verify_s, 3),
        "model_time_s": round(model_time_s, 3), "exec_time_s": round(exec_time_s, 3), "retry_wait_s": round(retry_wait_s, 3),
        "tokens": stats, "retries": retries,
    }
    (out_root / "results").mkdir(parents=True, exist_ok=True)
    (out_root / "traces").mkdir(parents=True, exist_ok=True)
    (out_root / "results" / f"{tid}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_root / "traces" / f"{tid}.json").write_text(json.dumps({"task_id": tid, "trace": trace}, ensure_ascii=False, indent=2), encoding="utf-8")
    client.close()
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--module", default="tb_tasks")
    ap.add_argument("--ids", default="", help="逗号分隔的任务 id 子集")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-steps", type=int, default=30)
    ap.add_argument("--model", default="qwen4-max")
    args = ap.parse_args()

    tmod = importlib.import_module(args.module)
    all_tasks = tmod.TASKS
    if args.ids:
        wanted = set(x.strip() for x in args.ids.split(",") if x.strip())
        all_tasks = [t for t in all_tasks if t["id"] in wanted]

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_root = SCRIPT_DIR.parent / "results" / "runs" / f"run_{run_id}"
    (out_root / "results").mkdir(parents=True, exist_ok=True)
    (out_root / "traces").mkdir(parents=True, exist_ok=True)

    sandbox_root = tempfile.mkdtemp(prefix=f"tb41sim_{run_id}_", dir="/tmp")
    meta = {
        "run_id": run_id, "module": args.module, "model": args.model,
        "endpoint_region": "ap-southeast-1 (Alibaba Cloud Model Studio International, Singapore; paired URL from env)",
        "key_env": KEY_ENV, "url_env": URL_ENV if os.environ.get(URL_ENV) else "fallback dashscope-intl public endpoint",
        "sandbox_root": sandbox_root, "workers": args.workers, "max_steps": args.max_steps,
        "llm_params": {"max_tokens": 32768, "preserve_thinking": False, "reasoning_effort": "default(high)"},
        "isolation": "Fresh /tmp sandbox per task, isolated HOME/TMPDIR, minimal env (no Qoder/AI-KB env vars), fresh conversation per task, no memory/knowledge-base context, verifier scripts outside sandbox.",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    (out_root / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[START] model={args.model} module={args.module} tasks={len(all_tasks)} workers={args.workers} sandbox={sandbox_root}", flush=True)
    all_t0 = time.perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_task, t, out_root, sandbox_root, args.max_steps, args.model): t["id"] for t in all_tasks}
        for i, fut in enumerate(as_completed(futs), 1):
            tid = futs[fut]
            try:
                rec = fut.result()
            except Exception as e:
                rec = {"id": tid, "passed": False, "tier": "unknown", "error": f"harness exception: {e}", "tokens": {}, "wall_s": 0.0}
            results.append(rec)
            tk = rec.get("tokens", {})
            print(f"[{i}/{len(all_tasks)}] {tid}: {'PASS' if rec.get('passed') else 'FAIL'} "
                  f"steps={rec.get('steps')} wall={rec.get('wall_s', 0):.1f}s total_tok={tk.get('total_tokens', 0)} "
                  f"(p={tk.get('prompt_tokens', 0)}, c={tk.get('completion_tokens', 0)})", flush=True)
            if not rec.get("passed"):
                print(f"    reason: {rec.get('failure_reason', rec.get('error', ''))[:300]}", flush=True)

    overall_wall_s = time.perf_counter() - all_t0
    order = {t["id"]: i for i, t in enumerate(all_tasks)}
    results.sort(key=lambda r: order.get(r["id"], 999))
    tok_keys = ["prompt_tokens", "completion_tokens", "total_tokens", "reasoning_tokens", "cached_tokens"]
    tok_sum = {k: sum(r.get("tokens", {}).get(k, 0) for r in results) for k in tok_keys}
    passed_n = sum(1 for r in results if r.get("passed"))
    summary = {
        "meta": meta, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "score": {"passed": passed_n, "total": len(all_tasks), "pass_rate_pct": round(100.0 * passed_n / len(all_tasks), 2)},
        "tokens_total": tok_sum,
        "timing_seconds": {
            "overall_wall_s": round(overall_wall_s, 2),
            "sum_task_wall_s": round(sum(r.get("wall_s", 0) for r in results), 2),
        },
        "per_task": results,
    }
    (out_root / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_root / "DONE").write_text(f"exit=0\nfinished_at={summary['finished_at_utc']}\n", encoding="utf-8")
    print(f"[ALL DONE] score={passed_n}/{len(all_tasks)} ({summary['score']['pass_rate_pct']}%) "
          f"overall_wall={overall_wall_s:.1f}s total_tokens={tok_sum['total_tokens']} out={out_root}", flush=True)


if __name__ == "__main__":
    main()
