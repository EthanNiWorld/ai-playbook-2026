"""能力自适应 Music MV：创意/音乐与视觉预制作并行，规划器按模型能力编译分镜。

用法：
  python pipeline.py --theme "南京，游子带孩回乡" --name nanjing
  python pipeline.py --theme "海边小城" --name seaside --stop-after director
  python pipeline.py --theme "海边小城" --name seaside --profile draft
"""
from __future__ import annotations

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import clients
import config
import qa
from capabilities import (
    MusicCapabilities,
    ProductionProfile,
    VideoCapabilities,
    get_profile,
    resolve_capabilities,
)
from planner import ExecutionPlan, compile_execution_plan
from runtime import (
    RunLedger,
    atomic_write_json,
    file_sha256,
    read_task_id,
    reject_legacy_task,
    stable_hash,
)


def _llm_signature(system: str, user: str) -> str:
    return stable_hash({
        "schema": "mv-llm-request/v1", "model": config.TEXT_MODEL, "system": system, "user": user,
    })


def _artifact_path(workdir: Path, value: str) -> Path:
    """新产物只存相对路径；旧绝对路径仅取文件名并绑定到当前运行目录。"""
    source = Path(value)
    candidate = workdir / source.name if source.is_absolute() else workdir / source
    candidate = candidate.resolve()
    root = workdir.resolve()
    if root not in candidate.parents:
        raise ValueError(f"产物路径逃逸当前运行目录：{source.name}")
    return candidate


def lyrics_system(music: MusicCapabilities) -> str:
    tags = " / ".join(music.supported_section_tags)
    return (
        "你是中文歌曲作词人与音乐制作人。只输出 JSON，不要输出任何解释。"
        "格式：{\"title\": 歌名, \"style_prompt\": 曲风与演唱要求, \"lyrics\": 带段落标签的歌词}。"
        f"硬要求：①歌词只用 {tags} 段落标签，禁止自造标签；"
        "②每行是一句短句（≤14 字），长意必须拆成两行，便于模型逐行演唱不重复；"
        f"③总行数 16–22 行（不含标签），适配 {music.max_song_seconds} 秒以内成品；"
        "④风格温暖叙事、意象具体、避免生僻字与容易误读的词；"
        "⑤style_prompt 里写明：严格逐行演唱、每行只唱一遍、不增删不改写、"
        f"总时长约 {music.max_song_seconds} 秒以内、BPM、男声或女声、乐器与段落情绪变化。"
    )


VISUAL_BIBLE_SYSTEM = (
    "你是 MV 视觉导演。根据主题和锁定歌词制定全片视觉圣经，只输出 JSON："
    "{\"logline\": 一句话故事, \"narrative_arc\": 情绪与叙事推进, \"visual_style\": 视觉风格, "
    "\"characters\": 角色外观服装与连续性约束, \"locations\": 地点与地域物件约束, "
    "\"color_and_light\": 色彩光线, \"camera_language\": 镜头语言, \"forbidden\": 禁止事项}。"
    "要求意象服务歌词，不堆砌场景；角色、服装、道具、时间和光线必须能跨镜头复用。"
)


def director_system(plan: ExecutionPlan) -> str:
    count = len(plan.shot_windows)
    windows = "；".join(
        f"{w.index}={w.start_sec:g}-{w.end_sec:g}s/生成{w.duration}s" for w in plan.shot_windows
    )
    granularity = (
        "每个窗口可以包含完整的原生多镜头叙事，镜头顺序和情绪转折要写清"
        if plan.prompt_mode == "native_sequence" else
        "每个窗口只写一个地点、一个核心动作、一套光线，禁止在单窗口塞入多个场景"
    )
    return (
        "你是 MV 视觉导演。执行计划已锁定全部时间边界，你只负责画面内容。只输出 JSON："
        "{\"shots\": [{\"name\": 段落名, \"prompt\": 画面指令, \"landmark_en\": 可检索地标或空字符串}]}。"
        f"必须恰好输出 {count} 个 shots，顺序对应窗口：{windows}。不要输出 start_sec/end_sec/duration。"
        f"叙事粒度：{granularity}。"
        "每个 prompt 都要继承输入 visual_bible 的角色、服装、道具、色彩与地域约束，并对应该时段歌词意象。"
        + config.NO_TEXT_RULE +
        "人物以背影/远景/侧面为主，避免大位移复杂动作；横版16:9；prompt 末尾写无配乐、无人声。"
    )


