"""把模型能力编译为确定性执行计划；强模型减少工作流补偿，弱模型增加分段保护。"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace

from capabilities import MusicCapabilities, ProductionProfile, VideoCapabilities


@dataclass(frozen=True)
class ShotWindow:
    index: int
    start_sec: float
    end_sec: float
    duration: int


@dataclass(frozen=True)
class ExecutionPlan:
    schema_version: str
    video_model: str
    music_model: str
    profile: str
    resolution: str
    song_duration_sec: float
    orchestration_mode: str
    prompt_mode: str
    reference_policy: str
    visual_qa: bool
    max_video_workers: int
    max_music_attempts: int
    max_shot_repairs: int
    shot_windows: tuple[ShotWindow, ...]
    video_capabilities: dict
    music_capabilities: dict
    reason: str
    plan_source: str = "auto"
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)


def _lyric_cuts(timed_lyrics: list[dict] | None, duration: float) -> list[float]:
    cuts = set()
    for row in timed_lyrics or []:
        for key in ("start_ms", "end_ms"):
            value = row.get(key)
            if value is None:
                continue
            sec = float(value) / 1000
            if 0 < sec < duration:
                cuts.add(round(sec, 2))
    return sorted(cuts)


def _make_cuts(duration: float, count: int, caps: VideoCapabilities,
               timed_lyrics: list[dict] | None, snap_tolerance: float = 2.0) -> list[float]:
    if count == 1:
        return [0.0, duration]
    lyric_cuts = _lyric_cuts(timed_lyrics, duration)
    cuts = [0.0]
    for idx in range(1, count):
        ideal = duration * idx / count
        remaining = count - idx
        candidates = sorted(lyric_cuts, key=lambda value: abs(value - ideal))
        candidates = [value for value in candidates if abs(value - ideal) <= snap_tolerance]
        candidates.append(ideal)
        chosen = None
        for candidate in candidates:
            left = candidate - cuts[-1]
            right = duration - candidate
            if not caps.min_shot_seconds <= left <= caps.max_shot_seconds:
                continue
            if not (caps.min_shot_seconds * remaining <= right <= caps.max_shot_seconds * remaining):
                continue
            chosen = candidate
            break
        if chosen is None:
            equal_cuts = [duration * idx / count for idx in range(count)] + [duration]
            durations = [equal_cuts[idx + 1] - equal_cuts[idx] for idx in range(count)]
            if all(caps.min_shot_seconds <= value <= caps.max_shot_seconds for value in durations):
                return equal_cuts
            raise ValueError("无法在模型时长限制内对齐歌词切点，请调整能力档案")
        cuts.append(chosen)
    cuts.append(duration)
    return cuts


def _cut_warnings(windows: list[ShotWindow], timed_lyrics: list[dict] | None) -> tuple[str, ...]:
    warnings = []
    for window in windows[:-1]:
        cut = window.end_sec
        for row in timed_lyrics or []:
            text = str(row.get("text") or "").strip()
            if not text or text.startswith("["):
                continue
            start, end = float(row["start_ms"]) / 1000, float(row["end_ms"]) / 1000
            if start < cut < end:
                warnings.append(f"切点 {cut:g}s 位于歌词「{text}」{start:g}-{end:g}s 内")
    return tuple(warnings)


def _integer_durations(cuts: list[float], caps: VideoCapabilities) -> list[int]:
    raw = [cuts[idx + 1] - cuts[idx] for idx in range(len(cuts) - 1)]
    count = len(raw)
    target = int(round(cuts[-1]))
    target = max(caps.min_shot_seconds * count, min(caps.max_shot_seconds * count, target))
    values = [max(caps.min_shot_seconds, min(caps.max_shot_seconds, math.floor(value))) for value in raw]
    fractions = [value - math.floor(value) for value in raw]
    while sum(values) < target:
        candidates = [idx for idx in range(count) if values[idx] < caps.max_shot_seconds]
        if not candidates:
            raise ValueError("整数分镜时长无法覆盖歌曲")
        idx = max(candidates, key=lambda item: (fractions[item], -item))
        values[idx] += 1
        fractions[idx] = -1.0
    while sum(values) > target:
        candidates = [idx for idx in range(count) if values[idx] > caps.min_shot_seconds]
        if not candidates:
            raise ValueError("整数分镜时长无法满足模型下限")
        idx = min(candidates, key=lambda item: (fractions[item], item))
        values[idx] -= 1
        fractions[idx] = 1.0
    return values


def compile_execution_plan(
    song_duration: float,
    timed_lyrics: list[dict] | None,
    video: VideoCapabilities,
    music: MusicCapabilities,
    profile: ProductionProfile,
) -> ExecutionPlan:
    """生成与模型无关的版本化计划；时间边界由代码锁定，LLM 只负责画面内容。"""
    if song_duration < video.min_shot_seconds:
        raise ValueError(
            f"歌曲 {song_duration:.2f}s 短于模型最小生成时长 {video.min_shot_seconds}s"
        )
    if song_duration > music.max_song_seconds:
        raise ValueError(f"歌曲实际时长 {song_duration:.2f}s 超出 {music.model} 的已声明上限")

    min_count = math.ceil(song_duration / video.max_shot_seconds)
    max_count = math.floor(song_duration / video.min_shot_seconds)
    desired_count = math.ceil(song_duration / video.preferred_shot_seconds)
    count = max(1, min(max(desired_count, min_count), max_count))
    cuts = _make_cuts(song_duration, count, video, timed_lyrics)
    durations = _integer_durations(cuts, video)

    windows = []
    cursor = 0
    for idx, duration in enumerate(durations, start=1):
        windows.append(ShotWindow(idx, float(cursor), float(cursor + duration), duration))
        cursor += duration

    native = video.native_multi_shot
    return ExecutionPlan(
        schema_version="mv-plan/v1",
        video_model=video.model,
        music_model=music.model,
        profile=profile.name,
        resolution=profile.resolution,
        song_duration_sec=round(song_duration, 2),
        orchestration_mode="model_native" if native else "workflow_compensation",
        prompt_mode="native_sequence" if native else "single_scene",
        reference_policy="optional" if native else "recommended",
        visual_qa=profile.visual_qa,
        max_video_workers=profile.max_video_workers,
        max_music_attempts=profile.max_music_attempts,
        max_shot_repairs=profile.max_shot_repairs,
        shot_windows=tuple(windows),
        video_capabilities=asdict(video),
        music_capabilities=asdict(music),
        reason=(
            "模型已声明可靠的原生多镜头能力，减少切分和外部叙事补偿"
            if native else
            "当前模型未声明原生多镜头能力，采用外部剪辑补偿"
        ),
        warnings=_cut_warnings(windows, timed_lyrics),
    )


def compile_manual_execution_plan(
    shots: list[dict],
    song_duration: float,
    timed_lyrics: list[dict] | None,
    video: VideoCapabilities,
    music: MusicCapabilities,
    profile: ProductionProfile,
) -> ExecutionPlan:
    """人工窗口是唯一时间源；模型档案只校验单段能力，不反向凑分镜。"""
    if not isinstance(shots, list) or not shots:
        raise ValueError("人工分镜必须是非空数组")
    base = compile_execution_plan(song_duration, None, video, music, profile)
    windows = []
    cursor = 0.0
    for idx, shot in enumerate(shots, start=1):
        try:
            start = float(shot["start_sec"])
            end = float(shot["end_sec"])
            duration = float(shot["duration"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"人工分镜第 {idx} 段时间字段无效") from exc
        if not all(math.isfinite(value) for value in (start, end, duration)):
            raise ValueError(f"人工分镜第 {idx} 段存在非有限时间")
        if start != cursor or end - start != duration or not duration.is_integer():
            raise ValueError(f"人工分镜第 {idx} 段必须连续且时长为整数")
        if not video.min_shot_seconds <= duration <= video.max_shot_seconds:
            raise ValueError(f"人工分镜第 {idx} 段超出模型 {video.min_shot_seconds}-{video.max_shot_seconds}s 能力")
        windows.append(ShotWindow(idx, start, end, int(duration)))
        cursor = end
    if cursor != float(round(song_duration)):
        raise ValueError(f"人工分镜结束点 {cursor:g}s 必须等于歌曲取整时长 {round(song_duration)}s")
    return replace(
        base,
        shot_windows=tuple(windows),
        reason="人工分镜锁定时间窗口，模型能力仅约束单段时长",
        plan_source="manual_shots_file",
        warnings=_cut_warnings(windows, timed_lyrics),
    )
