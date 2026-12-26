"""Music MV 端到端流水线：qwen4-max 填词 → HappyShrimp 出歌 → ASR 质检 → qwen4-max 导演 → happywan-prime 出片 → ffmpeg 合成。

用法：
  python pipeline.py --theme "南京，游子带孩回乡" --name nanjing                # 全流程
  python pipeline.py --theme "海边小城" --name seaside --stop-after director  # 只到分镜（不产出视频费用）
  python pipeline.py --theme "海边小城" --name seaside --stop-after song      # 只到音乐 + ASR 质检

产物全部落在 output/<name>/：lyrics.json、song.mp3/.wav、song_meta.json、asr_verify.json、
shots.json、shot_01.mp4…、final.mp4、report.json。视频任务 ID 落盘，可断点续跑不重复计费。
"""
from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import clients
import config

LYRICS_SYSTEM = (
    "你是中文歌曲作词人与音乐制作人。只输出 JSON，不要输出任何解释。"
    "格式：{\"title\": 歌名, \"style_prompt\": 曲风与演唱要求, \"lyrics\": 带段落标签的歌词}。"
    "硬要求：①歌词只用 [Verse] / [Chorus] / [Outro] 三种段落标签，禁止自造标签；"
    "②每行是一句短句（≤14 字），长意必须拆成两行，便于模型逐行演唱不重复；"
    "③总行数 16–22 行（不含标签），适配 90 秒以内成品；"
    "④风格温暖叙事、意象具体、避免生僻字与容易误读的词；"
    "⑤style_prompt 里写明：严格逐行演唱、每行只唱一遍、不增删不改写、"
    "总时长约 90 秒以内、BPM、男声或女声、乐器与段落情绪变化。"
)

DIRECTOR_SYSTEM = (
    "你是 MV 导演。根据歌词与逐句时间戳设计分镜，只输出 JSON："
    "{\"shots\": [{\"name\": 段落名, \"start_sec\": 起点秒, \"end_sec\": 终点秒, \"prompt\": 英文或中文画面指令}]}。"
    "硬要求：①分段尽量少（90 秒歌曲 2–3 段），每段 ≤45 秒且 ≥8 秒，起点从 0 开始、终点覆盖歌曲总时长，"
    "切点优先落在间奏或段落边界，不要卡在唱句中段；"
    "②每段 prompt 内按秒级写明镜头顺序与对应歌词意象，风格统一为写实电影感、暖色调、横版 16:9、镜头缓慢；"
    "③" + config.NO_TEXT_RULE + "④人物以背影/远景/侧面为主，不直视镜头，避免大位移复杂动作；"
    "⑤prompt 里写「无配乐、无人声」，音频由后期统一贴歌曲。"
)


def step_write_lyrics(theme: str, workdir: Path) -> dict:
    user = f"主题：{theme}\n请创作一首 90 秒以内的中文叙事歌曲。"
    data = clients.parse_json_block(clients.chat_text(LYRICS_SYSTEM, user))
    assert data.get("lyrics") and data.get("style_prompt"), "填词结果缺字段"
    (workdir / "lyrics.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[1/5] 填词完成：《{data.get('title')}》")
    return data


def step_song(lyrics_data: dict, workdir: Path) -> dict:
    attempts = []
    for attempt in range(1, config.MAX_MUSIC_ATTEMPTS + 1):
        prompt = lyrics_data["style_prompt"]
        if attempts:
            weak = "；".join(r["line"] for r in attempts[-1]["weak_lines"][:4])
            prompt += f"\n上一版有以下问题请避免：平均匹配 {attempts[-1]['avg_ratio']}，疑似漏唱/加唱/改词的行：{weak}。"
        basename = f"song_v{attempt}"
        meta = clients.generate_song(prompt, lyrics_data["lyrics"], lyrics_data["title"], workdir, basename)
        duration = (meta.get("usage") or {}).get("output_audio_duration")
        print(f"[2/5] 第 {attempt} 版歌曲：{duration}s（task {meta['task_id']}）")
        asr_text = clients.asr_transcribe(Path(meta["files"][".mp3"]))
        report = clients.verify_song(asr_text, meta.get("lyrics_returned") or lyrics_data["lyrics"])
        report["attempt"] = attempt
        (workdir / f"asr_verify_v{attempt}.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"[3/5] ASR 质检：平均 {report['avg_ratio']}，≥0.9 行 {report['lines_ge_090']}/{report['lines_total']}，"
              f"通过={report['pass']}（拼音口径 {report['pinyin_enabled']}）")
        if report["pass"]:
            meta["asr_report"] = report
            return meta
        attempts.append(report)
    raise SystemExit("ASR 质检连续未通过，请人工调整歌词后重跑（避免反复计费）")


