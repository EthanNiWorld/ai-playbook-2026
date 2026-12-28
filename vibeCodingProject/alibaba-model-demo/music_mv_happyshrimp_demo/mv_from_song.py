"""从已验收歌曲生成 MV，不重新填词或出歌；歌词与制作人由后期精确叠加。"""
from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import config
import pipeline
import postprocess
import qa
from capabilities import get_profile, resolve_capabilities
from planner import compile_execution_plan, compile_manual_execution_plan
from runtime import RunLedger, atomic_write_json, file_sha256, stable_hash


def asr_lineage_status(asr: dict, lyrics_text: str, timed_lyrics: list[dict],
                       audio_sha256: str) -> tuple[list[str], list[str]]:
    expected = {
        "song_sha256": audio_sha256,
        "lyrics_sha256": stable_hash(lyrics_text),
        "timed_lyrics_sha256": stable_hash(timed_lyrics),
    }
    missing = [key for key in expected if not asr.get(key)]
    mismatched = [key for key, value in expected.items() if asr.get(key) and asr[key] != value]
    return missing, mismatched


def write_assembly_report(run_dir: Path, video_files: list[str], clean: Path,
                          audio_sha256: str, legacy_migration: bool = False) -> dict:
    report = {
        "schema_version": "mv-assembly/v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "audio_sha256": audio_sha256,
        "video_files": [{"file": Path(value).name, "sha256": file_sha256(run_dir / Path(value).name)} for value in video_files],
        "output": clean.name,
        "output_sha256": file_sha256(clean),
    }
    if legacy_migration:
        report["legacy_migration"] = True
        report["note"] = "仅绑定迁移时点的本地文件，不回填首轮生成耗时"
    atomic_write_json(run_dir / "assembly_report.json", report)
    return report


