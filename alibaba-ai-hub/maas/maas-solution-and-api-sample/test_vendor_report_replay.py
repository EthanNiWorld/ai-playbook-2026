# -*- coding: utf-8 -*-
"""
供应商测试报告回放验证脚本（deepseek-v4.1-flash 等 OpenAI 兼容模型）
====================================================================

背景
----
上游供应商测试平台（"供应商测试报告"）对 deepseek-v4.1-flash-1214 跑了 33 条
脚本化 API 协议验收用例（5 个阻塞性分组：基础生成与指令遵循 17、工具调用和
结构化输出 7、推理和思考控制 4、缓存 2、多模态理解 3），报告 HTML 里保留了
每一步的请求体、响应体与断言结果。本脚本把报告里的请求体重新打回百炼节点，
按断言类型重新评估，用于验证报告结论（尤其是不通过用例）能否复现。

用法
----
    python test_vendor_report_replay.py --report /path/to/vendor-report.html \
        [--cases 1,2,3] [--model deepseek-v4.1-flash] \
        [--key-var DASHSCOPE_API_KEY_INTL_SG_TEST] [--endpoint ws|public] \
        [--out /tmp/replay_result.json] [--html /tmp/replay_report.html]

说明
----
- 报告内请求 URL 是 workspace 专属域名，脚本不读取、不打印它，统一改写为所选端点；
  端点由 `--key-var` 配对变量 `<KEY_VAR>_URL`（ws）或 `--base-url`（public）提供。
- 密钥从仓库根 `.env` 用 python-dotenv 读取，不打印、不落盘。
- 断言按报告中的类型（http_status / jsonpath_* / finish_reason / script 等）重建；
  复合表达式 assertion_expression 与无法识别的类型记为 SKIP（不计入通过率）。
- 用例回放为静态重放（多轮用例沿用报告记录的历史消息）；工具调用等依赖模型
  动态输出的步骤，仅校验收到的响应是否满足原断言，不重放后续拼装逻辑。
- `--html` 输出的报告复用原报告的 CSS 与 HTML 骨架（基础信息 / 结果概览 /
  模板分组 → 子分组 → 用例表格 → 每步请求响应与断言），仅把数据换成回放值。
"""

import argparse
import html
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = ROOT / ".env"

DEFAULT_KEY_VAR = "DASHSCOPE_API_KEY_INTL_SG_TEST"
DEFAULT_MODEL = "deepseek-v4.1-flash"
PUBLIC_BASE = {
    "INTL_SG": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
    "CN": "https://dashscope.aliyuncs.com/compatible-mode/v1",
}
# 响应头白名单（合并进 HTML 的「响应头」小节，避免带出无关字段）
_RESP_HDR_KEEP = {
    "content-type", "date", "server", "vary", "x-request-id",
    "x-dashscope-finished", "x-dashscope-timeout",
    "x-envoy-upstream-service-time", "req-arrive-time", "req-cost-time",
    "resp-start-time",
}


