"""模型能力档案与生产档位：模型升级时改档案，不改流水线补偿逻辑。"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class VideoCapabilities:
    """描述已验证的可靠能力，而不是接口文档里的理论上限。"""

    model: str
    api_format: str = "happywan_async_v1"
    min_shot_seconds: int = 8
    max_shot_seconds: int = 45
    preferred_shot_seconds: int = 45
    native_multi_shot: bool = True
    supports_first_frame: bool = True
    supports_reference_image: bool = True
    supports_negative_prompt: bool = True
    supports_prompt_extend: bool = True
    supports_audio: bool = True
    supports_watermark: bool = True

    def __post_init__(self) -> None:
        if self.min_shot_seconds <= 0:
            raise ValueError("min_shot_seconds 必须为正数")
        if not self.min_shot_seconds <= self.preferred_shot_seconds <= self.max_shot_seconds:
            raise ValueError("镜头时长必须满足 min <= preferred <= max")


@dataclass(frozen=True)
class MusicCapabilities:
    model: str
    max_song_seconds: int = 90
    supported_section_tags: tuple[str, ...] = ("[Verse]", "[Chorus]", "[Outro]")
    supports_reference_audio: bool = True

    def __post_init__(self) -> None:
        if self.max_song_seconds <= 0 or not self.supported_section_tags:
            raise ValueError("音乐能力档案缺少有效时长或段落标签")


@dataclass(frozen=True)
class ProductionProfile:
    name: str
    resolution: str
    max_video_workers: int
    max_music_attempts: int
    max_shot_repairs: int
    visual_qa: bool


PROFILES = {
    "draft": ProductionProfile("draft", "720P", 4, 1, 0, False),
    "balanced": ProductionProfile("balanced", "1080P", 3, 2, 0, True),
    "quality": ProductionProfile("quality", "1080P", 3, 2, 1, True),
}

DEFAULT_VIDEO = VideoCapabilities(model="happywan-prime")
DEFAULT_MUSIC = MusicCapabilities(model="happyshrimp-2.0")


def _video_from_dict(model: str, values: dict, base: VideoCapabilities | None) -> VideoCapabilities:
    if base is None:
        required = {
            "api_format", "min_shot_seconds", "max_shot_seconds", "preferred_shot_seconds",
            "native_multi_shot", "supports_first_frame", "supports_reference_image",
            "supports_negative_prompt", "supports_prompt_extend", "supports_audio", "supports_watermark",
        }
        missing = sorted(required - values.keys())
        if missing:
            raise ValueError(f"新视频模型 {model} 必须完整声明能力，缺少：{missing}")
    data = asdict(base) if base else {}
    data.update(values)
    data["model"] = model
    try:
        return VideoCapabilities(**data)
    except TypeError as exc:
        raise ValueError(f"视频模型 {model} 的能力字段无效：{exc}") from exc


def _music_from_dict(model: str, values: dict, base: MusicCapabilities | None) -> MusicCapabilities:
    if base is None:
        required = {"max_song_seconds", "supported_section_tags", "supports_reference_audio"}
        missing = sorted(required - values.keys())
        if missing:
            raise ValueError(f"新音乐模型 {model} 必须完整声明能力，缺少：{missing}")
    data = asdict(base) if base else {}
    data.update(values)
    data["model"] = model
    if isinstance(data.get("supported_section_tags"), list):
        data["supported_section_tags"] = tuple(data["supported_section_tags"])
    try:
        return MusicCapabilities(**data)
    except TypeError as exc:
        raise ValueError(f"音乐模型 {model} 的能力字段无效：{exc}") from exc


def resolve_capabilities(
    video_model: str,
    music_model: str,
    overrides_path: Path | None = None,
) -> tuple[VideoCapabilities, MusicCapabilities]:
    """解析内置档案与可选 JSON 覆盖；未知模型必须显式声明能力，禁止静默套用旧默认值。"""
    video = DEFAULT_VIDEO if video_model == DEFAULT_VIDEO.model else None
    music = DEFAULT_MUSIC if music_model == DEFAULT_MUSIC.model else None
    if overrides_path:
        payload = json.loads(overrides_path.read_text(encoding="utf-8"))
        if payload.get("schema_version") != 1:
            raise ValueError("能力档案需要 schema_version: 1")
        video_values = (payload.get("video_models") or {}).get(video_model)
        music_values = (payload.get("music_models") or {}).get(music_model)
        if video_values is not None:
            video = _video_from_dict(video_model, video_values, video)
        if music_values is not None:
            music = _music_from_dict(music_model, music_values, music)
    if video is None:
        raise ValueError(f"未知视频模型 {video_model}，请在 --capabilities-file 中声明其可靠能力")
    if music is None:
        raise ValueError(f"未知音乐模型 {music_model}，请在 --capabilities-file 中声明其可靠能力")
    return video, music


def get_profile(name: str, *, visual_qa: bool | None = None) -> ProductionProfile:
    try:
        profile = PROFILES[name]
    except KeyError as exc:
        raise ValueError(f"未知生产档位 {name}") from exc
    if visual_qa is not None:
        profile = replace(profile, visual_qa=visual_qa)
    return profile