def step_write_lyrics(theme: str, workdir: Path, music: MusicCapabilities) -> dict:
    path = workdir / "lyrics.json"
    user = f"主题：{theme}\n请创作一首 {music.max_song_seconds} 秒以内的中文叙事歌曲。"
    signature = _llm_signature(lyrics_system(music), user)
    if path.is_file():
        cached = json.loads(path.read_text(encoding="utf-8"))
        if cached.get("_signature") == signature and cached.get("lyrics") and cached.get("style_prompt"):
            print(f"[创意与音乐总监] 复用锁定歌词：《{cached.get('title')}》")
            return cached
    data = clients.parse_json_block(clients.chat_text(lyrics_system(music), user))
    assert data.get("lyrics") and data.get("style_prompt"), "填词结果缺字段"
    data["_signature"] = signature
    atomic_write_json(path, data)
    print(f"[创意与音乐总监] 填词完成：《{data.get('title')}》")
    return data


def step_visual_bible(theme: str, lyrics_data: dict, workdir: Path) -> dict:
    path = workdir / "visual_bible.json"
    user = json.dumps({"theme": theme, **lyrics_data}, ensure_ascii=False)
    signature = _llm_signature(VISUAL_BIBLE_SYSTEM, user)
    if path.is_file():
        cached = json.loads(path.read_text(encoding="utf-8"))
        if cached.get("_signature") == signature and cached.get("visual_style"):
            print("[视觉导演] 复用视觉圣经")
            return cached
    try:
        data = clients.parse_json_block(clients.chat_text(VISUAL_BIBLE_SYSTEM, user, max_tokens=4000))
        assert data.get("visual_style") and data.get("characters"), "视觉圣经缺字段"
    except (ValueError, KeyError, AssertionError) as exc:
        print(f"[视觉导演] 视觉圣经输出异常（{exc}），使用保守默认设定")
        data = {
            "logline": theme,
            "narrative_arc": "按歌词段落从铺垫到情绪释放",
            "visual_style": "写实电影感、自然暖色、横版16:9",
            "characters": "同一角色全片保持年龄、发型、服装与道具一致",
            "locations": "地点与地域物件符合歌词背景",
            "color_and_light": "同一时空保持连续色温与光线方向",
            "camera_language": "缓慢运镜，人物以背影远景侧面为主",
            "forbidden": "字幕、水印、乱码、错误地域物件",
        }
    data["_signature"] = signature
    atomic_write_json(path, data)
    print("[视觉导演] 视觉圣经完成（已与音乐生成并行）")
    return data


