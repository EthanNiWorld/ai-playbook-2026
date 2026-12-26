"""百炼 API 客户端：qwen4-max 对话、HappyShrimp 音乐、qwen-audio ASR、happywan-prime 视频。

统一约定：
- 原生异步接口走 {host}/api/v1/...，兼容模式对话走 {compat_base}/chat/completions；
- 密钥与 workspace 端点不打印明文，签名 URL 不落盘；
- 所有轮询对 DNS 抖动 / 临时断网容错，task_id 由调用方落盘以便续查不重复计费。
"""
from __future__ import annotations

import base64
import difflib
import json
import re
import time
from pathlib import Path

import requests

import config

MUSIC_CREATE = "/api/v1/services/aigc/music-generation/music-synthesis"
VIDEO_CREATE = "/api/v1/services/aigc/video-generation/video-synthesis"
TASK_QUERY = "/api/v1/tasks/{task_id}"
ASR_GEN = "/api/v1/services/aigc/multimodal-generation/generation"


def _headers(api_key: str, async_: bool = False, sse_off: bool = False) -> dict:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if async_:
        headers["X-DashScope-Async"] = "enable"
    if sse_off:
        headers["X-DashScope-SSE"] = "disable"
    return headers


def chat_text(system: str, user: str, max_tokens: int = 4000) -> str:
    """qwen4-max 兼容模式对话，返回文本（填词 / 导演分镜均走这里）。"""
    api_key, _, compat_base = config.load_credentials()
    payload = {
        "model": config.TEXT_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
    }
    resp = requests.post(
        f"{compat_base}/chat/completions",
        headers=_headers(api_key),
        json=payload,
        timeout=300,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"qwen4-max HTTP {resp.status_code}: {resp.text[:400]}")
    body = resp.json()
    return body["choices"][0]["message"]["content"]


def chat_with_images(system: str, user_text: str, image_urls: list[str]) -> str:
    """qwen4-max 多模态（文本 + 图片 URL）：用于真实地标素材的筛选与验收。"""
    api_key, _, compat_base = config.load_credentials()
    content: list[dict] = [{"type": "text", "text": user_text}]
    content += [{"type": "image_url", "image_url": {"url": url}} for url in image_urls]
    payload = {
        "model": config.TEXT_MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": content}],
        "max_tokens": 1500,
    }
    resp = requests.post(f"{compat_base}/chat/completions",
                         headers=_headers(api_key), json=payload, timeout=300)
    if resp.status_code != 200:
        raise RuntimeError(f"多模态 HTTP {resp.status_code}: {resp.text[:300]}")
    return resp.json()["choices"][0]["message"]["content"]


def parse_json_block(text: str) -> dict:
    """从模型输出提取 JSON（容忍 ```json 围栏与前后说明文字）。"""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"输出中未找到 JSON: {text[:200]}")
    return json.loads(match.group(0))


def _wait_task(host: str, api_key: str, task_id: str, max_wait: int = 3600) -> dict:
    deadline = time.time() + max_wait
    while time.time() < deadline:
        time.sleep(20)
        try:
            resp = requests.get(
                host + TASK_QUERY.format(task_id=task_id),
                headers=_headers(api_key),
                timeout=60,
            )
        except requests.RequestException:
            continue  # 网络抖动下轮重试，不视为任务失败
        if resp.status_code != 200:
            continue
        data = resp.json()
        out = data.get("output", {})
        status = out.get("task_status")
        if status == "SUCCEEDED":
            return data
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            raise RuntimeError(f"任务 {task_id} {status}: {json.dumps(out, ensure_ascii=False)[:500]}")
    raise TimeoutError(f"任务 {task_id} 轮询超时，可续查")


