"""旧照片开场 CLI 的兼容壳；实际执行统一走 mv_agent Recipe 引擎。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import config
import qa
from capabilities import get_profile, resolve_capabilities
from mv_agent import run_recipe
from recipe import SCHEMA_VERSION
from runtime import atomic_write_json, file_sha256


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--clean-master", type=Path, required=True)
    parser.add_argument("--image-a", type=Path, required=True)
    parser.add_argument("--image-b", type=Path, required=True)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--duration", type=float, default=6.0)
    args = parser.parse_args()
    if not 2.0 <= args.duration <= 10.0:
        raise SystemExit("开场时长须在 2-10 秒之间")

    source_dir = args.source_dir.resolve()
    source_clean = args.clean_master.resolve()
    images = [args.image_a.resolve(), args.image_b.resolve()]
    if not source_clean.is_file() or not all(path.is_file() for path in images):
        raise SystemExit("缺少照片或源干净母版")
    audio = source_dir / "song_v1.mp3"
    audio_sha256 = file_sha256(audio)
    try:
        source_assembly = json.loads((source_clean.parent / "assembly_report.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit("源干净母版缺少可验证的拼接血缘") from exc
    if (source_assembly.get("output_sha256") != file_sha256(source_clean)
            or source_assembly.get("audio_sha256") != audio_sha256):
        raise SystemExit("源干净母版或歌曲与源拼接报告不一致")

    fade = 0.5
    image_duration = (args.duration + fade) / 2
    recipe = {
        "schema_version": SCHEMA_VERSION,
        "segments": [
            {"id": "opening_image_1", "type": "image_motion", "asset": "image_1",
             "duration": image_duration, "effect": {"zoom_max": 1.025}},
            {"id": "opening_image_2", "type": "image_motion", "asset": "image_2",
             "duration": image_duration, "effect": {"zoom_max": 1.025}},
            {"id": "existing_main", "type": "video_clip", "asset": "main_video",
             "source_start": args.duration, "duration": round(qa.media_duration(audio)) - args.duration},
        ],
        "transitions": [{"type": "fade", "duration": fade}, {"type": "cut", "duration": 0}],
        "postprocess": {"lyrics": True, "opening_card_align": "left"},
    }
    assets = {
        "image_1": {"id": "image_1", "type": "image", "path": images[0], "sha256": file_sha256(images[0])},
        "image_2": {"id": "image_2", "type": "image", "path": images[1], "sha256": file_sha256(images[1])},
        "main_video": {"id": "main_video", "type": "video", "path": source_clean, "sha256": file_sha256(source_clean)},
    }
    video, music = resolve_capabilities(config.VIDEO_MODEL, config.MUSIC_MODEL)
    delivery = run_recipe(
        recipe, assets, args.run_dir, source_dir, args.producer, video, music, get_profile("quality"),
    )
    opening_report = {
        "schema_version": "mv-photo-opening/v1", "status": delivery["status"],
        "created_at": delivery["run_id"], "images": ["opening_01", "opening_02"],
        "duration": args.duration, "motion": "Recipe image_motion + fade + cut",
        "source_clean_sha256": file_sha256(source_clean),
        "output_sha256": delivery["assembly"]["output_sha256"],
        "needs_human_review": delivery["needs_human_review"],
    }
    run_dir = args.run_dir.resolve()
    atomic_write_json(run_dir / "opening_report.json", opening_report)
    delivery["opening"] = opening_report
    atomic_write_json(run_dir / "delivery_report.json", delivery)
    print(f"开场 Recipe 已执行，待人工复核：{run_dir / 'final_credited.mp4'}")


if __name__ == "__main__":
    main()
