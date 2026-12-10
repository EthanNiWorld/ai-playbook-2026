"""
FastAPI 入口 — 聊天 SSE / 反馈 / 后台分析 / 知识库同步
========================================================
启动:
    uvicorn app.server:app --host 0.0.0.0 --port 8000
    # 或本地开发: python run.py
"""

import asyncio
import ipaddress
import json
import logging
import os
import re
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import asr, guide, knowledge, llm, pipeline, store, vendor_report
from .config import (
    KB_SYNC_INTERVAL_HOURS,
    PROJECT_ROOT,
    get_admin_token,
    get_chat_max_concurrency,
    get_llm_config,
    get_rate_limits,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
log = logging.getLogger("server")

STATIC_DIR = PROJECT_ROOT / "static"


async def _kb_auto_sync_loop() -> None:
    """周期性检查知识库远端提交：有新提交才 pull 并重建索引（失败只告警不报错）"""
    if os.getenv("KB_AUTO_SYNC", "1") != "1":
        log.info("知识库自动同步已通过 KB_AUTO_SYNC=0 关闭")
        return
    interval_s = KB_SYNC_INTERVAL_HOURS * 3600
    log.info(
        "知识库自动同步已启用：每 %.1f 小时检查远端提交，有更新才拉取",
        KB_SYNC_INTERVAL_HOURS,
    )
    while True:
        await asyncio.sleep(interval_s)
        try:
            n = knowledge.sync_if_remote_changed()
            if n is not None:
                log.info("知识库自动同步完成，索引重建: %d 个片段", n)
        except Exception:
            log.warning("知识库自动同步异常（跳过本轮）", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init_db()
    try:
        n = knowledge.build_default_index()
        log.info("知识库索引就绪: %d 个片段", n)
    except Exception:
        log.exception("启动时知识库构建失败（服务继续运行，可稍后在后台手动同步）")
    sync_task = asyncio.create_task(_kb_auto_sync_loop())
    yield
    sync_task.cancel()


app = FastAPI(title="阿里小可爱 EthanNi的小助手", lifespan=lifespan)

# ──────────────────────────── 安全响应头 ────────────────────────────
# 前三项所有响应都带；CSP 只加在问答首页（该页没有内联脚本）。
# /admin 的按钮是内联事件属性，/guide 是知识库里的独立 HTML，给它们套同一份 CSP
# 会让按钮和外链失效，故不加——首页 CSP 是回答渲染净化的第二道防线。
_BASE_SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"x-frame-options", b"SAMEORIGIN"),
]
_CSP_HEADER = (
    b"content-security-policy",
    b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    b"img-src 'self' data: https:; connect-src 'self'; object-src 'none'; "
    b"base-uri 'none'; form-action 'none'; frame-ancestors 'self'",
)


