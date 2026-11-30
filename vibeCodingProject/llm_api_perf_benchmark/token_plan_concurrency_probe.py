"""
Token Plan 端点并发探针
========================
对 .env 中的 token-plan-url / token-plan-api-key 做阶梯式并发探测：
按并发档位 [1, 2, 5, 10, 20, 50, ...] 逐档同时发请求，统计每档的
成功数 / 429 数 / 其他错误数、错误码分布、延迟 P50 / P90 / P99，
并打印首个 429 的限流响应头与原始 body。

凭据通过 python-dotenv 从仓库根目录 .env 读取，不在脚本中硬编码。

  python token_plan_concurrency_probe.py                              # 默认 qwen3.8-max
  python token_plan_concurrency_probe.py --model qwen3.8-flash
  python token_plan_concurrency_probe.py --levels 1 10 50 100 200
  python token_plan_concurrency_probe.py --max-tokens 256 --prompt "写一首五言绝句"
"""

import argparse
import asyncio
import time
from collections import Counter
from pathlib import Path

import httpx
from dotenv import dotenv_values

# 脚本位于 <repo>/vibeCodingProject/llm_api_perf_benchmark/，.env 在仓库根目录
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEVELS = [1, 2, 5, 10, 20, 50, 100, 200]
INTERESTING_HEADERS = ("retry-after", "x-request-id", "x-ratelimit", "throttling", "allocation")


def load_credentials():
    cfg = dotenv_values(REPO_ROOT / ".env")
    url = (cfg.get("token-plan-url") or "").rstrip("/")
    key = cfg.get("token-plan-api-key") or ""
    if not url or not key:
        raise SystemExit(f"缺少 token-plan-url / token-plan-api-key（读取自 {REPO_ROOT / '.env'}）")
    return url, key


async def fire(client: httpx.AsyncClient, url: str, model: str, prompt: str, max_tokens: int):
    t0 = time.perf_counter()
    try:
        r = await client.post(
            f"{url}/chat/completions",
            json={
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": False,
            },
        )
        lat = time.perf_counter() - t0
        if r.status_code == 200:
            usage = (r.json() or {}).get("usage") or {}
            return ("ok", lat, None, usage)
        code, message = None, None
        try:
            err = r.json().get("error") or {}
            code, message = err.get("code"), err.get("message")
        except Exception:
            message = r.text[:200]
        return (f"http_{r.status_code}", lat, (code, message, dict(r.headers)), None)
    except Exception as e:
        return (f"err_{type(e).__name__}", time.perf_counter() - t0, (None, str(e)[:200], {}), None)


def pct(sorted_vals, p):
    if not sorted_vals:
        return float("nan")
    k = max(0, min(len(sorted_vals) - 1, round((p / 100) * (len(sorted_vals) - 1))))
    return sorted_vals[k]


