"""
流式 TTFT / 解码速度 / 聚合吞吐 阶梯并发探针
==============================================
对指定端点 + Key 做阶梯并发流式请求，每路请求固定输出约 --max-tokens 个 token，
逐请求采集：
  - TTFT_any      首个任意 token（含 reasoning_content）到达时间
  - TTFT_content  首个正文 content token 到达时间
  - TPS           解码速度 = completion_tokens / (末 token 时刻 - 首 token 时刻)
每档并发聚合：
  - 成功 / 429 / 其他错误数
  - TTFT、TPS 的 P50 / P90 / P99
  - 聚合吞吐 = 全部输出 tokens / 该档 wall time（tokens/s）

用于区分"并发升高后是排队等待变长（TTFT 涨）"还是"单请求解码被拖慢（TPS 掉）"。
凭据通过 python-dotenv 从仓库根目录 .env 读取（变量名由 --url-var / --key-var 指定）。

  python token_plan_ttft_throughput_probe.py                                   # Token Plan 端点
  python token_plan_ttft_throughput_probe.py --levels 1 1 1 2 4 8 16 32 64 128
  python token_plan_ttft_throughput_probe.py --url-var DASHSCOPE_API_KEY_INTL_SG_TEST_URL \
                                                 --key-var DASHSCOPE_API_KEY_INTL_SG_TEST \
                                                 --tag payg-sg                        # 按量付费基线
"""

import argparse
import asyncio
import json
import time
from collections import Counter
from pathlib import Path

import httpx
from dotenv import dotenv_values

# 脚本位于 <repo>/vibeCodingProject/llm_api_perf_benchmark/，.env 在仓库根目录
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEVELS = [1, 1, 1, 2, 4, 8, 16, 32, 64, 128]
DEFAULT_PROMPT = "请写一篇约 3000 字的文章，介绍云计算从虚拟化到容器再到 Serverless 的发展历史，直接输出正文，不要标题。"


def load_credentials(url_var: str, key_var: str):
    cfg = dotenv_values(REPO_ROOT / ".env")
    url = (cfg.get(url_var) or "").rstrip("/")
    key = cfg.get(key_var) or ""
    if not url or not key:
        raise SystemExit(f"缺少 {url_var} / {key_var}（读取自 {REPO_ROOT / '.env'}）")
    return url, key


async def fire_stream(client: httpx.AsyncClient, url: str, model: str, prompt: str, max_tokens: int):
    """发一路流式请求，返回 (status, metrics, err)。"""
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.7,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    m = {"ttft_any": None, "ttft_content": None, "dur": None, "out_tok": 0, "in_tok": 0,
         "reasoning_chunks": 0, "content_chunks": 0, "finish": None}
    t0 = time.perf_counter()
    t_last = None
    try:
        async with client.stream("POST", f"{url}/chat/completions", json=body) as r:
            if r.status_code != 200:
                text = (await r.aread()).decode("utf-8", "replace")[:200]
                code = None
                try:
                    code = (json.loads(text).get("error") or {}).get("code")
                except Exception:
                    pass
                return (f"http_{r.status_code}", m, (code or text[:80], text))
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if not data or data == "[DONE]":
                    continue
                try:
                    obj = json.loads(data)
                except Exception:
                    continue
                usage = obj.get("usage")
                if usage:
                    m["out_tok"] = max(m["out_tok"], usage.get("completion_tokens") or 0)
                    m["in_tok"] = max(m["in_tok"], usage.get("prompt_tokens") or 0)
                choices = obj.get("choices") or []
                if not choices:
                    continue
                ch = choices[0]
                if ch.get("finish_reason"):
                    m["finish"] = ch["finish_reason"]
                delta = ch.get("delta") or {}
                now = time.perf_counter()
                if delta.get("reasoning_content"):
                    m["reasoning_chunks"] += 1
                    if m["ttft_any"] is None:
                        m["ttft_any"] = now - t0
                    t_last = now
                if delta.get("content"):
                    m["content_chunks"] += 1
                    if m["ttft_any"] is None:
                        m["ttft_any"] = now - t0
                    if m["ttft_content"] is None:
                        m["ttft_content"] = now - t0
                    t_last = now
        m["dur"] = time.perf_counter() - t0
        if m["ttft_any"] is None or t_last is None or m["out_tok"] == 0:
            # 无 usage 或无 token：用 chunk 数兜底
            m["out_tok"] = m["out_tok"] or (m["reasoning_chunks"] + m["content_chunks"])
            if m["ttft_any"] is None:
                return ("empty", m, (None, "no tokens received"))
        m["tps"] = m["out_tok"] / max(t_last - t0 - m["ttft_any"], 1e-6) if m["out_tok"] > 1 else None
        return ("ok", m, None)
    except Exception as e:
        m["dur"] = time.perf_counter() - t0
        return (f"err_{type(e).__name__}", m, (None, str(e)[:200]))


def pct(vals, p):
    vals = sorted(v for v in vals if v is not None)
    if not vals:
        return float("nan")
    k = max(0, min(len(vals) - 1, round((p / 100) * (len(vals) - 1))))
    return vals[k]


