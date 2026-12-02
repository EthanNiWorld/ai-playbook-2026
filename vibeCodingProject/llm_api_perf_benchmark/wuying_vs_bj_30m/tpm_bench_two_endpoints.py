"""
qwen4-max · 30M TPM 闭环压测 · 无影网关 vs 百炼北京 workspace 对比
====================================================================
负载与 qwen3.8-max-100M-TPM-TEST/qwen38_max_tpm_benchmark.py 完全一致（直接复用其上下文构造）：
  - 按时长运行 + 闭环控制并发，把总吞吐锁定在目标 TPM（默认 30,000,000）
  - 单请求输入 ~60000 tok + 输出 ~600 tok，会话内多轮前缀复用 context cache
  - 会话唯一 salt 防止跨会话共享缓存，还原真实命中曲线（round0 miss → round1+ hit）
  - 预热保护 + 温和渐进加并发；出现限流错误时回退并发

运行
  python tpm_bench_two_endpoints.py --profile wuying  --target-tpm 30000000 --duration 600
  python tpm_bench_two_endpoints.py --profile bj_test --target-tpm 30000000 --duration 600

--profile 取值（凭据来自项目根 .env，仅打印域名后两段，不落盘完整端点）：
  wuying  : wy-API-Host / wy-API-Key
  bj_test : DASHSCOPE_API_KEY_INTL_BJ_TEST_URL / DASHSCOPE_API_KEY_INTL_BJ_TEST
"""

import os
import re
import sys
import json
import time
import asyncio
import argparse
import random
import statistics
from collections import deque
from dataclasses import dataclass
from typing import List, Dict, Optional

import httpx
from dotenv import load_dotenv
from openai import AsyncOpenAI

_ENV_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
load_dotenv(_ENV_PATH)

# 复用既有 30M 压测的负载构造，保证两次测试工况可比
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "qwen3.8-max-100M-TPM-TEST"))
from qwen38_max_tpm_benchmark import (  # noqa: E402
    SYSTEM_PROMPT, OPENING_TASKS, FOLLOWUP_QUESTIONS,
    build_context, classify_error, percentile, geometric_turns,
)

PROFILES = {
    "wuying": ("wy-API-Host", "wy-API-Key"),
    "bj_test": ("DASHSCOPE_API_KEY_INTL_BJ_TEST_URL", "DASHSCOPE_API_KEY_INTL_BJ_TEST"),
    "cn_test": ("DASHSCOPE_API_KEY_CN_URL", "DASHSCOPE_API_KEY_CN_TEST"),
    "token_plan": ("token-plan-url", "token-plan-api-key"),
}

_URL_RE = re.compile(r"https?://\S+")


def scrub(text: str) -> str:
    """错误文本脱敏：去掉 URL（含 workspace 级端点），截断。"""
    return _URL_RE.sub("<url>", text)[:300]


def host_tail(url: str) -> str:
    """仅取域名后两段用于控制台展示。"""
    m = re.match(r"https?://([^/]+)", url or "")
    if not m:
        return "?"
    parts = m.group(1).split(".")
    return ".".join(parts[-2:])


@dataclass
class TurnResult:
    session_id: int
    turn_index: int
    success: bool
    t_start: float = 0.0                      # 本轮发起时刻（相对压测开始，s）
    ttft: float = 0.0                         # 首 token 延迟（s）
    latency: float = 0.0                      # 端到端延迟（s）
    gen_time: float = 0.0                     # 首 token → 末 token 生成耗时（s）
    tps: float = 0.0                          # 单请求生成速率（tok/s）
    tpot_ms: float = 0.0                      # 每输出 token 平均耗时（ms）
    prompt_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    content: str = ""
    error: Optional[str] = None
    err_kind: str = ""


