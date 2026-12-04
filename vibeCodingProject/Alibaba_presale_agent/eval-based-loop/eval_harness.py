"""评测集闭环 — 从历史交付记录自迭代生成 golden set，回归评估当前架构

三个子命令（准确性优先，完成时间并列重要）：
  build    挖 qa.db 历史 → LLM 提炼评测锚点 → 生成 golden set
  run      回放 golden set 打当前架构 → 准确性(pass/warn/fail) + 耗时(avg/p95/max)
  refresh  评判新增历史记录 → 自迭代追加 golden set（覆盖新题型）

运行:
  .venv/bin/python eval-based-loop/eval_harness.py build --limit 24
  .venv/bin/python eval-based-loop/eval_harness.py run
  .venv/bin/python eval-based-loop/eval_harness.py refresh --limit 10

前置: 8000 端口服务就绪；环境变量含 DASHSCOPE_API_KEY / DASHSCOPE_BASE_URL
产物: data/eval/golden_set.json（评测集，含真实客户问题 → 已 gitignore，不入库）
      data/reports/eval-<ts>.md/.json（回归报告）

分层判据（沿用项目「按出错成本分层」+ judge_quality.py）：
  - 代码硬指标：价格正确性由「实时证据链」保证——价格类硬门 = price_status==official
    且 price_audit 非 mismatch（**不**拿历史价格数字做等值断言，避免官方调价被误判回归）；
    内部路径泄漏、表格列序由代码判。另有两道不依赖 judge 的确定性硬门（2026-12-03）：
    缓存价硬门（官方结构化目录为 oracle，公布过缓存命中价的型号，回答表 Cache Input
    列不得为占位符）与地域硬门（行标签地域与 scope 自相矛盾即错标）。
  - GLM-5.3 跨厂商评审：要点覆盖 + 表达四维（structure/caliber/brevity/usability），
    绝不用 judge 自身记忆判价格对错。
  - 耗时：pipeline 已落库 latency_ms，run 直接取 done 事件，统计 avg/p95/max。

已知局限：run 以单轮独立回放（不携带历史），依赖上下文的省略式追问
（如“似乎没明白打几折的意思”）复现会失真，build 后可人工剔除此类 case。
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_quality import (  # noqa: E402  复用既有分层评审判据
    JUDGE_MODEL, RUBRIC, ask, hard_checks, judge_concurrency, judge_effort, judge_effort_name,
    verdict_of,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "qa.db"
SET_PATH = ROOT / "data" / "eval" / "golden_set.json"
BASELINE_PATH = ROOT / "data" / "eval" / "baseline.json"
# run 的逐 case 断点文件：每跑完一条就落盘，--resume 从中续跑，整轮成功后删除
PARTIAL_PATH = ROOT / "data" / "eval" / "eval-partial.json"
REPORT_DIR = ROOT / "data" / "reports"
BASE = os.getenv("EVAL_BASE", "http://127.0.0.1:8000")
PRICE_RE = re.compile(r"\$\s?\d+(?:\.\d+)?")

# ── 评测锚点提炼（build/refresh 用）──
EXTRACT_RUBRIC = """你是问答服务评测集的构建员。给定一条真实客户问题与当时的回答，
提炼出可复现的评测锚点，用于日后回归测试同一架构。

【重要边界】价格数字由代码从官方定价页抽取注入，不要用你的记忆判断价格对错，
锚点也不要依赖具体价格数字（官方会调价，依赖数字会造成假回归）。

只提炼以下内容：
- type：题型，取值 price/compare/spec/agent/fx/tpm/chitchat/stock/love/other
- must_contain：正确回答必须覆盖的要点（2-5 条，表述稳定，如"给出新加坡USD七列表格"
  "结论先行对比两模型""明确拒答不存在的型号"，不要写具体价格）
- must_avoid：必须避免的问题（如"答非所问""泄漏内部文件路径""编造不存在的型号"）
- focus：一句话考点