def download(url: str, target: Path, timeout: tuple[int, int] = (15, 60)) -> Path:
    """流式下载，避免大文件整体读取挂起；签名 URL 不打印。"""
    target.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=timeout) as resp:
        resp.raise_for_status()
        with target.open("wb") as fh:
            for chunk in resp.iter_content(1024 * 512):
                fh.write(chunk)
    return target


def generate_song(prompt: str, lyrics: str, title: str, workdir: Path, basename: str) -> dict:
    """文生音乐（不传参考音频），下载 mp3/wav 并落盘 meta（含 timed_lyrics，不含签名 URL）。"""
    api_key, host, _ = config.load_credentials()
    payload = {
        "model": config.MUSIC_MODEL,
        "input": {"prompt": prompt, "lyrics": lyrics, "title": title},
        "parameters": {"enable_aigc_watermark": False},
    }
    resp = requests.post(
        host + MUSIC_CREATE, headers=_headers(api_key, async_=True), json=payload, timeout=120
    )
    body = resp.json()
    if resp.status_code != 200 or "output" not in body:
        raise RuntimeError(f"音乐创建失败 HTTP {resp.status_code}: {json.dumps(body, ensure_ascii=False)[:500]}")
    task_id = body["output"]["task_id"]
    result = _wait_task(host, api_key, task_id)
    out = result["output"]
    files = {}
    for field, suffix in (("audio_url", ".mp3"), ("raw_audio_url", ".wav")):
        if out.get(field):
            files[suffix] = str(download(out[field], workdir / f"{basename}{suffix}"))
    meta = {
        "task_id": task_id,
        "model": config.MUSIC_MODEL,
        "title": out.get("title"),
        "usage": result.get("usage"),
        "timed_lyrics": out.get("timed_lyrics"),
        "lyrics_returned": out.get("lyrics"),
        "files": files,
    }
    (workdir / f"{basename}_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return meta


def asr_transcribe(audio_path: Path) -> str:
    """qwen-audio-3.1-asr-flash 同步多模态转写（Base64 data URI）。"""
    api_key, host, _ = config.load_credentials()
    raw = audio_path.read_bytes()
    suffix = audio_path.suffix.lower()
    mime = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4"}.get(suffix, "audio/mpeg")
    fmt = "wav" if suffix == ".wav" else "mp3"
    payload = {
        "model": config.ASR_MODEL,
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"input_audio": {"data": f"data:{mime};base64,{base64.b64encode(raw).decode()}", "format": fmt}}
                    ],
                }
            ]
        },
        "parameters": {"format": fmt, "sample_rate": 44100},
    }
    resp = requests.post(
        host + ASR_GEN, headers=_headers(api_key, sse_off=True), json=payload, timeout=600
    )
    if resp.status_code != 200:
        raise RuntimeError(f"ASR HTTP {resp.status_code}: {resp.text[:400]}")
    return (resp.json().get("output", {}).get("text") or "").strip()


# ---------- ASR 回验：字符 / 无调拼音双口径，取每行最大值 ----------

def _normalize(text: str) -> str:
    text = re.sub(r"\[[A-Za-z]+\]", "", text)
    return re.sub(r"[\s，。！？、；：”“‘’（）《》…—·,.!?;:'\"()~_-]", "", text).lower()


def _pinyin_normalize(text: str) -> str | None:
    """无调拼音口径：数字按读音展开，平翘舌与前后鼻音合并；缺库时返回 None 并提示。"""
    try:
        from pypinyin import Style, lazy_pinyin
    except ImportError:
        return None
    digits = {"0": "ling", "1": "yi", "2": "er", "3": "san", "4": "si",
              "5": "wu", "6": "liu", "7": "qi", "8": "ba", "9": "jiu"}
    expanded = "".join(digits.get(ch, ch) for ch in text)
    py = "".join(lazy_pinyin(expanded, style=Style.NORMAL))
    for a, b in (("zh", "z"), ("ch", "c"), ("sh", "s"),
                 ("ang", "an"), ("eng", "en"), ("ing", "in")):
        py = py.replace(a, b)
    return py


