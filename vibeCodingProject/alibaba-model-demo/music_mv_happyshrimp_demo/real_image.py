"""真实地标素材：Wikimedia Commons 联网取图 → qwen4-max 看图筛选 → 裁 1080P 首帧。

用途：解决纯文生视频「地标不像 + 长段画面重复」——用真实照片作 first_frame 图生视频。
版权：Wikimedia 各图许可不同，商用须按图片描述页要求署名；本模块返回来源 URL 供署名核对。
"""
from __future__ import annotations

import base64
import html
import json
import re
import subprocess
from pathlib import Path

import requests

import clients
import config

COMMONS_API = "https://commons.wikimedia.org/w/api.php"
BING_IMAGES = "https://cn.bing.com/images/search"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


def probe(url: str, timeout: int = 6) -> bool:
    """可达性预检：小超时 + 流式只读首块，不可用源直接跳过，避免逐镜长等。"""
    try:
        with requests.get(url, stream=True, timeout=timeout,
                          headers={"User-Agent": UA}) as resp:
            ok = resp.status_code < 400
            resp.close()
            return ok
    except requests.RequestException:
        return False


def search_bing(query: str, limit: int = 6) -> list[dict]:
    """Bing 中国图片搜索（本机实测 200 / 0.4s）：返回原图 murl、缩略图 turl、来源页 purl。"""
    resp = requests.get(BING_IMAGES, params={"q": query, "form": "HDRSC2"},
                        headers={"User-Agent": UA}, timeout=20)
    resp.raise_for_status()
    raw = resp.text

    def field(name: str) -> list[str]:
        found = re.findall(rf"&quot;{name}&quot;:&quot;(.*?)&quot;", raw) or \
            re.findall(rf'"{name}":"(.*?)"', raw)
        return [html.unescape(x) for x in found]

    results = []
    for murl, turl, purl in zip(field("murl"), field("turl"), field("purl")):
        results.append({"url": murl, "thumb": turl, "title": purl, "source": purl})
    return results[:limit]


def usable_candidates(candidates: list[dict]) -> list[dict]:
    """逐张预检：原图不可达则回退 Bing 缩略图（国内 CDN），都不可达则剔除。"""
    usable = []
    for cand in candidates:
        if probe(cand["url"]):
            usable.append(cand)
        elif cand.get("thumb") and probe(cand["thumb"]):
            usable.append({**cand, "url": cand["thumb"]})
    return usable


def search_bailian(query: str, limit: int = 8) -> list[dict]:
    """百炼 Responses API 文搜图（web_search_image，qwen4-max）：官方互联网真实图片。"""
    api_key, _, compat_base = config.load_credentials()
    resp = requests.post(
        f"{compat_base}/responses",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": config.TEXT_MODEL,
              "input": f"帮我找{query}的真实高清照片，横版、无水印，用于视频首帧",
              "tools": [{"type": "web_search_image"}]},
        timeout=300)
    resp.raise_for_status()
    images = []
    for item in resp.json().get("output", []):
        if item.get("type") == "web_search_image_call" and item.get("output"):
            images = json.loads(item["output"])
    return [{"url": img["url"], "title": img.get("title"), "source": img.get("url")}
            for img in images[:limit] if img.get("url")]


def search_images(query: str, limit: int = 4) -> list[dict]:
    """源优先级：百炼文搜图（官方）→ Bing 中国 → Wikimedia（仅可达时）。均带预检。"""
    try:
        found = usable_candidates(search_bailian(query, limit=limit * 2)[:limit])
        if found:
            return found
    except requests.RequestException as exc:
        print(f"  文搜图不可用（{type(exc).__name__}），降级 Bing")
    if probe(BING_IMAGES + "?q=test"):
        found = usable_candidates(search_bing(query, limit=limit * 2)[:limit])
        if found:
            return found
    if probe(COMMONS_API, timeout=5):
        return usable_candidates(search_commons(query, limit=limit))
    return []


def search_commons(query: str, limit: int = 4) -> list[dict]:
    """按地标关键词检索 Commons 图片，返回缩略图 URL 与来源页。"""
    params = {
        "action": "query", "format": "json",
        "generator": "search", "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": limit,
        "prop": "imageinfo", "iiprop": "url", "iiurlwidth": 1600,
    }
    resp = requests.get(COMMONS_API, params=params, timeout=45,
                        headers={"User-Agent": "music-mv-demo/1.0 (landmark reference)"})
    resp.raise_for_status()
    pages = (resp.json().get("query") or {}).get("pages") or {}
    results = []
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("thumburl"):
            results.append({"url": info["thumburl"], "title": page.get("title"),
                            "source": info.get("descriptionurl")})
    return results