def step_song(lyrics_data: dict, workdir: Path, music: MusicCapabilities,
              profile: ProductionProfile) -> dict:
    attempts = []
    for attempt in range(1, profile.max_music_attempts + 1):
        prompt = lyrics_data["style_prompt"]
        if attempts:
            previous = attempts[-1]
            weak = "；".join(r["line"] for r in previous["weak_lines"][:4])
            issues = "；".join(previous.get("structure_issues") or [])
            prompt += (f"\n上一版问题请避免：平均匹配 {previous['avg_ratio']}，"
                       f"疑似漏唱/加唱/改词行：{weak}；结构问题：{issues}。")
        basename = f"song_v{attempt}"
        signature = clients.song_request_signature(
            prompt, lyrics_data["lyrics"], lyrics_data["title"], music.model
        )
        state_path = workdir / f"{basename}_task.json"
        reject_legacy_task(state_path)
        existing = read_task_id(state_path, signature)
        meta_path = workdir / f"{basename}_meta.json"
        meta = None
        if existing and meta_path.is_file():
            cached = json.loads(meta_path.read_text(encoding="utf-8"))
            files = cached.get("files") or {}
            try:
                valid_cache = (
                    cached.get("task_id") == existing and cached.get("model") == music.model
                    and {".mp3", ".wav"}.issubset(files)
                    and all(qa.media_duration(_artifact_path(workdir, files[suffix])) > 0
                            for suffix in (".mp3", ".wav"))
                )
            except (OSError, ValueError, subprocess.CalledProcessError):
                valid_cache = False
            if valid_cache:
                meta = cached
        if meta is None:
            meta = clients.generate_song(
                prompt, lyrics_data["lyrics"], lyrics_data["title"], workdir, basename,
                existing_task_id=existing, task_state_path=state_path,
                signature=signature, model=music.model,
            )
        audio_path = _artifact_path(workdir, meta["files"][".mp3"])
        duration = qa.media_duration(audio_path)
        meta["actual_audio_duration"] = duration
        print(f"[音乐] 第 {attempt} 版：{duration:.2f}s（task {meta['task_id']}）")
        asr_text = clients.asr_transcribe(audio_path)
        report = clients.verify_song(
            asr_text, lyrics_data["lyrics"], meta.get("lyrics_returned"), meta.get("timed_lyrics")
        )
        report["attempt"] = attempt
        report["song_sha256"] = file_sha256(audio_path)
        report["lyrics_sha256"] = stable_hash(lyrics_data["lyrics"])
        report["timed_lyrics_sha256"] = stable_hash(meta.get("timed_lyrics") or [])
        atomic_write_json(workdir / f"asr_verify_v{attempt}.json", report)
        print(f"[音乐质检] 平均 {report['avg_ratio']}，通过={report['pass']}，"
              f"结构问题={report['structure_issues']}")
        if report["pass"]:
            meta["asr_report"] = report
            return meta
        attempts.append(report)
    raise SystemExit("音乐质检连续未通过，请人工调整歌词后重跑（避免反复计费）")


def step_director(song_meta: dict, lyrics_data: dict, visual_bible: dict,
                  plan: ExecutionPlan, workdir: Path) -> list[dict]:
    user = json.dumps({
        "song_title": lyrics_data["title"],
        "song_duration_sec": plan.song_duration_sec,
        "locked_lyrics": lyrics_data["lyrics"],
        "timed_lyrics": song_meta.get("timed_lyrics"),
        "visual_bible": visual_bible,
        "shot_windows": plan.to_dict()["shot_windows"],
    }, ensure_ascii=False)
    signature = _llm_signature(director_system(plan), user)
    manifest_path = workdir / "shots_manifest.json"
    if manifest_path.is_file():
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (cached.get("schema_version") == "mv-shots/v2"
                and cached.get("signature") == signature and cached.get("shots")):
            atomic_write_json(workdir / "shots.json", cached["shots"])
            print(f"[视觉导演] 复用 {len(cached['shots'])} 段锁定分镜")
            return cached["shots"]
    try:
        data = clients.parse_json_block(clients.chat_text(director_system(plan), user, max_tokens=8000))
        candidates = data["shots"]
        assert len(candidates) == len(plan.shot_windows), "分镜数量与执行计划不一致"
        assert all(str(item.get("prompt") or "").strip() for item in candidates), "分镜 prompt 为空"
    except (ValueError, KeyError, AssertionError, TypeError) as exc:
        print(f"[视觉导演] 输出异常（{exc}），按锁定窗口生成保守分镜")
        candidates = [{"name": f"part_{w.index:02d}", "prompt": "", "landmark_en": ""}
                      for w in plan.shot_windows]

    shots = []
    for window, candidate in zip(plan.shot_windows, candidates):
        prompt = str(candidate.get("prompt") or "").strip()
        if not prompt:
            prompt = (
                f"{window.start_sec:g}-{window.end_sec:g}s，为《{lyrics_data['title']}》生成叙事 MV，"
                f"{visual_bible['visual_style']}，按该时段歌词意象推进：{lyrics_data['lyrics']}。"
                + config.NO_TEXT_RULE + "人物以背影远景为主，横版16:9，无配乐无人声。"
            )
        shots.append({
            "name": candidate.get("name") or f"part_{window.index:02d}",
            "start_sec": window.start_sec,
            "end_sec": window.end_sec,
            "duration": window.duration,
            "resolution": plan.resolution,
            "landmark_en": candidate.get("landmark_en") or "",
            "prompt": prompt,
        })
    atomic_write_json(workdir / "shots.json", shots)
    atomic_write_json(manifest_path, {
        "schema_version": "mv-shots/v2", "signature": signature, "shots": shots,
    })
    print(f"[视觉导演] {plan.orchestration_mode}：{len(shots)} 段，" +
          " / ".join(f"{s['duration']}s" for s in shots))
    return shots