def _best_ratio(line: str, asr_norm: str) -> float:
    if not line:
        return 1.0
    if line in asr_norm:
        return 1.0
    n = len(line)
    best = 0.0
    for size in {n, n + 4, max(1, n - 4), n + 10}:
        for start in range(0, max(1, len(asr_norm) - size + 1), 2):
            ratio = difflib.SequenceMatcher(None, line, asr_norm[start : start + size]).ratio()
            best = max(best, ratio)
        if best > 0.97:
            break
    return best


def verify_song(asr_text: str, reference_lyrics: str) -> dict:
    """每行取「字符匹配率」与「无调拼音匹配率」的较大值，近音听写差异判为通过。"""
    asr_char = _normalize(asr_text)
    asr_py = _pinyin_normalize(asr_text)
    pinyin_available = asr_py is not None
    rows = []
    for raw in reference_lyrics.splitlines():
        line = raw.strip()
        if not line or line.startswith("[") or line.startswith("（"):
            continue
        char_ratio = _best_ratio(_normalize(line), asr_char)
        ratio, via = char_ratio, "char"
        if pinyin_available:
            py_ratio = _best_ratio(_pinyin_normalize(line) or "", asr_py)
            if py_ratio > ratio:
                ratio, via = py_ratio, "pinyin"
        rows.append({"line": line, "ratio": round(ratio, 3), "via": via})
    if not rows:
        raise ValueError("参考歌词为空")
    avg = sum(r["ratio"] for r in rows) / len(rows)
    weak = [r for r in rows if r["ratio"] < config.ASR_LINE_MIN]
    return {
        "pass": avg >= config.ASR_PASS_AVG and not weak,
        "avg_ratio": round(avg, 4),
        "lines_ge_090": sum(1 for r in rows if r["ratio"] >= 0.9),
        "lines_total": len(rows),
        "weak_lines": weak,
        "pinyin_enabled": pinyin_available,
        "asr_text": asr_text,
        "line_results": rows,
    }


def generate_shot(prompt: str, duration: int, workdir: Path, basename: str,
                  existing_task_id: str | None = None,
                  first_frame: str | None = None) -> dict:
    """happywan-prime 视频：1080P / 24fps，关闭自动配乐与 prompt 扩写，双侧禁文字。

    first_frame 传入公网 URL 或 Base64 data URI 时走图生视频（首帧），
    否则为纯文生；首帧与 reference_* 互斥，本函数只用首帧通道。
    """
    api_key, host, _ = config.load_credentials()
    task_id = existing_task_id
    if not task_id:
        input_payload: dict = {"prompt": prompt}
        parameters: dict = {
            "resolution": config.VIDEO_RESOLUTION,
            "duration": duration,
            "audio": False,
            "watermark": False,
            "prompt_extend": False,
            "negative_prompt": config.NEGATIVE_PROMPT,
        }
        if first_frame:
            input_payload["media"] = [{"type": "first_frame", "url": first_frame}]
            parameters["ratio"] = "adaptive"  # 首帧模式按素材比例，素材已预裁 16:9
        else:
            parameters["ratio"] = "16:9"
        payload = {"model": config.VIDEO_MODEL, "input": input_payload, "parameters": parameters}
        resp = requests.post(
            host + VIDEO_CREATE, headers=_headers(api_key, async_=True), json=payload, timeout=120
        )
        body = resp.json()
        if resp.status_code != 200 or "output" not in body:
            raise RuntimeError(f"视频创建失败 HTTP {resp.status_code}: {json.dumps(body, ensure_ascii=False)[:500]}")
        task_id = body["output"]["task_id"]
    result = _wait_task(host, api_key, task_id)
    out = result["output"]
    target = download(out["video_url"], workdir / f"{basename}.mp4")
    return {"task_id": task_id, "file": str(target), "usage": result.get("usage")}
