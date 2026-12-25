"""HappyOyster 1.5 Adventure Web SDK 最小体验 - 本地业务服务端。

职责：
1. 保管主 API Key（从仓库根目录 .env 读取 DASHSCOPE_API_KEY_INTL_SG_TEST），绝不下发浏览器。
2. 代调上游 OpenAPI：创建世界、查询构建状态、签发一次性 ticket、申请百炼临时 token。
3. 托管前端构建产物（dist/），实现单端口开箱体验。
"""

from __future__ import annotations

import asyncio
import os
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
ROOT_ENV_PATH = BASE_DIR.parents[2] / ".env"
DIST_DIR = BASE_DIR / "dist"

MODEL_ID = "happyoyster-1.5-adventure"

_env_file_values = dotenv_values(ROOT_ENV_PATH)


def _env(name: str) -> str:
    # 保持 load_dotenv 默认的不覆盖语义：进程环境变量优先，.env 兜底
    return (os.getenv(name) or _env_file_values.get(name) or "").strip()


API_KEY = _env("DASHSCOPE_API_KEY_INTL_SG_TEST")


def _resolve_api_origin() -> str:
    explicit_host = _env("HAPPY_OYSTER_API_HOST")
    if explicit_host:
        host = explicit_host.removeprefix("https://").removeprefix("http://").split("/")[0]
        return f"https://{host}"
    url = _env("DASHSCOPE_API_KEY_INTL_SG_TEST_URL")
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise RuntimeError(
            "缺少 DASHSCOPE_API_KEY_INTL_SG_TEST_URL（workspace 专属端点），"
            "无法与 DASHSCOPE_API_KEY_INTL_SG_TEST 配对。"
        )
    return f"{parsed.scheme}://{parsed.netloc}"


ORIGIN = _resolve_api_origin()
API_HOST = urlparse(ORIGIN).netloc  # Web SDK 的 APIHost 只接收裸 host
APP_BASE = f"{ORIGIN}/api/v2/apps/{MODEL_ID}"
UPSTREAM_TIMEOUT = httpx.Timeout(60.0, connect=15.0)

http_client: httpx.AsyncClient | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global http_client
    if not API_KEY:
        raise RuntimeError("未在 .env 或环境变量中找到 DASHSCOPE_API_KEY_INTL_SG_TEST")
    http_client = httpx.AsyncClient(timeout=UPSTREAM_TIMEOUT)
    try:
        yield
    finally:
        await http_client.aclose()
        http_client = None


app = FastAPI(title="HappyOyster 1.5 Adventure Minimal Demo", lifespan=lifespan)


async def upstream_request(method: str, url: str, **kwargs: Any) -> httpx.Response:
    """调用上游网关；对偶发 TLS 握手 reset / 网络抖动做有限重试（full jitter）。"""
    assert http_client is not None
    headers = kwargs.pop("headers", {}) or {}
    headers["Authorization"] = f"Bearer {API_KEY}"
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            resp = await http_client.request(method, url, headers=headers, **kwargs)
            # ws-* NLB 偶发在网关层返回 502/503，非业务码时可安全重试的只读请求才自动重试
            if resp.status_code in (502, 503) and method.upper() == "GET" and attempt < 3:
                await asyncio.sleep(random.uniform(0.2, 0.5 * (2**attempt)))
                continue
            return resp
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt == 3:
                break
            await asyncio.sleep(random.uniform(0.2, 0.5 * (2**attempt)))
    raise HTTPException(status_code=502, detail=f"上游网络连接失败（已重试）: {type(last_exc).__name__}")


def unwrap_bailian_body(resp: httpx.Response) -> Any:
    """百炼网关有两种外层：管理类包在 output 里；/api/v1/tokens 直接返回顶层字段。"""
    try:
        body = resp.json()
    except ValueError:
        raise HTTPException(status_code=502, detail=f"上游返回非 JSON（HTTP {resp.status_code}）")

    if not isinstance(body, dict):
        raise HTTPException(status_code=502, detail="上游响应格式异常")

    envelope: dict[str, Any] | None = None
    if isinstance(body.get("output"), dict):
        envelope = body["output"]
    elif isinstance(body.get("code"), (int, float)):
        envelope = body

    if envelope is not None:
        code = envelope.get("code", 0)
        if code != 0 or envelope.get("data") is None and resp.status_code >= 400:
            message = envelope.get("message") or "上游业务错误"
            raise HTTPException(
                status_code=resp.status_code if resp.status_code >= 400 else 400,
                detail=f"[{code}] {message}",
            )
        return envelope.get("data")

    if resp.status_code >= 400:
        message = body.get("message") or body.get("error") or str(body)[:300]
        raise HTTPException(status_code=resp.status_code, detail=f"HTTP {resp.status_code}: {message}")

    return body


# ---------------- 请求模型 ----------------


class CreateWorldRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    perspective: str = "third_person"
    resolution: str = "480p"
    image_url: str | None = None
    image_base64: str | None = None


class TravelSessionRequest(BaseModel):
    encryptedWorldId: str = Field(min_length=1)


# ---------------- 业务接口 ----------------


@app.get("/api/config")
async def get_config() -> dict[str, str]:
    return {"model": MODEL_ID, "apiHost": API_HOST, "region": "ap-southeast-1"}


@app.get("/api/worlds")
async def list_worlds(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> Any:
    resp = await upstream_request(
        "GET",
        f"{APP_BASE}/openapi/v1/worlds",
        params={"page": page, "pageSize": page_size},
    )
    return unwrap_bailian_body(resp)


@app.post("/api/worlds")
async def create_world(req: CreateWorldRequest) -> Any:
    prompt = req.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="prompt 不能为空")
    if req.perspective not in ("first_person", "third_person"):
        raise HTTPException(status_code=400, detail="perspective 仅支持 first_person / third_person")
    if req.resolution.lower() not in ("480p", "720p"):
        raise HTTPException(status_code=400, detail="resolution 仅支持 480p / 720p")

    image_ref: dict[str, str] = {"referenceType": "default"}
    if req.image_base64:
        image_ref["base64"] = req.image_base64
    elif req.image_url and req.image_url.strip():
        image_ref["url"] = req.image_url.strip()
    else:
        raise HTTPException(status_code=400, detail="必须提供首帧图 URL 或上传首帧图片")

    payload = {
        "model": MODEL_ID,
        "async": True,
        "creationModel": "simple",
        "uploadMode": "first_frame",
        "perspective": req.perspective,
        "resolution": req.resolution.lower(),
        "prompt": prompt,
        "firstFrameImage": image_ref,
    }
    resp = await upstream_request("POST", f"{APP_BASE}/openapi/v1/worlds", json=payload)
    return unwrap_bailian_body(resp)


@app.get("/api/worlds/{encrypted_world_id}/status")
async def get_world_status(encrypted_world_id: str) -> Any:
    resp = await upstream_request(
        "GET",
        f"{APP_BASE}/openapi/v1/worlds/build-status",
        params={"encryptedWorldId": encrypted_world_id},
    )
    return unwrap_bailian_body(resp)


@app.get("/api/travels/{encrypted_travel_id}/status")
async def get_travel_status(encrypted_travel_id: str) -> Any:
    resp = await upstream_request(
        "GET",
        f"{APP_BASE}/openapi/v1/travels/status",
        params={"encryptedTravelId": encrypted_travel_id},
    )
    return unwrap_bailian_body(resp)


@app.post("/api/travel-session")
async def create_travel_session(req: TravelSessionRequest) -> JSONResponse:
    # 1. 校验世界已就绪
    st_resp = await upstream_request(
        "GET",
        f"{APP_BASE}/openapi/v1/worlds/build-status",
        params={"encryptedWorldId": req.encryptedWorldId},
    )
    st_data = unwrap_bailian_body(st_resp) or {}
    status = st_data.get("status")
    if status != "ready":
        detail = st_data.get("errorMessage") or f"世界当前状态为 {status}，尚未 ready"
        raise HTTPException(status_code=400, detail=detail)

    # 2. 并发换取一次性 ticket 与百炼临时 API Key token
    ticket_resp, token_resp = await asyncio.gather(
        upstream_request(
            "POST",
            f"{APP_BASE}/openapi/v1/worlds/get-travel-credential",
            json={"encryptedWorldId": req.encryptedWorldId},
        ),
        upstream_request(
            "POST",
            f"{ORIGIN}/api/v1/tokens",
            params={"expire_in_seconds": 1800},
        ),
    )
    ticket_data = unwrap_bailian_body(ticket_resp) or {}
    token_data = unwrap_bailian_body(token_resp) or {}

    ticket = ticket_data.get("ticket") or ticket_data.get("accessToken")
    token = token_data.get("token")
    if not ticket or not token:
        raise HTTPException(status_code=502, detail="凭证响应缺少 ticket 或 token 字段")

    return JSONResponse(
        {
            "ticket": ticket,
            "token": token,
            "apiHost": API_HOST,
            "model": MODEL_ID,
            "expiresIn": ticket_data.get("expiresIn", 1800),
            "firstFrame": st_data.get("firstFrame"),
        }
    )


# ---------------- 前端静态产物（放在 /api 路由之后挂载） ----------------

if DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=str(DIST_DIR), html=True), name="static")
else:

    @app.get("/")
    async def root_hint(request: Request):
        return {
            "message": "前端尚未构建。请先在当前目录执行 npm install && npm run build，或开发模式用 npm run dev 访问 Vite 端口。",
            "api_docs": "/docs",
        }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