def step_videos(shots: list[dict], workdir: Path, plan: ExecutionPlan,
                video: VideoCapabilities) -> list[dict]:
    def run_one(item):
        idx, shot = item
        repair_instruction = ""
        for attempt in range(plan.max_shot_repairs + 1):
            suffix = "" if attempt == 0 else f"_repair{attempt}"
            basename = f"shot_{idx:02d}{suffix}"
            prompt = shot["prompt"] + repair_instruction
            reference_images = shot.get("reference_images")
            signature = clients.video_request_signature(
                prompt, shot["duration"], plan.resolution, video, reference_images=reference_images
            )
            state_path = workdir / f"{basename}_task.json"
            reject_legacy_task(state_path)
            existing = read_task_id(state_path, signature)
            target = workdir / f"{basename}.mp4"
            reused = bool(existing and qa.valid_video(target))
            if reused:
                result = {"task_id": existing, "file": str(target), "usage": None, "model": video.model}
            else:
                result = clients.generate_shot(
                    prompt, shot["duration"], workdir, basename, existing_task_id=existing,
                    reference_images=reference_images, capabilities=video, resolution=plan.resolution,
                    task_state_path=state_path, signature=signature,
                )
            if plan.visual_qa:
                qa_path = workdir / f"{basename}_qa.json"
                if reused and qa_path.is_file():
                    review = json.loads(qa_path.read_text(encoding="utf-8"))
                    valid_review = (
                        review.get("schema_version") == "mv-visual-qa/v2"
                        and review.get("signature") == signature
                        and review.get("qa_prompt_version") == qa.QA_PROMPT_VERSION
                        and review.get("qa_model") == config.TEXT_MODEL
                        and (review.get("vlm_status") in {"ok", "ok_retry"}
                             or (review.get("manual_review") or {}).get("result") == "pass")
                        and review.get("video_sha256") == file_sha256(target)
                    )
                    if not valid_review:
                        review = qa.review_shot(target, shot, workdir, signature)
                else:
                    review = qa.review_shot(target, shot, workdir, signature)
            else:
                review = {"schema_version": "mv-visual-qa/v2", "signature": signature,
                          "pass": True, "retryable": False, "needs_human_review": True,
                          "skipped": True, "defects": [], "warnings": ["当前生产档位未启用视觉 QA"]}
                atomic_write_json(workdir / f"{basename}_qa.json", review)
            result["qa"] = review
            print(f"[视频] 镜头 {idx} 第 {attempt + 1} 版：{Path(result['file']).name}，"
                  f"质检通过={review['pass']}")
            if review["pass"] or not review.get("retryable") or attempt == plan.max_shot_repairs:
                return {"shot": shot, **result}
            instructions = [
                str(defect.get("repair_instruction") or defect.get("detail") or "")
                for defect in review.get("defects", []) if isinstance(defect, dict)
            ]
            repair_instruction = "\n上一版视觉质检发现以下问题，新版必须逐项避免：" + "；".join(instructions)
        raise AssertionError("不可达")

    with ThreadPoolExecutor(max_workers=plan.max_video_workers) as pool:
        return list(pool.map(run_one, enumerate(shots, start=1)))