# ---------------------------------------------------------------------------
# 单轮请求：流式逐 chunk 精确计时
# ---------------------------------------------------------------------------
async def measure_turn(client: AsyncOpenAI, model: str, session_id: int, turn_index: int,
                       messages: List[Dict[str, str]], max_tokens: int,
                       enable_thinking: bool, t_start: float) -> TurnResult:
    kwargs = dict(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=1.0,
        stream=True,
        stream_options={"include_usage": True},
        extra_body={"enable_thinking": enable_thinking},
    )
    try:
        start = time.perf_counter()
        first_token_time: Optional[float] = None
        last_token_time: Optional[float] = None
        prompt_tokens = output_tokens = cached_tokens = 0
        chunk_count = 0
        content_parts: List[str] = []

        stream = await client.chat.completions.create(**kwargs)
        async for chunk in stream:
            now = time.perf_counter()
            if chunk.usage:
                prompt_tokens = chunk.usage.prompt_tokens or 0
                output_tokens = chunk.usage.completion_tokens or 0
                details = getattr(chunk.usage, "prompt_tokens_details", None)
                if details is not None:
                    cached_tokens = getattr(details, "cached_tokens", 0) or 0
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            reasoning = getattr(delta, "reasoning_content", None)
            content = delta.content
            if reasoning or content:
                if first_token_time is None:
                    first_token_time = now
                last_token_time = now
                chunk_count += 1
                if content:
                    content_parts.append(content)

        if first_token_time is None or last_token_time is None:
            return TurnResult(session_id, turn_index, False, t_start,
                              prompt_tokens=prompt_tokens, output_tokens=output_tokens,
                              error=f"no tokens received (output_tokens={output_tokens})",
                              err_kind="other")

        ttft = first_token_time - start
        latency = last_token_time - start
        gen_time = max(last_token_time - first_token_time, 1e-6)
        n_out = output_tokens if output_tokens > 0 else chunk_count
        return TurnResult(
            session_id, turn_index, True, t_start,
            ttft=ttft, latency=latency, gen_time=gen_time,
            tps=n_out / gen_time, tpot_ms=gen_time / max(n_out - 1, 1) * 1000,
            prompt_tokens=prompt_tokens, output_tokens=n_out, cached_tokens=cached_tokens,
            content="".join(content_parts),
        )
    except Exception as e:
        return TurnResult(session_id, turn_index, False, t_start,
                          error=scrub(f"{type(e).__name__}: {e}"),
                          err_kind=classify_error(e))


# ---------------------------------------------------------------------------
# 吞吐度量（滑动窗口）：TPM 与 RPM
# ---------------------------------------------------------------------------
class Throughput:
    def __init__(self, window: float = 30.0):
        self.window = window
        self.tok_events: deque = deque()
        self.req_events: deque = deque()
        self.t0 = time.perf_counter()
        self.peak_tpm = 0.0
        self.peak_rpm = 0.0
        self.series: List[dict] = []

    def record(self, tokens: int):
        now = time.perf_counter()
        self.tok_events.append((now, tokens))
        self.req_events.append((now, 1))

    def _trim(self, now: float):
        while self.tok_events and now - self.tok_events[0][0] > self.window:
            self.tok_events.popleft()
        while self.req_events and now - self.req_events[0][0] > self.window:
            self.req_events.popleft()

    def tpm(self) -> float:
        now = time.perf_counter()
        self._trim(now)
        tok = sum(t for _, t in self.tok_events)
        span = min(self.window, max(now - self.t0, 1e-6))
        v = tok / span * 60.0
        self.peak_tpm = max(self.peak_tpm, v)
        return v

    def rpm(self) -> float:
        now = time.perf_counter()
        self._trim(now)
        span = min(self.window, max(now - self.t0, 1e-6))
        v = len(self.req_events) / span * 60.0
        self.peak_rpm = max(self.peak_rpm, v)
        return v


