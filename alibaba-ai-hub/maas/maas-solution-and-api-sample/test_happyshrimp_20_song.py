"""HappyShrimp 2.0 文生音乐（自定义歌词）实测脚本。

用途：按用户要求用 DASHSCOPE_API_KEY_INTL_SG_TEST 的 Key 调北京节点，创作一首叙事民谣。
要点：
- HappyShrimp 仅支持北京业务空间专属域名，不支持 dashscope.aliyuncs.com；
  端点 host 取自 DASHSCOPE_API_KEY_INTL_BJ_TEST_URL（只取 scheme+netloc，路径换成音乐生成）。
- 密钥与 workspace 端点一律脱敏输出，不打印完整值。
- 创建任务即计费（文生 0.2 元/首），故支持 --task-id 续查，避免重复创建。

用法：
  python test_happyshrimp_20_song.py                # 创建任务并轮询下载
  python test_happyshrimp_20_song.py --task-id xxx  # 只续查已有任务
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import dotenv_values

MODEL = "happyshrimp-2.0"
CREATE_PATH = "/api/v1/services/aigc/music-generation/music-synthesis"
TASK_PATH = "/api/v1/tasks/{task_id}"
OUT_DIR = Path(__file__).resolve().parent / "temp_file"
OUT_BASENAME = "happyshrimp20_laodeng"

TITLE = "老登的勋章"
PROMPT = (
    "请严格按照给定歌词演唱，不要增删或改写歌词。"
    "创作一首约 4 分钟的华语叙事民谣摇滚，88 BPM，4/4 拍。"
    "沧桑而温暖的男声独唱，真声为主，主歌像讲旅途故事一样低声吟唱，副歌提高音区、情绪放开。"
    "前奏 8 秒木吉他指弹携手风琴铺垫，带一点机场与公路的旅途感；"
    "主歌以木吉他分解和弦和轻贝斯为主，第二段主歌加入轻鼓；"
    "副歌加入电吉他扫弦、完整鼓组与弦乐，唱到“老登的勋章”时拉长并叠加和声；"
    "最后一段“孩子问我”回到安静的木吉他与钢琴，像父亲低声讲述，尾声渐弱收尾。"
)
LYRICS = """[Verse]
护照上盖满褪色的章
布隆迪的雨 坦桑尼亚的烫
那年二十出头 扛着箱子闯机场
以为青春 永远不会打烊

[Verse]
津巴布韦的夜特别长
老挝的庙钟 敲醒了迷茫
巴厘岛深海 把过往遗忘
当年那个她 嫁去了远方

[Verse]
巴黎的蜗牛配着鹅肝香
罗马许愿池 硬币叮当响
胡志明的夜 日本街的亮
舌尖上的世界 喂饱了流浪
却喂不饱 想安定的心脏

[Chorus]
三十好几 奔四的年纪
00后笑我 是个老登而已
可他们不懂 非洲的雨季
也不懂 十年漂泊的勇气

[Verse]
新加坡的灯 泰国的海浪
香港时代广场 霓虹晃啊晃
从前觉得 漂泊就是流浪
现在明白 人生本该这样

[Chorus]
三十好几 奔四不慌张
老登的勋章 刻在皱纹上
十年的故事 倒进酒杯里
干一杯 敬这些年 走过的荒唐

[Outro]
孩子问我 海的那边是什么
我说是 爸爸年轻的战场
如今带着他 慢慢逛
这世界 还是当初的模样"""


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
    parser.add_argument(
        "--key-env",
        default="DASHSCOPE_API_KEY_INTL_SG_TEST",
        help="使用哪个 .env 变量作为 API Key（须与北京业务空间端点同地域配对）",
    )
    parser.add_argument(
        "--url-env",
        default="DASHSCOPE_API_KEY_INTL_BJ_TEST_URL",
        help="北京业务空间端点变量，须与 --key-env 同属一个业务空间",
    )
    parser.add_argument("--max-wait", type=int, default=1500, help="轮询上限秒数")
    parser.add_argument(
        "--out",
        default=OUT_BASENAME,
        help="输出文件 basename（不含扩展名），避免覆盖已有产物",
    )
    parser.add_argument(
        "--keep-watermark",
        action="store_true",
        help="保留结尾可听 AIGC 水印（默认关闭，即 enable_aigc_watermark=false）",
    )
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
            # 默认关闭可听 AIGC 水印；--keep-watermark 可恢复官方默认（结尾加“当前内容由AI生成”）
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
            # 只输出错误码与消息，不回显任何凭证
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
        "timed_lyrics_lines": len(out.get("timed_lyrics") or []),
        "submit_time": out.get("submit_time"),
        "end_time": out.get("end_time"),
        "lyrics_returned": returned_lyrics,
    }
    meta_path = OUT_DIR / (args.out + "_meta.json")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"元数据已存 {meta_path.name}（不含签名 URL）")


if __name__ == "__main__":
    main()