输出严格 JSON（不要 markdown 代码块、不要额外文字）：
{"type":"...","must_contain":["..."],"must_avoid":["..."],"focus":"..."}"""


def _client() -> OpenAI:
    if not os.getenv("DASHSCOPE_API_KEY"):
        print("未设置 DASHSCOPE_API_KEY")
        sys.exit(2)
    # 必须显式设超时：SDK 默认 600s 且不随系统休眠计时，机器休眠后连接失效时
    # 评审调用会无限期挂起，整轮结果（只在结束时落盘）全部丢失（2026-12-04 实测连丢两轮）。
    # 重试由 _llm_json 自己做，这里关掉 SDK 重试。
    return OpenAI(api_key=os.environ["DASHSCOPE_API_KEY"],
                  base_url=os.environ["DASHSCOPE_BASE_URL"],
                  timeout=float(os.getenv("EVAL_JUDGE_TIMEOUT", "300")), max_retries=0)


def _llm_json(client: OpenAI, prompt: str, max_tokens: int = 24000, retries: int = 3,
              model: str | None = None, enable_thinking: bool | None = None,
              extra_body: dict | None = None) -> dict:
    """调 judge 模型取严格 JSON（GLM-5.3 强制思考，max_tokens 给足预算）。

    带重试：远端 DashScope 端点偶发 DNS/连接抖动（本机 DNS 劫持），
    单次瞬时错误不应中断整轮评测。
    """
    last_err = ""
    for attempt in range(retries):
        try:
            request = {
                "model": model or JUDGE_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                # GLM-5.3 默认给足思考预算；日报可用 glm-5.2 关思考控制延迟。
                "max_tokens": max_tokens, "temperature": 0,
            }
            if enable_thinking is not None:
                request["extra_body"] = {"enable_thinking": enable_thinking}
            if extra_body:
                request["extra_body"] = {**(request.get("extra_body") or {}), **extra_body}
            resp = client.chat.completions.create(**request)
            choice = resp.choices[0]
            raw = (choice.message.content or "").strip()
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.M).strip()
            try:
                return json.loads(raw)
            except Exception as e:
                fin = choice.finish_reason
                used = resp.usage.total_tokens if resp.usage else "?"
                print(f"    [JSON 解析失败] {str(e)[:60]} | finish={fin} tokens={used} | raw={raw[:120]!r}")
                return {}
        except Exception as e:
            last_err = str(e)[:100]
            print(f"    [judge 连接失败 attempt{attempt + 1}/{retries}] {last_err}")
            time.sleep(3 * (attempt + 1))
    print(f"    [judge {retries} 次重试均失败] {last_err}")
    return {}


def _norm_q(q: str) -> str:
    q = (q or "").lower().strip()
    q = re.sub(r"[\s。？！?!，,、]+$", "", q)  # 去尾部标点（“了。”与“了”视为同题）
    return re.sub(r"\s+", "", q)


def _read_history(db_path: Path) -> list[dict]:
    """读历史交付记录（非中断、有答案），按 id 升序。

    排除 judge-* 会话：run/judge_quality 会往 qa.db 写评测记录，
    不过滤会让 refresh 把评测自身记录重新 ingest（自迭代污染）。
    """
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT id, question, answer, price_status, price_audit, latency_ms,"
            " feedback, feedback_reason, created_at FROM answers"
            " WHERE interrupted=0 AND answer!=''"
            " AND session_id NOT LIKE 'judge-%' AND session_id NOT LIKE 'replay-%'"
            " AND session_id NOT LIKE 'diagnose-%'"
            " ORDER BY id"
        ).fetchall()
    finally:
        conn.close()
    src = Path(db_path).stem
    out = []
    for r in rows:
        d = dict(r)
        d["_src"] = src          # 来源库标签（local/remote-qa），跨库 id 会碰撞，需前缀区分
        d["_db"] = str(db_path)
        out.append(d)
    return out


def _read_merged(db_paths: list[str]) -> list[dict]:
    """读多个 qa.db（本地 + 远端拷贝）并合并，每条带来源标签。"""
    rows: list[dict] = []
    for db in db_paths:
        p = Path(db)
        if not p.exists():
            print(f"[跳过] 库不存在: {db}")
            continue
        part = _read_history(p)
        print(f"  库 {p.name}: {len(part)} 条有效记录")
        rows += part
    return rows


def _pick_candidates(rows: list[dict], limit: int) -> list[dict]:
    """跨库去重 + 优先级排序：踩/审计不符(回归硬case) > 官方核实 > 其他。

    同问题跨库保留 created_at 最新一条；同优先级内新记录优先。
    """
    seen: dict[str, dict] = {}
    for r in rows:
        k = _norm_q(r["question"])
        if k not in seen or (r.get("created_at") or "") > (seen[k].get("created_at") or ""):
            seen[k] = r
    uniq = list(seen.values())

    def prio(r):
        if r.get("feedback") == "down" or (r.get("price_audit") or "").startswith("mismatch"):
            return 0
        if r.get("price_status") == "official":
            return 1
        return 2

    uniq.sort(key=lambda r: r.get("created_at") or "", reverse=True)  # 新→旧
    uniq.sort(key=prio)  # 稳定排序，同优先级内保持新记录优先
    return uniq[:limit]


def _extract_anchor(client: OpenAI, r: dict) -> dict:
    prompt = f"""{EXTRACT_RUBRIC}

<question>
{r['question']}
</question>

<answer>
{r['answer'][:3000]}
</answer>

只提炼锚点，直接输出 JSON。"""
    a = _llm_json(client, prompt)
    return {
        "type": a.get("type", "other"),
        "must_contain": a.get("must_contain", [])[:6],
        "must_avoid": a.get("must_avoid", [])[:6],
        "focus": a.get("focus", ""),
    }


def _load_set() -> dict:
    if SET_PATH.exists():
        return json.loads(SET_PATH.read_text(encoding="utf-8"))
    return {"meta": {}, "cases": []}


def _save_set(s: dict) -> None:
    SET_PATH.parent.mkdir(parents=True, exist_ok=True)
    SET_PATH.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


def cmd_build(args) -> None:
    rows = _read_merged(args.db)
    cands = _pick_candidates(rows, args.limit or 24)
    print(f"合并 {len(rows)} 条 → 跨库去重优先选取 {len(cands)} 条构建评测集")
    client = _client()
    cases = []
    for i, r in enumerate(cands, 1):
        print(f"[{i}/{len(cands)}] {r['_src']}#{r['id']} {r['question'][:46]}")
        anchor = _extract_anchor(client, r)
        ref_prices = sorted(set(PRICE_RE.findall(r["answer"]))) if r["price_status"] == "official" else []
        cases.append({
            "id": f"{r['_src']}-{r['id']}",
            "question": r["question"],
            "source": r["_src"],
            "source_answer_id": r["id"],
            "feedback": r.get("feedback") or "",
            "ref_price_status": r["price_status"],
            "ref_price_numbers": ref_prices,   # 仅信息展示，不作等值硬门
            "ref_latency_ms": r["latency_ms"],
            **anchor,
        })
        print(f"    type={anchor['type']} focus={anchor['focus'][:40]}")
    sources = {}
    for db in args.db:
        part = [r for r in rows if r["_db"] == str(Path(db))]
        sources[str(Path(db))] = {
            "last_max_id": max((r["id"] for r in part), default=0),
            "records": len(part),
        }
    s = {
        "meta": {
            "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "sources": sources,
            "judge_model": JUDGE_MODEL,
            "count": len(cases),
        },
        "cases": cases,
    }
    _save_set(s)
    print(f"\n评测集已生成: {SET_PATH}（{len(cases)} case，来源 {len(sources)} 库）")


def _run_judge(client: OpenAI, case: dict, answer: str, hard: dict) -> dict:
    """要点覆盖 + 表达四维评审（标签隔离，避免元数据被当回答内容）。"""
    mc = "\n".join(f"- {x}" for x in case.get("must_contain", [])) or "（无）"
    ma = "\n".join(f"- {x}" for x in case.get("must_avoid", [])) or "（无）"
    prompt = f"""{RUBRIC}

额外评审维度 coverage（1-5）：回答是否覆盖以下必须要点。
<must_contain>
{mc}
</must_contain>
<must_avoid>
{ma}
</must_avoid>

<question>
{case['question']}
</question>

<answer>
{answer}
</answer>

<system_meta has_table="{hard['has_table']}" price_status="{hard['price_status']}"
 kb_leak="{len(hard['kb_leak']) > 0}" />
<!-- system_meta 是系统元数据，不属于回答内容，不要当作回答泄漏来扣分 -->