# --------------------------------------------------------------------------
# 报告解析
# --------------------------------------------------------------------------
def _strip(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _raw_unescape(s: str) -> str:
    """保留原空白，仅做 HTML 反转义（用于请求体 JSON 与断言原文）。"""
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def _parse_asserts(chunk_html: str) -> list:
    out = []
    for ul in re.findall(r'<ul class="asserts">([\s\S]*?)</ul>', chunk_html):
        for cls, raw in re.findall(r'<li class="([^"]*)">([\s\S]*?)</li>', ul):
            text = _raw_unescape(raw).strip()
            parts = text.split(" · ", 2)
            prefix = parts[0].strip()
            desc = parts[1].strip() if len(parts) > 1 else ""
            result = parts[2].strip() if len(parts) > 2 else ""
            marker = "skip" if "跳过" in prefix else ("ok" if "通过" in prefix else "bad")
            atype = prefix.split("]", 1)[1].strip() if "]" in prefix else prefix
            out.append({"recorded": marker, "type": atype, "desc": desc, "result": result, "raw": text})
    return out


def parse_report(path: Path):
    """按「模板分组 → 子分组 → 用例 → 步骤」层级解析原报告，返回 (cases, css)。"""
    raw = path.read_text(encoding="utf-8", errors="replace")
    css_m = re.search(r"<style>([\s\S]*?)</style>", raw)
    css = css_m.group(1) if css_m else ""
    cases = []
    idx = 0
    for tg in re.split(r'<details class="template-group">', raw)[1:]:
        head_m = re.search(r'<summary class="template-group-heading">([\s\S]*?)</summary>', tg)
        head = head_m.group(1) if head_m else ""
        strong_m = re.search(r"<strong>([\s\S]*?)</strong>", head)
        tg_name = _strip(strong_m.group(1)) if strong_m else ""
        cons_m = re.search(r'<span class="status[^"]*">([\s\S]*?)</span>', head)
        constraint = _strip(cons_m.group(1)) if cons_m else ""
        for cg in re.split(r'<section class="case-group">', tg)[1:]:
            ch_m = re.search(r'<div class="case-group-heading">([\s\S]*?)</div>', cg)
            cg_strong = re.search(r"<strong>([\s\S]*?)</strong>", ch_m.group(1)) if ch_m else None
            cg_name = _strip(cg_strong.group(1)) if cg_strong else ""
            for p in re.split(r'<details class="case"', cg)[1:]:
                idx += 1
                cut = p.find('<details class="case"')
                if cut > 0:
                    p = p[:cut]
                name_m = re.search(r'class="name">([\s\S]*?)</span>', p)
                name = _strip(name_m.group(1)) if name_m else ""
                desc_m = re.search(r'class="description">([\s\S]*?)</span>', p)
                desc = _strip(desc_m.group(1)) if desc_m else ""
                h4 = [m.start() for m in re.finditer(r"<h4>第 \d+ 步", p)]
                if h4:
                    chunks = [p[:h4[0]]] + [
                        p[a:(h4[i + 1] if i + 1 < len(h4) else len(p))] for i, a in enumerate(h4)
                    ]
                else:
                    chunks = [p]
                steps = []
                for c in chunks:
                    m = re.search(r"<h5>请求体</h5><pre>([\s\S]*?)</pre>", c)
                    if not m:
                        continue
                    try:
                        body = json.loads(html.unescape(m.group(1)))
                    except Exception:
                        continue
                    steps.append({"body": body, "asserts": _parse_asserts(c)})
                cases.append({
                    "idx": idx, "group": tg_name, "constraint": constraint,
                    "subgroup": cg_name, "name": name, "desc": desc, "steps": steps,
                })
    return cases, css


# --------------------------------------------------------------------------
# HTTP 调用（含 SG ws 端点 TLS 重置重试与 429 退避）
# --------------------------------------------------------------------------
class Endpoint:
    def __init__(self, url: str, key: str, label: str, display_url: str):
        self.url = url.rstrip("/") + "/chat/completions"
        self.key = key
        self.label = label
        self.display_url = display_url
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        })

    def post(self, body: dict, stream: bool, max_attempts: int = 5):
        last_err = None
        for attempt in range(max_attempts):
            try:
                r = self.session.post(self.url, json=body, timeout=600, stream=bool(stream))
            except requests.RequestException as e:
                # SG ws 端点存在 TLS 握手期 connection reset，非凭证问题，退避重试
                last_err = f"{type(e).__name__}: {str(e)[:120]}"
                time.sleep(min(30, 2 * (2 ** attempt)) + random.uniform(0, 2))
                continue
            if r.status_code == 429:
                wait = min(60, 4 * (2 ** attempt)) + random.uniform(0, 3)
                time.sleep(wait)
                last_err = "HTTP 429"
                continue
            text = r.text
            headers = {k: v for k, v in r.headers.items() if k.lower() in _RESP_HDR_KEEP}
            return r.status_code, text, headers
        err = json.dumps({"error": f"request failed after retries: {last_err}"})
        return 0, err, {}


def parse_sse(text: str):
    chunks, done = [], False
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            done = True
            continue
        try:
            chunks.append(json.loads(payload))
        except Exception:
            continue
    return chunks, done


