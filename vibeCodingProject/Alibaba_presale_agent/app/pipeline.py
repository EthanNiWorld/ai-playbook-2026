"""
问答管线 v3 — 检索 → 确定性快路径 → LLM 工具循环 → 流式生成 → 交付记录入库
================================================================
v3（2026-11-09）：意图路由（何时查价/查汇率/查竞品）从正则开关改为 LLM
function calling 自主决策。旧版每个路由开关都是手写正则，漏一种问法
不会报错、只会静默降级成模型凭记忆拼答案——正是泛化差与幻觉的根源。
不变量：
  - 数值层：价格/汇率数字仍只能来自工具证据（verify_price / get_fx_rate
    内部是确定性抓取 + 结构化抽取 + 代码渲染），输出侧 audit_answer_prices
    审计保留；
  - 确定性快路径：缺型号反问、纯汇率秒回保留在循环之前（出错成本趋零，
    收益是秒回且零幻觉）；
  - SSE 事件 schema 不变（status/sources/delta/think/done/error），
    server 与前端零改动；sources 事件可多次下发，前端覆盖渲染。
"""

import asyncio
import logging
import re
import time

from . import fx, prompts, store, tools
from .config import REPO_BROWSE_URL, get_llm_config
from .knowledge import get_index, search_with_models
from .llm import stream_chat
from .unlisted import unlisted_reply
from .price_verifier import (
    _ECS_CONTEXT_RE,
    _PRODUCT_NAME_RE,
    _STOCK_CONTEXT_RE,
    PRICE_KEYWORDS_RE,
    _id_in_query,
    audit_answer_prices,
    audit_price_completeness,
    extract_model_names,
    verify_price_for,
    is_price_question,
    is_usage_cost_question,
    needs_model_clarify,
)

log = logging.getLogger("pipeline")

# 领域关键词：命中任一即认为问题在业务范围内，需要检索资料。
# 背景（2026-11-10 实测）：爱情/股票等出界问题 BM25 仍会靠高频单字（"我说的是，伊
# 斯坦布尔有爱情么" → 我/的/爱/斯/坦/尔）召出 5~6 条无关片段并展示为参考来源；
# 而出界题与业务题的分数区间重叠（51 vs 45~103），分数阈值无法区分，只能域门控。
_DOMAIN_HINT_RE = re.compile(
    r"百炼|模型|智能体|agent|大模型|llm|api|token|上下文|推理|训练|微调|部署|"
    r"选型|benchmark|多模态|语音|tts|asr|视频|图像|生图|缓存|限流|并发|吞吐|"
    r"gpu|ecs|服务器|裸金属|网关|编排|框架|rag|embedding|工作流|计费|收费|"
    r"价格|多少钱|额度|配额|开源|权重|幻觉|私有|合规|备案|鉴权|密钥|阿里云|阿里|"
    r"混元|文心|豆包|hunyuan|kimi|glm|dashscope",
    re.IGNORECASE,
)


def is_domain_question(question: str, history: list | None = None) -> bool:
    """问题是否在百炼/阿里云 AI 业务范围内（决定是否检索资料）。

    股票/投资语境优先级高于领域关键词：句中无型号名但命中股票语境
    （股价/投资/PE 等）时不检索本地资料库、直接交给工具循环联网检索
    （“腾讯和阿里的股价对比”里的“阿里”是公司而非阿里云，本地 AI 资料
    帮不上忙，用户 2026-11-10 指示）；句中含型号名则仍按业务题检索
    （“qwen3.8-max 值得投资吗”是 AI 话题）。
    """

    if extract_model_names(question):
        return True
    if _STOCK_CONTEXT_RE.search(question or ""):
        return False

    def _hit(text: str) -> bool:
        return bool(
            text
            and (
                extract_model_names(text)
                or is_price_question(text)
                or fx.is_fx_question(text)
                or _DOMAIN_HINT_RE.search(text)
            )
        )

    if _hit(question):
        return True
    # 省略式追问（"它支持视觉吗"）本身无领域词，但历史里问过业务问题
    for h in (history or [])[-6:]:
        if h.get("role") == "user" and _hit(str(h.get("content", ""))[:300]):
            return True
    return False