async def run_level(client, url, key, model, prompt, max_tokens, level):
    results = await asyncio.gather(*[fire(client, url, model, prompt, max_tokens) for _ in range(level)])
    status = Counter(r[0] for r in results)
    ok_lat = sorted(r[1] for r in results if r[0] == "ok")
    r429_lat = sorted(r[1] for r in results if r[0] == "http_429")
    all_lat = sorted(r[1] for r in results)
    codes = Counter()
    first_429 = None
    for s, lat, err, _ in results:
        if err:
            codes[f"{s}:{err[0] or err[1]}"] += 1
            if s == "http_429" and first_429 is None:
                first_429 = err
    slow = sorted(round(lat, 2) for s, lat, _, _ in results if lat > 30)
    in_tok = sum((r[3] or {}).get("prompt_tokens", 0) for r in results)
    out_tok = sum((r[3] or {}).get("completion_tokens", 0) for r in results)
    return {
        "level": level, "status": status, "codes": codes, "ok_lat": ok_lat, "all_lat": all_lat,
        "first_429": first_429, "in_tok": in_tok, "out_tok": out_tok, "slow": slow,
        "r429_lat": r429_lat,
    }


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="qwen3.8-max")
    ap.add_argument("--prompt", default="hi")
    ap.add_argument("--max-tokens", type=int, default=8)
    ap.add_argument("--levels", type=int, nargs="+", default=DEFAULT_LEVELS)
    ap.add_argument("--rest", type=float, default=5.0, help="档位间等待秒数（让 BurstRate 窗口恢复）")
    ap.add_argument("--stop-on-429", action="store_true", help="首个出现 429 的档位后停止")
    ap.add_argument("--timeout", type=float, default=180.0)
    ap.add_argument("--log", default="", help="结果同时追加写入的日志文件路径")
    args = ap.parse_args()

    url, key = load_credentials()
    print(f"Endpoint : {url}")
    print(f"Model    : {args.model}")
    print(f"Request  : prompt={args.prompt!r} max_tokens={args.max_tokens}")
    print(f"Levels   : {args.levels}  rest={args.rest}s  stop_on_429={args.stop_on_429}")

    log_lines = []

    def emit(s=""):
        print(s, flush=True)
        log_lines.append(s)

    emit(f"# token-plan concurrency probe {time.strftime('%Y-%m-%d %H:%M:%S')}")
    emit(f"endpoint={url}\nmodel={args.model}\nprompt={args.prompt!r}\nmax_tokens={args.max_tokens}")
    emit(f"levels={args.levels} rest={args.rest}s stop_on_429={args.stop_on_429}")

    limits = httpx.Limits(max_connections=max(args.levels) + 10, max_keepalive_connections=max(args.levels) + 10)
    async with httpx.AsyncClient(
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        timeout=httpx.Timeout(args.timeout, connect=15.0),
        limits=limits,
    ) as client:
        for i, level in enumerate(args.levels):
            if i:
                await asyncio.sleep(args.rest)
            t0 = time.perf_counter()
            res = await run_level(client, url, key, args.model, args.prompt, args.max_tokens, level)
            wall = time.perf_counter() - t0
            emit(f"\n[并发 {level:>4}] wall={wall:6.2f}s ok={res['status'].get('ok',0):<4} "
                 f"429={res['status'].get('http_429',0):<4} "
                 f"other={sum(v for k,v in res['status'].items() if k not in ('ok','http_429')):<4} "
                 f"tokens(in/out)={res['in_tok']}/{res['out_tok']}")
            ok_lat = res["ok_lat"]
            if ok_lat:
                emit(f"           成功延迟  P50={pct(ok_lat,50):6.2f}s  P90={pct(ok_lat,90):6.2f}s  "
                     f"P99={pct(ok_lat,99):6.2f}s  max={ok_lat[-1]:6.2f}s")
            for k, v in res["codes"].most_common():
                emit(f"           {k} × {v}")
            if res["slow"]:
                emit(f"           >30s 的请求: {len(res['slow'])} 个 (min={res['slow'][0]}s max={res['slow'][-1]}s)")
            if res["r429_lat"]:
                l = res["r429_lat"]
                emit(f"           429 返回时延 min={l[0]:.2f}s P50={pct(l,50):.2f}s max={l[-1]:.2f}s")
            if res["first_429"]:
                code, message, headers = res["first_429"]
                emit(f"           首个 429: code={code} message={message}")
                for hk, hv in headers.items():
                    if any(t in hk.lower() for t in INTERESTING_HEADERS):
                        emit(f"           {hk}: {hv}")
            if res["status"].get("ok", 0) == 0 and res["status"].get("http_429", 0) == 0:
                emit("全部为非 429 错误（鉴权 / 模型名 / 参数问题？），停止探测。")
                break
            if args.stop_on_429 and res["status"].get("http_429", 0) > 0:
                emit("已触发 429，按 --stop-on-429 停止。")
                break

    if args.log:
        Path(args.log).parent.mkdir(parents=True, exist_ok=True)
        with open(args.log, "a", encoding="utf-8") as f:
            f.write("\n".join(log_lines) + "\n")
        print(f"\n已追加写入 {args.log}")


if __name__ == "__main__":
    asyncio.run(main())