class _SecurityHeadersMiddleware:
    """纯 ASGI 中间件：不走 BaseHTTPMiddleware，避免把 SSE 响应多包一层任务组——
    「停止生成」依赖客户端断连向上游模型流的取消传播。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        csp = scope.get("path", "") in ("/", "/index.html")

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = message.setdefault("headers", [])
                headers.extend(_BASE_SECURITY_HEADERS)
                if csp:
                    headers.append(_CSP_HEADER)
            await send(message)

        await self.app(scope, receive, send_wrapper)


app.add_middleware(_SecurityHeadersMiddleware)


# ──────────────────────────── 请求模型 ────────────────────────────


class ChatRequest(BaseModel):
    question: str
    session_id: str = ""
    history: list = Field(default_factory=list)  # [{"role": "user"|"assistant", "content": str|list}]
    # 截图/图片输入（多模态）：data URL（data:image/png;base64,...）数组。
    # 前端限制单次最多 4 张、每张 ≤5MB；服务端仅做上限与格式校验。
    images: list[str] = Field(default_factory=list)


# 图片 data URL 校验：前缀白名单 + 大小上限（base64 后 ≤ 5MB×1.4）
_IMAGE_PREFIXES = ("data:image/png;base64,", "data:image/jpeg;base64,", "data:image/webp;base64,")
_MAX_IMAGE_B64 = 7 * 1024 * 1024
_MAX_IMAGES = 4


class FeedbackRequest(BaseModel):
    answer_id: int
    rating: str  # "up" | "down"
    reason: str = ""
    # 反馈只能改写本会话自己的回答，前端带上当前会话 ID 供服务端核对
    session_id: str = ""


class AsrRequest(BaseModel):
    # 语音识别：data:audio/wav;base64,... 或裸 base64（前端限制录音 ≤60s）。
    # context：实时分段识别时传上一段已识别文本（qwen-audio 上下文增强，≤400 字）
    audio: str
    context: str = ""


_MAX_AUDIO_B64 = 14 * 1024 * 1024  # base64 后 ≈10MB 音频上限


class ReportRequest(BaseModel):
    # 供应商测试报告 HTML 原文（前端 FileReader.readAsText 读入）。
    # 仅做报告内证据的智能定界分析，不执行报告里的请求、不打真实端点。
    html: str
    filename: str = ""
    focus: str = ""  # 用户随报告上传的补充关注点（可选，前端输入框文字）


_MAX_REPORT_CHARS = 3 * 1024 * 1024  # HTML 原文 ≈3MB 上限

_MAX_QUESTION_CHARS = 20000
# 对话历史随提问原样进入模型请求，这里约束它的结构、条数与体量
_MAX_HISTORY_ITEMS = 16     # 保留的最近历史条数（管线只注入最近 8 条）
_MAX_HISTORY_TEXT = 4000   # 单条历史文本长度
_MAX_HISTORY_IMAGES = 16   # 历史里保留的截图块上限（4 轮 × 4 张）


def _sanitize_history(history) -> list:
    """只放行 user/assistant 两种角色的文本块与截图块，其余结构丢弃。

    本轮截图有数量与体积校验，历史里的截图此前没有——可以把任意多、任意大的
    图片（或任意外链地址）塞进 history 绕过。历史截图沿用本轮同一套校验：
    只认图片 data URL 前缀 + 大小上限，超出张数的不再保留。"""
    out: list = []
    n_images = 0
    for h in (history or [])[-_MAX_HISTORY_ITEMS:]:
        if not isinstance(h, dict) or h.get("role") not in ("user", "assistant"):
            continue
        content = h.get("content", "")
        if isinstance(content, str):
            out.append({"role": h["role"], "content": content[:_MAX_HISTORY_TEXT]})
            continue
        if not isinstance(content, list):
            continue
        blocks: list = []
        for item in content:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text":
                t = str(item.get("text", ""))[:_MAX_HISTORY_TEXT]
                if t:
                    blocks.append({"type": "text", "text": t})
            elif item.get("type") == "image_url":
                n_images += 1
                iu = item.get("image_url")
                url = iu.get("url") if isinstance(iu, dict) else None
                if n_images > _MAX_HISTORY_IMAGES or not isinstance(url, str):
                    continue
                if url.startswith(_IMAGE_PREFIXES) and len(url) <= _MAX_IMAGE_B64:
                    blocks.append({"type": "image_url", "image_url": {"url": url}})
        if blocks:
            out.append({"role": h["role"], "content": blocks})
    return out


def _log_safe(s) -> str:
    """写日志前去掉控制字符：会话 ID、文件名由客户端提供，原样入日志可插入换行伪造日志行"""
    return re.sub(r"[\x00-\x1f\x7f]", "", str(s or ""))


# ──────────────────────────── 鉴权 ────────────────────────────


def _peer_ip(host: str | None):
    """连接对端地址解析成 IP 对象；不是合法 IP（如测试客户端的 testclient）返回 None"""
    try:
        return ipaddress.ip_address((host or "").split("%", 1)[0])
    except ValueError:
        return None


def require_admin(request: Request, x_admin_token: str = Header(default="")):
    """后台接口保护。

    配置了 ADMIN_TOKEN：必须带一致的 X-Admin-Token（恒定时间比较，不泄露比较耗时）。
    未配置：只放行本机回环请求（本地开发 python run.py 无需口令），其它来源一律拒绝——
    否则按 compose 默认值部署（ADMIN_TOKEN 为空）会把全部问答记录与导出接口敞开。
    """
    token = get_admin_token()
    supplied = x_admin_token or ""
    if token:
        if not secrets.compare_digest(supplied.encode("utf-8"), token.encode("utf-8")):
            raise HTTPException(status_code=401, detail="invalid admin token")
        return
    peer = _peer_ip(request.client.host if request.client else "")
    if peer is None or not peer.is_loopback:
        # 用 503 而非 401：401 会让后台页引导去填口令，而此时服务端根本没有口令可填
        raise HTTPException(
            status_code=503,
            detail="服务端未配置 ADMIN_TOKEN，后台接口已关闭；请在 .env 设置 ADMIN_TOKEN 后重建容器",
        )


def client_ip_of(request: Request) -> str:
    """取真实提问者 IP。

    只有连接对端是回环/内网地址（nginx 或 docker 网桥）时才相信代理头；
    对端是公网地址说明是直连，X-Real-IP / X-Forwarded-For 由客户端自填，不可信。
    代理头内部优先级：X-Real-IP（nginx 用 $remote_addr 设置）
    > X-Forwarded-For 首跳 > 直连对端地址。
    """
    peer = request.client.host if request.client else ""
    ip = ""
    p = _peer_ip(peer)
    if p is not None and (p.is_loopback or p.is_private):
        ip = request.headers.get("x-real-ip", "").strip()
        if not ip:
            xff = request.headers.get("x-forwarded-for", "")
            ip = xff.split(",")[0].strip() if xff else ""
    if not ip:
        ip = peer or ""
    # IPv4-mapped IPv6 / 本机回环归一化，便于排查
    if ip.startswith("::ffff:"):
        ip = ip[len("::ffff:"):]
    if ip in ("::1", "localhost"):
        ip = "127.0.0.1"
    return ip[:64]


# ──────────────────────────── 应用层限流 ────────────────────────────
# nginx limit_req 是第一道闸（按连接对端 IP）；这里按提问者 IP 再做一道，
# 直连容器端口的请求同样受限。阈值高于正常人工使用，只拦脚本刷量。

_RATE_BUCKETS: dict[str, deque] = {}
_RATE_BUCKET_MAX = 5000


def _rate_allowed(name: str, key: str, limit: int, window_s: int = 60) -> bool:
    """每 IP 滑动窗口计数；limit<=0 表示不限制。单进程单事件循环，无需加锁。"""
    if limit <= 0:
        return True
    now = time.monotonic()
    k = f"{name}:{key}"
    bucket = _RATE_BUCKETS.get(k)
    if bucket is None:
        if len(_RATE_BUCKETS) >= _RATE_BUCKET_MAX:
            # 键数到上限：清掉整窗无请求的桶，防止换着 IP 刷把内存撑大
            for old in [b for b, q in _RATE_BUCKETS.items() if not q or now - q[-1] >= window_s]:
                del _RATE_BUCKETS[old]
        bucket = _RATE_BUCKETS.setdefault(k, deque())
    while bucket and now - bucket[0] >= window_s:
        bucket.popleft()
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True


_chat_inflight = 0


async def _enter_chat(max_n: int, wait_s: float = 20.0) -> bool:
    """全局并发闸：同时在答的提问流达到上限时排队等一小会儿，等不到返回 False。
    不用 asyncio.Semaphore：它绑定首次使用的事件循环，换循环（测试客户端）会报错。"""
    global _chat_inflight
    if max_n <= 0:
        return True
    deadline = time.monotonic() + wait_s
    while _chat_inflight >= max_n:
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(0.25)
    _chat_inflight += 1
    return True


def _leave_chat() -> None:
    global _chat_inflight
    _chat_inflight = max(0, _chat_inflight - 1)


# ──────────────────────────── 页面 ────────────────────────────


# 页面 HTML 禁缓存：保证样式/脚本版本参数改动后一次普通刷新即生效
_NO_CACHE = {"Cache-Control": "no-cache, must-revalidate"}


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC_DIR / "index.html", headers=_NO_CACHE)


@app.get("/admin", include_in_schema=False)
async def admin_page():
    return FileResponse(STATIC_DIR / "admin.html", headers=_NO_CACHE)


# 知识库未就绪时的兜底页：说明原因并给回首页的入口，而不是抛裸 404
_GUIDE_MISSING = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>售前指南暂不可用</title><style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#fcfbf9;color:#0d0d0d;
font-family:-apple-system,'PingFang SC',sans-serif;padding:24px}
div{max-width:520px;line-height:1.8}h1{font-size:18px;margin:0 0 12px}
p{color:#666;font-size:14px;margin:0 0 18px}
a{color:#ff6a00;font-size:14px}
</style></head><body><div>
<h1>售前指南暂不可用</h1>
<p>知识库尚未克隆完成，或 <code>alibaba-ai-hub/maas/sales-tools/</code>
下还没有 <code>*-api-sales-guide-*.html</code>。等首次索引建好后刷新本页即可。</p>
<a href="/">← 返回问答首页</a>
</div></body></html>"""