# ECS 纯询价题不检索本地知识库：实例价格只能来自 get_ecs_price 确定性直查，
# maas 资料帮不上忙，BM25 反而靠“价格/多少钱”等高频词召出无关模型文档并
# 展示为参考来源（用户 2026-11-18 截图反馈）。混合题仍检索：含型号名或
# 模型话题词（“ECS 上部署大模型怎么选”）说明还要知识库答能力/选型部分。
_NON_ECS_TOPIC_RE = re.compile(
    r"模型|百炼|token|视频|图像|生图|语音|tts|asr|限流|并发|吞吐|部署|训练|微调|"
    r"上下文|agent|智能体|llm|rag|embedding",
    re.IGNORECASE,
)


def is_ecs_price_only(question: str, history: list | None = None) -> bool:
    """是否为纯 ECS 服务器询价会话（含省略式追问/报价出链接），命中则跳过本地知识检索。

    上下文窗口判定：本轮 + 最近两条 user 轮里同时出现 ECS 语境与价格意图
    即命中（“那香港的 ebmg9ae.48xlarge 呢？”本轮无价格词、靠上一轮 chip
    问法补齐）。型号名/模型话题词是硬排除：混合题与新话题仍检索。"""
    q = question or ""
    if extract_model_names(q) or _NON_ECS_TOPIC_RE.search(q):
        return False
    recent = [str(h.get("content", ""))[:300]
              for h in (history or []) if h.get("role") == "user"][-2:]
    recent.append(q)
    return bool(
        any(_ECS_CONTEXT_RE.search(t) for t in recent)
        and any(PRICE_KEYWORDS_RE.search(t) for t in recent)
    )


# 模型纯询价题不检索本地知识库（用户 2026-12-04 指示：定价相关不需要搜索知识库）。
# 价格数字只能来自 verify_price 的联网证据，资料片段里的定价段帮不上忙：它常不含
# 所问型号（“qwen3.8-omni-flash 价格”召出的是 qwen.md 定价段，模型还得先说一句
# “片段里没有”再联网），只会白耗 token 并在参考来源区挂一条无关引用。
# 仍检索的三类：混合题（价格之外还问能力/选型/限流等，知识库要答另一半）、
# 产品订阅价（Qoder 等，没有联网工具，只能靠资料片段）、没有具体型号的问法
# （家族词/列举式，资料片段提供在售型号清单）。
_NON_PRICE_TOPIC_RE = re.compile(
    r"能力|支持|区别|差异|对比|比较|选型|推荐|适合|上下文|benchmark|评测|跑分|"
    r"效果|质量|速度|性能|限流|并发|rpm|rps|部署|微调|调用|接入|"
    r"哪个(?!便宜|划算)",
    re.IGNORECASE,
)
# 纯比价说法（“价格对比”）不算混合题：先剔除再匹配话题词。
_PRICE_COMPARE_RE = re.compile(r"价格对比|价格比较|对比价格|比较价格|比价|价格差异")


def is_model_price_only(question: str, history: list | None = None) -> bool:
    """是否为纯模型询价会话（含省略式追问），命中则跳过本地知识检索。

    本轮句同时含价格意图与具体型号即命中；省略式追问（“价格。”“新加坡呢？”）
    自身可能缺价格词或型号，用本轮 + 最近两条 user 轮的窗口补齐（同
    is_ecs_price_only），且当前句须短（≤30 字），长句是新话题而非追问。
    能力/选型/限流等话题词与产品订阅名（Qoder 等）是硬排除：混合题仍检索。"""
    q = question or ""
    recent = [str(h.get("content", ""))[:300]
              for h in (history or []) if h.get("role") == "user"][-2:]
    recent.append(q)
    if any(_PRODUCT_NAME_RE.search(t) for t in recent):
        return False
    if _NON_PRICE_TOPIC_RE.search(_PRICE_COMPARE_RE.sub("", q)):
        return False
    if PRICE_KEYWORDS_RE.search(q) and extract_model_names(q):
        return True
    return bool(
        len(q) <= 30
        and any(PRICE_KEYWORDS_RE.search(t) for t in recent)
        and any(extract_model_names(t) for t in recent)
    )


