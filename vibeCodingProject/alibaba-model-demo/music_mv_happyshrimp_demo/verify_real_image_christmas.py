"""验证：真实地标素材 + 短分镜，只重做圣诞 MV 第一段（0–32.32s）。

背景：纯文生版第一段 13s 与 29s 画面重复（长段多镜头导致模型复用构图）。
本脚本把第一段拆成 3 个 8–15s 短镜，逐镜用 Wikimedia 实景首帧图生视频，
后两段（shot_02 / shot_03）与歌曲、ASR 结果全部复用，只重拼 final_real_image.mp4。

用法：python verify_real_image_christmas.py
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import clients
import pipeline
import real_image

RUN_DIR = Path(__file__).resolve().parent / "output" / "christmas_nanjing"

SHORT_DIRECTOR = (
    "你是 MV 导演。把给定长镜头拆成 3 个短镜头（每个 8–15 秒，时长之和必须等于原长镜头）。"
    "只输出 JSON：{\"shots\": [{\"name\": 名, \"start_sec\": 起, \"end_sec\": 止, "
    "\"duration\": 整数秒, \"landmark_en\": 用于 Wikimedia 检索的英文地标或场景关键词, "
    "\"prompt\": 画面指令}]}。"
    "要求：①每镜一个核心场景，避免与相邻镜头同构图（这是为了解决长段画面重复）；"
    "②landmark_en 要能被图库检索到真实照片（如 Confucius Temple Nanjing / Laomendong Nanjing），"
    "纯人物或抽象场景可留空字符串；"
    "③prompt 保留原段时间分配与雪夜暖光电影感，横版16:9、无配乐无人声，"
    "每镜只保留一个地点、一个时段和一套光线，首帧实景也必须是雪夜夜景，禁止白天转黑夜；"
    "景深不要太浅，店铺招牌与街景细节保持清晰可读，不要刻意虚化；"
    "默认不出现字幕/水印/logo，人物以背影远景为主；"
    "④出现钱币时必须是中国人民银行发行的人民币（RMB），禁止美元或其他外币。"
)


def main() -> None:
    shots = json.loads((RUN_DIR / "shots.json").read_text(encoding="utf-8"))
    first = shots[0]
    meta = json.loads((RUN_DIR / "song_v1_meta.json").read_text(encoding="utf-8"))
    user = json.dumps({
        "原长镜头": {"start_sec": first["start_sec"], "end_sec": first["end_sec"],
                     "prompt": first["prompt"]},
        "歌曲": meta.get("title"),
        "逐句时间戳": meta.get("timed_lyrics"),
    }, ensure_ascii=False)
    data = clients.parse_json_block(clients.chat_text(SHORT_DIRECTOR, user, max_tokens=5000))
    shorts = data["shots"][:3]
    for shot in shorts:
        shot["duration"] = max(8, min(15, int(shot["duration"])))
        if shot.get("landmark_en"):  # 歌曲为雪夜主题：实景检索也限定夜景，避免首帧白天与后续夜景跳变
            shot["landmark_en"] += " night"
    (RUN_DIR / "shorts_real_image.json").write_text(
        json.dumps(shorts, ensure_ascii=False, indent=2), encoding="utf-8")
    print("短分镜：", [(s["name"], s["duration"], s.get("landmark_en")) for s in shorts])

    def run_one(item):
        idx, shot = item
        existing = RUN_DIR / f"real_{idx:02d}.mp4"
        if existing.is_file():  # 已出片的镜头复用，不重复计费
            print(f"镜头{idx}: 复用 {existing.name}")
            return {"file": str(existing), "landmark_source": None, "shot": shot}
        result = real_image.generate_from_landmark(shot, RUN_DIR, f"real_{idx:02d}")
        src = result.get("landmark_source")
        print(f"镜头{idx}: {Path(result['file']).name} 首帧={'纯文生' if not src else src['title']}")
        return result

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run_one, enumerate(shorts, start=1)))

    videos = [r["file"] for r in results] + [
        str(RUN_DIR / "shot_02.mp4"), str(RUN_DIR / "shot_03.mp4")]
    final = pipeline.assemble(videos, str(RUN_DIR / "song_v1.wav"),
                              RUN_DIR / "final_real_image.mp4", crossfade=0.4)
    (RUN_DIR / "real_image_sources.json").write_text(json.dumps(
        [{"shot": r["shot"]["name"] if "shot" in r else r.get("task_id"),
          "source": r.get("landmark_source")} for r in results],
        ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"完成：{final}")


if __name__ == "__main__":
    main()