@app.get("/guide", include_in_schema=False)
async def guide_page():
    """售前指南：始终指向知识库里版本日期最新的那份 HTML。"""
    page = guide.latest_guide()
    if page is None:
        return Response(_GUIDE_MISSING, status_code=404, media_type="text/html; charset=utf-8")
    # X-Guide-File 便于线上核对当前到底在放哪一版（文件名日期会滚动）
    return FileResponse(
        page,
        media_type="text/html; charset=utf-8",
        headers={**_NO_CACHE, "X-Guide-File": page.name},
    )


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "kb_chunks": knowledge.get_index().size,
        "llm_model": get_llm_config()["model"],
    }


# ──────────────────────────── 聊天（SSE 流式） ────────────────────────────


@app.post("/api/chat")
async def chat(req: ChatRequest, request: Request):
    question = req.question.strip()
    # 截图问答：允许无文本纯图提问（“[图片]”占位后仍可走检索），但图数超限直接拒
    if not question and not req.images:
        raise HTTPException(status_code=400, detail="question is empty")
    if len(question) > _MAX_QUESTION_CHARS:
        raise HTTPException(status_code=400, detail="问题过长，请精简后再提问（最多 2 万字）")
    images = [img for img in req.images if isinstance(img, str)][:_MAX_IMAGES]
    for img in images:
        if not img.startswith(_IMAGE_PREFIXES):
            raise HTTPException(status_code=400, detail="unsupported image format")
        if len(img) > _MAX_IMAGE_B64:
            raise HTTPException(status_code=400, detail="image too large (max 5MB)")
    history = _sanitize_history(req.history)
    session_id = (req.session_id or "anonymous")[:64]
    client_ip = client_ip_of(request)
    user_agent = request.headers.get("user-agent", "")[:300]
    rules = get_rate_limits()
    if not _rate_allowed("chat", client_ip, rules["chat"]):
        raise HTTPException(status_code=429, detail="提问过于频繁，请稍后再试")
    log.info(
        "chat session=%s ip=%s images=%d",
        _log_safe(session_id),
        client_ip,
        len(images),
    )
    max_conc = get_chat_max_concurrency()

    async def event_gen():
        # 并发闸放在生成器内部：流真正开始迭代才占名额，断连或结束时必定释放
        entered = False
        try:
            entered = await _enter_chat(max_conc)
            if not entered:
                yield _sse({"type": "error", "message": "当前提问人数较多，请稍后再试"})
                return
            async for ev in pipeline.stream_answer(
                question,
                history,
                session_id,
                client_ip=client_ip,
                user_agent=user_agent,
                images=images,
            ):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        except Exception:
            # 异常原文不回给客户端：模型 SDK / 抓取 / git 的报错可能带出内部端点与密钥片段
            log.exception("chat 管线异常")
            yield _sse({"type": "error", "message": "服务暂时不可用，请稍后重试"})
        finally:
            if entered and max_conc > 0:
                _leave_chat()

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # nginx 反代下禁用缓冲，保证 SSE 实时
        },
    )