def assemble(video_files: list[str], audio_file: str, output: Path, crossfade: float = 0.0,
             resolution: str = "1080P") -> Path:
    """统一分辨率/24fps 拼接并贴歌曲音轨；总长偏差 >0.5s 时微变速对齐。"""
    dimensions = {"480P": (854, 480), "720P": (1280, 720), "1080P": (1920, 1080)}
    if resolution not in dimensions:
        raise ValueError(f"未定义输出画布：{resolution}")
    width, height = dimensions[resolution]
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
        labels.append(f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                      f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps=24,setsar=1[v{idx}]")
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
    effective_video_dur = video_dur - (crossfade * (len(video_files) - 1) if crossfade > 0 else 0)
    speed = audio_dur / effective_video_dur if abs(effective_video_dur - audio_dur) > 0.5 else 1.0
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
    parser = argparse.ArgumentParser(description="能力自适应 Music MV demo")
    parser.add_argument("--theme", required=True, help="歌曲主题 / 故事大意")
    parser.add_argument("--name", required=True, help="产物子目录名 output/<name>")
    parser.add_argument("--stop-after", choices=["song", "director", "all"], default="all")
    parser.add_argument("--profile", choices=["draft", "balanced", "quality"], default="quality")
    parser.add_argument("--video-model", default=config.VIDEO_MODEL)
    parser.add_argument("--music-model", default=config.MUSIC_MODEL)
    parser.add_argument("--capabilities-file", type=Path, help="新模型能力档案 JSON")
    parser.add_argument("--no-visual-qa", action="store_true", help="只跳过 VLM 评审，产物标记需人工复核")
    args = parser.parse_args()
    try:
        video, music = resolve_capabilities(args.video_model, args.music_model, args.capabilities_file)
        profile = get_profile(args.profile, visual_qa=False if args.no_visual_qa else None)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        raise SystemExit(str(exc)) from exc

    workdir = config.OUT_DIR / args.name
    workdir.mkdir(parents=True, exist_ok=True)
    ledger = RunLedger(workdir)

    def measured(name, fn):
        with ledger.stage(name):
            return fn()

    lyrics_data = measured("creative_music", lambda: step_write_lyrics(args.theme, workdir, music))
    if args.stop_after == "song":
        measured("music", lambda: step_song(lyrics_data, workdir, music, profile))
        return

    with ThreadPoolExecutor(max_workers=2) as pool:
        song_future = pool.submit(measured, "music", lambda: step_song(lyrics_data, workdir, music, profile))
        bible_future = pool.submit(
            measured, "visual_preproduction", lambda: step_visual_bible(args.theme, lyrics_data, workdir)
        )
        song_meta = song_future.result()
        visual_bible = bible_future.result()

    audio_path = _artifact_path(workdir, song_meta["files"][".wav"])
    duration = qa.media_duration(audio_path)
    try:
        plan = compile_execution_plan(duration, song_meta.get("timed_lyrics"), video, music, profile)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    atomic_write_json(workdir / "execution_plan.json", plan.to_dict())
    shots = measured("timed_storyboard", lambda: step_director(song_meta, lyrics_data, visual_bible, plan, workdir))
    if args.stop_after == "director":
        return

    videos = measured("video_generation_and_qa", lambda: step_videos(shots, workdir, plan, video))
    final = measured("assembly", lambda: assemble(
        [v["file"] for v in videos], str(audio_path), workdir / "final.mp4",
        resolution=plan.resolution,
    ))
    visual_reports = [{"video": Path(v["file"]).name, **v["qa"]} for v in videos]
    assessment = qa.final_assessment(final, duration, plan.resolution, visual_reports, plan.visual_qa)
    atomic_write_json(workdir / "report.json", {
        "schema_version": "mv-report/v2",
        "theme": args.theme,
        "title": lyrics_data["title"],
        "asr": {k: song_meta["asr_report"][k] for k in (
            "pass", "avg_ratio", "lines_ge_090", "lines_total", "structure_issues"
        )},
        "execution_plan": plan.to_dict(),
        "shots": shots,
        "visual_qa": visual_reports,
        "overall_pass": assessment["overall_pass"],
        "status": assessment["status"],
        "needs_human_review": assessment["needs_human_review"],
        "final": final.name,
        "final_qa": assessment,
        "timings": ledger.data["stages"],
    })
    if assessment["overall_pass"]:
        print(f"完成并通过质检：{final}")
    else:
        print(f"成片已输出但未通过全部质检，需要人工复核：{final}")


if __name__ == "__main__":
    main()
