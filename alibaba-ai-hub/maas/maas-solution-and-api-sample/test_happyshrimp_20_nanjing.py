"""HappyShrimp 2.0 文生音乐：南京主题叙事歌曲（自定义歌词，含尾声念白）。

复用 test_happyshrimp_20_song.py 的调用链：
- 仅北京业务空间专属域名（本任务用 DASHSCOPE_API_KEY_CN_TEST + DASHSCOPE_API_KEY_CN_URL）；
- 创建任务即按首计费，支持 --task-id 续查，避免重复创建；
- 密钥与 workspace 端点一律脱敏输出。

用法：
  python test_happyshrimp_20_nanjing.py                # 创建任务并轮询下载
  python test_happyshrimp_20_nanjing.py --task-id xxx  # 只续查已有任务
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import requests
from dotenv import dotenv_values

MODEL = "happyshrimp-2.0"
CREATE_PATH = "/api/v1/services/aigc/music-generation/music-synthesis"
TASK_PATH = "/api/v1/tasks/{task_id}"
OUT_DIR = Path(__file__).resolve().parent / "temp_file"
OUT_BASENAME = "happyshrimp20_nanjing"

TITLE = "南京啊"
PROMPT = (
    "请严格按照给定歌词演唱，不要增删或改写歌词；[Outro] 段按括号提示放慢、用念白而非演唱。"
    "创作一首总时长约 90 秒的华语城市叙事民谣，76 BPM，4/4 拍，温暖略带沧桑的男声独唱。"
    "主歌像讲城市记忆一样轻声吟唱，木吉他分解和弦加轻钢琴铺垫，带一点江南水汽的湿润感；"
    "副歌音区抬高、情绪放开，加入弦乐与轻鼓组，唱到“南京啊”时拉长并叠和声；"
    "第二段主歌保持旅行叙事感，最后一段回到安静的木吉他与钢琴，像父亲对孩子低声讲述；"
    "尾声念白只保留木吉他余音，渐弱收尾。"
)
LYRICS = """[Verse 1]
仙林的晨雾 江浦的晚风
1701 的木门 山阴路的夏天
老师放下粉笔说 你们迟早要散场
那年二十出头 以为青春不打烊

[Chorus]
南京啊 年少都留在你怀里
中山陵的台阶 玄武湖的涟漪
夫子庙的灯火 老门东的雨
走遍半个地球 最想回的 还是你

[Verse 2]
护照盖满褪色的章
布隆迪的雨 坦桑的烫
胡志明的夜 泰国湾的浪
喂饱了流浪 喂不饱想安定的心脏
00后笑我是老登 我笑笑不声响

[Final Chorus]
孩子问海的那边 是爸爸年轻的战场
如今牵着他回南京 故事慢慢讲
南京啊 我带着他回到你怀里
世界还是当初的模样 你也是

[Outro]
（放慢，念白）
鸭血粉丝汤 来两碗
一碗我的青春 一碗他的成长"""


def find_env() -> Path:
    """从脚本位置向上查找仓库根 .env，不依赖当前工作目录。"""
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
    """workspace 级端点只保留地域后缀，隐去 workspace ID。"""
    return re.sub(r"^(https?://)[^.]+(\.)", r"\1<workspace-id>\2", url or "")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-id", default="", help="只续查已有任务，不再创建")
    parser.add_argument("--key-env", default="DASHSCOPE_API_KEY_CN_TEST")
    parser.add_argument("--url-env", default="DASHSCOPE_API_KEY_CN_URL")
    parser.add_argument("--max-wait", type=int, default=1500, help="轮询上限秒数")
    parser.add_argument("--out", default=OUT_BASENAME, help="输出文件 basename（不含扩展名）")
    parser.add_argument("--keep-watermark", action="store_true", help="保留结尾可听 AIGC 水印")
    args = parser.parse_args()

    env = dotenv_values(find_env())
    api_key = env.get(args.key_env) or ""
    bj_url = env.get(args.url_env) or ""
    if not api_key or not bj_url:
        raise SystemExit(f"缺少 {args.key_env} 或 {args.url_env}")

    base = re.match(r"^(https?://[^/]+)", bj_url)
    if not base:
        raise SystemExit("北京端点 URL 形态异常")
    base = base.group(1)
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-DashScope-Async": "enable",
    }
    print(f"Key  : {args.key_env} = {mask_key(api_key)}")
    print(f"Host : {mask_url(base)}  (来自 {args.url_env})")
    print(f"Model: {MODEL} | 歌词 {len(LYRICS)} 字符 | prompt {len(PROMPT)} 字符")
    print(f"水印: {'保留' if args.keep_watermark else '关闭（enable_aigc_watermark=false）'} | 输出: {args.out}")

    task_id = args.task_id
    if not task_id:
        payload = {
            "model": MODEL,
            "input": {"prompt": PROMPT, "lyrics": LYRICS, "title": TITLE},
            "parameters": {"enable_aigc_watermark": bool(args.keep_watermark)},
        }
        resp = requests.post(base + CREATE_PATH, headers=headers, json=payload, timeout=60)
        print(f"\n[创建任务] HTTP {resp.status_code}")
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
        print("任务已创建（文生音乐按首计费），开始轮询，请勿重复提交。")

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
    print("\n=== 生成成功 ===")
    print(f"歌名: {out.get('title')}")
    print(f"时长: {usage.get('output_audio_duration')} 秒 | 首数: {usage.get('song_count')} | 参考音频: {usage.get('ref_audio_count')}")
    returned_lyrics = out.get("lyrics") or ""
    print(f"返回歌词 {len(returned_lyrics)} 字符，逐句时间戳 {len(out.get('timed_lyrics') or [])} 句")
    print(f"时间: submit={out.get('submit_time')} end={out.get('end_time')}")

    OUT_DIR.mkdir(exist_ok=True)
    for field, suffix in (("audio_url", ".mp3"), ("raw_audio_url", ".wav")):
        url = out.get(field)
        if not url:
            print(f"{field} 未返回")
            continue
        audio = requests.get(url, timeout=300)
        target = OUT_DIR / (args.out + suffix)
        target.write_bytes(audio.content)
        print(f"已下载 {target.name}  {len(audio.content) / 1024 / 1024:.2f} MB  (链接 24h 有效，已转存本地)")

    meta = {
        "model": MODEL,
        "task_id": task_id,
        "title": out.get("title"),
        "usage": usage,
        "timed_lyrics": out.get("timed_lyrics"),
        "submit_time": out.get("submit_time"),
        "end_time": out.get("end_time"),
        "lyrics_returned": returned_lyrics,
    }
    meta_path = OUT_DIR / (args.out + "_meta.json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"元数据已存 {meta_path.name}（含逐句时间戳，供视频卡点；不含签名 URL）")


if __name__ == "__main__":
    main()