# ──────────────────────────── 反馈 ────────────────────────────


def _sse(ev: dict) -> str:
    return f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"


@app.post("/api/feedback")
async def feedback(req: FeedbackRequest):
    # 会话不匹配与记录不存在返回同一个 404：不向调用方区分
    ok = store.add_feedback(
        req.answer_id, req.rating, req.reason, session_id=(req.session_id or "")[:64]
    )
    if not ok:
        raise HTTPException(status_code=404, detail="answer not found or invalid rating")
    return {"ok": True}


@app.post("/api/asr")
async def speech_to_text(req: AsrRequest, request: Request):
    """语音识别：qwen-audio-3.1-asr-flash（3.0 兜底），wav base64 → 文本。"""
    if not _rate_allowed("asr", client_ip_of(request), get_rate_limits()["asr"]):
        raise HTTPException(status_code=429, detail="语音识别请求过于频繁，请稍后再试")
    audio = (req.audio or "").strip()
    if not audio:
        raise HTTPException(status_code=400, detail="audio is empty")
    if len(audio) > _MAX_AUDIO_B64:
        raise HTTPException(status_code=400, detail="audio too large (max ~10MB)")
    result = await asr.transcribe(audio, (req.context or "")[:400])
    if result.get("error"):
        return {"ok": False, "error": result["error"]}
    return {"ok": True, "text": result.get("text", ""), "model": result.get("model", "")}


# ──────────────────────────── 供应商报告定界分析 ────────────────────────────