只评审 <answer> 内文本。输出 JSON，scores 增加 coverage 键：
{{"scores":{{"structure":n,"caliber":n,"brevity":n,"usability":n,"coverage":n}},
 "verdict":"pass|warn|fail","issues":["..."],"one_line":"..."}}"""
    # 思考强度与并发数一样，两处评审共用 judge_quality 里的同一个开关（依据见 judge_effort）
    out = _llm_json(client, prompt, extra_body=judge_effort())
    # verdict_of 靠 raw_ok 区分「评审没有给出可用结果」。这里必须补：_llm_json 解析失败
    # 返回 {}，而这里以前原样返回，raw_ok 恒为空 → 全部 case 被判 warn，pass 分支走不到
    # （2026-11-12 至 12-04 的报告全部 pass=0）。verdict 是三档之一且有非空 scores 才算可用。
    return {**out, "raw_ok": _judge_valid(out)}


_VERDICTS = ("pass", "warn", "fail")


def _judge_valid(jd: dict) -> bool:
    """评审结果可用：verdict 是三档之一，且 scores 是非空字典。"""
    return (jd.get("verdict") in _VERDICTS
            and isinstance(jd.get("scores"), dict) and bool(jd["scores"]))


def _verdict_recorded(r: dict) -> str:
    """报告里一条结果的最终判定，按现行规则读。

    2026-12-04 之前 run 的评审结果不带 raw_ok，verdict_of 把它们一律判成 warn。
    旧报告存了评审的 verdict 与分数，这里按现行规则重算，不必重跑；硬门失败、评审
    没有给出可用结果、评审自己判 warn/fail 的保持原判。
    """
    jd = r.get("judge") or {}
    if r.get("hard_fail") or jd.get("raw_ok") is not None or not _judge_valid(jd):
        return r["verdict"]
    return verdict_of(r.get("hard") or {"kb_leak": []}, {**jd, "raw_ok": True})


def _percentile(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    k = max(0, min(len(s) - 1, int(round(p / 100 * (len(s) - 1)))))
    return s[k]


# ── 缓存价 oracle 与地域硬门（代码层确定性判据，不依赖 judge 记忆）──
# 背景（2026-12-03 事故）：官方文档页下线缓存子表后，证据表缓存列全是「—」，
# 但 price_status 仍为 official、输出审计也不报 mismatch——旧硬门对此完全无感。
# 判据：以官方结构化价格目录为 oracle，oracle 标明该型号在该地域公布过缓存
# 命中单价时，回答表里的「缓存输入价格 (Cache Input)」列不得为占位符。
CATALOG_API = ("https://home.qwencloud.com/data/api.json"
               "?product=AliyunDeliveryService&action=ListModelSeries")
CATALOG_FORM = {"product": "AliyunDeliveryService", "action": "ListModelSeries", "sec_token": ""}
_CACHE_TYPES = ("input_token_cache", "input_token_cache_read", "omni_input_token_cache")
_PLACEHOLDER = {"—", "-", "–", ""}
_ORACLE_REGION = {"Singapore": "ap-southeast-1", "China (Beijing)": "cn-beijing"}
# 标准价格表的型号标题行：**<官方 model id> · ...**（表格由代码渲染、LLM 逐字输出）
_TABLE_TITLE_RE = re.compile(r"^\*\*([a-z0-9][a-z0-9._-]*) · [^*\n]+\*\*\s*$")
# 行标签 = <Region>[ · <scope/时段>]：地域与 scope 指向不同地理即自相矛盾
_FOREIGN_SCOPE_RE = re.compile(
    r"^(?:China \(Beijing\)|Singapore) · "
    r"(?:Virginia|United States.*|US \(.*|Hong Kong.*|European Union.*|Japan.*)"
)
_ORACLE: dict[str, dict] | None = None


def _load_oracle() -> dict[str, dict] | None:
    """{region: {model_id: {price_type: price}}}，单次 run 内常驻；目录不可达返回 None。

    目录是 qwencloud.com/pricing/api 页面背后的官方结构化数据（匿名可读）。
    评测中只作 oracle：判「该型号在该地域是否公布过缓存命中价」，不拿它做等值断言
    （服务端与评测各自独立取数，服务端断网降级时仍能被这里判出来）。
    """
    global _ORACLE
    if _ORACLE is not None:
        return _ORACLE
    out: dict[str, dict] = {}
    try:
        for region, rid in _ORACLE_REGION.items():
            params = {"orderType": "Featured", "language": "en-US", "modelRegion": rid}
            r = httpx.post(CATALOG_API, timeout=30, data={
                **CATALOG_FORM, "region": rid, "params": json.dumps(params)})
            r.raise_for_status()
            data = (r.json().get("data") or {}).get("Data") or []
            prices: dict[str, dict] = {}
            for group in data:
                for item in group.get("Items") or []:
                    if item.get("Model") and item.get("Prices"):
                        prices[item["Model"]] = {
                            p.get("Type"): p.get("Price") for p in item["Prices"] if p.get("Type")
                        }
            out[region] = prices
        _ORACLE = out
    except Exception as e:
        print(f"  [oracle] 官方价格目录不可达，缓存价硬门本轮跳过: {str(e)[:60]}")
    return _ORACLE


def _price_tables(answer: str) -> list[tuple[str | None, list[list[str]]]]:
    """回答里的标准价格表 → [(型号, [表头, 数据行...])]；型号取表上方 **<id> · ...** 标题。

    无法确定型号（LLM 改写了标题行）时型号为 None，调用方据此跳过，不臆测。
    """
    tables: list[tuple[str | None, list[list[str]]]] = []
    model: str | None = None
    cur: list[list[str]] | None = None
    for line in answer.splitlines():
        s = line.strip()
        m = _TABLE_TITLE_RE.match(s)
        if m:
            model = m.group(1)
            cur = None
            continue
        if s.startswith("|"):
            if cur is None:
                cur = []
                tables.append((model, cur))
            cur.append([c.strip() for c in s.strip("|").split("|")])
        else:
            cur = None
    out = []
    for mdl, rows in tables:
        data = [r for r in rows[1:] if r and not r[0].startswith("-")]
        if data and any("cache input" in c.lower() for c in rows[0]):
            out.append((mdl, [rows[0]] + data))
    return out


def _question_models(question: str, oracle: dict) -> set[str]:
    """问题文本命中的 oracle 型号（归一后子串匹配；被更长命中覆盖的短前缀剔除）。"""
    q = re.sub(r"[^a-z0-9]", "", (question or "").lower())
    hits = {
        m
        for prices in oracle.values()
        for m in prices
        if (k := re.sub(r"[^a-z0-9]", "", m.lower())) and k in q
    }
    return {m for m in hits if not any(m != n and n.startswith(m) for n in hits)}


def cache_gate(answer: str, question: str = "") -> list[str]:
    """缓存价硬门：oracle 有该型号该地域的缓存命中价，回答却留占位符 → 违规。

    型号优先取表上方的 **<id> · ...** 标题行；LLM 常不抄标题（2026-12-03 基线实测
    事故原题的表就没有），此时退回问题文本定型号——只在问题恰好命中一个 oracle
    型号时才判，命中多个则无法把表归属到型号，跳过不臆测（由 judge coverage 兜）。
    """
    oracle = _load_oracle()
    if not oracle:
        return []
    q_models = _question_models(question, oracle)
    bad = []
    for model, rows in _price_tables(answer):
        if not model:
            if len(q_models) != 1:
                continue
            model = next(iter(q_models))
        ci = next(i for i, c in enumerate(rows[0]) if "cache input" in c.lower())
        for cells in rows[1:]:
            region = cells[0].split(" · ")[0].strip()
            prices = oracle.get(region, {}).get(model, {})
            if any(t in prices for t in _CACHE_TYPES) and ci < len(cells) and cells[ci] in _PLACEHOLDER:
                bad.append(f"{model}@{region} 缓存输入价为占位符")
    return sorted(set(bad))


def region_gate(answer: str) -> list[str]:
    """地域硬门：行标签的地域与 scope 自相矛盾即为错标（如 China (Beijing) · Virginia）。"""
    return sorted({
        f"地域标错: {cells[0]}"
        for _, rows in _price_tables(answer) for cells in rows[1:]
        if cells and _FOREIGN_SCOPE_RE.match(cells[0])
    })


def _ask_robust(question: str, attempts: int = 2) -> dict:
    """ask 的瞬态容错：问答失败（空回答 / 流中断）时重试，免得把网络抖动记成 fail。

    2026-12-04 实测机器休眠后偶发拿到没有 SSE 事件的响应（error 与 answer 都为空），
    单次失败直接落成 fail 会污染准确性指标。
    """
    last: dict = {}
    for n in range(1, attempts + 1):
        try:
            r = ask(question)
        except Exception as e:
            r = {"answer": "", "done": {}, "elapsed": 0,
                 "error": f"{type(e).__name__}: {str(e)[:100]}"}
        if r["answer"] and not r["error"]:
            return r
        last = {**r, "error": r["error"] or "响应内无 SSE 事件（answer/done 均为空）"}
        if n < attempts:
            print(f"  ⚠️ 问答失败（第 {n} 次），重试: {last['error'][:80]}")
            time.sleep(2)
    return last


def cmd_run(args) -> None:
    s = _load_set()
    cases = s.get("cases", [])
    if not cases:
        print("评测集为空，先跑 build")
        sys.exit(2)
    if args.limit:
        cases = cases[:args.limit]
    if args.ids:
        # 按前缀筛选回放（补跑新增 case / 定向复测用）；无命中直接报错，不静默跑全集
        cases = [c for c in cases if any(c["id"].startswith(p) for p in args.ids)]
        if not cases:
            print(f"--ids 未匹配任何 case: {args.ids}")
            sys.exit(2)
    try:
        httpx.get(f"{BASE}/api/health", timeout=5).raise_for_status()
    except Exception as e:
        print(f"服务不可用: {e}")
        sys.exit(2)
    client = _client()
    print("=" * 64)
    print(f"架构回归评测 — {len(cases)} case · 生成 qwen / 评审 {JUDGE_MODEL}"
          f"（思考档位 {judge_effort_name()}）")
    print("=" * 64)

    results = []
    # 续跑：上一轮已拿到回答的 case 直接复用（回答 / 耗时 / 硬门 / 评审都是当时记下的，
    # 不重跑）；问答阶段失败、或评审重试全失败（没有评分）的 case 照常重跑
    done_map: dict[str, dict] = {}
    if args.resume and PARTIAL_PATH.exists():
        try:
            done_map = {x["id"]: x for x in json.loads(
                PARTIAL_PATH.read_text(encoding="utf-8")).get("results", [])
                if x.get("answer") and not x.get("judge_failed")}
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"断点文件不可用（忽略并从头跑）: {str(e)[:80]}")
    run_ids = {c["id"] for c in cases}
    results = [done_map[c["id"]] for c in cases if c["id"] in done_map]
    todo = [c for c in cases if c["id"] not in done_map]
    if results:
        print(f"续跑：已完成 {len(results)} case，待跑 {len(todo)} case（断点 {PARTIAL_PATH.name}）")

    def save_partial() -> None:
        # 不在本次 --ids 范围内的已完成结果原样保留，免得补跑时把它们的断点冲掉
        keep = [x for k, x in done_map.items() if k not in run_ids]
        PARTIAL_PATH.parent.mkdir(parents=True, exist_ok=True)
        PARTIAL_PATH.write_text(
            json.dumps({"ts": time.strftime("%Y%m%d-%H%M%S"), "results": results + keep},
                       ensure_ascii=False), encoding="utf-8")

    # 评审并发化：回答仍逐个串行提问（一次只有一个在途请求，耗时指标不受并发干扰），
    # 但评审放进线程池后台跑，与下一个 case 的生成重叠。评审彼此独立，提示词、模型、
    # 参数都不变，判定口径不变。2026-12-04 实测评审端变慢（≈70~95s/次，前一日 ≈5s），
    # 串行结构把评审耗时原样传导到总时长（≈100s/case）；并发后总时长 ≈ max(回答总和,
    # 评审总和 / 并发数)。并发数可用环境变量 EVAL_JUDGE_CONCURRENCY 调整。
    conc = judge_concurrency()
    pending: list[tuple] = []
    pool = ThreadPoolExecutor(max_workers=conc)

    def drain(block: bool) -> None:
        """把已完成的评审落结果并写断点（队首是提交最早的，按提交顺序收）。

        block=False 只收已完成且排在队首的；block=True 等全部完成。每问下一题前调一次，
        进程被中断时最多只丢队首那一个还在评审的 case，而不是全部在途评审。
        """
        while pending and (block or pending[0][9].done()):
            (i, case, answer, latency, pstatus, paudit, hard, hard_fail, answer_id,
             fut) = pending.pop(0)
            jd = fut.result()
            v = "fail" if hard_fail else verdict_of(hard, jd)
            sc = jd.get("scores") or {}
            print(f"  ↳ [{i}] {len(answer)}字 / {latency/1000:.1f}s / {v.upper()} "
                  + " ".join(f"{k}={sc.get(k, '-')}" for k in
                             ("coverage", "structure", "caliber", "brevity", "usability")))
            if hard_fail:
                print(f"    硬门失败: {hard_fail}")
            print(f"    结论: {jd.get('one_line', '')[:70]}")
            results.append({
                **case, "answer": answer, "hard": hard, "judge": jd,
                "verdict": v, "hard_fail": hard_fail, "latency_ms": latency,
                "price_status": pstatus, "price_audit": paudit,
                "answer_id": answer_id,
                "judge_failed": not jd.get("raw_ok"),   # 评审没有可用结果：续跑时重判
            })
            save_partial()

    try:
        for i, case in enumerate(todo, 1):
            drain(block=False)
            print(f"\n[{i}/{len(todo)}] {case['id']} ({case.get('type')}) {case['question'][:46]}")
            try:
                r = _ask_robust(case["question"])
            except Exception as e:
                print(f"  ❌ 问答连接失败: {str(e)[:80]}")
                results.append({**case, "verdict": "fail", "phase": "answer",
                                "issues": [str(e)[:120]], "latency_ms": 0})
                save_partial()
                continue
            if r["error"] or not r["answer"]:
                print(f"  ❌ 问答失败: {r['error'][:80]}")
                results.append({**case, "verdict": "fail", "phase": "answer",
                                "issues": [r["error"]], "latency_ms": 0})
                save_partial()
                continue
            done = r["done"]
            pstatus = done.get("price_status", "")
            paudit = done.get("price_audit", "")
            latency = done.get("latency_ms") or int(r["elapsed"] * 1000)
            hard = hard_checks(r["answer"], pstatus)

            # 准确性硬门（代码层，先于 judge）
            hard_fail = []
            if hard["kb_leak"]:
                hard_fail.append("内部路径泄漏")
            # 价格硬门只作用于真正的价格题（走 verify_price 证据链）。
            # TPM/对比等题虽可能含官方价，但走 estimate_tpm_cost 等工具，
            # price_status 不由 verify_price 置位，不能拿它当硬门（否则误判）。
            if case.get("type") == "price":
                if pstatus != "official":
                    hard_fail.append(f"价格未官方核实({pstatus or 'none'})")
                if paudit.startswith("mismatch"):
                    hard_fail.append("价格审计不符")
                # 缓存价 / 地域两道硬门只作用于带标准价格表的回答（无表由 judge coverage 判）
                hard_fail += cache_gate(r["answer"], case["question"]) + region_gate(r["answer"])

            print(f"  已回答 {len(r['answer'])}字 / {latency/1000:.1f}s · 评审中（并发 {conc}）"
                  + (f" · 硬门失败: {hard_fail}" if hard_fail else ""))
            pending.append((i, case, r["answer"], latency, pstatus, paudit, hard, hard_fail,
                            done.get("answer_id"),
                            pool.submit(_run_judge, client, case, r["answer"], hard)))

        # 回答全部收齐，等在途评审跑完
        drain(block=True)
    finally:
        pool.shutdown(wait=False)

    # 报告按评测集顺序列出（评审是完成即记，results 此刻是乱序）
    order = {c["id"]: n for n, c in enumerate(cases)}
    results.sort(key=lambda x: order.get(x["id"], len(order)))

    # 全部跑完才出报告；断点里已没有范围外的结果时断点文件即失效（--ids 补跑子集时
    # 其他 case 的断点还要留给下一次续跑，不能删）
    if PARTIAL_PATH.exists() and not any(k not in run_ids for k in done_map):
        PARTIAL_PATH.unlink()
    _report(results, s, args)


def _compare(cur: dict, base: dict | None) -> dict:
    """本次 vs 基线：准确性/耗时双指标 delta + 逐 case 判定迁移 + 迭代结论。

    迭代判据（准确性优先，耗时并列）：
      - 准确性硬门退化（pass→fail 且含 hard_fail）是一票否决；
      - judge 判定退化（无 hard_fail）可能是评审噪声，提示复跑；
      - 通过率↑ 或 持平且 p95↓ → 改进。
    通过率与逐 case 判定按现行规则对两份报告重算（_verdict_recorded），只在两边都有的
    case 上比。
    """
    if not base:
        return {"has_base": False}
    cl, bl = cur["latency"], base.get("latency", {})
    # 逐 case 判定与通过率都按现行规则重算（旧报告的 pass 被判成了 warn，见 _verdict_recorded），
    # 且只在两边都有的 case 上比：--ids 跑子集时基线是全集，直接比通过率口径不一致
    bver = {x["id"]: _verdict_recorded(x) for x in base.get("results") or []}
    cver = {x["id"]: _verdict_recorded(x) for x in cur["results"]}
    chard = {x["id"]: x.get("hard_fail") for x in cur["results"]}
    common = [k for k in cver if k in bver]
    if common:
        ca = round(sum(cver[k] == "pass" for k in common) / len(common) * 100, 1)
        ba = round(sum(bver[k] == "pass" for k in common) / len(common) * 100, 1)
    else:
        ca, ba = cur["accuracy"], base.get("accuracy", 0)
    acc_d = round(ca - ba, 1)
    lat_avg_d = round(cl["avg"] - bl.get("avg", 0), 1)
    lat_p95_d = round(cl["p95"] - bl.get("p95", 0), 1)
    regress, improve, hard_regress = [], [], []
    for cid, cv in cver.items():
        if cid not in bver:
            continue
        bv = bver[cid]
        if bv == "pass" and cv == "fail":
            regress.append(cid)
            if chard[cid]:
                hard_regress.append(cid)
        elif bv in ("fail", "warn") and cv == "pass":
            improve.append(cid)
    if hard_regress:
        verdict = "❌ 不可接受：准确性硬门退化"
    elif regress:
        verdict = "⚠️ judge 判定退化（可能噪声，建议复跑确认）"
    elif acc_d > 0 or (acc_d == 0 and lat_p95_d < -1):
        verdict = "✅ 改进"
    elif acc_d < 0:
        verdict = "⚠️ 通过率下降"
    elif lat_p95_d > 1:
        verdict = "⚠️ 耗时上升（准确性持平）"
    else:
        verdict = "➖ 基本持平"
    return {
        "has_base": True, "base_ts": base.get("ts", "?"),
        "accuracy": ca, "base_accuracy": ba,
        "acc_delta": acc_d, "lat_avg_delta": lat_avg_d, "lat_p95_delta": lat_p95_d,
        "regressions": regress, "improvements": improve, "hard_regressions": hard_regress,
        # 评审思考档位不同的两份报告，判定层可比但边界题可能翻转，对比段要注明
        "base_judge_effort": base.get("judge_effort", "default"),
        "judge_effort_changed": base.get("judge_effort", "default") != cur["judge_effort"],
        "verdict": verdict,
    }


def _report(results: list[dict], s: dict, args) -> None:
    cnt = {"pass": 0, "warn": 0, "fail": 0}
    for x in results:
        cnt[x["verdict"]] = cnt.get(x["verdict"], 0) + 1
    n = len(results)
    acc = round(cnt["pass"] / n * 100, 1) if n else 0.0
    lats = [x["latency_ms"] / 1000 for x in results if x.get("latency_ms")]
    lat_stat = {
        "avg": round(sum(lats) / len(lats), 1) if lats else 0,
        "p95": round(_percentile(lats, 95), 1),
        "max": round(max(lats), 1) if lats else 0,
    }
    scored = [x["judge"]["scores"] for x in results if x.get("judge", {}).get("scores")]
    avg = {}
    for k in ("coverage", "structure", "caliber", "brevity", "usability"):
        vals = [sc[k] for sc in scored if isinstance(sc.get(k), (int, float))]
        avg[k] = round(sum(vals) / len(vals), 2) if vals else None

    # 基线对比：优先 --baseline 指定 > 固定基线 baseline.json > 上次报告
    ts = time.strftime("%Y%m%d-%H%M%S")
    payload = {"ts": ts, "judge_model": JUDGE_MODEL, "judge_effort": judge_effort_name(),
               "accuracy": acc,
               "count": cnt, "latency": lat_stat, "avg_scores": avg,
               "set_meta": s.get("meta", {}), "results": results}
    base = None
    if getattr(args, "baseline", None):
        bp = Path(args.baseline)
        base = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else None
    elif BASELINE_PATH.exists():
        base = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    else:
        base = _latest_report()
    cmp = _compare(payload, base)
    payload["comparison"] = cmp

    print("\n" + "-" * 64)
    print(f"准确性: pass={cnt['pass']} warn={cnt['warn']} fail={cnt['fail']} → 通过率 {acc}%")
    print(f"耗时: avg={lat_stat['avg']}s p95={lat_stat['p95']}s max={lat_stat['max']}s")
    print(f"均分(n={len(scored)}): " + " ".join(f"{k}={v}" for k, v in avg.items()))
    if cmp.get("has_base"):
        print(f"—— 对比基线 {cmp['base_ts']} ——")
        print(f"  准确性 {cmp['accuracy']}% ← 基线 {cmp['base_accuracy']}%（{cmp['acc_delta']:+.1f}pp） | "
              f"耗时 avg {cmp['lat_avg_delta']:+.1f}s / p95 {cmp['lat_p95_delta']:+.1f}s")
        if cmp["regressions"]:
            print(f"  ⚠️ 退化(pass→fail): {cmp['regressions']}")
        if cmp["improvements"]:
            print(f"  ✅ 改进(→pass): {cmp['improvements']}")
        print(f"  迭代结论: {cmp['verdict']}")
        if cmp["judge_effort_changed"]:
            print(f"  注: 基线评审思考档位 {cmp['base_judge_effort']} / 本次 {payload['judge_effort']}，"
                  "边界题可能翻转（pass→fail 且无硬门失败的建议换档复跑）")
    else:
        print("（无基线，首次运行；用 --save-baseline 固定本次为基线）")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / f"eval-{ts}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    md = [f"# 架构回归评测 {ts}", "",
          f"- 评测集: {s.get('meta', {}).get('count', '?')} case（构建于 {s.get('meta', {}).get('built_at', '?')}）",
          f"- 生成模型: {os.getenv('QA_MODEL', 'qwen3.8-max')} 评审: {JUDGE_MODEL}"
          f"（思考档位 {payload['judge_effort']}）",
          f"- **准确性**: pass={cnt['pass']} / warn={cnt['warn']} / fail={cnt['fail']} → 通过率 **{acc}%**",
          f"- **耗时**: avg={lat_stat['avg']}s / p95={lat_stat['p95']}s / max={lat_stat['max']}s",
          f"- 均分: " + " ".join(f"{k} {v}" for k, v in avg.items()), ""]
    if cmp.get("has_base"):
        md += [f"## 基线对比（vs {cmp['base_ts']}）", "",
               f"- 准确性 **{cmp['accuracy']}%**（基线 {cmp['base_accuracy']}%，**{cmp['acc_delta']:+.1f}pp**；两边都有的 case 上比） | 耗时 avg **{cmp['lat_avg_delta']:+.1f}s** / p95 **{cmp['lat_p95_delta']:+.1f}s**",
               f"- 迭代结论: **{cmp['verdict']}**", ""]
        if cmp["judge_effort_changed"]:
            md += [f"> 注: 基线评审思考档位 {cmp['base_judge_effort']} / 本次 {payload['judge_effort']}，"
                   "边界题可能翻转", ""]
        if cmp["regressions"]:
            md += [f"> ⚠️ 退化(pass→fail): {', '.join(cmp['regressions'])}", ""]
        if cmp["improvements"]:
            md += [f"> ✅ 改进(→pass): {', '.join(cmp['improvements'])}", ""]
    md += ["| case | 题型 | 判定 | 耗时 | coverage | 硬门 | 结论 |",
           "|---|---|---|---|---|---|---|"]
    for x in results:
        sc = x.get("judge", {}).get("scores") or {}
        md.append(f"| {x['id']} | {x.get('type', '')} | {x['verdict']} | "
                  f"{(x.get('latency_ms') or 0)/1000:.1f}s | {sc.get('coverage', '-')} | "
                  f"{';'.join(x.get('hard_fail', [])) or '—'} | {x.get('judge', {}).get('one_line', '')[:40]} |")
    md += ["", "## 明细", ""]
    for x in results:
        md += [f"### {x['id']} · {x['verdict'].upper()} · {x.get('type', '')}", "",
               f"**问题**：{x['question']} ", f"**考点**：{x.get('focus', '')}", ""]
        if x.get("hard_fail"):
            md += [f"**硬门失败**：{'; '.join(x['hard_fail'])}", ""]
        if x.get("judge", {}).get("issues"):
            md += ["**问题项**："] + [f"- {i}" for i in x["judge"]["issues"]] + [""]
        md += ["**回答原文**：", "", "```", x.get("answer", "")[:1500], "```", ""]
    (REPORT_DIR / f"eval-{ts}.md").write_text("\n".join(md), encoding="utf-8")
    print(f"报告: {REPORT_DIR}/eval-{ts}.md")
    if getattr(args, "save_baseline", False):
        BASELINE_PATH.parent.mkdir(parents=True, exist_ok=True)
        BASELINE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已固定为基线: {BASELINE_PATH}")
    sys.exit(0 if cnt["fail"] == 0 else 1)


def _latest_report() -> dict | None:
    files = sorted(REPORT_DIR.glob("eval-*.json"))
    if not files:
        return None
    try:
        return json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None


def cmd_refresh(args) -> None:
    """自迭代：逐库评判 last_max_id 之后的新记录，追加覆盖新题型的 case。"""
    s = _load_set()
    if not s.get("cases"):
        print("评测集为空，先跑 build")
        sys.exit(2)
    meta = s.get("meta", {})
    sources = meta.get("sources", {})
    # 兼容旧单库格式 meta.last_max_id
    rows = _read_merged(args.db)
    new = []
    for db in args.db:
        key = str(Path(db))
        last_id = sources.get(key, {}).get("last_max_id", meta.get("last_max_id", 0))
        new += [r for r in rows if r["_db"] == key and r["id"] > last_id]
    existing = {_norm_q(c["question"]) for c in s["cases"]}
    fresh = [r for r in new if _norm_q(r["question"]) not in existing]
    fresh = _pick_candidates(fresh, args.limit or 24)
    if not fresh:
        print(f"无新增可评测问题（新记录 {len(new)} 条均已覆盖）")
        return
    print(f"新增 {len(new)} 条 → 跨库去重后 {len(fresh)} 条待评判追加")
    client = _client()
    added = 0
    for i, r in enumerate(fresh, 1):
        print(f"[{i}/{len(fresh)}] {r['_src']}#{r['id']} {r['question'][:46]}")
        anchor = _extract_anchor(client, r)
        ref_prices = sorted(set(PRICE_RE.findall(r["answer"]))) if r["price_status"] == "official" else []
        s["cases"].append({
            "id": f"{r['_src']}-{r['id']}", "question": r["question"],
            "source": r["_src"], "source_answer_id": r["id"],
            "feedback": r.get("feedback") or "",
            "ref_price_status": r["price_status"], "ref_price_numbers": ref_prices,
            "ref_latency_ms": r["latency_ms"], "added_by": "refresh", **anchor,
        })
        added += 1
        print(f"    + type={anchor['type']} focus={anchor['focus'][:40]}")
    for db in args.db:
        key = str(Path(db))
        part = [r for r in rows if r["_db"] == key]
        prev = sources.get(key, {}).get("last_max_id", 0)
        sources[key] = {"last_max_id": max((r["id"] for r in part), default=prev),
                        "records": len(part)}
    meta["sources"] = sources
    meta.pop("last_max_id", None)
    meta["count"] = len(s["cases"])
    meta["refreshed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    s["meta"] = meta
    _save_set(s)
    print(f"\n自迭代追加 {added} case，评测集现 {len(s['cases'])} case → {SET_PATH}")


def _replay(question: str) -> dict:
    """重放一题打当前架构（diagnose-* 会话，不入语料），收 SSE 取答案与元信息。"""
    t0 = time.time()
    r = httpx.post(f"{BASE}/api/chat",
                   json={"question": question, "history": [],
                         "session_id": f"diagnose-{int(time.time() * 1000)}"},
                   timeout=300)
    parts, done, err = [], {}, ""
    for line in r.text.splitlines():
        if not line.startswith("data: "):
            continue
        try:
            ev = json.loads(line[6:])
        except Exception:
            continue
        if ev["type"] == "delta":
            parts.append(ev["text"])
        elif ev["type"] == "done":
            done = ev
        elif ev["type"] == "error":
            err = ev.get("message", "")
    return {"answer": "".join(parts), "done": done, "error": err,
            "elapsed": round(time.time() - t0, 1)}


def _mine_problems(rows: list[dict]) -> list[dict]:
    """挖问题信号（踩/审计不符/中断/慢>120s），按问题跨库聚合去重。

    跨记录聚合同一问题的信号：踩因保留最新非空（避免最新一条点踩未填原因
    而丢掉早期有意义的踩因）；慢取最大耗时；审计/中断取是否出现过。
    """
    agg: dict[str, dict] = {}
    for r in rows:
        key = _norm_q(r["question"])
        a = agg.setdefault(key, {
            "question": r["question"], "_src": r["_src"], "id": r["id"],
            "created_at": r.get("created_at") or "", "has_down": False,
            "down_reason": "", "audit": "", "interrupted": False, "max_latency": 0,
        })
        if (r.get("created_at") or "") > a["created_at"]:
            a.update(created_at=r.get("created_at") or "", question=r["question"],
                     _src=r["_src"], id=r["id"])
        reason = r.get("feedback_reason") or ""
        if r.get("feedback") == "down" and "回归测试" not in reason:
            a["has_down"] = True
            if reason:
                a["down_reason"] = reason
        if (r.get("price_audit") or "").startswith("mismatch"):
            a["audit"] = r["price_audit"]
        if r.get("interrupted"):
            a["interrupted"] = True
        else:
            a["max_latency"] = max(a["max_latency"], r.get("latency_ms") or 0)
    problems = []
    for a in agg.values():
        sig = []
        if a["has_down"]:
            sig.append(("down", a["down_reason"]))
        if a["audit"]:
            sig.append(("audit", a["audit"]))
        if a["interrupted"]:
            sig.append(("interrupted", ""))
        if a["max_latency"] > 120000:
            sig.append(("slow", a["max_latency"]))
        if sig:
            problems.append({**a, "signals": sig})
    return sorted(problems, key=lambda r: r.get("created_at") or "")


_WORK_PITCH = ("模型价格、选型", "随时喊我", "需要我帮忙的时候")


def _classify(orig: dict, rp: dict) -> tuple[str, list, float]:
    """按原始信号类型判重放结果。返回 (总体判定, 逐信号明细, 重放耗时s)。

    确定性信号（审计/耗时）自动判；语义类点踩除已知模式外标「需人工」。
    """
    d = rp["done"]
    audit = d.get("price_audit") or ""
    status = d.get("price_status") or ""
    lat = (d.get("latency_ms") or rp["elapsed"] * 1000) / 1000
    ans = rp["answer"]
    detail = []
    for kind, val in orig["signals"]:
        if kind == "audit":
            if audit.startswith("mismatch"):
                detail.append(("审计", "❌仍存在", f"重放仍 mismatch:{audit[:36]}"))
            else:
                detail.append(("审计", "✅已解决", f"重放 audit={audit or 'ok'}"))
        elif kind in ("slow", "interrupted"):
            if lat < 60:
                detail.append(("耗时", "✅已解决", f"重放 {lat:.0f}s"))
            elif lat <= 120:
                detail.append(("耗时", "🟡改善但仍慢", f"重放 {lat:.0f}s"))
            else:
                detail.append(("耗时", "❌仍慢", f"重放 {lat:.0f}s"))
        elif kind == "down":
            if any(k in val for k in ("该问", "反问", "哪个模型")):
                v = "✅已解决" if status == "clarify" else "❌仍存在"
                detail.append(("反问", v, f"重放 status={status or '-'}"))
            elif "爱情" in val or "结尾" in val:
                pitch = any(k in ans for k in _WORK_PITCH)
                v = "❌仍存在" if pitch else "✅已解决"
                detail.append(("爱情尾巴", v, "仍有工作引导" if pitch else "无引导尾巴"))
            else:
                detail.append(("点踩", "🟡需人工", f"踩因:{val[:30]}"))
    sev = {"❌": 2, "🟡": 1, "✅": 0}
    overall = max(detail, key=lambda x: sev.get(x[1][0], 0))[1] if detail else "🟡需人工"
    return overall, detail, lat


def cmd_diagnose(args) -> None:
    """挖历史问题 → 重放当前架构 → 分类「已解决/仍存在/需人工」。

    避免重复修已修好的问题：只有重放仍复现的才是真优化目标。
    """
    rows = _read_merged(args.db)
    problems = _mine_problems(rows)
    if args.limit:
        problems = problems[:args.limit]
    if not problems:
        print("未挖到问题信号（无踩/审计不符/中断/慢请求）")
        return
    try:
        httpx.get(f"{BASE}/api/health", timeout=5).raise_for_status()
    except Exception as e:
        print(f"服务不可用: {e}")
        sys.exit(2)
    print(f"挖到 {len(problems)} 个去重问题题，逐一重放当前架构...\n")
    results = []
    for i, p in enumerate(problems, 1):
        sig_txt = "/".join(k for k, _ in p["signals"])
        print(f"[{i}/{len(problems)}] ({sig_txt}) {p['question'][:46]}")
        try:
            rp = _replay(p["question"])
        except Exception as e:
            print(f"    重放失败: {str(e)[:60]}")
            results.append({**p, "overall": "🟡需人工", "detail": [], "latency_s": 0,
                            "replay_answer": "", "error": str(e)[:120]})
            continue
        overall, detail, lat = _classify(p, rp)
        print(f"    {overall} | {lat:.0f}s | " + "; ".join(f"{k}:{v}" for k, v, _ in detail))
        results.append({**p, "overall": overall, "detail": detail, "latency_s": round(lat, 1),
                        "replay_answer": rp["answer"][:600], "replay_status": rp["done"].get("price_status"),
                        "replay_audit": rp["done"].get("price_audit")})

    cnt = {"✅已解决": 0, "🟡": 0, "❌": 0}
    for x in results:
        if x["overall"].startswith("✅"):
            cnt["✅已解决"] += 1
        elif x["overall"].startswith("❌"):
            cnt["❌"] += 1
        else:
            cnt["🟡"] += 1
    remaining = [x for x in results if x["overall"].startswith("❌")]
    manual = [x for x in results if x["overall"].startswith("🟡")]

    print("\n" + "-" * 64)
    print(f"诊断汇总: ✅已解决 {cnt['✅已解决']} | 🟡改善/需人工 {cnt['🟡']} | ❌仍存在 {cnt['❌']}")
    if remaining:
        print("❌ 仍需优化（重放复现）:")
        for x in remaining:
            print(f"  - {x['question'][:50]} | {'; '.join(n for _, _, n in x['detail'])}")
    if manual:
        print("🟡 需人工复核（语义类点踩，附重放答案）:")
        for x in manual:
            print(f"  - {x['question'][:50]}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    payload = {"ts": ts, "summary": cnt, "results": results}
    (REPORT_DIR / f"diagnose-{ts}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# 架构问题诊断 {ts}", "",
          f"重放 {len(results)} 个历史问题题打当前架构：",
          f"- ✅已解决 **{cnt['✅已解决']}** | 🟡改善/需人工 **{cnt['🟡']}** | ❌仍存在 **{cnt['❌']}**", "",
          "| 问题 | 原信号 | 重放判定 | 耗时 | 明细 |", "|---|---|---|---|---|"]
    for x in results:
        sig = "/".join(k for k, _ in x["signals"])
        det = "; ".join(f"{k}:{v}" for k, v, _ in x.get("detail", []))
        md.append(f"| {x['question'][:40]} | {sig} | {x['overall']} | {x.get('latency_s', 0)}s | {det} |")
    if remaining:
        md += ["", "## ❌ 仍需优化", ""]
        for x in remaining:
            md += [f"### {x['question'][:60]}", "",
                   f"- 原信号: {'/'.join(k for k, _ in x['signals'])}",
                   f"- 重放: {'; '.join(n for _, _, n in x['detail'])}", "",
                   "```", x.get("replay_answer", "")[:500], "```", ""]
    if manual:
        md += ["", "## 🟡 需人工复核", ""]
        for x in manual:
            md += [f"### {x['question'][:60]}", "",
                   f"- 踩因: {'; '.join(v for k, v in x['signals'] if k == 'down')}", "",
                   "```", x.get("replay_answer", "")[:500], "```", ""]
    (REPORT_DIR / f"diagnose-{ts}.md").write_text("\n".join(md), encoding="utf-8")
    print(f"报告: {REPORT_DIR}/diagnose-{ts}.md")


def main():
    ap = argparse.ArgumentParser(description="评测集闭环：build/run/refresh")
    ap.add_argument("cmd", choices=["build", "run", "refresh", "diagnose"])
    ap.add_argument("--limit", type=int, default=None,
                    help="build/refresh 选取条数上限（默认 24）；对 run/diagnose 是截断条数上限"
                         "——run 默认跑全集（旧版默认 24 会把后追加的 case 静默截掉）")
    ap.add_argument("--ids", nargs="+", default=None,
                    help="run 仅回放 id 以前缀匹配的 case（补跑新增 case / 定向复测）")
    ap.add_argument("--resume", action="store_true",
                    help="run 从断点文件 data/eval/eval-partial.json 续跑：已有回答的 case "
                         "复用其结果，只补跑剩余与问答失败的 case")
    ap.add_argument("--db", nargs="+", default=[str(DEFAULT_DB)],
                    help="qa.db 路径，可多个（本地 + 远端拷贝）合并去重")
    ap.add_argument("--save-baseline", action="store_true",
                    help="run 后把本次结果固定为基线（data/eval/baseline.json）")
    ap.add_argument("--baseline", default=None,
                    help="run 对比的基线文件（默认 baseline.json，无则上次报告）")
    args = ap.parse_args()
    {"build": cmd_build, "run": cmd_run, "refresh": cmd_refresh, "diagnose": cmd_diagnose}[args.cmd](args)


if __name__ == "__main__":
    main()
