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
import os
import re
import time
from collections import Counter
from pathlib import Path

import requests

import config
from capabilities import VideoCapabilities
from runtime import atomic_write_json, stable_hash, write_task_state

MUSIC_CREATE = "/api/v1/services/aigc/music-generation/music-synthesis"
VIDEO_CREATE = "/api/v1/services/aigc/video-generation/video-synthesis"
TASK_QUERY = "/api/v1/tasks/{task_id}"
ASR_GEN = "/api/v1/services/aigc/multimodal-generation/generation"


class TaskTerminalError(RuntimeError):
    """服务端终态或任务不存在；只有这类失败才允许后续重新创建任务。"""


class TaskPollTimeout(TimeoutError):
    """本地轮询达到上限，远端状态未知，必须保留 task_id 续查。"""


class TaskQueryError(RuntimeError):
    """鉴权、限流配置或响应异常，远端状态未知。"""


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


def generate_image(prompt: str, workdir: Path, basename: str,
                   size: str = "1664*928") -> dict:
    """Qwen-Image 同步文生图，供角色阵容等通用参考素材使用。"""
    api_key, host, _ = config.load_credentials()
    last_error = ""
    for model in config.IMAGE_MODEL_CANDIDATES:
        payload = {
            "model": model,
            "input": {"messages": [{"role": "user", "content": [{"text": prompt}]}]},
            "parameters": {"size": size, "n": 1},
        }
        resp = requests.post(host + ASR_GEN, headers=_headers(api_key), json=payload, timeout=300)
        if resp.status_code == 200:
            body = resp.json()
            content = body["output"]["choices"][0]["message"]["content"]
            url = next((item.get("image") for item in content if item.get("image")), None)
            if url:
                target = download(url, workdir / f"{basename}.jpg")
                return {"file": str(target), "model": model}
            last_error = "响应缺少图片"
        else:
            last_error = f"{model} HTTP {resp.status_code}"
            if resp.status_code not in {403, 404, 429}:
                raise RuntimeError(f"文生图失败：{last_error}")
    raise RuntimeError(f"文生图模型均不可用：{last_error}")


def parse_json_block(text: str) -> dict:
    """从模型输出提取 JSON（容忍 ```json 围栏与前后说明文字）。"""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"输出中未找到 JSON: {text[:200]}")
    return json.loads(match.group(0))


def _wait_task(host: str, api_key: str, task_id: str, max_wait: int = 3600) -> dict:
    deadline = time.time() + max_wait
    delay = 5
    while time.time() < deadline:
        time.sleep(delay)  # 仅作轮询节拍，完成判据始终是服务端任务状态
        delay = min(20, delay * 2)
        try:
            resp = requests.get(
                host + TASK_QUERY.format(task_id=task_id),
                headers=_headers(api_key),
                timeout=60,
            )
        except requests.RequestException:
            continue  # 网络抖动下轮重试，不视为任务失败
        if resp.status_code == 404:
            raise TaskTerminalError(f"任务 {task_id} 不存在或不属于当前工作空间")
        if resp.status_code in (400, 401, 403):
            raise TaskQueryError(f"任务查询鉴权或参数失败 HTTP {resp.status_code}")
        if resp.status_code != 200 and (resp.status_code != 429 and resp.status_code < 500):
            raise TaskQueryError(f"任务查询异常 HTTP {resp.status_code}")
        if resp.status_code != 200:
            continue
        data = resp.json()
        out = data.get("output", {})
        status = out.get("task_status")
        if status == "SUCCEEDED":
            return data
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            code = out.get("code") or "unknown"
            raise TaskTerminalError(f"任务 {task_id} {status}，code={code}")
    raise TaskPollTimeout(f"任务 {task_id} 本地轮询超时，远端状态未知，可续查")