@app.post("/api/report/analyze")
async def report_analyze(req: ReportRequest, request: Request):
    """上传供应商测试报告 HTML → 解析阻塞性失败用例 → 流式输出逐条技术定界。

    事件类型与 /api/chat 对齐（meta/status/think/delta/done/error），前端复用渲染。
    不做 DB 落库与反馈（报告分析是一次性技术结论，非售前问答）。
    """
    if not _rate_allowed("report", client_ip_of(request), get_rate_limits()["report"]):
        raise HTTPException(status_code=429, detail="报告分析请求过于频繁，请稍后再试")
    html_text = req.html or ""
    if not html_text.strip():
        raise HTTPException(status_code=400, detail="report is empty")
    if len(html_text) > _MAX_REPORT_CHARS:
        raise HTTPException(status_code=400, detail="report too large (max ~3MB)")
    if "template-group-heading" not in html_text:
        raise HTTPException(status_code=400, detail="不是可识别的供应商测试报告（缺少分组结构）")
    parsed = vendor_report.parse_report(html_text)
    st = parsed["stats"]
    log.info(
        "report analyze filename=%s model=%s blocking=%d/%d failures=%d",
        _log_safe((req.filename or "")[:120]),
        parsed["meta"].get("模型 ID", "?"),
        st["blocking_passed"],
        st["blocking_total"],
        st["failure_count"],
    )

    async def event_gen():
        try:
            meta_ev = {
                "type": "meta",
                "summary": vendor_report.summary_text(parsed),
                "stats": st,
                "meta": parsed["meta"],
            }
            yield f"data: {json.dumps(meta_ev, ensure_ascii=False)}\n\n"
            if not parsed["groups"]:
                msg = ("⚠️ 未能识别报告的分组结构。本工具适配含「template-group-heading」分组的供应商测试报告模板；"
                       "当前文件虽含该标记但未解析出有效分组，可能是模板版本不同或文件损坏，请确认报告格式后重试。")
                yield f"data: {json.dumps({'type': 'delta', 'text': msg}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
                return
            if not parsed["blocking_failures"]:
                msg = "✅ 该报告阻塞性分组全部通过，没有需要定界的失败用例。"
                nb = [g for g in parsed["groups"]
                      if not g["blocking"] and g["passed"] < g["total"]]
                if nb:
                    msg += "\n\n非阻塞组未满足项（仅统计，不影响验收）：" + "；".join(
                        f"{g['name']} {g['passed']}/{g['total']}" for g in nb)
                yield f"data: {json.dumps({'type': 'delta', 'text': msg}, ensure_ascii=False)}\n\n"
                yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
                return
            status_ev = {"type": "status",
                         "message": f"正在定界 {st['failure_count']} 条阻塞失败用例…"}
            yield f"data: {json.dumps(status_ev, ensure_ascii=False)}\n\n"
            messages = vendor_report.build_messages(parsed, req.focus)
            async for kind, text in llm.stream_chat(
                messages, enable_thinking=True, max_tokens=8192
            ):
                if kind == "think":
                    yield f"data: {json.dumps({'type': 'think', 'text': text}, ensure_ascii=False)}\n\n"
                elif kind == "text":
                    yield f"data: {json.dumps({'type': 'delta', 'text': text}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"
        except Exception:
            log.exception("report analyze 异常")
            yield _sse({"type": "error", "message": "分析失败，请稍后重试"})

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ──────────────────────────── 后台分析 ────────────────────────────


@app.get("/api/admin/stats", dependencies=[Depends(require_admin)])
async def admin_stats():
    return store.stats()


@app.get("/api/admin/answers", dependencies=[Depends(require_admin)])
async def admin_answers(
    limit: int = Query(50, le=500),
    offset: int = Query(0, ge=0),
    rating: str = Query("", pattern="^(up|down|)$"),
    q: str = Query("", max_length=100),
):
    items = store.list_answers(
        limit=limit,
        offset=offset,
        rating=rating or None,
        q=q or None,
    )
    return {"items": items}


@app.get("/api/admin/export.csv", dependencies=[Depends(require_admin)])
async def admin_export():
    csv_text = store.export_csv()
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=answers.csv"},
    )


@app.post("/api/admin/kb/sync", dependencies=[Depends(require_admin)])
async def admin_kb_sync():
    """手动同步知识库（git 拉最新）并重建索引"""
    try:
        n = knowledge.sync_and_rebuild()
        return {"ok": True, "chunks": n}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# 静态资源（最后挂载，避免遮蔽上面的路由）
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
