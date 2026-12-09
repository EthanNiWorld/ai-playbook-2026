"""视频评审可行性探测：qwen4-max 视频输入 / 多图输入 / 多模态向量一致性度量。

一次性探测脚本（结论已并入 eval-based-loop/judge_video.py 的实现口径）。
运行：.venv/bin/python -u scripts/probe_video_judge.py
"""
import base64
import os
import subprocess
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402

RUN = os.path.join(config.RUNS_DIR, "run_005_20261209_112149")
VIDEO = os.path.join(RUN, "scene_1_take0.mp4")
REF = os.path.join(RUN, config.CHARREF_GENERATED)
SMALL = "/tmp/sdp_probe_small.mp4"
SHEET = "/tmp/sdp_probe_sheet.jpg"
BASE = config.OPENAI_BASE_URL.rstrip("/")
NATIVE = config.NATIVE_BASE_URL.rstrip("/")
H = {"Authorization": f"Bearer {config.API_KEY}"}


def b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def chat(content, model="qwen4-max", max_tokens=300):
    body = {"model": model, "messages": [{"role": "user", "content": content}],
            "temperature": 0, "max_tokens": max_tokens}
    try:
        r = requests.post(f"{BASE}/chat/completions", headers=H, json=body, timeout=240)
        return r.status_code, r.text[:500]
    except Exception as e:
        return -1, f"{type(e).__name__}: {str(e)[:200]}"


print("== 0. 素材 ==")
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                      "format=duration,size:stream=codec_type,width,height,r_frame_rate",
                      "-of", "json", VIDEO], capture_output=True, text=True).stdout[:400])

subprocess.run(["ffmpeg", "-y", "-i", VIDEO, "-vf", "scale=480:-2,fps=8",
                "-c:v", "libx264", "-crf", "30", "-preset", "fast",
                "-c:a", "aac", "-b:a", "64k", SMALL], capture_output=True, check=True)
subprocess.run(["ffmpeg", "-y", "-i", VIDEO, "-vf", "fps=1/3,scale=360:-1,tile=4x2",
                "-frames:v", "1", "-q:v", "3", SHEET], capture_output=True, check=True)
print(f"降采样视频 {os.path.getsize(SMALL) / 1e6:.2f}MB / 抽帧拼图 {os.path.getsize(SHEET) / 1e6:.2f}MB")

print("\n== 1. qwen4-max 视频输入（video_url base64）==")
code, text = chat([
    {"type": "video_url", "video_url": {"url": f"data:video/mp4;base64,{b64(SMALL)}"}},
    {"type": "text", "text": "用一句话描述这段视频里发生了什么。"},
])
print(f"HTTP {code}: {text[:300]}")

print("\n== 2. qwen4-max 多图输入（参考图 + 抽帧拼图）==")
code, text = chat([
    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64(REF)}"}},
    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64(SHEET)}"}},
    {"type": "text", "text": "图1是角色锚定图，图2是成片抽帧拼图。人物发型服饰是否一致？一句话回答。"},
])
print(f"HTTP {code}: {text[:300]}")

print("\n== 3. qwen4-max 视频 + 图混合输入 ==")
code, text = chat([
    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64(REF)}"}},
    {"type": "video_url", "video_url": {"url": f"data:video/mp4;base64,{b64(SMALL)}"}},
    {"type": "text", "text": "图1是角色锚定图，视频是成片。人物是否与图1一致？动作是否流畅？两句话。"},
])
print(f"HTTP {code}: {text[:300]}")

print("\n== 4. 多模态向量（人物一致性确定性度量）==")
for model in ("qwen3-vl-embedding", "multimodal-embedding-v1"):
    body = {"model": model, "input": {"contents": [
        {"image": f"data:image/png;base64,{b64(REF)}"},
        {"image": f"data:image/jpeg;base64,{b64(SHEET)}"},
    ]}}
    try:
        r = requests.post(f"{NATIVE}/services/embeddings/multimodal-embedding/multimodal-embedding",
                          headers=H, json=body, timeout=120)
        out = r.json()
        embs = (out.get("output") or {}).get("embeddings") or []
        print(f"{model}: HTTP {r.status_code} embeddings={len(embs)} "
              f"dim={len(embs[0]['embedding']) if embs else '-'} "
              f"msg={str(out.get('message', ''))[:120]}")
    except Exception as e:
        print(f"{model}: {type(e).__name__} {str(e)[:150]}")