def download(url: str, target: Path, timeout: tuple[int, int] = (15, 60)) -> Path:
    """先写 .part 再原子替换；任何异常都不回显签名 URL。"""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    try:
        with requests.get(url, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            with part.open("wb") as fh:
                for chunk in resp.iter_content(1024 * 512):
                    fh.write(chunk)
        if part.stat().st_size == 0:
            raise OSError("空下载产物")
        os.replace(part, target)
        return target
    except (requests.RequestException, OSError) as exc:
        part.unlink(missing_ok=True)
        status = exc.response.status_code if isinstance(exc, requests.RequestException) and exc.response else None
        detail = f" HTTP {status}" if status else ""
        raise RuntimeError(f"下载失败：{type(exc).__name__}{detail}，目标 {target.name}") from None


def build_song_payload(prompt: str, lyrics: str, title: str, model: str) -> dict:
    return {
        "model": model,
        "input": {"prompt": prompt, "lyrics": lyrics, "title": title},
        "parameters": {"enable_aigc_watermark": False},
    }


def song_request_signature(prompt: str, lyrics: str, title: str, model: str) -> str:
    return stable_hash({"schema": "mv-song-request/v1",
                        "payload": build_song_payload(prompt, lyrics, title, model)})


def generate_song(prompt: str, lyrics: str, title: str, workdir: Path, basename: str,
                  existing_task_id: str | None = None, task_state_path: Path | None = None,
                  signature: str | None = None, model: str | None = None) -> dict:
    """文生音乐；任务提交即落盘，生成成功后即使下载失败也可续查原任务。"""
    model = model or config.MUSIC_MODEL
    signature = signature or song_request_signature(prompt, lyrics, title, model)

    def save_state(status: str, error_type: str | None = None) -> None:
        if task_state_path:
            write_task_state(task_state_path, task_id=task_id, signature=signature, model=model,
                             status=status, artifact=f"{basename}.mp3", error_type=error_type)

    api_key, host, _ = config.load_credentials()
    task_id = existing_task_id
    if not task_id:
        resp = requests.post(
            host + MUSIC_CREATE, headers=_headers(api_key, async_=True),
            json=build_song_payload(prompt, lyrics, title, model), timeout=120,
        )
        body = resp.json()
        if resp.status_code != 200 or "output" not in body:
            raise RuntimeError(f"音乐创建失败 HTTP {resp.status_code}: {json.dumps(body, ensure_ascii=False)[:500]}")
        task_id = body["output"]["task_id"]
        save_state("SUBMITTED")
    try:
        result = _wait_task(host, api_key, task_id)
    except TaskTerminalError as exc:
        save_state("FAILED", type(exc).__name__)
        raise
    except TaskPollTimeout as exc:
        save_state("POLL_TIMEOUT", type(exc).__name__)
        raise
    except Exception as exc:
        save_state("POLL_UNKNOWN", type(exc).__name__)
        raise
    save_state("SUCCEEDED")
    out = result["output"]
    files = {}
    for field, suffix in (("audio_url", ".mp3"), ("raw_audio_url", ".wav")):
        if out.get(field):
            files[suffix] = f"{basename}{suffix}"
            download(out[field], workdir / files[suffix])
    meta = {
        "task_id": task_id,
        "model": model,
        "title": out.get("title"),
        "usage": result.get("usage"),
        "timed_lyrics": out.get("timed_lyrics"),
        "lyrics_returned": out.get("lyrics"),
        "files": files,
    }
    atomic_write_json(workdir / f"{basename}_meta.json", meta)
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


def _aligned_segments(reference_lines: list[str], asr_char: str) -> list[str]:
    """把全曲全局对齐结果切回各参考行，禁止每行独立复用同一段 ASR。"""
    reference_char = "".join(reference_lines)
    opcodes = difflib.SequenceMatcher(None, reference_char, asr_char, autojunk=False).get_opcodes()
    segments = []
    cursor = 0
    for line in reference_lines:
        start, end = cursor, cursor + len(line)
        cursor = end
        pieces = []
        for tag, i1, i2, j1, j2 in opcodes:
            if tag == "insert" or i2 <= i1:
                continue
            left, right = max(start, i1), min(end, i2)
            if left >= right:
                continue
            scale = (j2 - j1) / (i2 - i1)
            left_j = j1 + int((left - i1) * scale)
            right_j = j1 + int((right - i1) * scale)
            pieces.append(asr_char[left_j:right_j])
        segments.append("".join(pieces))
    return segments


def verify_song(asr_text: str, reference_lyrics: str, returned_lyrics: str | None = None,
                timed_lyrics: list[dict] | None = None) -> dict:
    """原始歌词为唯一基准；全曲有序对齐校验次数与顺序，近音差异仍放行。"""
    asr_char = _normalize(asr_text)
    asr_py = _pinyin_normalize(asr_text)
    pinyin_available = asr_py is not None
    raw_lines = []
    reference_lines = []
    for raw in reference_lyrics.splitlines():
        line = raw.strip()
        if not line or line.startswith("[") or line.startswith("（"):
            continue
        raw_lines.append(line)
        reference_lines.append(_normalize(line))
    if not reference_lines:
        raise ValueError("参考歌词为空")

    segments = _aligned_segments(reference_lines, asr_char)
    rows = []
    for raw, line, segment in zip(raw_lines, reference_lines, segments):
        char_ratio = _best_ratio(line, segment)
        ratio, via = char_ratio, "char"
        if pinyin_available:
            py_ratio = _best_ratio(_pinyin_normalize(line) or "", _pinyin_normalize(segment) or "")
            if py_ratio > ratio:
                ratio, via = py_ratio, "pinyin"
        rows.append({"line": raw, "ratio": round(ratio, 3), "via": via, "asr_segment": segment})

    structure_issues = []
    structure_warnings = []
    reference_char = "".join(reference_lines)
    if returned_lyrics is not None and _normalize(returned_lyrics) != reference_char:
        structure_issues.append("接口返回歌词与原始锁定歌词不一致")

    reference_counts = Counter(reference_lines)
    timed_counts = Counter(
        _normalize(str(row.get("text") or "")) for row in timed_lyrics or [] if row.get("text")
    )
    extra_lines = sorted(
        line for line, count in timed_counts.items()
        if line and count > reference_counts.get(line, 0)
    )
    missing_lines = sorted(
        line for line, count in reference_counts.items()
        if line and count > timed_counts.get(line, 0)
    ) if timed_counts else []
    matched_unique = sum(1 for line in reference_counts if timed_counts.get(line, 0) > 0)
    timed_coverage = matched_unique / len(reference_counts)
    timed_checked = bool(timed_counts) and timed_coverage >= 0.8
    if timed_checked:
        if extra_lines:
            structure_issues.append("逐句时间戳中存在超出原始歌词的重复演唱")
        if missing_lines:
            structure_issues.append("逐句时间戳中存在缺失演唱")
    elif timed_counts:
        structure_warnings.append("时间戳歌词无法稳定逐行对齐，已回退到 ASR 全曲结构检查")

    length_delta_count = len(asr_char) - len(reference_char)
    length_delta = length_delta_count / max(1, len(reference_char))
    if abs(length_delta_count) > max(4, len(reference_char) * 0.12):
        structure_issues.append("ASR 全文长度差异过大，疑似漏唱、加唱或重复段")
    elif abs(length_delta_count) > max(2, len(reference_char) * 0.06):
        structure_warnings.append("ASR 全文长度有明显差异，建议复听结构边界")

    avg = sum(r["ratio"] for r in rows) / len(rows)
    weak = [r for r in rows if r["ratio"] < config.ASR_LINE_MIN]
    full_ratio = difflib.SequenceMatcher(None, reference_char, asr_char, autojunk=False).ratio()
    full_py_ratio = 0.0
    if pinyin_available:
        full_py_ratio = difflib.SequenceMatcher(
            None, _pinyin_normalize(reference_char) or "", asr_py, autojunk=False
        ).ratio()
    structural_ratio = max(full_ratio, full_py_ratio)
    if structural_ratio < 0.65:
        structure_issues.append("ASR 全曲有序匹配率过低，疑似结构缺失或额外演唱")
    return {
        "pass": avg >= config.ASR_PASS_AVG and not weak and not structure_issues,
        "avg_ratio": round(avg, 4),
        "full_char_ratio": round(full_ratio, 4),
        "full_pinyin_ratio": round(full_py_ratio, 4),
        "structural_ratio": round(structural_ratio, 4),
        "lines_ge_090": sum(1 for r in rows if r["ratio"] >= 0.9),
        "lines_total": len(rows),
        "weak_lines": weak,
        "structure_issues": structure_issues,
        "structure_warnings": structure_warnings,
        "structure_coverage": "asr_global+timed_lyrics" if timed_checked else "asr_global",
        "timed_lyrics_coverage": round(timed_coverage, 4),
        "extra_timed_lines": extra_lines,
        "missing_timed_lines": missing_lines,
        "asr_length_delta_ratio": round(length_delta, 4),
        "pinyin_enabled": pinyin_available,
        "asr_text": asr_text,
        "line_results": rows,
    }


def build_video_payload(prompt: str, duration: int, resolution: str, caps: VideoCapabilities,
                        first_frame: str | None = None,
                        reference_images: list[str] | None = None) -> dict:
    if caps.api_format != "happywan_async_v1":
        raise ValueError(f"尚未实现视频 API 适配器：{caps.api_format}")
    if first_frame and reference_images:
        raise ValueError("first_frame 与 reference_image 不能组合，请按镜头选择一种路由")
    if first_frame and not caps.supports_first_frame:
        raise ValueError(f"{caps.model} 未声明首帧能力")
    if reference_images and not caps.supports_reference_image:
        raise ValueError(f"{caps.model} 未声明参考图能力")
    input_payload: dict = {"prompt": prompt}
    parameters: dict = {"resolution": resolution, "duration": duration}
    if caps.supports_audio:
        parameters["audio"] = False
    if caps.supports_watermark:
        parameters["watermark"] = False
    if caps.supports_prompt_extend:
        parameters["prompt_extend"] = False
    if caps.supports_negative_prompt:
        parameters["negative_prompt"] = config.NEGATIVE_PROMPT
    if first_frame:
        input_payload["media"] = [{"type": "first_frame", "url": first_frame}]
        parameters["ratio"] = "adaptive"
    elif reference_images:
        input_payload["media"] = [{"type": "reference_image", "url": url} for url in reference_images]
        parameters["ratio"] = "adaptive"
        parameters["reference_task_type"] = "reference"
    else:
        parameters["ratio"] = "16:9"
    return {"model": caps.model, "input": input_payload, "parameters": parameters}


def video_request_signature(prompt: str, duration: int, resolution: str, caps: VideoCapabilities,
                            first_frame: str | None = None,
                            reference_images: list[str] | None = None) -> str:
    payload = build_video_payload(prompt, duration, resolution, caps, first_frame, reference_images)
    return stable_hash({"schema": "mv-video-request/v1", "payload": payload})


def generate_shot(prompt: str, duration: int, workdir: Path, basename: str,
                  existing_task_id: str | None = None, first_frame: str | None = None,
                  reference_images: list[str] | None = None,
                  capabilities: VideoCapabilities | None = None, resolution: str | None = None,
                  task_state_path: Path | None = None, signature: str | None = None) -> dict:
    """按能力档案构建同构 HappyWan 请求；首帧与参考图路由互斥。"""
    caps = capabilities or VideoCapabilities(model=config.VIDEO_MODEL)
    resolution = resolution or config.VIDEO_RESOLUTION
    payload = build_video_payload(prompt, duration, resolution, caps, first_frame, reference_images)
    signature = signature or video_request_signature(
        prompt, duration, resolution, caps, first_frame, reference_images
    )

    def save_state(status: str, error_type: str | None = None) -> None:
        if task_state_path:
            write_task_state(task_state_path, task_id=task_id, signature=signature, model=caps.model,
                             status=status, artifact=f"{basename}.mp4", error_type=error_type)

    api_key, host, _ = config.load_credentials()
    task_id = existing_task_id
    if not task_id:
        resp = requests.post(
            host + VIDEO_CREATE, headers=_headers(api_key, async_=True), json=payload, timeout=120
        )
        body = resp.json()
        if resp.status_code != 200 or "output" not in body:
            raise RuntimeError(f"视频创建失败 HTTP {resp.status_code}: {json.dumps(body, ensure_ascii=False)[:500]}")
        task_id = body["output"]["task_id"]
        save_state("SUBMITTED")
    try:
        result = _wait_task(host, api_key, task_id)
    except TaskTerminalError as exc:
        save_state("FAILED", type(exc).__name__)
        raise
    except TaskPollTimeout as exc:
        save_state("POLL_TIMEOUT", type(exc).__name__)
        raise
    except Exception as exc:
        save_state("POLL_UNKNOWN", type(exc).__name__)
        raise
    save_state("SUCCEEDED")
    out = result["output"]
    target = download(out["video_url"], workdir / f"{basename}.mp4")
    return {"task_id": task_id, "file": str(target), "usage": result.get("usage"), "model": caps.model}