# 寒暄 / 自我介绍快路径：整句（剥掉标点、空白与语气词后）只由问候词构成才命中。
# 命中即由代码直出 prompts.GREETING_TEXT_*，不经 LLM——这类题不检索资料、不调工具，
# 模型只能凭记忆举型号（2026-12-11 实测举了已换代的 qwen3-max）。
_GREETING_TOKENS = (
    r"hi|hello|hey|yo|sup|whatsup|there|goodmorning|goodafternoon|goodevening|howareyou|"
    r"whoareyou|whoareu|whatcanyoudo|whatdoyoudo|introduceyourself|"
    r"你好|您好|嗨|哈喽|嘿|在吗|在不在|有人吗|你是谁|你叫什么|你叫什么名字|"
    r"你能做什么|你会做什么|你能帮我做什么|介绍一下你自己|自我介绍|"
    r"你是干嘛的|你是做什么的|你有什么功能"
)
# 归一化时剥掉的字符：空白、中英文标点与常见语气词（“你好呀”“在吗？”→“你好”“在吗”）
_GREETING_STRIP_RE = re.compile(
    r"[\s.,!?;:'\"`~()\[\]{}\-，。！？、；：“”‘’（）《》～…—·呀啊哦呢吧嘛喔噢]+"
)
_GREETING_RE = re.compile(rf"^(?:{_GREETING_TOKENS})+$", re.IGNORECASE)
_GREETING_MAX_LEN = 30  # 超长句不是打招呼（“你好，帮我看下这段报错”）
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def is_greeting_question(question: str, history: list | None = None) -> bool:
    """是否为纯寒暄 / 自我介绍（命中即代码直出文案，不经 LLM）。

    判定必须窄：误命中会把真问题劫持成打招呼。is_domain_question 已覆盖本句与历史里的
    型号名、价格/汇率意图、领域词与业务上下文，任一命中即不是寒暄
    （“你好，qwen4-max 多少钱”、会话中途的“你好”都排除）；带截图由调用方排除。
    """
    q = (question or "").strip()
    if not q or len(q) > _GREETING_MAX_LEN:
        return False
    if is_domain_question(q, history):
        return False
    return bool(_GREETING_RE.fullmatch(_GREETING_STRIP_RE.sub("", q.lower())))


MAX_CHUNKS = 6          # 注入知识库片段数
CHUNK_CHARS = 1500       # 每个片段截断长度
MAX_HISTORY = 8          # 注入对话历史轮数（user+assistant 条数）
MAX_TOOL_ROUNDS = 3      # 工具循环轮数上限（前 N-1 轮可调工具，最后一轮强制收尾）

# 来源展示优先级：官方定价页 > 搜索旁证 > 知识库引用。
# 知识库仓库公开可核对，故 KB 引用也对客户展示（可点击 GitHub 链接自查）。
_KIND_ORDER = {"official": 0, "web": 1, "knowledge": 2}


# 展示上限：参考来源区最多显示 3 条（官方 > 搜索 > 知识片段按可信度取前 3）。
# 截断只发生在推送给前端的列表，落库仍是全量（后台可追溯全部来源）。
_DISPLAY_SOURCE_LIMIT = 3


def order_sources(sources: list[dict], limit: int = _DISPLAY_SOURCE_LIMIT) -> list[dict]:
    """按可信度排序后截断，供前端展示（含知识引用）。"""
    return sorted(sources, key=lambda s: _KIND_ORDER.get(s.get("kind"), 3))[:limit]


def _format_kb(chunks: list[dict]) -> str:
    """知识片段注入 prompt。不给模型文件路径（relpath），保持正文简洁；
    来源引用由系统以可点击的 GitHub 链接（sources 事件）统一展示给客户自查。"""
    if not chunks:
        return "（未检索到相关资料片段）"
    parts = []
    for i, c in enumerate(chunks, 1):
        parts.append(
            f"### 片段[{i}]（已整理的内部资料）· {c['title']}\n{c['text'][:CHUNK_CHARS]}"
        )
    return "\n\n".join(parts)