def validate_assembly_lineage(assembly: dict, reports: list[dict], run_dir: Path,
                              audio_sha256: str, clean: Path) -> None:
    if assembly.get("audio_sha256") != audio_sha256:
        raise ValueError("拼接报告与当前歌曲哈希不一致")
    if assembly.get("output") != clean.name or assembly.get("output_sha256") != file_sha256(clean):
        raise ValueError("干净母版与拼接报告不一致")
    report_by_video = {item.get("video"): item for item in reports}
    video_files = assembly.get("video_files") or []
    if not video_files:
        raise ValueError("拼接报告缺少输入镜头")
    for item in video_files:
        name = item.get("file")
        path = (run_dir / name).resolve()
        if run_dir not in path.parents or not path.is_file():
            raise ValueError(f"拼接镜头路径无效：{name}")
        if item.get("sha256") != file_sha256(path):
            raise ValueError(f"镜头已变化：{name}")
        if (report_by_video.get(name) or {}).get("video_sha256") != item.get("sha256"):
            raise ValueError(f"镜头与视觉 QA 血缘不一致：{name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="用已有 MP3 制作带歌词与署名的 MV")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path, help="已有歌曲与歌词目录，默认与 run-dir 相同")
    theme = parser.add_mutually_exclusive_group(required=True)
    theme.add_argument("--theme")
    theme.add_argument("--theme-file", type=Path)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--profile", choices=["draft", "balanced", "quality"], default="quality")
    parser.add_argument("--capabilities-file", type=Path)
    parser.add_argument("--shots-file", type=Path, help="人工确认后的分镜 JSON，绕过导演重写")
    parser.add_argument("--stop-after", choices=["director", "all"], default="all")
    parser.add_argument("--no-visual-qa", action="store_true")
    parser.add_argument("--postprocess-only", action="store_true", help="只重做歌词署名，禁止创建视频任务")
    parser.add_argument("--finalize-only", action="store_true", help="只刷新质检与交付状态，禁止创建视频任务")
    args = parser.parse_args()
    if args.postprocess_only and args.finalize_only:
        raise SystemExit("--postprocess-only 与 --finalize-only 不能同时使用")
    args.producer = postprocess.normalize_producer_credit(args.producer)

    run_dir = args.run_dir.resolve()
    source_dir = (args.source_dir or run_dir).resolve()
    theme_text = args.theme or args.theme_file.read_text(encoding="utf-8").strip()
    lyrics = json.loads((source_dir / "lyrics.json").read_text(encoding="utf-8"))
    song_meta = json.loads((source_dir / "song_v1_meta.json").read_text(encoding="utf-8"))
    asr = json.loads((source_dir / "asr_verify_v1.json").read_text(encoding="utf-8"))
    if not asr.get("pass"):
        raise SystemExit("歌曲 ASR 未通过，禁止进入付费视频阶段")
    timed_lyrics = song_meta.get("timed_lyrics") or []
    valid_lyrics = [row for row in timed_lyrics
                    if str(row.get("text") or "").strip() and not str(row.get("text")).startswith("[")]
    if not valid_lyrics:
        raise SystemExit("缺少有效逐句歌词时间戳，禁止进入付费视频阶段")
    for row in valid_lyrics:
        start, end = float(row["start_ms"]), float(row["end_ms"])
        if not math.isfinite(start) or not math.isfinite(end) or end <= start:
            raise SystemExit("歌词时间戳存在无效区间")
    audio_path = source_dir / "song_v1.mp3"
    if not audio_path.is_file():
        raise SystemExit("缺少 song_v1.mp3")
    audio_sha256 = file_sha256(audio_path)
    local_mode = args.postprocess_only or args.finalize_only
    missing_lineage, mismatched_lineage = asr_lineage_status(
        asr, lyrics["lyrics"], timed_lyrics, audio_sha256,
    )
    if mismatched_lineage or (missing_lineage and (not local_mode or len(missing_lineage) < 3)):
        raise SystemExit(f"ASR 与当前歌曲血缘不一致：{mismatched_lineage or missing_lineage}")
    if missing_lineage:
        print("[血缘提醒] 旧 ASR 缺少签名，仅允许整理已有本地成片，禁止新付费生成")

    video, music = resolve_capabilities(config.VIDEO_MODEL, config.MUSIC_MODEL, args.capabilities_file)
    profile = get_profile(args.profile, visual_qa=False if args.no_visual_qa else None)
    duration = qa.media_duration(audio_path)
    manual_shots = json.loads(args.shots_file.read_text(encoding="utf-8")) if args.shots_file else None
    if manual_shots is not None:
        plan = compile_manual_execution_plan(
            manual_shots, duration, timed_lyrics, video, music, profile,
        )
    else:
        plan = compile_execution_plan(duration, timed_lyrics, video, music, profile)
    for warning in plan.warnings:
        print(f"[分镜提醒] {warning}")
    run_id = datetime.now(timezone.utc).isoformat()
    mode = "postprocess_only" if args.postprocess_only else "finalize_only" if args.finalize_only else "generation_or_cache"
    ledger = RunLedger(run_dir, run_id=run_id, mode=mode)

    def measured(name, fn):
        with ledger.stage(name):
            return fn()

    delivery_path = run_dir / "delivery_report.json"
    try:
        previous_delivery = json.loads(delivery_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previous_delivery = {}
    running = {
        "schema_version": "mv-delivery/v2", "run_id": run_id, "status": "running",
        "title": lyrics["title"], "producer": args.producer,
        "overall_pass": False, "needs_human_review": True,
        "song_sha256": audio_sha256, "started_at": run_id,
    }

    def complete_delivery(clean: Path, post: dict, reports: list[dict], plan_data: dict,
                          assembly: dict) -> None:
        final_path = run_dir / "final_credited.mp4"
        validate_assembly_lineage(assembly, reports, run_dir, audio_sha256, clean)
        assessment = qa.final_assessment(
            final_path, duration, plan_data["resolution"], reports, plan_data["visual_qa"],
        )
        post_ok = (
            post.get("status") == "succeeded" and post.get("lyric_count", 0) > 0
            and post.get("audio_streams", 0) >= 1 and bool(post.get("visibility_checks"))
            and post.get("input") == clean.name and post.get("input_sha256") == file_sha256(clean)
            and post.get("output") == final_path.name
            and post.get("output_sha256") == file_sha256(final_path)
        )
        assessment["overall_pass"] = assessment["overall_pass"] and post_ok
        assessment["status"] = "succeeded" if assessment["overall_pass"] else "needs_human_review"
        assessment["needs_human_review"] = assessment["needs_human_review"] or not post_ok
        assessment["postprocess_status"] = post.get("status")
        atomic_write_json(run_dir / "timings.json", ledger.data)
        atomic_write_json(delivery_path, {
            **running,
            "status": assessment["status"],
            "overall_pass": assessment["overall_pass"],
            "needs_human_review": assessment["needs_human_review"],
            "clean_master": clean.name,
            "final": final_path.name,
            "execution_plan": plan_data,
            "assembly": assembly,
            "visual_qa": reports,
            "final_qa": assessment,
            "postprocess": post,
            "timings": ledger.data["stages"],
        })
        print(f"MV：{final_path}；状态={assessment['status']}")

    lock_path = run_dir / "production.lock"
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise SystemExit("该目录已有生产任务在运行，禁止并发重跑") from exc
    os.write(fd, str(os.getpid()).encode("ascii"))
    atomic_write_json(delivery_path, running)
    try:
        if args.postprocess_only or args.finalize_only:
            if not previous_delivery.get("execution_plan"):
                try:
                    previous_delivery["execution_plan"] = json.loads(
                        (run_dir / "execution_plan.json").read_text(encoding="utf-8")
                    )
                except (OSError, json.JSONDecodeError) as exc:
                    raise SystemExit("局部后期需要已有执行计划") from exc
            if previous_delivery.get("song_sha256") != audio_sha256:
                raise SystemExit("当前歌曲与既有交付音频哈希不一致，禁止局部放行")
            plan_data = previous_delivery["execution_plan"]
            if manual_shots is not None:
                candidate = plan.to_dict()
                keys = ("video_model", "music_model", "resolution", "visual_qa", "shot_windows")
                if any(json.dumps(candidate.get(key), sort_keys=True)
                       != json.dumps(plan_data.get(key), sort_keys=True) for key in keys):
                    raise SystemExit("局部模式不得改变既有成片的分镜计划")
            atomic_write_json(run_dir / "execution_plan.json", plan_data)
            assembly = json.loads((run_dir / "assembly_report.json").read_text(encoding="utf-8"))
            report_seeds = previous_delivery.get("visual_qa") or assembly.get("video_files") or []
            reports = []
            for item in report_seeds:
                video_name = item.get("video") or item.get("file")
                qa_path = run_dir / f"{Path(video_name).stem}_qa.json"
                if qa_path.is_file():
                    item = {"video": video_name, **json.loads(qa_path.read_text(encoding="utf-8"))}
                else:
                    item = {**item, "video": video_name}
                reports.append(item)
            if not reports:
                raise SystemExit("局部后期缺少既有视觉 QA 报告")
            clean = run_dir / previous_delivery.get("clean_master", "final_clean.mp4")
            if args.postprocess_only:
                post = measured("postprocess", lambda: postprocess.burn_lyrics_and_credit(
                    clean, run_dir / "final_credited.mp4", song_meta,
                    lyrics["title"], args.producer, duration,
                ))
            else:
                post = json.loads((run_dir / "postprocess_report.json").read_text(encoding="utf-8"))
            complete_delivery(clean, post, reports, plan_data, assembly)
            return

        atomic_write_json(run_dir / "execution_plan.json", plan.to_dict())
        if manual_shots is not None:
            shots = manual_shots
            for shot in shots:
                if not isinstance(shot, dict) or not str(shot.get("prompt") or "").strip():
                    raise SystemExit("人工分镜存在空 prompt")
                if shot.get("resolution") != plan.resolution:
                    raise SystemExit(f"人工分镜分辨率不一致：{shot.get('name')}")
            atomic_write_json(run_dir / "shots.json", shots)
        else:
            bible = measured("visual_preproduction",
                             lambda: pipeline.step_visual_bible(theme_text, lyrics, run_dir))
            shots = measured("timed_storyboard",
                             lambda: pipeline.step_director(song_meta, lyrics, bible, plan, run_dir))
        if args.stop_after == "director":
            atomic_write_json(delivery_path, {**running, "status": "director_ready",
                                              "execution_plan": plan.to_dict()})
            print(f"分镜已就绪：{run_dir / 'shots.json'}")
            return

        videos = measured("video_generation_and_qa",
                          lambda: pipeline.step_videos(shots, run_dir, plan, video))
        clean = measured("assembly", lambda: pipeline.assemble(
            [item["file"] for item in videos], str(audio_path), run_dir / "final_clean.mp4",
            resolution=plan.resolution,
        ))
        assembly = write_assembly_report(
            run_dir, [item["file"] for item in videos], clean, audio_sha256,
        )
        reports = [{"video": Path(item["file"]).name, **item["qa"]} for item in videos]
        post = measured("postprocess", lambda: postprocess.burn_lyrics_and_credit(
            clean, run_dir / "final_credited.mp4", song_meta, lyrics["title"], args.producer, duration
        ))
        complete_delivery(clean, post, reports, plan.to_dict(), assembly)
    except BaseException as exc:
        atomic_write_json(delivery_path, {
            **previous_delivery, **running, "status": "failed", "error_type": type(exc).__name__,
        })
        raise
    finally:
        os.close(fd)
        lock_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