# ---------------------------------------------------------------------------
# 单会话：巨型开场 + 短追问，多轮累积复用长前缀；每轮结果即时入账
# ---------------------------------------------------------------------------
async def run_session(client: AsyncOpenAI, model: str, sid: int, cpt: float,
                      tp: Throughput, args: argparse.Namespace, start: float,
                      results: List[TurnResult]):
    turns_planned = geometric_turns(args.max_turns, p=args.turn_p)
    context = build_context(args.input_tokens, salt=f"S{sid}", chars_per_token=cpt)
    messages: List[Dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    for turn in range(turns_planned):
        if time.perf_counter() - start >= args.duration:
            break
        if turn == 0:
            user_msg = (context + "\n\n" + random.choice(OPENING_TASKS)
                        + "\n\n请给出详细、完整、可运行的分析与代码，篇幅约 600 tokens。")
        else:
            user_msg = random.choice(FOLLOWUP_QUESTIONS) + "（请详细回答，约 600 tokens）"
        messages.append({"role": "user", "content": user_msg})

        r = await measure_turn(client, model, sid, turn, messages,
                               args.out_max_tokens, args.enable_thinking,
                               time.perf_counter() - start)
        results.append(r)
        if not r.success:
            break
        tp.record(r.prompt_tokens + r.output_tokens)
        messages.append({"role": "assistant", "content": r.content})


# ---------------------------------------------------------------------------
# 闭环驱动：按时长运行，动态调并发把 TPM 锁定在目标；限流则回退；收尾有界排空
# ---------------------------------------------------------------------------
async def drive(client: AsyncOpenAI, model: str, cpt: float, args: argparse.Namespace,
                init_conc: int) -> tuple:
    tp = Throughput(window=args.window)
    results: List[TurnResult] = []
    active: set = set()
    start = time.perf_counter()
    sid = 0
    target_conc = max(1, init_conc)
    ceil_conc = args.max_concurrency
    # 单个 2s 周期最多新开的会话数（由爬坡速率换算），无爬坡限制时用 --spawn-batch
    spawn_cap = args.spawn_batch if args.ramp_rate <= 0 else max(1, int(args.ramp_rate * 2 / 60 + 0.999))
    last_adjust = start
    last_print = start
    fail_seen_at_adjust = 0
    cancelled_inflight = 0
    # 线性慢爬坡：并发上限沿斜线上升（--ramp-rate 个/分钟），遇限流回退后从回退点重新起爬
    ramp_base, ramp_t0 = target_conc, start

    def ramp_line(now: float) -> float:
        if args.ramp_rate <= 0:
            return float(ceil_conc)
        return min(ceil_conc, ramp_base + args.ramp_rate * (now - ramp_t0) / 60.0)

    while True:
        now = time.perf_counter()
        elapsed = now - start
        within = elapsed < args.duration
        cur_target = step_target(args, elapsed)
        if not within and not active:
            break
        # 排空保护：到时后只给 drain_grace 秒，挂死请求直接取消，避免拖满读超时
        if not within and now - start > args.duration + args.drain_grace and active:
            cancelled_inflight = len(active)
            for t in active:
                t.cancel()
            await asyncio.gather(*active, return_exceptions=True)
            active = set()
            break

        new_target = min(target_conc, int(ramp_line(now)))
        # 爬坡限速只约束"新增"并发（target_conc 尚未超过在途数时缺口来自爬坡）；补齐已结束会话不受限
        cap_now = spawn_cap if target_conc <= len(active) else args.spawn_batch
        target_conc = new_target
        if within and len(active) < target_conc:
            batch = min(cap_now, target_conc - len(active))
            for _ in range(batch):
                active.add(asyncio.create_task(
                    run_session(client, model, sid, cpt, tp, args, start, results)))
                sid += 1
        if not active:
            await asyncio.sleep(0.5)
            continue

        done, active = await asyncio.wait(active, timeout=2.0, return_when=asyncio.FIRST_COMPLETED)
        for d in done:
            if not d.cancelled() and d.exception() is not None:
                print(f"  [session error] {scrub(str(d.exception()))}", flush=True)

        warmed = (now - start >= args.window) and (len(results) >= init_conc)
        if within and warmed and now - last_adjust >= args.adjust_interval:
            cur = tp.tpm()
            fails = sum(1 for r in results if not r.success and r.err_kind.startswith("throttle"))
            new_throttle = fails - fail_seen_at_adjust
            fail_seen_at_adjust = fails
            if new_throttle > 0:
                # 出现限流：回退并发并从回退点重新起爬，让管道泄压
                target_conc = max(1, int(target_conc * 0.8))
                ramp_base, ramp_t0 = target_conc, now
            elif cur < cur_target * 0.90:
                step = min(args.max_step, max(2, int(target_conc * 0.12) + 2))
                target_conc = min(ceil_conc, target_conc + step)
            elif cur > cur_target * 1.10:
                target_conc = max(1, target_conc - max(2, target_conc // 10))
            last_adjust = now

        if now - last_print >= 10:
            phase = "warmup" if not warmed else ("steady" if within else "drain")
            nfail = sum(1 for r in results if not r.success)
            tpm_v, rpm_v = tp.tpm(), tp.rpm()
            tp.series.append({"t": round(elapsed), "phase": phase, "tpm": round(tpm_v),
                              "rpm": round(rpm_v), "conc": len(active), "target_conc": target_conc,
                              "target_tpm": round(cur_target), "turns": len(results), "fail": nfail})
            print(f"  [t={elapsed:5.0f}s|{phase:<6}] TPM={tpm_v:>12,.0f}  RPM={rpm_v:>7,.0f}  "
                  f"target={cur_target:,.0f}  conc={len(active)}/{target_conc}(max{ceil_conc})  "
                  f"turns={len(results)} fail={nfail}", flush=True)
            last_print = now

    return results, time.perf_counter() - start, tp, cancelled_inflight


# ---------------------------------------------------------------------------
# TPM 阶梯：目标 TPM 逐级上升，每级前段平滑过渡、后段保持；统计取保持段
# ---------------------------------------------------------------------------
def parse_steps(spec: str) -> List[tuple]:
    """解析 '5M:180,10M:180,30M:300' 为 [(5e6, 180.0), ...]。"""
    steps = []
    for item in spec.split(","):
        tpm_s, sec_s = item.split(":")
        tpm_s = tpm_s.strip().upper()
        mult = 1e6 if tpm_s.endswith("M") else (1e3 if tpm_s.endswith("K") else 1)
        steps.append((float(tpm_s.rstrip("MK")) * mult, float(sec_s)))
    return steps


def step_target(args: argparse.Namespace, elapsed: float) -> float:
    """阶梯模式下返回 t 时刻的目标 TPM：每级前 40% 时间从上一级目标线性过渡到本级目标，之后保持。"""
    if not getattr(args, "steps", None):
        return float(args.target_tpm)
    prev, t0 = 0.0, 0.0
    for tpm, secs in args.steps:
        if elapsed < t0 + secs:
            trans = secs * 0.4
            w = min(1.0, (elapsed - t0) / trans) if trans > 0 else 1.0
            return prev + (tpm - prev) * w
        prev, t0 = tpm, t0 + secs
    return prev


def step_windows(args: argparse.Namespace) -> List[dict]:
    """每级的统计窗口：取该级后 50% 时间（已过渡完成、负载稳定）。"""
    out, t0 = [], 0.0
    for tpm, secs in args.steps:
        out.append({"target_tpm": tpm, "t0": t0, "t1": t0 + secs,
                    "w0": t0 + secs * 0.5, "w1": t0 + secs})
        t0 += secs
    return out


# ---------------------------------------------------------------------------
# 标定：发 1 个请求，校正上下文长度，并估算初始并发
# ---------------------------------------------------------------------------
async def calibrate(client: AsyncOpenAI, model: str, args: argparse.Namespace):
    print(f"\n⏳ 标定上下文长度（目标输入 ~{args.input_tokens:,} tok）...")
    context = build_context(args.input_tokens)
    msgs = [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": context + "\n\n" + OPENING_TASKS[0]
             + "\n\n请给出详细、完整的分析与代码，篇幅约 600 tokens。"}]
    t0 = time.perf_counter()
    r = await measure_turn(client, model, -1, 0, msgs, args.out_max_tokens,
                           args.enable_thinking, 0.0)
    lat = time.perf_counter() - t0
    if not r.success:
        print(f"  ❌ 标定请求失败: {r.error}")
        sys.exit(1)
    print(f"  实测: prompt={r.prompt_tokens:,} tok  output={r.output_tokens} tok  "
          f"latency={lat:.1f}s  ttft={r.ttft:.2f}s  tps={r.tps:.1f} tok/s  cached={r.cached_tokens}")
    cpt = len(context) / max(r.prompt_tokens, 1)
    if abs(r.prompt_tokens - args.input_tokens) / args.input_tokens > 0.08:
        print(f"  校正: 按 {cpt:.2f} chars/tok（偏差 {(r.prompt_tokens - args.input_tokens):+,} tok）")
    target_tps = args.target_tpm / 60.0
    tokens_per_req = r.prompt_tokens + r.output_tokens
    init_conc = max(2, round(target_tps * lat / max(tokens_per_req, 1)))
    init_conc = min(init_conc, args.max_concurrency)
    if args.init_conc > 0:
        init_conc = min(args.init_conc, args.max_concurrency)
    print(f"  初始并发估算: {init_conc}（target_tps={target_tps:.0f}, "
          f"tokens/req≈{tokens_per_req:,}, lat≈{lat:.1f}s）")
    return cpt, init_conc


# ---------------------------------------------------------------------------
# 指标计算 + 报告
# ---------------------------------------------------------------------------
def metrics(rs: List[TurnResult]) -> Dict:
    ok = [r for r in rs if r.success]
    m: Dict = {"turns": len(rs), "ok": len(ok), "fail": len(rs) - len(ok)}
    if not ok:
        return m
    ttfts = [r.ttft for r in ok]
    tpots = [r.tpot_ms for r in ok]
    prompt = sum(r.prompt_tokens for r in ok)
    output = sum(r.output_tokens for r in ok)
    cached = sum(r.cached_tokens for r in ok)
    lats = [r.latency for r in ok]
    m.update({
        "ttft_avg": statistics.mean(ttfts),
        "ttft_p50": percentile(ttfts, 50), "ttft_p90": percentile(ttfts, 90),
        "ttft_p95": percentile(ttfts, 95), "ttft_p99": percentile(ttfts, 99),
        "tpot_avg": statistics.mean(tpots), "tpot_p50": percentile(tpots, 50),
        "tpot_p90": percentile(tpots, 90), "tpot_p95": percentile(tpots, 95),
        "tpot_p99": percentile(tpots, 99),
        "tps_avg": statistics.mean([r.tps for r in ok]),
        "gen_speed": output / sum(r.gen_time for r in ok),
        "latency_avg": statistics.mean(lats),
        "latency_p50": percentile(lats, 50), "latency_p90": percentile(lats, 90),
        "latency_p95": percentile(lats, 95), "latency_p99": percentile(lats, 99),
        "prompt_tokens": prompt, "output_tokens": output, "cached_tokens": cached,
        "cache_rate": cached / prompt * 100 if prompt else 0.0,
        "avg_prompt": statistics.mean([r.prompt_tokens for r in ok]),
        "avg_output": statistics.mean([r.output_tokens for r in ok]),
    })
    return m


def step_stats(results, tp: Throughput, args) -> List[dict]:
    """每级保持段（后 50% 时间）的指标：TPM 取窗口内 30s 采样的均值，延迟/成功率取该窗口内发起的轮次。"""
    out = []
    for w in step_windows(args):
        rs = [r for r in results if w["w0"] <= r.t_start < w["w1"]]
        smp = [x for x in tp.series if w["w0"] <= x["t"] < w["w1"]]
        m = metrics(rs)
        concs = sorted(x["conc"] for x in smp)
        out.append({
            "target_tpm": w["target_tpm"],
            "tpm": sum(x["tpm"] for x in smp) / len(smp) if smp else 0.0,
            "rpm": sum(x["rpm"] for x in smp) / len(smp) if smp else 0.0,
            "conc": concs[len(concs) // 2] if concs else 0,
            "success_rate": m["ok"] / max(m["turns"], 1) * 100 if m.get("turns") else 0.0,
            **{k: m.get(k, 0.0) for k in ("turns", "ok", "fail", "ttft_avg", "ttft_p50", "ttft_p90",
                                           "ttft_p99", "tpot_p50", "tps_avg", "cache_rate")},
        })
    return out


def step_table(st: List[dict]) -> str:
    lines = ["|  目标TPM  实际TPM  并发  成功/失败  成功率   TTFT p50   TTFT p90   TPOT p50  缓存命中".ljust(TABLE_W + 1) + "|"]
    for s in st:
        lines.append((f"|  {s['target_tpm'] / 1e6:>5.0f}M  {s['tpm'] / 1e6:>7.1f}M  {s['conc']:>5}  "
                      f"{s['ok']:>5}/{s['fail']:<4} {s['success_rate']:>6.2f}%  {s['ttft_p50']:>7.2f} s  "
                      f"{s['ttft_p90']:>7.2f} s  {s['tpot_p50']:>7.2f} ms  {s['cache_rate']:>6.2f}%")
                     .ljust(TABLE_W + 1) + "|")
    return "\n".join(lines)


TABLE_W = 68


def build_report(results, duration, tp: Throughput, args, model: str, label: str,
                 cancelled: int) -> str:
    lines: List[str] = []
    A = lines.append

    def hline():
        A("+" + "-" * TABLE_W + "+")

    def title(t: str):
        A("| " + t.ljust(TABLE_W - 2) + " |")

    def kv(k: str, v: str, indent: int = 2):
        dots = TABLE_W + 1 - indent - len(k) - 1 - len(v) - 2
        A("|" + " " * indent + k + "." * max(dots, 2) + " " + v + "  |")

    def stat_section(name: str, m: Dict, key: str, unit: str, fmt="{:.2f}"):
        hline(); title(name); hline()
        for p in ("avg", "p50", "p90", "p95", "p99"):
            kv(p, f"{fmt.format(m[key + '_' + p])} {unit}", indent=4)

    ok = [r for r in results if r.success]
    failed = len(results) - len(ok)
    if not ok:
        return "ALL REQUESTS FAILED"

    # steady：按发起时刻落在 [steady_start, duration) 的轮次（剔除爬坡期与排空期）
    steady = [r for r in results if args.steady_start <= r.t_start < args.duration]
    overall = metrics(results)
    steady_m = metrics(steady)
    dur_eff = min(duration, args.duration)
    total_prompt = overall["prompt_tokens"]
    total_output = overall["output_tokens"]

    hline(); title(f"BENCHMARK RESULTS · {model} · {label}"); hline()
    kv("Profile", label)
    kv("Endpoint host", host_tail(args.base_url))
    kv("Model", model)
    kv("Target TPM", f"{args.target_tpm:,}")
    kv("Peak TPM (30s win)", f"{tp.peak_tpm:,.0f}")
    kv("Peak RPM (30s win)", f"{tp.peak_rpm:,.0f}")
    kv("Duration", f"{duration:.1f} s (planned {args.duration:.0f} s)")
    kv("Total turns", f"{len(results)}")
    kv("Success turns", f"{len(ok)}")
    kv("Failed turns", f"{failed}")
    kv("Cancelled in-flight (drain)", f"{cancelled}")
    kv("Avg prompt length", f"{overall['avg_prompt']:.0f} tok")
    kv("Avg output length", f"{overall['avg_output']:.0f} tok")

    hline(); title("THROUGHPUT（全程均值，含爬坡）"); hline()
    kv("Request rate", f"{len(results) / dur_eff:.2f} req/s")
    kv("Input tokens", f"{total_prompt / dur_eff:,.0f} tok/s")
    kv("Output tokens", f"{total_output / dur_eff:,.0f} tok/s")
    kv("Total tokens", f"{(total_prompt + total_output) / dur_eff * 60:,.0f} TPM")

    hline(); title("LATENCY · OVERALL（全部成功轮次）"); hline()
    stat_section("TTFT (s)", overall, "ttft", "s")
    stat_section("End-to-end latency (s)", overall, "latency", "s")
    stat_section("TPOT (ms/tok)", overall, "tpot", "ms")
    kv("Gen speed per-request avg", f"{overall['tps_avg']:.1f} tok/s", indent=4)
    kv("Gen speed (aggregate)", f"{overall['gen_speed']:.1f} tok/s", indent=4)
    kv("Cache hit rate", f"{overall['cache_rate']:.2f}%", indent=4)

    if steady_m.get("ok"):
        hline(); title(f"STEADY · 发起时刻 ∈ [{args.steady_start:.0f}s, {args.duration:.0f}s)"); hline()
        kv("Turns ok / fail", f"{steady_m['ok']} / {steady_m['fail']}")
        kv("Success rate", f"{steady_m['ok'] / max(steady_m['turns'], 1) * 100:.2f}%")
        stat_section("TTFT (s) · steady", steady_m, "ttft", "s")
        stat_section("End-to-end latency (s) · steady", steady_m, "latency", "s")
        stat_section("TPOT (ms/tok) · steady", steady_m, "tpot", "ms")
        kv("Gen speed per-request avg", f"{steady_m['tps_avg']:.1f} tok/s", indent=4)
        kv("Gen speed (aggregate)", f"{steady_m['gen_speed']:.1f} tok/s", indent=4)
        kv("Cache hit rate", f"{steady_m['cache_rate']:.2f}%", indent=4)

    rounds: Dict[int, List[TurnResult]] = {}
    for r in ok:
        rounds.setdefault(r.turn_index, []).append(r)
    hline(); title("PER-ROUND BREAKDOWN"); hline()
    A("|  Round   Reqs    TTFT avg   TTFT p90     Lat avg     Cache".ljust(TABLE_W + 1) + "|")
    A("|  " + "-" * (TABLE_W - 4) + "  |")
    for idx in sorted(rounds):
        rs = rounds[idx]
        prompt = sum(r.prompt_tokens for r in rs)
        cached = sum(r.cached_tokens for r in rs)
        row = (f"|  {idx:>5}  {len(rs):>6}  {statistics.mean([r.ttft for r in rs]):>7.2f} s  "
               f"{percentile([r.ttft for r in rs], 90):>7.2f} s  "
               f"{statistics.mean([r.latency for r in rs]):>8.2f} s  "
               f"{(cached / prompt * 100 if prompt else 0):>6.2f}%")
        A(row.ljust(TABLE_W + 1) + "|")

    if getattr(args, "steps", None):
        st = step_stats(results, tp, args)
        hline(); title("TPM STEP PROFILE · 每级取后 50% 时间"); hline()
        for ln in step_table(st).split("\n"):
            A(ln)
        hline()

    if failed:
        A(""); A("失败原因分布:")
        kinds: Dict[str, List[str]] = {}
        for r in results:
            if not r.success:
                kinds.setdefault(r.err_kind or "?", []).append(r.error or "")
        for k, v in sorted(kinds.items(), key=lambda x: -len(x[1])):
            A(f"  {len(v):>5}  {k}")
            for sample in v[:2]:
                A(f"          e.g. {sample[:160]}")
    hline()
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
async def main():
    parser = argparse.ArgumentParser(description="qwen4-max 双端点 30M TPM 闭环压测")
    parser.add_argument("--profile", choices=list(PROFILES), required=True)
    parser.add_argument("--model", default="qwen4-max")
    parser.add_argument("--target-tpm", type=int, default=30_000_000)
    parser.add_argument("--duration", type=float, default=600.0)
    parser.add_argument("--input-tokens", type=int, default=60000)
    parser.add_argument("--out-max-tokens", type=int, default=800)
    parser.add_argument("--max-turns", type=int, default=8)
    parser.add_argument("--turn-p", type=float, default=0.82)
    parser.add_argument("--max-concurrency", type=int, default=800)
    parser.add_argument("--max-step", type=int, default=16)
    parser.add_argument("--spawn-batch", type=int, default=16)
    parser.add_argument("--window", type=float, default=30.0)
    parser.add_argument("--adjust-interval", type=float, default=5.0)
    parser.add_argument("--drain-grace", type=float, default=60.0)
    parser.add_argument("--read-timeout", type=float, default=600.0)
    parser.add_argument("--enable-thinking", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=str, default=None, help="报告 txt 保存路径")
    parser.add_argument("--json", type=str, default=None, help="指标 JSON 保存路径")
    parser.add_argument("--init-conc", type=int, default=0,
                        help="起始并发（默认 0=按 Little 定律估算；慢爬坡时建议设小）")
    parser.add_argument("--ramp-rate", type=float, default=0.0,
                        help="并发爬坡速率（个/分钟，默认 0=不限，仅闭环调节）")
    parser.add_argument("--steady-start", type=float, default=0.0,
                        help="steady 统计起点秒（默认 0=取 --window）")
    parser.add_argument("--steps", type=str, default="",
                        help="TPM 阶梯，如 5M:180,10M:180,30M:300；指定后覆盖 --target-tpm / --duration")
    args = parser.parse_args()
    if args.steady_start <= 0:
        args.steady_start = args.window
    args.steps = parse_steps(args.steps) if args.steps else None
    if args.steps:
        args.target_tpm = int(max(t for t, _ in args.steps))
        args.duration = sum(s for _, s in args.steps)
        args.steady_start = args.duration * 0.5

    url_key, key_name = PROFILES[args.profile]
    args.base_url = (os.getenv(url_key) or "").rstrip("/")
    api_key = os.getenv(key_name) or ""
    if not api_key or not args.base_url:
        print(f"❌ 缺少 {url_key} / {key_name}")
        sys.exit(1)

    random.seed(args.seed)
    label = args.profile
    print(f"\n{'=' * 70}")
    print(f"{args.model} · {args.target_tpm:,} TPM 闭环压测 · profile={label}")
    print(f"{'=' * 70}")
    print(f"  Endpoint    : {host_tail(args.base_url)}")
    print(f"  Model       : {args.model}")
    print(f"  Target TPM  : {args.target_tpm:,}")
    print(f"  Duration    : {args.duration:.0f} s")
    print(f"  Per-req     : input ~{args.input_tokens:,} tok / output ~600 tok")
    print(f"  Thinking    : {'on' if args.enable_thinking else 'off'}")
    print(f"  Ramp        : rate={args.ramp_rate:g} conc/min" + (" (不限)" if args.ramp_rate <= 0 else ""))
    print(f"{'=' * 70}")

    cap = max(2000, args.max_concurrency * 4)
    http_client = httpx.AsyncClient(
        limits=httpx.Limits(max_connections=cap, max_keepalive_connections=cap // 2),
        timeout=httpx.Timeout(args.read_timeout, connect=30.0),
    )
    client = AsyncOpenAI(api_key=api_key, base_url=args.base_url,
                         http_client=http_client, max_retries=0)

    cpt, init_conc = await calibrate(client, args.model, args)
    print(f"\n🚀 开始闭环压测：锁定 {args.target_tpm:,} TPM，持续 {args.duration:.0f}s\n")
    results, duration, tp, cancelled = await drive(client, args.model, cpt, args, init_conc)

    ok = sum(1 for r in results if r.success)
    print(f"\n✅ 压测结束：成功 {ok}/{len(results)} 轮，实际耗时 {duration:.1f}s，"
          f"取消在途 {cancelled}")
    print(f"   峰值 TPM={tp.peak_tpm:,.0f}  峰值 RPM={tp.peak_rpm:,.0f}\n")
    report = build_report(results, duration, tp, args, args.model, label, cancelled)
    print(report)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(f"# {args.model} {args.target_tpm:,} TPM 压测 · profile={label}\n")
            f.write(f"# target={args.target_tpm:,} duration={args.duration:.0f}s "
                    f"input~{args.input_tokens:,}tok thinking={'on' if args.enable_thinking else 'off'}\n")
            f.write(report + "\n")
        print(f"\n📄 报告已保存: {args.output}")
    if args.json:
        steady = [r for r in results if args.steady_start <= r.t_start < args.duration]
        dur_eff = min(duration, args.duration)
        o = metrics(results)
        summary = {
            "profile": label, "model": args.model, "target_tpm": args.target_tpm,
            "duration": duration, "duration_eff": dur_eff,
            "peak_tpm": tp.peak_tpm, "peak_rpm": tp.peak_rpm,
            "avg_tpm": (o.get("prompt_tokens", 0) + o.get("output_tokens", 0)) / dur_eff * 60,
            "cancelled_inflight": cancelled,
            "overall": metrics(results), "steady": metrics(steady),
            "steps": step_stats(results, tp, args) if args.steps else None,
            "series": tp.series,
        }
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"📄 指标 JSON 已保存: {args.json}")

    await http_client.aclose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[中断] 用户取消")