async def _unlisted_block(models: list[str]) -> str:
    """百炼未上架口径：代码先核对官方价格来源，查不到的型号把答复原句放到用户问题旁边。

    任何型号只要官方模型广场目录与定价页里都没有（且没有目录候选），都按
    app/unlisted.py 里的口径回答。2026-12-04 实测：口径只靠提示词或埋在资料
    片段里，问法一变就漏（漏联系人、多推荐别的型号）；放在问题旁边后十种问法一致。
    判定失败或来源没取到时不注入，交正常工具流程。
    """
    found: list[str] = []
    for m in (models or [])[:3]:
        try:
            ev = await verify_price_for(m, search_web=False)
        except Exception:
            log.exception("未上架判定失败 %s", m)
            continue
        if ev.get("unlisted") and ev.get("sources_ok"):
            found.extend(unlisted_reply(u) for u in ev["unlisted"])
    if not found:
        return ""
    return (
        "\n\n## 已确认：百炼未上架口径（系统已核对官方模型广场目录与定价页，无需再调工具核实；"
        "问到该型号的价格或是否上架时，就用这几句回答——不报任何单价、不推荐其他型号、不追加自选建议）\n"
        + "".join(f"- {t}\n" for t in found)
    )


def _mm_user_content(text: str, images: list[str]) -> str | list[dict]:
    """把「文本 + 截图」组装成多模态 content blocks；无图时退回纯字符串
    （与历史消息的 str content 兼容，DashScope 两种写法均接受）。"""
    if not images:
        return text
    blocks: list[dict] = [
        {"type": "image_url", "image_url": {"url": img}} for img in images
    ]
    blocks.append({"type": "text", "text": text})
    return blocks


def _mm_history_content(content: object, max_chars: int = 4000) -> str | list:
    """历史消息 content 透传前的体量控制：str 照旧截断；list（含图片 blocks）
    保留图片块 + 文本块（历史重发截图，多轮追问“图里第二行”可见）；
    丢弃图片块会让追问失明，故不允许。文本块仍受 max_chars 约束。"""
    if not isinstance(content, list):
        return str(content)[:max_chars]
    out: list = []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "image_url":
            out.append(item)
    text_total = 0
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text":
            t = str(item.get("text", ""))
            if text_total >= max_chars:
                break
            out.append({"type": "text", "text": t[: max_chars - text_total]})
            text_total += len(t)
    return out if out else str(content)[:max_chars]


def _history_has_images(history: list) -> bool:
    """历史里是否有携带截图的 user 轮（多模态 blocks）：
    追问轮的快路径判定必须感知图片 —— 模型名可能写在截图里，文本正则看不到。"""
    for h in (history or [])[-MAX_HISTORY:]:
        if h.get("role") == "user" and isinstance(h.get("content"), list):
            if any(
                isinstance(it, dict) and it.get("type") == "image_url"
                for it in h["content"]
            ):
                return True
    return False


def _history_snapshot(history: list) -> list[dict]:
    """最近几轮对话的脱敏快照：只保留文本，不存图片。"""
    out: list[dict] = []
    for h in (history or [])[-4:]:
        role = h.get("role")
        content = h.get("content", "")
        if isinstance(content, list):
            content = " ".join(
                str(it.get("text", ""))
                for it in content
                if isinstance(it, dict) and it.get("type") == "text"
            )
        else:
            content = str(content)
        if role in ("user", "assistant") and content.strip():
            out.append({"role": role, "content": content[:1000]})
    return out


