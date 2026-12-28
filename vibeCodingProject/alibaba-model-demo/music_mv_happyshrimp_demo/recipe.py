"""通用 MV Recipe 协议：场景只写数据，算子与执行引擎不为主题改代码。"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from capabilities import VideoCapabilities
from runtime import file_sha256

SCHEMA_VERSION = "mv-recipe/v1"
OPERATORS = {"generated_video", "image_motion", "video_clip"}


def validate_recipe(recipe: dict, song_duration: float, video: VideoCapabilities,
                    resolution: str) -> dict:
    if not isinstance(recipe, dict) or recipe.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"Recipe 需要 schema_version={SCHEMA_VERSION}")
    result = copy.deepcopy(recipe)
    segments = result.get("segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError("Recipe segments 必须是非空数组")
    transition = result.get("transition") or {"type": "cut", "duration": 0}
    if transition.get("type") not in {"cut", "fade"}:
        raise ValueError("转场只支持 cut 或 fade")

    ids = set()
    total = 0.0
    for index, segment in enumerate(segments, start=1):
        if not isinstance(segment, dict):
            raise ValueError(f"第 {index} 段不是对象")
        operator = segment.get("type")
        if operator not in OPERATORS:
            raise ValueError(f"第 {index} 段使用未声明算子：{operator}")
        segment_id = str(segment.get("id") or f"segment_{index:02d}")
        if segment_id in ids or not segment_id.replace("_", "").replace("-", "").isalnum():
            raise ValueError(f"段落 ID 重复或无效：{segment_id}")
        ids.add(segment_id)
        segment["id"] = segment_id
        try:
            duration = float(segment["duration"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{segment_id} 缺少有效 duration") from exc
        if not math.isfinite(duration) or duration <= 0:
            raise ValueError(f"{segment_id} 时长无效")
        if operator == "generated_video":
            if not str(segment.get("prompt") or "").strip():
                raise ValueError(f"{segment_id} 缺少视频 prompt")
            references = segment.get("reference_assets") or []
            if not isinstance(references, list) or any(not isinstance(item, str) or not item for item in references):
                raise ValueError(f"{segment_id} reference_assets 必须是逻辑素材 ID 数组")
            people = segment.get("expected_people")
            if people is not None:
                if not isinstance(people, dict) or type(people.get("total")) is not int or people["total"] <= 0:
                    raise ValueError(f"{segment_id} expected_people.total 必须是正整数")
                male, female = people.get("male", 0), people.get("female", 0)
                if type(male) is not int or type(female) is not int or male < 0 or female < 0:
                    raise ValueError(f"{segment_id} 男女数量必须是非负整数")
                if male + female != people["total"]:
                    raise ValueError(f"{segment_id} 男女数量之和必须等于 total")
            if not duration.is_integer() or not video.min_shot_seconds <= duration <= video.max_shot_seconds:
                raise ValueError(f"{segment_id} 超出模型 {video.min_shot_seconds}-{video.max_shot_seconds}s 能力")
            if segment.get("resolution", resolution) != resolution:
                raise ValueError(f"{segment_id} 分辨率与生产档位不一致")
            segment["resolution"] = resolution
        else:
            if not str(segment.get("asset") or "").strip():
                raise ValueError(f"{segment_id} 缺少逻辑素材 ID")
            if operator == "video_clip":
                start = float(segment.get("source_start", 0))
                if not math.isfinite(start) or start < 0:
                    raise ValueError(f"{segment_id} source_start 无效")
                segment["source_start"] = start
            else:
                effect = segment.get("effect") or {}
                zoom = float(effect.get("zoom_max", 1.025))
                if not 1.0 <= zoom <= 1.1:
                    raise ValueError(f"{segment_id} zoom_max 必须在 1.0-1.1 之间")
                segment["effect"] = {"zoom_max": zoom}
        total += duration
        segment["duration"] = int(duration) if duration.is_integer() else duration
    raw_boundaries = result.pop("transitions", None)
    if raw_boundaries is None:
        raw_boundaries = [transition] * (len(segments) - 1)
    if len(raw_boundaries) != len(segments) - 1:
        raise ValueError("transitions 数量必须等于段数减一")
    boundaries = []
    for idx, boundary in enumerate(raw_boundaries):
        if boundary.get("type") not in {"cut", "fade"}:
            raise ValueError("转场只支持 cut 或 fade")
        fade = float(boundary.get("duration", 0)) if boundary["type"] == "fade" else 0.0
        if not math.isfinite(fade) or not 0 <= fade <= 2:
            raise ValueError("fade 时长必须在 0-2 秒之间")
        if fade > segments[idx]["duration"] or fade > segments[idx + 1]["duration"]:
            raise ValueError("fade 不能超过相邻镜头各自的时长")
        boundaries.append({"type": boundary["type"] if fade else "cut", "duration": fade})
    result["transitions"] = boundaries
    result.pop("transition", None)
    effective = total - sum(row["duration"] for row in boundaries)
    if abs(effective - round(song_duration)) > 0.75:
        raise ValueError(f"Recipe 成片时长 {effective:.2f}s 与歌曲取整时长 {round(song_duration)}s 不一致")
    post = result.get("postprocess") or {}
    if post.get("opening_card_align", "center") not in {"center", "left"}:
        raise ValueError("opening_card_align 只支持 center 或 left")
    result["postprocess"] = {
        "lyrics": bool(post.get("lyrics", True)),
        "opening_card_align": post.get("opening_card_align", "center"),
    }
    if not result["postprocess"]["lyrics"]:
        raise ValueError("当前交付必须启用逐句歌词")
    return result


def load_assets(path: Path) -> dict[str, dict]:
    """素材路径只用于执行；持久化报告只保留逻辑 ID、类型和哈希。"""
    payload = json.loads(path.read_text(encoding="utf-8"))
    declarations = payload.get("assets", payload)
    if not isinstance(declarations, dict):
        raise ValueError("素材声明必须是对象；无素材时可使用空对象")
    assets = {}
    for asset_id, value in declarations.items():
        if isinstance(value, str):
            value = {"path": value}
        if not isinstance(value, dict) or not value.get("path"):
            raise ValueError(f"素材 {asset_id} 缺少 path")
        source = Path(value["path"])
        source = source if source.is_absolute() else path.parent / source
        source = source.resolve()
        if not source.is_file():
            raise FileNotFoundError(f"素材不存在：{asset_id}")
        kind = value.get("type") or ("image" if source.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} else "video")
        if kind not in {"image", "video"}:
            raise ValueError(f"素材 {asset_id} 类型无效：{kind}")
        assets[asset_id] = {"id": asset_id, "type": kind, "path": source, "sha256": file_sha256(source)}
    return assets


def public_asset_manifest(assets: dict[str, dict]) -> list[dict]:
    return [
        {"id": asset_id, "type": item["type"], "sha256": item["sha256"]}
        for asset_id, item in sorted(assets.items())
    ]