def synth_stream_response(chunks: list, model: str | None = None) -> dict:
    """把流式 chunk 合并成与原报告一致的结构（含 _joined），便于复用断言与渲染。"""
    content, reasoning, tool_calls = "", "", {}
    finish_reason, usage = None, None
    for c in chunks:
        if c.get("usage"):
            usage = c["usage"]
        for ch in c.get("choices") or []:
            if ch.get("finish_reason"):
                finish_reason = ch["finish_reason"]
            d = ch.get("delta") or {}
            if d.get("content"):
                content += d["content"]
            if d.get("reasoning_content"):
                reasoning += d["reasoning_content"]
            for tc in d.get("tool_calls") or []:
                i = tc.get("index", 0)
                slot = tool_calls.setdefault(i, {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if tc.get("id"):
                    slot["id"] = tc["id"]
                fn = tc.get("function") or {}
                if fn.get("name"):
                    slot["function"]["name"] += fn["name"]
                if fn.get("arguments"):
                    slot["function"]["arguments"] += fn["arguments"]
    msg = {"role": "assistant", "content": content}
    if reasoning:
        msg["reasoning_content"] = reasoning
    if tool_calls:
        msg["tool_calls"] = [tool_calls[k] for k in sorted(tool_calls)]
    choice = {"finish_reason": finish_reason, "message": msg}
    resp = {"_joined": content, "choices": [choice]}
    if model:
        resp["model"] = model
    if usage:
        resp["usage"] = usage
    return resp


# --------------------------------------------------------------------------
# JSONPath 子集解析 + 断言评估
# --------------------------------------------------------------------------
_TOKEN_RE = re.compile(r"\.([A-Za-z0-9_]+)|\[(\*|\d+)\]")


def jresolve(obj, path: str) -> list:
    if not path.startswith("$"):
        return [None]
    vals = [obj]
    for key, idx in _TOKEN_RE.findall(path[1:]):
        nxt = []
        for v in vals:
            if key:
                if isinstance(v, dict) and key in v:
                    nxt.append(v[key])
                else:
                    nxt.append(None)
            elif idx == "*":
                if isinstance(v, list) and v:
                    nxt.extend(v)
                else:
                    nxt.append(None)
            else:
                i = int(idx)
                if isinstance(v, list) and 0 <= i < len(v):
                    nxt.append(v[i])
                else:
                    nxt.append(None)
        vals = nxt
    return vals if vals else [None]


def _is_empty(v) -> bool:
    return v is None or v == "" or v == [] or v == {}


def _first_path(assertion: dict) -> str:
    for src in (assertion["result"], assertion["desc"], assertion["raw"]):
        m = re.search(r"\$[A-Za-z0-9_\.\[\]\*]+", src)
        if m:
            return m.group(0)
    return ""


def _first_choice(ctx):
    cs = (ctx["resp"] or {}).get("choices") or []
    return cs[0] if cs else {}


def _assistant_text(ctx) -> str:
    msg = _first_choice(ctx).get("message") or {}
    c = msg.get("content")
    if isinstance(c, list):
        return json.dumps(c, ensure_ascii=False)
    return c or ""


def _cached_tokens(usage: dict) -> int:
    if not usage:
        return 0
    d = usage.get("prompt_tokens_details") or {}
    if d.get("cached_tokens") is not None:
        return int(d.get("cached_tokens") or 0)
    for k in ("prompt_cache_hit_tokens", "cache_creation_input_tokens"):
        if usage.get(k) is not None:
            return int(usage.get(k) or 0)
    return 0


def eval_assert(a: dict, ctx: dict):
    """返回 (status, detail)：status ∈ {True, False, None(=SKIP)}。"""
    t = a["type"]
    res, desc, raw = a["result"], a["desc"], a["raw"]
    resp = ctx["resp"] or {}

    if t == "http_status":
        m = re.search(r"期望\s*(\d+)", res)
        expect = int(m.group(1)) if m else 200
        ok = ctx["status"] == expect
        return ok, f"status={ctx['status']} 期望 {expect}"

    if t == "http_status_in":
        m = re.search(r"期望∈\[([^\]]+)\]", res)
        allowed = [int(x) for x in re.findall(r"\d+", m.group(1))] if m else [200]
        ok = ctx["status"] in allowed
        return ok, f"status={ctx['status']} 期望∈{allowed}"

    if t == "finish_reason":
        m = re.search(r"期望\s*([A-Za-z_]+)", res)
        expect = m.group(1) if m else "stop"
        got = _first_choice(ctx).get("finish_reason")
        return got == expect, f"finish_reason={got} 期望 {expect}"

    if t in ("jsonpath_exists", "jsonpath_not_exists"):
        path = _first_path(a)
        vals = jresolve(resp, path)
        if t == "jsonpath_exists":
            ok = any(v is not None for v in vals)
            return ok, f"{path} {'存在' if ok else '不存在'}：{str(vals)[:120]}"
        ok = all(v is None for v in vals)
        return ok, f"{path} {'均不存在' if ok else '仍存在'}：{str(vals)[:120]}"

    if t in ("jsonpath_empty", "jsonpath_not_empty"):
        path = _first_path(a)
        vals = jresolve(resp, path)
        if t == "jsonpath_empty":
            ok = all(_is_empty(v) for v in vals)
            return ok, f"{path} {'为空' if ok else '非空'}：{str(vals)[:120]}"
        ok = all(not _is_empty(v) for v in vals)
        return ok, f"{path} {'非空' if ok else '为空'}：{str(vals)[:120]}"

    if t == "jsonpath_eq":
        path = _first_path(a)
        m = re.search(r"期望\s*(.+)$", res)
        expect = m.group(1).strip().strip('"').strip("'") if m else ""
        vals = jresolve(resp, path)
        got = vals[0]

        def _eq(g, e):
            if str(g) == e:
                return True
            try:
                return float(g) == float(e)
            except (TypeError, ValueError):
                return False
        ok = any(_eq(v, expect) for v in vals if v is not None)
        return ok, f"{path}={str(got)[:80]} 期望 {expect}"

    if t in ("jsonpath_gt", "jsonpath_lt"):
        path = _first_path(a)
        m = re.search(r"期望\s*([<>])\s*(-?\d+(?:\.\d+)?)", res)
        if not m:
            return None, "无法解析阈值"
        op, thr = m.group(1), float(m.group(2))
        vals = [v for v in jresolve(resp, path) if isinstance(v, (int, float))]
        ok = any((v > thr) if op == ">" else (v < thr) for v in vals)
        return ok, f"{path}={vals[:3]} 期望 {op} {thr}"

    if t == "jsonpath_len_gt":
        path = _first_path(a)
        m = re.search(r"期望\s*>\s*(\d+)", res)
        thr = int(m.group(1)) if m else 1
        vals = jresolve(resp, path)
        lens = [len(v) if isinstance(v, (str, list, dict)) else 0 for v in vals]
        ok = any(n > thr for n in lens)
        return ok, f"{path} 长度={lens[:3]} 期望 > {thr}"

    if t == "jsonpath_contains":
        path = _first_path(a)
        m = re.search(r'包含\s*"([^"]+)"', res) or re.search(r"包含\s*'([^']+)'", res)
        if not m:
            return None, "无法解析候选词"
        needle = m.group(1)
        vals = jresolve(resp, path)
        ok = any(needle in (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                 for v in vals if v is not None)
        return ok, f"{path} {'包含' if ok else '未包含'} {needle!r}"

    if t in ("jsonpath_contains_any", "jsonpath_not_contains_any"):
        path = _first_path(a)
        kw = "包含任一" if t == "jsonpath_contains_any" else "不包含任一"
        m = re.search(kw + r"\[([^\]]*)\]", res)
        cands = m.group(1).split() if m else []
        vals = jresolve(resp, path)
        text = " ".join(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
                        for v in vals if v is not None)
        hit = [c for c in cands if c and c in text]
        ok = bool(hit) if t == "jsonpath_contains_any" else not hit
        return ok, f"{path} 候选{cands} 命中{hit}"

    if t == "contains":
        m = re.search(r"包含\s*'([^']+)'", desc) or re.search(r'包含\s*"([^"]+)"', desc)
        if not m:
            return None, "无法解析候选词"
        needle = m.group(1)
        ok = needle in _assistant_text(ctx)
        return ok, f"assistant 文本 {'包含' if ok else '未包含'} {needle!r}"

    if t == "tool_call":
        m = re.search(r"期望≥\s*(\d+)", res)
        least = int(m.group(1)) if m else 1
        tcs = (_first_choice(ctx).get("message") or {}).get("tool_calls") or []
        return len(tcs) >= least, f"tool_calls={len(tcs)} 期望≥{least}"

    if t == "json_object":
        try:
            obj = json.loads(_assistant_text(ctx))
            ok = isinstance(obj, dict)
            return ok, f"content 解析为 {type(obj).__name__}"
        except Exception as e:
            return False, f"content 非合法 JSON: {str(e)[:80]}"

    if t == "json_schema":
        try:
            from jsonschema import validate
        except ImportError:
            return None, "jsonschema 未安装，跳过"
        rf = ctx["body"].get("response_format") or {}
        schema = (rf.get("json_schema") or {}).get("schema")
        if not schema:
            return None, "请求体无 json_schema"
        try:
            validate(instance=json.loads(_assistant_text(ctx)), schema=schema)
            return True, "schema 匹配"
        except Exception as e:
            return False, f"schema 不匹配: {str(e)[:120]}"

    if t == "usage_range":
        m = re.search(r"期望∈\[(\d+),\s*(\d+)\]", res)
        lo, hi = (int(m.group(1)), int(m.group(2))) if m else (0, 10 ** 9)
        val = _cached_tokens(resp.get("usage") or {})
        ok = lo <= val <= hi
        return ok, f"cache_tokens={val} 期望∈[{lo},{hi}]"

    if t == "sse_has_chunks":
        m = re.search(r"不少于\s*(\d+)", desc)
        least = int(m.group(1)) if m else 2
        n = len(ctx.get("chunks") or [])
        return n >= least, f"SSE chunks={n} 期望≥{least}"

    if t == "sse_done":
        ok = bool(ctx.get("done"))
        return ok, f"[DONE] {'收到' if ok else '未收到'}"

    if t == "stream_chunk_match_jsonpath":
        if "not_contains" in raw and "function" in raw:
            ok = True
            for c in ctx.get("chunks") or []:
                for ch in c.get("choices") or []:
                    if ch.get("finish_reason") == "tool_calls":
                        d = ch.get("delta") or {}
                        if "function" in json.dumps(d, ensure_ascii=False):
                            ok = False
            return ok, f"finish_reason=tool_calls 块 delta {'不含' if ok else '含'} function"
        return None, "stream 断言未重建"

    if t == "assertion_expression":
        return None, "复合表达式（由各子断言判定）"

    if t == "script":
        low = desc + " " + raw

        def _logprob_tokens():
            cs = (_first_choice(ctx).get("logprobs") or {}).get("content") or []
            return cs

        if "长度必须等于请求的 top_logprobs=5" in low:
            cs = _logprob_tokens()
            ok = bool(cs) and all(len(e.get("top_logprobs") or []) == 5 for e in cs)
            return ok, f"content 条数={len(cs)} top_logprobs 长度集合=" + str(
                sorted({len(e.get('top_logprobs') or []) for e in cs}))
        if "top_logprobs 必须存在且长度为 0" in low:
            cs = _logprob_tokens()
            ok = bool(cs) and all(len(e.get("top_logprobs") or []) == 0 for e in cs)
            return ok, f"content 条数={len(cs)} top_logprobs 长度集合=" + str(
                sorted({len(e.get('top_logprobs') or []) for e in cs}))
        if "思考内容不能进入 logprobs.content" in low:
            msg = _first_choice(ctx).get("message") or {}
            cs = _logprob_tokens()
            joined = "".join(e.get("token") or "" for e in cs)
            ok = bool(msg.get("reasoning_content")) and joined == (msg.get("content") or "")
            return ok, (f"reasoning 非空={bool(msg.get('reasoning_content'))} "
                        f"token 拼接等值={joined == (msg.get('content') or '')}")
        if "缓存命中率" in low:
            m = re.search(r">=\s*(\d+)%", desc)
            thr = int(m.group(1)) if m else 90
            usage = resp.get("usage") or {}
            pt = int(usage.get("prompt_tokens") or 0)
            hit = _cached_tokens(usage)
            rate = (hit / pt * 100) if pt else 0.0
            return rate >= thr, f"cached_tokens/prompt_tokens={hit}/{pt}={rate:.1f}% 期望≥{thr}%"
        return None, "script 断言未重建"

    return None, f"未知断言类型 {t}"


# --------------------------------------------------------------------------
# 回放主流程
# --------------------------------------------------------------------------
def _pretty(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2)


def run_case(case: dict, ep: Endpoint, model: str | None):
    results = []
    for i, step in enumerate(case["steps"], 1):
        body = json.loads(json.dumps(step["body"], ensure_ascii=False))
        if model:
            body["model"] = model
        stream = bool(body.get("stream"))
        t0 = time.time()
        status, text, headers = ep.post(body, stream=stream)
        elapsed = time.time() - t0
        parsed, chunks, done = None, None, False
        if stream and status == 200:
            chunks, done = parse_sse(text)
            parsed = synth_stream_response(chunks, model=body.get("model"))
            resp_obj = parsed
        else:
            try:
                parsed = json.loads(text)
                resp_obj = parsed
            except Exception:
                parsed = {"raw": text[:500]}
                resp_obj = text[:4000]
        ctx = {"status": status, "resp": parsed, "body": body, "chunks": chunks, "done": done, "text": text}
        asserts_out = []
        for a in step["asserts"]:
            if a["recorded"] == "skip":
                asserts_out.append({"type": a["type"], "status": None,
                                    "detail": "原报告标记跳过（不参与表达式）",
                                    "desc": a["desc"], "recorded": "skip"})
                continue
            ok, detail = eval_assert(a, ctx)
            asserts_out.append({"type": a["type"],
                                "status": None if ok is None else bool(ok),
                                "detail": detail, "desc": a["desc"], "recorded": a["recorded"]})
        usage = (parsed or {}).get("usage") if isinstance(parsed, dict) else None
        results.append({
            "step": i,
            "status": status,
            "elapsed_s": round(elapsed, 2),
            "elapsed_ms": int(round(elapsed * 1000)),
            "usage": usage,
            "req_body": body,
            "resp_body": resp_obj,
            "resp_headers": dict(sorted(headers.items())),
            "asserts": asserts_out,
        })
    return results


# --------------------------------------------------------------------------
# HTML 渲染（复用原报告模板骨架）
# --------------------------------------------------------------------------
def _fmt_dur(sec: float) -> str:
    s = int(round(sec))
    if s >= 60:
        return f"{s // 60}m {s % 60}s"
    return f"{s}s"


def _tokens_of(steps: list):
    ins = outs = 0
    seen = False
    for st in steps:
        u = st.get("usage") or {}
        if u.get("prompt_tokens") is not None or u.get("completion_tokens") is not None:
            seen = True
            ins += int(u.get("prompt_tokens") or 0)
            outs += int(u.get("completion_tokens") or 0)
    return (ins, outs) if seen else None


def render_html(summary: list, meta: dict, css: str) -> str:
    """按原供应商报告 HTML 骨架渲染回放结果（同 CSS/同层级/同字段名）。"""
    esc = html.escape
    total = len(summary)
    passed = sum(1 for s in summary if s["ok"])
    failed = total - passed
    pass_rate = int(round(passed / total * 100)) if total else 0
    fail_rate = int(round(failed / total * 100)) if total else 0
    total_sec = sum((st.get("elapsed_s") or 0) for s in summary for st in s["steps"])
    tot_in = tot_out = 0
    for s in summary:
        for st in s["steps"]:
            u = st.get("usage") or {}
            tot_in += int(u.get("prompt_tokens") or 0)
            tot_out += int(u.get("completion_tokens") or 0)
    overall_status = "通过" if failed == 0 else "未通过"

    out = [
        "<!doctype html>",
        '<html lang="zh-CN">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>测试报告 {esc(meta['model'])}</title>",
        "<style>" + css + "</style>",
        "</head>",
        "<body>",
        f"  <h1>测试报告 {esc(meta['model'])}</h1>"
        '<span class="status ok header-status">回放验证</span>',
        f'  <p class="sub">生成时间：{esc(meta["generated_at"])}</p>',
        "  <section class=\"overview-section\">",
        "    <h2>基础信息</h2>",
        '    <div class="overview-grid">',
    ]

    def _ov(label, value):
        return (f'<div class="overview-item"><span class="overview-label">{esc(label)}</span>'
                f'<span class="overview-value">{esc(value)}</span></div>')

    out.append(_ov("模型 ID", meta["model"]))
    out.append(_ov("模型协议", "openai_chat"))
    out.append(_ov("平台 / 供应商", meta["platform"]))
    out.append(_ov("API 地址", meta["display_url"]))
    out.append(_ov("TPM", "-"))
    out.append(_ov("RPM", "-"))
    out.append(_ov("状态", overall_status))
    out.append(_ov("开始时间", meta["start_at"]))
    out.append(_ov("结束时间", meta["end_at"]))
    out.append(_ov("Token 用量", f"输入 {tot_in:,} · 输出 {tot_out:,} · 总计 {tot_in + tot_out:,}"))
    out.append("    </div>")
    out.append("  </section>")

    out += [
        '  <section class="summary-section">',
        "    <h2>结果概览</h2>",
        f'    <div class="progress-label"><strong>已完成 {total} / 总 {total} 个用例</strong><span>100%</span></div>',
        '    <div class="progress"><span style="width:100%"></span></div>',
        '    <div class="metrics">',
        f"      <div><span>测试用例数</span><strong>{total}</strong></div>",
        f'      <div><span>通过用例数</span><strong class="ok-text">{passed}</strong></div>',
        f'      <div><span>不通过用例数</span><strong class="bad-text">{failed}</strong></div>',
        '      <div><span>告警用例数</span><strong class="warn-text">0</strong></div>',
        "      <div><span>待执行用例数</span><strong>0</strong></div>",
        f"      <div><span>用例通过率</span><strong>{pass_rate}%</strong></div>",
        f'      <div><span>用例不通过率</span><strong class="bad-text">{fail_rate}%</strong></div>',
        f"      <div><span>测试耗时</span><strong>{_fmt_dur(total_sec)}</strong></div>",
        "    </div>",
        "  </section>",
        '  <div class="toolbar">',
        '    <button type="button" onclick="document.querySelectorAll(\'details.template-group, details.case\').forEach(function(d){d.open=true;})">展开全部</button>',
        '    <button type="button" onclick="document.querySelectorAll(\'details.template-group, details.case\').forEach(function(d){d.open=false;})">收起全部</button>',
        "  </div>",
        f'  <h2 style="font-size:16px;">结果详情（{total}）</h2>',
    ]

    # 分组：模板分组 → 子分组（保序）
    tg_order, tg_map = [], {}
    for s in summary:
        g = s.get("group") or ""
        if g not in tg_map:
            tg_map[g] = {"constraint": s.get("constraint") or "阻塞性 · 必须全部通过",
                         "subs": [], "sub_map": {}}
            tg_order.append(g)
        sub = s.get("subgroup") or g
        if sub not in tg_map[g]["sub_map"]:
            tg_map[g]["sub_map"][sub] = []
            tg_map[g]["subs"].append(sub)
        tg_map[g]["sub_map"][sub].append(s)

    for g in tg_order:
        info = tg_map[g]
        gs = [s for sub in info["subs"] for s in info["sub_map"][sub]]
        gp = sum(1 for x in gs if x["ok"])
        g_ok = gp == len(gs)
        out.append('  <details class="template-group">')
        out.append(
            f'  <summary class="template-group-heading"><strong>{esc(g)}</strong>'
            f'<span class="status {"ok" if g_ok else "bad"}">{esc(info["constraint"])}</span>'
            f"<span>通过 {gp} / {len(gs)}</span>"
            f'<span>{"约束已满足" if g_ok else "未满足约束"}</span></summary>'
        )
        for sub in info["subs"]:
            ss = info["sub_map"][sub]
            sp = sum(1 for x in ss if x["ok"])
            sf = len(ss) - sp
            out.append('  <section class="case-group">')
            head = (f'  <div class="case-group-heading"><strong>{esc(sub)}</strong>'
                    f"<span>{len(ss)} 个用例</span>"
                    f'<span class="status ok">通过 {sp}</span>')
            if sf > 0:
                head += f'<span class="status bad">未通过 {sf}</span>'
            head += "</div>"
            out.append(head)
            out.append('  <div class="case-table-header"><span aria-hidden="true"></span><span>序号</span>'
                       "<span>用例名称</span><span>用例描述</span><span>耗时</span>"
                       "<span>Token（输入 / 输出）</span><span>状态</span><span>操作</span></div>")
            out.append('  <div class="case-list">')
            for s in ss:
                steps = s["steps"]
                dur_ms = sum(int(st.get("elapsed_ms") or 0) for st in steps)
                toks = _tokens_of(steps)
                tok_txt = f"{toks[0]:,} / {toks[1]:,}" if toks else "-"
                st_cls = "ok" if s["ok"] else "bad"
                st_txt = "通过 · 通过率 100%" if s["ok"] else "未通过 · 通过率 0%"
                out.append('  <details class="case">')
                out.append("  <summary>")
                out.append(f'    <span class="idx">{s["idx"]}.</span>')
                out.append(f'    <span class="name">{esc(s["name"])}</span>')
                out.append(f'    <span class="description">{esc(s.get("desc") or "")}</span>')
                out.append(f'    <span class="duration">{dur_ms}ms</span>')
                out.append(f'    <span class="tokens">{tok_txt}</span>')
                out.append(f'    <span class="status {st_cls}">{st_txt}</span>')
                out.append('    <span class="action">执行日志</span>')
                out.append("  </summary>")
                meta_txt = (f"分组：{s.get('subgroup') or ''}\u3000·\u3000说明：{s.get('desc') or ''}"
                            f"\u3000·\u3000耗时：{dur_ms}ms")
                if toks:
                    meta_txt += f"\u3000·\u3000Token：输入 {toks[0]:,} · 输出 {toks[1]:,}"
                errs = [a for st in steps for a in st["asserts"] if a["status"] is False]
                if errs:
                    a0 = errs[0]
                    meta_txt += f"\u3000·\u3000错误：{a0['type']}: {a0['detail']}"
                out.append(f'  <p class="meta">{esc(meta_txt)}</p>')
                multi = len(steps) > 1
                for st in steps:
                    if multi:
                        out.append(f"  <h4>第 {st['step']} 步（replay）</h4>")
                    out.append(f"<h5>请求 URL</h5><pre>{esc(meta['display_url'])}</pre>")
                    out.append(f"<h5>请求体</h5><pre>{esc(_pretty(st.get('req_body')))}</pre>")
                    out.append('<h5>请求头</h5><pre>{\n  "Content-Type": "application/json"\n}</pre>')
                    resp_txt = _pretty(st.get("resp_body")) if not isinstance(st.get("resp_body"), str) \
                        else st.get("resp_body")
                    out.append(f"<h5>响应体</h5><pre>{esc(resp_txt)}</pre>")
                    out.append(f"<h5>响应头</h5><pre>{esc(_pretty(st.get('resp_headers') or {}))}</pre>")
                    lis = []
                    for a in st["asserts"]:
                        if a["status"] is True:
                            cls, tag = "ok", "通过"
                        elif a["status"] is False:
                            cls, tag = "bad", "失败"
                        else:
                            cls, tag = "", "跳过"
                        text = f"[{tag}] {a['type']} · {a.get('desc') or ''} · {a['detail']}"
                        lis.append(f'<li class="{cls}">{esc(text)}</li>')
                    out.append('<h5>断言</h5><ul class="asserts">' + "\n".join(lis) + "</ul>")
                out.append("</details>")
            out.append("</div>")
            out.append("</section>")
        out.append("</details>")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="回放供应商测试报告用例到百炼端点")
    ap.add_argument("--report", required=True, help="供应商测试报告 HTML 路径")
    ap.add_argument("--cases", default="", help="只跑指定用例序号，逗号分隔；默认全部")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="替换请求体中的 model，传空字符串则保持原值")
    ap.add_argument("--key-var", default=DEFAULT_KEY_VAR, help=".env 中的密钥变量名")
    ap.add_argument("--endpoint", choices=["ws", "public"], default="ws",
                    help="ws=用 <KEY_VAR>_URL；public=按地域公共域名")
    ap.add_argument("--base-url", default="", help="显式指定 compatible-mode 基址（优先于 --endpoint）")
    ap.add_argument("--out", default="", help="结果 JSON 输出路径（可选）")
    ap.add_argument("--html", default="", help="HTML 报告输出路径（可选，复用原报告模板）")
    args = ap.parse_args()

    env = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    key = (env.get(args.key_var) or "").strip()
    if not key:
        print(f"[ERROR] .env 缺少变量 {args.key_var}")
        return 2
    if args.base_url:
        base, label, disp = args.base_url, f"custom({args.key_var})", "<custom-base-url>/chat/completions"
    elif args.endpoint == "ws":
        base = (env.get(args.key_var + "_URL") or "").strip()
        if not base:
            print(f"[ERROR] .env 缺少配对变量 {args.key_var}_URL（可改用 --endpoint public）")
            return 2
        label = f"ws:{args.key_var}_URL"
        region_host = "ap-southeast-1" if "SG" in args.key_var else ("cn-beijing" if "BJ" in args.key_var else "ap-southeast-1")
        disp = f"https://<workspace-endpoint>.{region_host}.maas.aliyuncs.com/compatible-mode/v1/chat/completions"
    else:
        region = "INTL_SG" if ("SG" in args.key_var or "INTL" in args.key_var) else "CN"
        base, label = PUBLIC_BASE[region], f"public:{region}"
        disp = base.rstrip("/") + "/chat/completions"
    ep = Endpoint(base, key, label, disp)

    cases, css = parse_report(Path(args.report))
    wanted = {int(x) for x in args.cases.split(",") if x.strip()} if args.cases else None
    model = args.model or None
    print(f"报告: {Path(args.report).name} | 用例数: {len(cases)} | 端点: {label} | 模型: {model or '(保持原值)'}")

    t_start = datetime.now()
    summary = []
    for c in cases:
        if wanted and c["idx"] not in wanted:
            continue
        if not c["steps"]:
            print(f"[{c['idx']:>2}] {c['name']}  -> 无可回放请求体，跳过")
            continue
        res = run_case(c, ep, model)
        flat = [a["status"] for st in res for a in st["asserts"] if a["status"] is not None]
        case_ok = all(flat) if flat else True
        rec = [a["recorded"] for st in res for a in st["asserts"] if a.get("recorded") != "skip"]
        recorded_ok = ("bad" not in rec) if rec else None
        summary.append({
            "idx": c["idx"], "name": c["name"], "group": c["group"],
            "constraint": c["constraint"], "subgroup": c["subgroup"], "desc": c["desc"],
            "ok": case_ok, "recorded_ok": recorded_ok, "steps": res,
        })
        print(f"[{c['idx']:>2}] {'PASS' if case_ok else 'FAIL'} {c['name']} | "
              f"steps={len(res)} status={[s['status'] for s in res]}")
        for st in res:
            for a in st["asserts"]:
                tag = "OK  " if a["status"] is True else ("FAIL" if a["status"] is False else "SKIP")
                print(f"      step{st['step']} {tag} {a['type']}: {a['detail']}")
    t_end = datetime.now()

    passed = sum(1 for s in summary if s["ok"])
    print(f"\n合计: {passed}/{len(summary)} 用例通过")
    if args.out:
        Path(args.out).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"结果已写入: {args.out}")
    if args.html:
        platform = "Aliyun(sg) 回放" if "SG" in args.key_var else ("Aliyun(cn) 回放" if args.key_var else "回放")
        meta = {
            "generated_at": t_end.strftime("%Y/%m/%d %H:%M:%S"),
            "start_at": t_start.strftime("%Y/%m/%d %H:%M:%S"),
            "end_at": t_end.strftime("%Y/%m/%d %H:%M:%S"),
            "report_name": Path(args.report).name,
            "endpoint_label": label,
            "display_url": disp,
            "platform": platform,
            "model": model or DEFAULT_MODEL,
        }
        Path(args.html).write_text(render_html(summary, meta, css), encoding="utf-8")
        print(f"HTML 报告已写入: {args.html}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