def _small_data_uri(url: str, workdir: Path, name: str) -> str:
    """下载并压成 800 宽 JPEG data URI，供多模态审核（避免百炼服务端直抓外网图失败）。"""
    workdir.mkdir(parents=True, exist_ok=True)
    raw = requests.get(url, timeout=45).content
    src = workdir / f"{name}_src"
    src.write_bytes(raw)
    dst = workdir / f"{name}.jpg"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
                    "-vf", "scale=800:-2", "-q:v", "5", str(dst)], check=True)
    src.unlink(missing_ok=True)
    return f"data:image/jpeg;base64,{base64.b64encode(dst.read_bytes()).decode('ascii')}"


def pick_image(landmark: str, candidates: list[dict]) -> dict | None:
    """qwen4-max 看图选首帧；URL 审核失败时改走本地 data URI 再审。"""
    if not candidates:
        return None
    numbered = "\n".join(f"{i+1}. {c['title']}" for i, c in enumerate(candidates))
    system = (
        "你是素材审核员。从候选图片中为 MV 选一张真实地标首帧。"
        "要求：像目标地标、摄影清晰、尽量横版、无明显水印/文字覆盖/拼贴。"
        "只输出 JSON：{\"pick\": 序号数字，不合适则为 0, \"reason\": 一句中文理由}"
    )
    workdir = Path(__file__).resolve().parent / "output" / "_review_tmp"
    try:
        # 首选本地 data URI：避免百炼服务端直抓外网图片 400（实测会发生）
        uris = [_small_data_uri(c["url"], workdir, f"cand{i}") for i, c in enumerate(candidates)]
        text = clients.chat_with_images(system, f"目标地标：{landmark}\n候选：\n{numbered}", uris)
    except (RuntimeError, requests.RequestException, subprocess.CalledProcessError):
        return None
    try:
        data = clients.parse_json_block(text)
        idx = int(data.get("pick") or 0)
    except (ValueError, TypeError):
        return None
    if 1 <= idx <= len(candidates):
        chosen = dict(candidates[idx - 1])
        chosen["review"] = data.get("reason")
        return chosen
    return None


def prepare_first_frame(url: str, workdir: Path, name: str) -> str:
    """下载并居中裁成 1920×1080 JPEG，返回 Base64 data URI（首帧比例即输出比例）。"""
    workdir.mkdir(parents=True, exist_ok=True)
    raw = requests.get(url, timeout=60).content
    src = workdir / f"{name}_src"
    src.write_bytes(raw)
    dst = workdir / f"{name}.jpg"
    # 原图质量门槛：短边过小（缩略图/小图）直接拒绝，避免图生视频糊掉
    probe_out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height", "-of", "csv=p=0", str(src)], text=True).strip()
    width, height = (int(x) for x in probe_out.split(","))
    if min(width, height) < 1080:
        raise ValueError(f"原图分辨率不足 {width}x{height}（低于 1080P 首帧要求）")
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(src),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080",
        "-q:v", "1", str(dst)], check=True)
    src.unlink(missing_ok=True)
    b64 = base64.b64encode(dst.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def generate_from_landmark(shot: dict, workdir: Path, basename: str) -> dict:
    """一个短镜头：地标取图 → 筛选 → 首帧图生视频；无合适图则回退纯文生。"""
    landmark = shot.get("landmark_en") or ""
    first_frame, source = None, None
    if landmark:
        candidates = search_images(landmark)
        chosen = pick_image(landmark, candidates)
        ordered = ([chosen] if chosen else []) + [c for c in candidates if c is not chosen]
        for cand in ordered[:4]:  # 首选不合格时逐个尝试次选，不直接放弃
            try:
                first_frame = prepare_first_frame(cand["url"], workdir, basename + "_frame")
                source = cand
                break
            except (requests.RequestException, subprocess.CalledProcessError, ValueError) as exc:
                print(f"  候选首帧不合格（{exc}），换下一张")
                continue
    result = clients.generate_shot(shot["prompt"], shot["duration"], workdir, basename,
                                   first_frame=first_frame)
    result["landmark_source"] = source
    return result