def step_director(song_meta: dict, lyrics_data: dict, workdir: Path) -> list[dict]:
    duration = float((song_meta.get("usage") or {}).get("output_audio_duration") or config.MAX_SONG_SECONDS)
    user = json.dumps({
        "song_title": lyrics_data["title"],
        "song_duration_sec": duration,
        "lyrics": song_meta.get("lyrics_returned") or lyrics_data["lyrics"],
        "timed_lyrics": song_meta.get("timed_lyrics"),
    }, ensure_ascii=False)
    try:
        data = clients.parse_json_block(clients.chat_text(DIRECTOR_SYSTEM, user, max_tokens=6000))
        shots = data["shots"]
        assert shots, "分镜为空"
    except (ValueError, KeyError, AssertionError) as exc:
        print(f"[4/5] 导演输出异常（{exc}），回退为两段平均分镜")
        shots = [{"name": "part1", "start_sec": 0, "end_sec": min(45, duration), "prompt": ""},
                 {"name": "part2", "start_sec": min(45, duration), "end_sec": duration, "prompt": ""}] if duration > 45 else [
            {"name": "full", "start_sec": 0, "end_sec": duration, "prompt": ""}]
        for shot in shots:
            shot["prompt"] = (
                f"为中文叙事歌曲《{lyrics_data['title']}》生成写实电影感 MV，暖色调，横版16:9，"
                f"镜头缓慢，按歌词意象推进：{song_meta.get('lyrics_returned') or lyrics_data['lyrics']}。"
                + config.NO_TEXT_RULE + "人物以背影远景为主，无配乐无人声。"
            )
    # 规整：时长取整、单段限制在 [8,45]、末段覆盖歌曲总长
    shots.sort(key=lambda s: s["start_sec"])
    cursor = 0.0
    for idx, shot in enumerate(shots):
        start = max(cursor, float(shot["start_sec"]))
        end = float(shot["end_sec"])
        if idx == len(shots) - 1:
            end = duration
        end = min(max(end, start + 8), start + config.MAX_SHOT_SECONDS, duration)
        shot["start_sec"], shot["end_sec"] = round(start, 2), round(end, 2)
        shot["duration"] = max(8, min(config.MAX_SHOT_SECONDS, round(end - start)))
        cursor = shot["end_sec"]
    (workdir / "shots.json").write_text(json.dumps(shots, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[4/5] 导演分镜 {len(shots)} 段：" + " / ".join(f"{s['name']} {s['start_sec']}-{s['end_sec']}s" for s in shots))
    return shots


def step_videos(shots: list[dict], workdir: Path) -> list[dict]:
    def run_one(item):
        idx, shot = item
        task_file = workdir / f"shot_{idx:02d}_task.json"
        existing = None
        if task_file.is_file():
            existing = json.loads(task_file.read_text(encoding="utf-8")).get("task_id")
        result = clients.generate_shot(shot["prompt"], shot["duration"], workdir, f"shot_{idx:02d}", existing)
        task_file.write_text(json.dumps({"task_id": result["task_id"], "file": result["file"]},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[5/5] 镜头 {idx} 出片：{Path(result['file']).name}")
        return {"shot": shot, **result}

    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(run_one, enumerate(shots, start=1)))


def assemble(video_files: list[str], audio_file: str, output: Path, crossfade: float = 0.0) -> Path:
    """统一 1080P/24fps 拼接并贴歌曲音轨；总长偏差 >0.5s 时视频微变速对齐（±3% 内）。

    crossfade > 0 时相邻镜头用 xfade 淡入淡出，减少硬切（offset 按各段实际时长计算）。
    """
    def duration_of(path: str) -> float:
        out = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", path], text=True)
        return float(out.strip())

    audio_dur = duration_of(audio_file)
    video_dur = sum(duration_of(f) for f in video_files)
    inputs, labels = [], []
    for idx, file in enumerate(video_files):
        inputs += ["-i", file]
        labels.append(f"[{idx}:v]scale=1920:1080:force_original_aspect_ratio=decrease,"
                      f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=24,setsar=1[v{idx}]")
    inputs += ["-i", audio_file]
    filter_graph = ";".join(labels) + ";"
    if crossfade > 0 and len(video_files) > 1:
        # 逐段 xfade：offset = 前段净时长（已扣 crossfade）累计
        offsets, acc = [], 0.0
        for idx, file in enumerate(video_files[:-1]):
            acc += duration_of(file) - crossfade
            offsets.append(acc)
        chain, current = "", "[v0]"
        for idx in range(1, len(video_files)):
            nxt = f"[x{idx}]"
            chain += f"{current}[v{idx}]xfade=transition=fade:duration={crossfade}:offset={offsets[idx-1]:.3f}{nxt};"
            current = nxt
        filter_graph += chain + f"{current}concat=n=1:v=1:a=0[vcat]"
    else:
        filter_graph += "".join(f"[v{i}]" for i in range(len(video_files))) + \
            f"concat=n={len(video_files)}:v=1:a=0[vcat]"
    speed = audio_dur / video_dur if abs(video_dur - audio_dur) > 0.5 else 1.0
    speed = min(1.03, max(0.97, speed))
    filter_graph += f";[vcat]setpts={speed:.6f}*PTS[v]"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs,
           "-filter_complex", filter_graph,
           "-map", "[v]", "-map", f"{len(video_files)}:a",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(output)]
    subprocess.run(cmd, check=True)
    print(f"成片：{output.name}（视频 {video_dur:.2f}s / 音频 {audio_dur:.2f}s，变速比 {speed:.4f}）")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Music MV demo：qwen4-max + HappyShrimp + ASR + happywan-prime")
    parser.add_argument("--theme", required=True, help="歌曲主题 / 故事大意")
    parser.add_argument("--name", required=True, help="产物子目录名 output/<name>")
    parser.add_argument("--stop-after", choices=["song", "director", "all"], default="all")
    args = parser.parse_args()

    workdir = config.OUT_DIR / args.name
    workdir.mkdir(parents=True, exist_ok=True)
    lyrics_data = step_write_lyrics(args.theme, workdir)
    song_meta = step_song(lyrics_data, workdir)
    if args.stop_after == "song":
        return
    shots = step_director(song_meta, lyrics_data, workdir)
    if args.stop_after == "director":
        return
    videos = step_videos(shots, workdir)
    final = assemble([v["file"] for v in videos], song_meta["files"][".wav"], workdir / "final.mp4")
    (workdir / "report.json").write_text(json.dumps({
        "theme": args.theme, "title": lyrics_data["title"],
        "asr": {k: song_meta["asr_report"][k] for k in ("pass", "avg_ratio", "lines_ge_090", "lines_total")},
        "shots": shots, "final": str(final),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"完成：{final}")


if __name__ == "__main__":
    main()
