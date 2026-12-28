"""通用 MV Recipe Agent：LLM 只产出 Recipe，确定性引擎执行三类算子与交付。"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageOps

import clients
import config
import pipeline
import postprocess
import qa
from capabilities import MusicCapabilities, ProductionProfile, VideoCapabilities, get_profile, resolve_capabilities
from mv_from_song import asr_lineage_status, write_assembly_report
from recipe import load_assets, public_asset_manifest, validate_recipe
from runtime import RunLedger, atomic_write_json, file_sha256, stable_hash

FPS = 24
DIMENSIONS = {"480P": (854, 480), "720P": (1280, 720), "1080P": (1920, 1080)}


def render_image_motion(image: Path, output: Path, duration: float, resolution: str,
                        effect: dict | None = None) -> None:
    width, height = DIMENSIONS[resolution]
    frames = max(1, round(duration * FPS))
    zoom_max = float((effect or {}).get("zoom_max", 1.025))
    increment = (zoom_max - 1.0) / frames
    filters = (
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},gblur=sigma=32,eq=brightness=0.04:saturation=1.12[bg];"
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2[base];"
        f"[base]zoompan=z='min(zoom+{increment:.8f},{zoom_max:.4f})':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:"
        f"s={width}x{height}:fps={FPS},trim=duration={duration:.3f},"
        "setpts=PTS-STARTPTS,format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(image),
        "-filter_complex", filters, "-map", "[v]", "-t", f"{duration:.3f}",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", str(output),
    ], check=True)


def trim_video(source: Path, output: Path, start: float, duration: float, resolution: str) -> None:
    width, height = DIMENSIONS[resolution]
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.3f}", "-i", str(source),
        "-t", f"{duration:.3f}", "-vf",
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={FPS},setsar=1,format=yuv420p",
        "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", str(output),
    ], check=True)


def transition_chunks(transitions: list[dict], durations: list[float]) -> tuple[list[list[int]], list[float]]:
    """连续 cut 段先 concat；返回 chunk 内索引及 chunk 间真实 fade。"""
    chunks, current, fades = [], [0], []
    for idx, boundary in enumerate(transitions, start=1):
        if boundary["type"] == "cut":
            current.append(idx)
        else:
            chunks.append(current)
            current = [idx]
            fades.append(float(boundary["duration"]))
    chunks.append(current)
    return chunks, fades


def assemble_segments(segment_paths: list[Path], audio: Path, output: Path,
                      transitions: list[dict], resolution: str, durations: list[float]) -> None:
    width, height = DIMENSIONS[resolution]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for path in segment_paths:
        cmd += ["-i", str(path)]
    cmd += ["-i", str(audio)]
    filters = []
    for idx in range(len(segment_paths)):
        filters.append(
            f"[{idx}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,fps={FPS},settb=AVTB,setsar=1,"
            f"setpts=PTS-STARTPTS[v{idx}]"
        )
    chunks, fades = transition_chunks(transitions, durations)
    chunk_labels = []
    for chunk_idx, indices in enumerate(chunks):
        if len(indices) == 1:
            chunk_labels.append(f"[v{indices[0]}]")
        else:
            label = f"[chunk{chunk_idx}]"
            filters.append("".join(f"[v{idx}]" for idx in indices) +
                           f"concat=n={len(indices)}:v=1:a=0{label}")
            chunk_labels.append(label)
    current = chunk_labels[0]
    accumulated = sum(durations[idx] for idx in chunks[0])
    for chunk_idx, fade in enumerate(fades, start=1):
        target = f"[xfade{chunk_idx}]"
        offset = accumulated - fade
        filters.append(
            f"{current}{chunk_labels[chunk_idx]}xfade=transition=fade:duration={fade:.3f}:"
            f"offset={offset:.3f}{target}"
        )
        current = target
        accumulated += sum(durations[idx] for idx in chunks[chunk_idx]) - fade
    filters.append(f"{current}format=yuv420p[v]")
    cmd += [
        "-filter_complex", ";".join(filters), "-map", "[v]", "-map", f"{len(segment_paths)}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-shortest", str(output),
    ]
    subprocess.run(cmd, check=True)


def plan_recipe(request: str, assets: dict[str, dict], song_meta: dict, lyrics: dict,
                duration: float, video: VideoCapabilities, profile: ProductionProfile) -> dict:
    asset_view = []
    for item in public_asset_manifest(assets):
        row = {"id": item["id"], "type": item["type"]}
        if item["type"] == "video":
            row["duration"] = round(qa.media_duration(assets[item["id"]]["path"]), 3)
        asset_view.append(row)
    system = (
        "你是通用 MV 导演。只输出 mv-recipe/v1 JSON，不输出代码或解释。"
        "可用算子只有 generated_video（文生视频，必须有prompt和整数duration，可选reference_assets锁定人物）、"
        "image_motion（已有照片轻微推近，必须有asset）、video_clip（既有视频裁剪，必须有asset和source_start）。"
        "每个拼接点可用 cut 或 fade；有效总时长=sum(duration)-所有fade之和，必须接近歌曲取整秒数。"
        "只能使用用户提供的逻辑素材ID，缺画面才使用generated_video，不得发明素材或文件路径。"
        "根据歌词时间安排画面，优先利用长视频模型能力，避免无意义碎切。"
        "JSON结构：{schema_version:'mv-recipe/v1',segments:[...],"
        "transitions:[{type:'cut'|'fade',duration:数字}]（数量等于段数减一），"
        "postprocess:{lyrics:true,opening_card_align:'center'|'left'}}。"
    )
    user = json.dumps({
        "request": request,
        "song": {"title": lyrics["title"], "duration": duration, "lyrics": lyrics["lyrics"],
                 "timed_lyrics": song_meta.get("timed_lyrics")},
        "assets": asset_view,
        "video_capabilities": {"min": video.min_shot_seconds, "max": video.max_shot_seconds,
                               "preferred": video.preferred_shot_seconds,
                               "native_multi_shot": video.native_multi_shot},
        "resolution": profile.resolution,
    }, ensure_ascii=False)
    return clients.parse_json_block(clients.chat_text(system, user, max_tokens=8000))


def _image_data_uri(path: Path) -> str:
    if path.suffix.lower() in {".jpg", ".jpeg"}:
        raw = path.read_bytes()
    else:
        image = ImageOps.exif_transpose(Image.open(path))
        if image.mode in {"RGBA", "LA"}:
            background = Image.new("RGB", image.size, "white")
            background.paste(image, mask=image.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=92)
        raw = buffer.getvalue()
    return f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}"


def run_recipe(recipe: dict, assets: dict[str, dict], run_dir: Path, source_dir: Path,
               producer: str, video: VideoCapabilities, music: MusicCapabilities,
               profile: ProductionProfile) -> dict:
    run_dir, source_dir = run_dir.resolve(), source_dir.resolve()
    audio_path = source_dir / "song_v1.mp3"
    lyrics = json.loads((source_dir / "lyrics.json").read_text(encoding="utf-8"))
    song_meta = json.loads((source_dir / "song_v1_meta.json").read_text(encoding="utf-8"))
    asr_path = run_dir / "asr_verify_v1.json"
    if not asr_path.is_file():
        asr_path = source_dir / "asr_verify_v1.json"
    asr = json.loads(asr_path.read_text(encoding="utf-8"))
    if not asr.get("pass"):
        raise ValueError("歌曲 ASR 未通过")
    duration = qa.media_duration(audio_path)
    audio_sha256 = file_sha256(audio_path)
    recipe = validate_recipe(recipe, duration, video, profile.resolution)
    generated = [row for row in recipe["segments"] if row["type"] == "generated_video"]
    missing, mismatched = asr_lineage_status(asr, lyrics["lyrics"], song_meta.get("timed_lyrics") or [], audio_sha256)
    if mismatched or (missing and generated):
        raise ValueError(f"ASR 血缘不满足生成要求：{mismatched or missing}")
    run_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now(timezone.utc).isoformat()
    ledger = RunLedger(run_dir, run_id=run_id, mode="recipe_agent")
    delivery_path = run_dir / "delivery_report.json"
    producer = postprocess.normalize_producer_credit(producer)
    running = {
        "schema_version": "mv-delivery/v2", "run_id": run_id, "status": "running",
        "title": lyrics["title"], "producer": producer, "overall_pass": False,
        "needs_human_review": True, "song_sha256": audio_sha256,
        "recipe_sha256": stable_hash(recipe),
    }
    lock_path = run_dir / "production.lock"
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise RuntimeError("该目录已有 MV Agent 任务在运行") from exc
    os.write(fd, str(os.getpid()).encode("ascii"))
    atomic_write_json(delivery_path, running)
    temp_paths = []
    try:
        atomic_write_json(run_dir / "agent_recipe.json", recipe)
        asset_manifest = public_asset_manifest(assets)
        atomic_write_json(run_dir / "asset_manifest.json", asset_manifest)
        segment_paths = [None] * len(recipe["segments"])
        segment_manifest = []
        local_pending = []
        generated_jobs = []
        for idx, segment in enumerate(recipe["segments"]):
            operator = segment["type"]
            if operator == "generated_video":
                generated_jobs.append((idx, segment))
                continue
            asset = assets.get(segment["asset"])
            if not asset:
                raise ValueError(f"未声明素材：{segment['asset']}")
            expected_type = "image" if operator == "image_motion" else "video"
            if asset["type"] != expected_type:
                raise ValueError(f"素材 {segment['asset']} 类型与算子不匹配")
            target = run_dir / f"segment_{idx + 1:02d}.mp4"
            temp = run_dir / f"segment_{idx + 1:02d}.tmp.mp4"
            temp_paths.append(temp)
            if operator == "image_motion":
                render_image_motion(asset["path"], temp, segment["duration"], profile.resolution, segment.get("effect"))
            else:
                source_duration = qa.media_duration(asset["path"])
                if segment["source_start"] + segment["duration"] > source_duration + 0.75:
                    raise ValueError(f"素材 {segment['asset']} 不足以裁剪 {segment['id']}")
                trim_video(asset["path"], temp, segment["source_start"], segment["duration"], profile.resolution)
            os.replace(temp, target)
            segment_paths[idx] = target
            local_pending.append(segment["id"])

        reports = []
        if generated_jobs:
            shots = []
            for _, segment in generated_jobs:
                reference_images = []
                for asset_id in segment.get("reference_assets") or []:
                    asset = assets.get(asset_id)
                    if not asset or asset["type"] != "image":
                        raise ValueError(f"人物参考素材 {asset_id} 不存在或不是图片")
                    reference_images.append(_image_data_uri(asset["path"]))
                shots.append({
                    "name": segment["id"], "prompt": segment["prompt"], "duration": segment["duration"],
                    "resolution": profile.resolution, "start_sec": 0, "end_sec": segment["duration"],
                    "landmark_en": segment.get("landmark_en", ""), "reference_images": reference_images,
                    "expected_people": segment.get("expected_people"),
                })
            video_plan = SimpleNamespace(
                max_shot_repairs=profile.max_shot_repairs, resolution=profile.resolution,
                visual_qa=profile.visual_qa, max_video_workers=profile.max_video_workers,
            )
            results = pipeline.step_videos(shots, run_dir, video_plan, video)
            for (idx, _), result in zip(generated_jobs, results):
                segment_paths[idx] = Path(result["file"])
                reports.append({"video": Path(result["file"]).name, **result["qa"]})

        for idx, path in enumerate(segment_paths):
            segment = recipe["segments"][idx]
            segment_manifest.append({
                "id": segment["id"], "type": segment["type"], "file": path.name,
                "asset": segment.get("asset"), "sha256": file_sha256(path),
            })
        atomic_write_json(run_dir / "segment_manifest.json", segment_manifest)
        clean = run_dir / "final_clean.mp4"
        clean_tmp = run_dir / "final_clean.tmp.mp4"
        temp_paths.append(clean_tmp)
        with ledger.stage("assembly"):
            assemble_segments(segment_paths, audio_path, clean_tmp, recipe["transitions"],
                              profile.resolution, [row["duration"] for row in recipe["segments"]])
        os.replace(clean_tmp, clean)
        assembly = write_assembly_report(
            run_dir, [path.name for path in segment_paths], clean, audio_sha256,
        )
        assembly.update({
            "recipe_sha256": stable_hash(recipe), "assets": asset_manifest,
            "segments": segment_manifest, "transitions": recipe["transitions"],
        })
        atomic_write_json(run_dir / "assembly_report.json", assembly)
        with ledger.stage("postprocess"):
            post = postprocess.burn_lyrics_and_credit(
                clean, run_dir / "final_credited.mp4", song_meta, lyrics["title"], producer,
                duration, opening_card_align=recipe["postprocess"]["opening_card_align"],
            )
        final_path = run_dir / "final_credited.mp4"
        review_seed = reports or [{"pass": True, "needs_human_review": False, "skipped": "local_only_pending"}]
        assessment = qa.final_assessment(final_path, duration, profile.resolution, review_seed, True)
        post_ok = (
            post.get("status") == "succeeded" and post.get("lyric_count", 0) > 0
            and post.get("audio_streams", 0) >= 1 and bool(post.get("visibility_checks"))
            and post.get("input_sha256") == file_sha256(clean)
            and post.get("output_sha256") == file_sha256(final_path)
        )
        technical_pass = assessment["overall_pass"] and post_ok
        overall = technical_pass and not local_pending
        delivery = {
            **running, "status": "succeeded" if overall else "needs_human_review",
            "overall_pass": overall, "needs_human_review": not overall,
            "technical_pass": technical_pass, "local_review_pending": local_pending,
            "clean_master": clean.name, "final": final_path.name,
            "recipe": recipe, "assembly": assembly, "visual_qa": reports,
            "final_qa": assessment, "postprocess": post, "timings": ledger.data["stages"],
        }
        atomic_write_json(run_dir / "timings.json", ledger.data)
        atomic_write_json(delivery_path, delivery)
        print(f"MV：{final_path}；状态={delivery['status']}；待人工复核={local_pending}")
        return delivery
    except BaseException as exc:
        for path in temp_paths:
            path.unlink(missing_ok=True)
        atomic_write_json(delivery_path, {**running, "status": "failed", "error_type": type(exc).__name__})
        raise
    finally:
        os.close(fd)
        lock_path.unlink(missing_ok=True)


def approve_local_segments(run_dir: Path, reviewer: str, notes: str,
                           expected_run_id: str | None = None) -> dict:
    run_dir = run_dir.resolve()
    path = run_dir / "delivery_report.json"
    delivery = json.loads(path.read_text(encoding="utf-8"))
    if delivery.get("status") != "needs_human_review":
        raise ValueError("只有 needs_human_review 的当前轮次可以批准")
    if expected_run_id and delivery.get("run_id") != expected_run_id:
        raise ValueError("run_id 与批准目标不一致")
    pending = delivery.get("local_review_pending") or []
    if not pending or not delivery.get("technical_pass"):
        raise ValueError("当前没有可批准的本地段或技术验收未通过")
    assembly = delivery.get("assembly") or {}
    recipe = delivery.get("recipe") or {}
    if (not delivery.get("run_id") or not delivery.get("recipe_sha256")
            or stable_hash(recipe) != delivery["recipe_sha256"]
            or assembly.get("recipe_sha256") != delivery["recipe_sha256"]):
        raise ValueError("Recipe 与当前轮次血缘不一致")
    clean = run_dir / delivery["clean_master"]
    final = run_dir / delivery["final"]
    post = delivery["postprocess"]
    if assembly.get("output_sha256") != file_sha256(clean) or post.get("input_sha256") != file_sha256(clean):
        raise ValueError("干净母版已变化，不能批准本地段")
    if post.get("output_sha256") != file_sha256(final):
        raise ValueError("最终成片已变化，不能批准本地段")
    delivery["local_reviews"] = [{
        "segment": segment, "result": "pass", "reviewer": reviewer, "notes": notes,
    } for segment in pending]
    delivery["local_review_pending"] = []
    delivery["overall_pass"] = True
    delivery["status"] = "succeeded"
    delivery["needs_human_review"] = False
    opening_path = run_dir / "opening_report.json"
    if opening_path.is_file():
        opening = json.loads(opening_path.read_text(encoding="utf-8"))
        opening["status"] = "succeeded"
        opening["needs_human_review"] = False
        opening["manual_review"] = {"result": "pass", "reviewer": reviewer, "notes": notes}
        atomic_write_json(opening_path, opening)
        delivery["opening"] = opening
    atomic_write_json(path, delivery)
    return delivery


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path)
    parser.add_argument("--assets", type=Path)
    parser.add_argument("--approve-local", action="store_true", help="人工复核本地算子后完成交付")
    parser.add_argument("--reviewer", default="人工复核")
    parser.add_argument("--review-notes", default="本地素材、构图、转场与字幕已复核")
    parser.add_argument("--run-id", help="可选：明确要批准的当前 run_id")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--request", help="自然语言需求，由 LLM 生成 Recipe")
    source.add_argument("--recipe", type=Path, help="人工确认或修改后的 Recipe JSON")
    parser.add_argument("--producer")
    parser.add_argument("--profile", choices=["draft", "balanced", "quality"], default="quality")
    parser.add_argument("--capabilities-file", type=Path)
    parser.add_argument("--stop-after", choices=["plan", "all"], default="all")
    args = parser.parse_args()
    if args.approve_local:
        delivery = approve_local_segments(args.run_dir, args.reviewer, args.review_notes, args.run_id)
        print(f"本地段复核完成：状态={delivery['status']}")
        return
    if not args.source_dir or not args.assets or not args.producer or not (args.request or args.recipe):
        parser.error("生产 Recipe 需要 --source-dir、--assets、--producer，以及 --request 或 --recipe")
    assets = load_assets(args.assets.resolve())
    video, music = resolve_capabilities(config.VIDEO_MODEL, config.MUSIC_MODEL, args.capabilities_file)
    profile = get_profile(args.profile)
    source_dir = args.source_dir.resolve()
    duration = qa.media_duration(source_dir / "song_v1.mp3")
    lyrics = json.loads((source_dir / "lyrics.json").read_text(encoding="utf-8"))
    song_meta = json.loads((source_dir / "song_v1_meta.json").read_text(encoding="utf-8"))
    raw = (json.loads(args.recipe.read_text(encoding="utf-8")) if args.recipe else
           plan_recipe(args.request, assets, song_meta, lyrics, duration, video, profile))
    recipe = validate_recipe(raw, duration, video, profile.resolution)
    if args.stop_after == "plan":
        args.run_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_json(args.run_dir / "agent_recipe.json", recipe)
        atomic_write_json(args.run_dir / "agent_plan_report.json", {
            "schema_version": "mv-agent-plan/v1", "status": "plan_ready",
            "recipe_sha256": stable_hash(recipe), "paid_video_generation": False,
        })
        print(f"Recipe 已就绪：{args.run_dir / 'agent_recipe.json'}")
        return
    run_recipe(recipe, assets, args.run_dir, source_dir, args.producer, video, music, profile)


if __name__ == "__main__":
    main()