def fmt(v):
    return "  n/a" if v != v else f"{v:6.2f}"


async def run_level(client, url, model, prompt, max_tokens, level):
    t0 = time.perf_counter()
    results = await asyncio.gather(*[fire_stream(client, url, model, prompt, max_tokens) for _ in range(level)])
    wall = time.perf_counter() - t0
    status = Counter(r[0] for r in results)
    oks = [r[1] for r in results if r[0] == "ok"]
    errs = Counter()
    first_err = None
    for s, _, err in results:
        if err:
            errs[f"{s}:{err[0] or err[1][:80]}"] += 1
            if first_err is None:
                first_err = err
    out_total = sum(m["out_tok"] for m in oks)
    reasoning_share = sum(1 for m in oks if m["reasoning_chunks"] > 0)
    return {
        "level": level, "wall": wall, "status": status, "errs": errs, "first_err": first_err,
        "ttft_any": [m["ttft_any"] for m in oks],
        "ttft_content": [m["ttft_content"] for m in oks],
        "tps": [m.get("tps") for m in oks],
        "dur": [m["dur"] for m in oks],
        "out_total": out_total, "out_avg": (out_total / len(oks)) if oks else 0,
        "agg_tps": out_total / wall, "rps": len(oks) / wall,
        "reasoning_share": reasoning_share, "n_ok": len(oks),
    }


def render(res):
    lines = [
        f"[并发 {res['level']:>4}] wall={res['wall']:6.2f}s ok={res['n_ok']:<4} "
        f"429={res['status'].get('http_429', 0):<4} "
        f"other={sum(v for k, v in res['status'].items() if k not in ('ok', 'http_429')):<4} "
        f"out_tok={res['out_total']}({res['out_avg']:.0f}/req) "
        f"含reasoning={res['reasoning_share']}/{res['n_ok']}",
        f"           TTFT_any     P50={fmt(pct(res['ttft_any'], 50))}  P90={fmt(pct(res['ttft_any'], 90))}  "
        f"P99={fmt(pct(res['ttft_any'], 99))}  max={fmt(pct(res['ttft_any'], 100))}",
        f"           TTFT_content P50={fmt(pct(res['ttft_content'], 50))}  P90={fmt(pct(res['ttft_content'], 90))}",
        f"           TPS/req      P50={fmt(pct(res['tps'], 50))}  P10={fmt(pct(res['tps'], 10))}  "
        f"P90={fmt(pct(res['tps'], 90))}",
        f"           总时长/req   P50={fmt(pct(res['dur'], 50))}  P90={fmt(pct(res['dur'], 90))}  max={fmt(pct(res['dur'], 100))}",
        f"           聚合吞吐    {res['agg_tps']:8.1f} tok/s   {res['rps']:6.2f} req/s",
    ]
    for k, v in res["errs"].most_common():
        lines.append(f"           {k} × {v}")
    if res["first_err"] and res["first_err"][1]:
        lines.append(f"           首个错误: {res['first_err'][1][:160]}")
    return lines


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepseek-v4.1-flash")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--levels", type=int, nargs="+", default=DEFAULT_LEVELS)
    ap.add_argument("--rest", type=float, default=5.0, help="档位间等待秒数")
    ap.add_argument("--timeout", type=float, default=300.0)
    ap.add_argument("--url-var", default="token-plan-url")
    ap.add_argument("--key-var", default="token-plan-api-key")
    ap.add_argument("--tag", default="token-plan", help="日志中的标签")
    ap.add_argument("--log", default="")
    args = ap.parse_args()

    url, key = load_credentials(args.url_var, args.key_var)
    out = []

    def emit(s=""):
        print(s, flush=True)
        out.append(s)

    emit(f"# {args.tag} ttft/throughput probe {time.strftime('%Y-%m-%d %H:%M:%S')}")
    emit(f"endpoint={url}\nmodel={args.model}\nmax_tokens={args.max_tokens}\n"
         f"prompt={args.prompt[:40]}...\nlevels={args.levels} rest={args.rest}s")

    limits = httpx.Limits(max_connections=max(args.levels) + 10,
                          max_keepalive_connections=max(args.levels) + 10)
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        timeout=httpx.Timeout(args.timeout, connect=15.0),
        limits=limits,
    ) as client:
        for i, level in enumerate(args.levels):
            if i:
                await asyncio.sleep(args.rest)
            res = await run_level(client, url, args.model, args.prompt, args.max_tokens, level)
            emit(f"\n{time.strftime('%H:%M:%S')}")
            for ln in render(res):
                emit(ln)
            if res["n_ok"] == 0 and res["status"].get("http_429", 0) == 0:
                emit("全部为非 429 错误（鉴权 / 模型名 / 参数问题？），停止探测。")
                break

    if args.log:
        Path(args.log).parent.mkdir(parents=True, exist_ok=True)
        with open(args.log, "a", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
        print(f"\n已追加写入 {args.log}")


if __name__ == "__main__":
    asyncio.run(main())