async def stream_answer(
    question: str,
    history: list,
    session_id: str,
    client_ip: str = "",
    user_agent: str = "",
    images: list[str] | None = None,
):
    """async generator，产出 SSE 事件 dict（server 层负责序列化）。

    images：可选截图/图片 data URL 列表（最多 4 张，server 层已校验格式与体量），
    与问题一起组装为多模态 content 发给 qwen3.8-max；随历史在后续轮重发
    （多轮追问“图里第二行多少钱”始终可见）。探针：tests/e2e/test_vision_probe.py。

    事件类型：
      status   {stage: retrieving|answering|thinking|tool|direct|verifying_fx, message}
      sources  {sources: [{title, url, kind}]}        — 可多次下发，前端覆盖渲染
      delta    {text}                        — 流式回答增量
      think    {text}                        — 思考过程增量（折叠展示）
      done     {answer_id, price_status, price_audit, latency_ms, usage, finish_reason}
               usage 为工具循环各轮累计 token 用量（快路径未经 LLM 时无 usage）；
               finish_reason=aborted 表示用户中断、length 表示被截断（任务未完成）
      error    {message}
    """
    t0 = time.time()
    images = list(images or [])
    # 纯图无文本时给占位问题，保证检索与快路径判定不炸
    question = (question or "").strip() or "[图片] 这张截图/图片是什么？请结合图片回答。"
    sources: list[dict] = []
    seen_urls: set[str] = set()
    price_status = ""
    price_audit = ""
    official_md = ""
    competitor_md = ""
    calculated_md = ""  # calculate_token_cost 的确定性派生费用（审计白名单独立累加）
    price_checked = False  # 是否调过 verify_price（决定输出侧审计）
    # 用量截图测算题：模型必须走 calculate_token_cost；代码侧不信任它的自由文本。
    cost_intent = is_usage_cost_question(
        question, history, bool(images) or _history_has_images(history)
    )
    # 审计元数据：工具轨迹、脱敏对话快照、截图数量（不存原图）。
    tool_trace: list[dict] = []
    history_snapshot = _history_snapshot(history)
    image_count = len(images)

    def add_source(s: dict) -> None:
        if s.get("url") and s["url"] not in seen_urls:
            seen_urls.add(s["url"])
            sources.append(s)

    # ── 1. 本地知识检索（仅业务范围内问题：出界题（爱情/股票/寒暄）不注入
    # 无关片段，参考来源区也因此不再展示凭单字噪声匹配出来的假链接；
    # 纯询价题（ECS / 模型）同样不检索，价格只走联网证据）──
    yield {"type": "status", "stage": "retrieving", "message": "🔍 检索资料..."}
    chunks = []
    if (
        is_domain_question(question, history)
        and not is_ecs_price_only(question, history)
        and not is_model_price_only(question, history)
    ):
        chunks = search_with_models(
            question, extract_model_names(question), top_k=MAX_CHUNKS
        )
    for c in chunks:
        add_source(
            {
                "title": f"{c['relpath']} · {c['title']}"[:90],
                "url": f"{REPO_BROWSE_URL}/blob/main/{c['relpath']}",
                "kind": "knowledge",
            }
        )

    # ── 2. 确定性快路径（不经 LLM，秒回且零幻觉）──
    # 带截图（本轮或历史任一 user 轮）时跳过全部快路径：型号/数字可能写在图片里，
    # 文本正则看不到，反问或直答都会答非所问；交工具循环让模型看图自主决策
    # （模型发现真缺型号时会自己反问）。
    direct_text = ""
    direct_stage = ""
    no_images = not images and not _history_has_images(history)
    if no_images and is_greeting_question(question, history):
        # 2a. 寒暄 / 自我介绍：代码直出文案（不经 LLM，秒回且不可能举错型号）。
        direct_text = (
            prompts.GREETING_TEXT_ZH
            if _CJK_RE.search(question)
            else prompts.GREETING_TEXT_EN
        )
        direct_stage = "👋 你好，我是阿里小可爱"
    elif no_images:
        # 汇率意图先判：换算类问题含“美元/美元价格词”时会误命中价格意图，
        # 若不先排除会把它劫持进缺型号反问（“1.65 美元是多少人民币”实测踩坑）。
        fx_q = fx.is_fx_question(question)
        # 2a. 纯汇率查询：只要一个数字，直接回（不调 LLM，秒回且不会抄错数）。
        if fx_q and fx.is_pure_rate_query(question):
            yield {"type": "status", "stage": "verifying_fx", "message": "💱 获取实时汇率..."}
            fx_info = await fx.usd_cny()
            if fx_info:
                direct_text = fx.direct_answer(fx_info)
                add_source(
                    {
                        "title": f"实时汇率 1 USD = {fx_info['rate']} CNY · {fx_info['source']}",
                        "url": fx_info.get("page")
                        or "https://finance.sina.com.cn/money/forex/hq/USDCNY.shtml",
                        "kind": "web",
                    }
                )
            else:
                direct_text = fx.no_source_answer()
        # 2b. 缺型号反问：价格意图明确但没说型号（快路径窄场景，见 is_price_question
        #     docstring）。确定性分支：不猜型号、不联网、不报价。换算类（fx_q）排除在外。
        elif (
            not fx_q
            and is_price_question(question, history)
            and needs_model_clarify(question, history)
        ):
            direct_text = prompts.MODEL_CLARIFY_TEXT
            price_status = "clarify"

    # ── 2c. 百炼未上架口径 ──
    # 调模型之前由代码判定，避免模型拿着「未能核实」自由发挥；带截图 / 成本测算 /
    # 已走反问快路径时不做。任一环节失败就不注入，照常走工具流程。
    unlisted_block = ""
    if (
        not direct_text
        and not cost_intent
        and not images
        and not _history_has_images(history)
        and is_domain_question(question, history)
    ):
        pre_models = extract_model_names(question)
        if pre_models and not is_ecs_price_only(question, history):
            unlisted_block = await _unlisted_block(pre_models)

    yield {"type": "sources", "sources": order_sources(sources)}

    parts: list[str] = []
    think_parts: list[str] = []
    # 模型用量与结束原因：跨工具循环各轮累加，供评测算单题成本、识别截断。
    # 只含回答模型自身的调用；search_web 内部的 enable_search 用量不计入。
    usage = {"prompt_tokens": 0, "cached_tokens": 0,
             "completion_tokens": 0, "reasoning_tokens": 0}
    finish_reason = ""
    cfg = get_llm_config()

    def persist(interrupted: bool) -> int:
        return store.insert_answer(
            session_id=session_id,
            question=("[图片] " * 0 + question) if not images else question + f"（附 {len(images)} 张截图）",
            answer="".join(parts),
            sources=sources,
            price_status=price_status,
            price_audit=price_audit,
            llm_model=cfg["model"],
            latency_ms=int((time.time() - t0) * 1000),
            thinking="".join(think_parts),
            client_ip=client_ip,
            user_agent=user_agent,
            interrupted=interrupted,
            tool_trace=tool_trace,
            history=history_snapshot,
            image_count=image_count,
            usage=usage if usage["prompt_tokens"] else None,
            finish_reason=finish_reason,
        )

    if direct_text:
        stage_msg = direct_stage or (
            "🤔 先确认是哪个模型..." if price_status == "clarify" else "💱 实时汇率已就绪..."
        )
        yield {"type": "status", "stage": "direct", "message": stage_msg}
        parts.append(direct_text)
        yield {"type": "delta", "text": direct_text}
        answer_id = persist(False)
        yield {
            "type": "done",
            "answer_id": answer_id,
            "price_status": price_status,
            "price_audit": price_audit,
            "latency_ms": int((time.time() - t0) * 1000),
        }
        return

    # ── 3. LLM 工具循环：模型自主决定查价/查汇率/搜索 ──
    # 用量截图测算题只开放核价 / 确定性计算 / 汇率三个工具，减少绕开计算器的路径；
    # 即使模型仍不调用 calculate_token_cost，收尾处的代码闸门也会拒收自由文本成本。
    available_tools = (
        [
            t
            for t in tools.TOOLS
            if t["function"]["name"]
            in ("verify_price", "calculate_token_cost", "get_fx_rate")
        ]
        if cost_intent
        else tools.TOOLS
    )
    system_content = prompts.ANSWER_SYSTEM_PROMPT
    if cost_intent:
        system_content += "\n\n" + prompts.USAGE_COST_HARD_GATE
    messages: list[dict] = [{"role": "system", "content": system_content}]
    for h in history[-MAX_HISTORY:]:
        role = h.get("role")
        content = _mm_history_content(h.get("content", ""))
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append(
        {
            "role": "user",
            "content": _mm_user_content(
                "## 资料片段（按相关度排序）\n"
                + _format_kb(chunks)
                + unlisted_block
                + f"\n\n## 用户问题\n{question}",
                images,
            ),
        }
    )

    yield {"type": "status", "stage": "answering", "message": "✍️ 生成回答..."}

    async def tool_loop():
        """工具循环主体。前 MAX_TOOL_ROUNDS-1 轮带工具；最后一轮强制收尾作答。
        循环由 tool_calls 非空驱动（不信 finish_reason）：某轮未产出工具调用
        即视为模型已作答完毕，正常收尾。所有轮的 text 都正常流式输出——
        模型在带工具轮也可能不调工具直接作答（能力题知识库够答时），丢弃
        会丢整段回答；探针已验证 qwen3.8-max 工具轮前无正文泄漏。

        用量截图成本题例外：正文先缓冲，拿到 calculate_token_cost 的成品表后
        直接由代码输出；拿不到就落澄清话术，不允许自由文本成本进入交付。"""
        nonlocal price_status, official_md, competitor_md, calculated_md
        nonlocal price_checked, finish_reason
        for rnd in range(MAX_TOOL_ROUNDS):
            use_tools = rnd < MAX_TOOL_ROUNDS - 1
            thinking = False
            tool_calls: list[dict] = []
            async for kind, text in stream_chat(
                messages, tools=available_tools if use_tools else None
            ):
                if kind == "think":
                    if not thinking:
                        thinking = True
                        yield {
                            "type": "status",
                            "stage": "thinking",
                            "message": "🧠 模型思考中（过程实时显示）...",
                        }
                    think_parts.append(text)
                    yield {"type": "think", "text": text}
                elif kind == "tool_calls":
                    tool_calls = text
                elif kind == "usage":
                    for k in usage:
                        usage[k] += int(text.get(k) or 0)
                elif kind == "finish":
                    # 任一轮被截断即保持 length：中间轮截断同样意味着任务未完成
                    finish_reason = "length" if finish_reason == "length" else text
                else:  # text：工具轮与收尾轮同样保留；成本题先缓冲，避免自由文本成本外泄
                    parts.append(text)
                    if not cost_intent:
                        yield {"type": "delta", "text": text}
            if not tool_calls:
                return
            # 回填 assistant 工具调用消息 + 执行结果，进入下一轮
            messages.append(
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": c["id"] or f"call_{i}",
                            "type": "function",
                            "function": {
                                "name": c["name"],
                                "arguments": c["arguments"] or "{}",
                            },
                        }
                        for i, c in enumerate(tool_calls)
                    ],
                }
            )
            for i, c in enumerate(tool_calls):
                yield {"type": "status", "stage": "tool", "message": tools.status_of(c["name"])}
                started = time.perf_counter()
                trace = {
                    "name": c["name"],
                    "arguments": (c["arguments"] or "")[:2000],
                    "status": "ok",
                }
                try:
                    result = await tools.execute_tool(c["name"], c["arguments"])
                except Exception as e:
                    log.exception("工具执行失败 %s", c["name"])
                    result = {"content": f"工具执行失败：{e}"}
                    trace["status"] = "error"
                    trace["error"] = str(e)[:500]
                finally:
                    trace["latency_ms"] = int((time.perf_counter() - started) * 1000)
                    tool_trace.append(trace)
                if "price_status" in result:
                    price_status = result["price_status"]
                    # 多模型问题会连调多次 verify_price（如 4 个型号各一次）：
                    # 证据必须累加，若用赋值覆盖，白名单只剩最后一次的证据，
                    # 其余型号的官方价会被审计误判 mismatch（id 72 实测事故）。
                    if result.get("official_md"):
                        official_md = (
                            official_md + "\n\n" + result["official_md"]
                            if official_md
                            else result["official_md"]
                        )
                    if result.get("competitor_md"):
                        competitor_md = (
                            competitor_md + "\n\n" + result["competitor_md"]
                            if competitor_md
                            else result["competitor_md"]
                        )
                    price_checked = True
                if result.get("calculated_md"):
                    calculated_md = (
                        calculated_md + "\n\n" + result["calculated_md"]
                        if calculated_md
                        else result["calculated_md"]
                    )
                for s in result.get("sources", []):
                    add_source(s)
                yield {"type": "sources", "sources": order_sources(sources)}
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": c["id"] or f"call_{i}",
                        "content": result.get("content", ""),
                    }
                )
            # 成本题拿到确定性成品表后提前收尾：不再进入自由文本生成轮。
            if cost_intent and calculated_md:
                return
            yield {"type": "status", "stage": "answering", "message": "✍️ 整理证据，生成回答..."}

    try:
        async for ev in tool_loop():
            yield ev
    except (asyncio.CancelledError, GeneratorExit):
        # 客户点「停止」或直接关闭页面：uvicorn 取消任务，上游 LLM 流随之关闭（真省 token）。
        # 取消路径里不能再 await，只能同步写库；已生成部分仍入库存档并标记 interrupted，
        # 便于后台统计「哪些问题用户等不下去」。（无内容可存时直接跳过）
        if parts or think_parts:
            try:
                finish_reason = finish_reason or "aborted"
                persist(True)
                log.info("用户中断，已保存部分回答：%d 字", len("".join(parts)))
            except Exception:
                log.exception("中断记录落库失败")
        raise
    except Exception:
        # 异常原文不回给客户端：模型 SDK 的报错可能带出内部端点与密钥片段，详情看日志
        log.exception("LLM 流式生成失败")
        yield {"type": "error", "message": "生成失败，请稍后重试"}
        return

    # ── 3.5 空回答兜底 ──
    # 最后一轮不带工具却一个字没说：2026-12-04 实测证据自相矛盾时，模型连续重核到
    # 轮数耗尽，收尾轮输出空正文——用户对着空白，徽章却亮「价格已联网核实」。
    # 宁可给一句如实的重试提示，并撤掉核实徽章，不给空回答背书。
    if not cost_intent and not "".join(parts).strip():
        empty_text = "抱歉，这次没能生成有效回答，请换个说法再问一次。"
        parts.append(empty_text)
        price_status = ""
        finish_reason = finish_reason if finish_reason in ("length", "aborted") else "empty"
        log.warning("模型收尾轮输出空正文，已落兜底提示（finish_reason=%s）", finish_reason)
        yield {"type": "delta", "text": empty_text}

    # ── 4. 成本题代码闸门：只允许 calculated_md 或澄清话术 ──
    # 不信任模型自由文本：#198 曾把非缓存输入放大 10 倍，追问后才纠正。
    if cost_intent:
        parts.clear()
        if calculated_md:
            final_text = "按官方单价与原始整数 tokens 计算：\n\n" + calculated_md
        else:
            final_text = prompts.USAGE_COST_CLARIFY_TEXT
        parts.append(final_text)
        yield {"type": "delta", "text": final_text}

    # ── 5. 输出侧价格审计 + 交付记录入库 ──
    # 调过 verify_price 才审计：核对回答表格里的 $ 金额是否都来自官方证据，
    # 抄错/臆造则标记 mismatch（前端「已联网核实」徽章只看 official，不能为抄错背书）。
    if price_checked:
        result = audit_answer_prices(
            "".join(parts), official_md + "\n\n" + calculated_md, competitor_md, question
        )
        completeness = {"checked": False, "missing_rows": []}
        if not cost_intent and not result["mismatched"]:
            completeness = audit_price_completeness("".join(parts), official_md, question)
        if result["checked"]:
            audit_parts: list[str] = []
            if result["mismatched"]:
                audit_parts.append("mismatch:" + "|".join(result["mismatched"]))
                log.warning(
                    "价格审计 mismatch：回答表格出现官方证据外的价格 %s",
                    result["mismatched"],
                )
            if completeness["checked"] and completeness["missing_rows"]:
                missing_rows = "; ".join(
                    " | ".join(row) for row in completeness["missing_rows"]
                )
                audit_parts.append("incomplete:" + missing_rows)
                log.warning(
                    "价格审计 incomplete：回答漏掉官方证据行 %s",
                    completeness["missing_rows"],
                )
            price_audit = ";".join(audit_parts) if audit_parts else "ok"
    answer_id = persist(False)
    yield {
        "type": "done",
        "answer_id": answer_id,
        "price_status": price_status,
        "price_audit": price_audit,
        "latency_ms": int((time.time() - t0) * 1000),
        "usage": usage,
        "finish_reason": finish_reason,
    }
