"""HappyShrimp 2.0 音乐编辑：只重做《南京啊》的 Final Chorus，其余段落保留。

背景：文生成品（happyshrimp20_nanjing.mp3）ASR 回验发现最后一段副歌把
「孩子问海的那边，是爸爸年轻的战场」唱了两遍，且「如今」咬字不清。
按官方音乐编辑路径：input.ref_audios 传原曲（Base64 data URI），
input.prompt 写明「修改位置 + 修改内容 + 保留内容」，一次只改一处。

注意：
- 传参考音频后按参考生计费（¥0.4/首），支持 --task-id 续查，勿重复创建；
- 密钥与 workspace 端点脱敏输出；原曲只从本地 temp_file 读取，不外传他处。

用法：
  python test_happyshrimp_20_nanjing_edit.py                # 创建编辑任务并轮询下载
  python test_happyshrimp_20_nanjing_edit.py --task-id xxx  # 只续查已有任务
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import time
from pathlib import Path

import requests
from dotenv import dotenv_values

MODEL = "happyshrimp-2.0"
CREATE_PATH = "/api/v1/services/aigc/music-generation/music-synthesis"
TASK_PATH = "/api/v1/tasks/{task_id}"
SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "temp_file"
SOURCE_AUDIO = OUT_DIR / "happyshrimp20_nanjing.mp3"
OUT_BASENAME = "happyshrimp20_nanjing_edit1"

PROMPT = (
    "音频1是我已生成的完整歌曲《南京啊》，总时长约90秒。请只修改最后一段副歌"
    "（约第62秒到第82秒，即“孩子问海的那边”到“世界还是当初的模样，你也是”这一段），改两点："
    "1）“孩子问海的那边，是爸爸年轻的战场”这句在原曲里被重复唱了两遍，请只唱一遍，不要重复；"
    "2）紧接着的“如今牵着他回南京，故事慢慢讲”中，“如今”两个字要咬字清晰准确，"
    "唱成“如今”，不要唱成“军”。"
    "这一段的其他歌词“南京啊，我带着他回到你怀里”“世界还是当初的模样，你也是”保持原样。"
    "除这一处外，其他所有段落的歌词、顺序、旋律、声线、伴奏、歌曲结构和总时长都与音频1完全一致，"
    "不要新增或删除任何句子，最后“鸭血粉丝汤”的念白尾声也原样保留。"
)


def find_env() -> Path:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / ".env"
        if candidate.is_file():
            return candidate
    raise SystemExit("未找到 .env")


def mask_key(value: str) -> str:
    if not value:
        return "<empty>"
    return f"{value[:6]}****{value[-3:]} (len={len(value)})"


def mask_url(url: str) -> str:
    return re.sub(r"^(https?://)[^.]+(\.)", r"\1<workspace-id>\2", url or "")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-id", default="", help="只续查已有任务，不再创建")
    parser.add_argument("--key-env", default="DASHSCOPE_API_KEY_CN_TEST")
    parser.add_argument("--url-env", default="DASHSCOPE_API_KEY_CN_URL")
    parser.add_argument("--max-wait", type=int, default=1500)
    parser.add_argument("--out", default=OUT_BASENAME)
    parser.add_argument("--keep-watermark", action="store_true")
    args = parser.parse_args()

    env = dotenv_values(find_env())
    api_key = env.get(args.key_env) or ""
    bj_url = env.get(args.url_env) or ""
    if not api_key or not bj_url:
        raise SystemExit(f"缺少 {args.key_env} 或 {args.url_env}")
    base = re.match(r"^(https?://[^/]+)", bj_url).group(1)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-DashScope-Async": "enable",
    }
    print(f"Key  : {args.key_env} = {mask_key(api_key)}")
    print(f"Host : {mask_url(base)}  (来自 {args.url_env})")
    print(f"Model: {MODEL} | 原曲: {SOURCE_AUDIO.name} | 输出: {args.out}")

    task_id = args.task_id
    if not task_id:
        raw = SOURCE_AUDIO.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        payload = {
            "model": MODEL,
            "input": {
                "prompt": PROMPT,
                "ref_audios": [
                    {"url": f"data:audio/mpeg;base64,{b64}", "tags": ["完整歌曲"]}
                ],
            },
            "parameters": {"enable_aigc_watermark": bool(args.keep_watermark)},
        }
        resp = requests.post(base + CREATE_PATH, headers=headers, json=payload, timeout=120)
        print(f"\n[创建编辑任务] HTTP {resp.status_code}")
        try:
            body = resp.json()
        except ValueError:
            print(resp.text[:500])
            raise SystemExit(1)
        if resp.status_code != 200 or "output" not in body:
            print(json.dumps(body, ensure_ascii=False)[:800])
            raise SystemExit(1)
        task_id = body["output"]["task_id"]
        print(f"task_id={task_id} status={body['output'].get('task_status')}")
        print("编辑任务已创建（参考生按首计费），开始轮询，请勿重复提交。")

    deadline = time.time() + args.max_wait
    result = None
    while time.time() < deadline:
        time.sleep(20)
        r = requests.get(
            base + TASK_PATH.format(task_id=task_id),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60,
        )
        if r.status_code != 200:
            print(f"  查询 HTTP {r.status_code}: {r.text[:200]}")
            continue
        data = r.json()
        out = data.get("output", {})
        status = out.get("task_status")
        print(f"  [{time.strftime('%H:%M:%S')}] {status}")
        if status == "SUCCEEDED":
            result = data
            break
        if status in ("FAILED", "CANCELED", "UNKNOWN"):
            print(json.dumps(out, ensure_ascii=False)[:800])
            raise SystemExit(1)
    if not result:
        raise SystemExit(f"轮询超时，task_id={task_id} 可用 --task-id 续查")

    out = result["output"]
    usage = result.get("usage", {})
    print("\n=== 编辑成功 ===")
    print(f"歌名: {out.get('title')}")
    print(f"时长: {usage.get('output_audio_duration')} 秒 | 首数: {usage.get('song_count')} | 参考音频: {usage.get('ref_audio_count')}")
    returned_lyrics = out.get("lyrics") or ""
    print(f"返回歌词 {len(returned_lyrics)} 字符，逐句时间戳 {len(out.get('timed_lyrics') or [])} 句")

    OUT_DIR.mkdir(exist_ok=True)
    for field, suffix in (("audio_url", ".mp3"), ("raw_audio_url", ".wav")):
        url = out.get(field)
        if not url:
            print(f"{field} 未返回")
            continue
        audio = requests.get(url, timeout=300)
        target = OUT_DIR / (args.out + suffix)
        target.write_bytes(audio.content)
        print(f"已下载 {target.name}  {len(audio.content) / 1024 / 1024:.2f} MB")

    meta = {
        "model": MODEL,
        "task_id": task_id,
        "title": out.get("title"),
        "usage": usage,
        "timed_lyrics": out.get("timed_lyrics"),
        "submit_time": out.get("submit_time"),
        "end_time": out.get("end_time"),
        "lyrics_returned": returned_lyrics,
        "edit_of": SOURCE_AUDIO.name,
        "edit_prompt": PROMPT,
    }
    meta_path = OUT_DIR / (args.out + "_meta.json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"元数据已存 {meta_path.name}（不含签名 URL）")


if __name__ == "__main__":
    main()
