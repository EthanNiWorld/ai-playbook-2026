"""PIL 精确歌词与制作人署名叠加；只处理本地视频，不调用生成 API。"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

from runtime import atomic_write_json, file_sha256

WIDTH, HEIGHT = 1920, 1080
FONT_CANDIDATES = (
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
)


def _font(size: int) -> ImageFont.FreeTypeFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    raise RuntimeError("未找到可用中文字体，请安装 Noto Sans CJK 或苹方字体")


def _center(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, y: float,
            fill: str = "white", stroke: int = 2) -> None:
    box = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    width = box[2] - box[0]
    draw.text(((WIDTH - width) / 2 - box[0], y), text, font=font, fill=fill,
              stroke_width=stroke, stroke_fill=(0, 0, 0, 220))


def _lyric_image(text: str, target: Path) -> None:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _font(56)
    box = draw.textbbox((0, 0), text, font=font, stroke_width=2)
    text_width = box[2] - box[0]
    left = (WIDTH - text_width) / 2 - 42
    right = (WIDTH + text_width) / 2 + 42
    draw.rounded_rectangle((left, HEIGHT - 166, right, HEIGHT - 76), radius=22,
                           fill=(0, 0, 0, 112))
    _center(draw, text, font, HEIGHT - 151, fill=(255, 250, 238, 255), stroke=2)
    image.save(target)


def _card_image(title: str, producer: str, target: Path, closing: bool,
                align: str = "center") -> None:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    title_font, producer_font = _font(94), _font(46)
    if align == "left" and not closing:
        draw.text((140, 390), f"《{title}》", font=title_font, fill=(255, 224, 156, 255),
                  stroke_width=3, stroke_fill=(0, 0, 0, 220))
        draw.text((140, 548), producer, font=producer_font, fill=(255, 255, 255, 255),
                  stroke_width=2, stroke_fill=(0, 0, 0, 220))
    else:
        _center(draw, f"《{title}》", title_font, 390, fill=(255, 224, 156, 255), stroke=3)
        _center(draw, producer, producer_font, 548, fill=(255, 255, 255, 255), stroke=2)
    if closing:
        _center(draw, "2027 · 问题不大，往前走", _font(38), 652,
                fill=(255, 244, 214, 255), stroke=2)
    image.save(target)


def normalize_producer_credit(value: str) -> str:
    name = " ".join(str(value).strip().split())
    for prefix in ("制作人：", "制作人:"):
        if name.startswith(prefix):
            name = name[len(prefix):].strip()
            break
    if not name:
        raise ValueError("制作人署名不能为空")
    return f"制作人：{name}"


def build_event_plan(timed_lyrics: list[dict], duration: float, title: str,
                     producer: str) -> tuple[list[dict], list[str]]:
    if duration <= 0:
        raise ValueError("音频时长必须为正数")
    producer = normalize_producer_credit(producer)
    events = [{"kind": "card", "start": min(0.4, duration / 2), "end": min(5.5, duration),
               "title": title, "producer": producer, "closing": False}]
    for row in timed_lyrics:
        text = str(row.get("text") or "").strip()
        if not text or text.startswith("["):
            continue
        start = max(0.0, float(row["start_ms"]) / 1000)
        end = min(duration, float(row["end_ms"]) / 1000)
        if end > start:
            events.append({"kind": "lyric", "start": start, "end": end, "text": text})
    if not any(event["kind"] == "lyric" for event in events):
        raise ValueError("缺少有效逐句歌词时间戳，禁止交付无字幕版本")
    last_lyric_end = max(event["end"] for event in events if event["kind"] == "lyric")
    closing_start = max(last_lyric_end + 0.8, duration - 7)
    warnings = []
    if closing_start < duration - 0.1:
        events.append({"kind": "card", "start": closing_start, "end": duration - 0.1,
                       "title": title, "producer": producer, "closing": True})
    else:
        warnings.append("尾句接近歌曲结尾，省略片尾卡以避免遮挡歌词；制作人已在片头展示")
    for event in events:
        if not 0 <= event["start"] < event["end"] <= duration:
            raise ValueError(f"无效后期事件区间：{event}")
    return events, warnings


def build_events(timed_lyrics: list[dict], duration: float, title: str, producer: str) -> list[dict]:
    return build_event_plan(timed_lyrics, duration, title, producer)[0]


def _probe_media(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(path),
    ], text=True)
    data = json.loads(raw)
    video = next(stream for stream in data["streams"] if stream.get("codec_type") == "video")
    return {
        "duration": float(data["format"]["duration"]),
        "width": int(video["width"]), "height": int(video["height"]),
        "audio_streams": sum(stream.get("codec_type") == "audio" for stream in data["streams"]),
    }


def _frame_difference(clean: Path, credited: Path, timestamp: float, workdir: Path) -> float:
    frames = []
    for name, video in (("clean", clean), ("credited", credited)):
        target = workdir / f"check_{name}.png"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
            "-i", str(video), "-frames:v", "1", str(target),
        ], check=True)
        frames.append(Image.open(target).convert("RGB"))
    difference = ImageChops.difference(frames[0], frames[1])
    return sum(ImageStat.Stat(difference).mean) / 3


def _safe_cli_path(run_dir: Path, value: str) -> Path:
    if Path(value).is_absolute():
        raise ValueError("输入输出只允许 run-dir 内的相对路径")
    path = (run_dir / value).resolve()
    if run_dir not in path.parents:
        raise ValueError("输入输出路径不得逃逸 run-dir")
    return path


def burn_lyrics_and_credit(clean_video: Path, output: Path, song_meta: dict,
                           title: str, producer: str, duration: float,
                           opening_card_align: str = "center") -> dict:
    run_dir = clean_video.parent.resolve()
    output = output.resolve()
    if output.parent != run_dir or output == clean_video.resolve():
        raise ValueError("输出必须位于输入视频目录，且不得覆盖干净母版")
    events, warnings = build_event_plan(song_meta.get("timed_lyrics") or [], duration, title, producer)
    producer = events[0]["producer"]
    report_path = run_dir / "postprocess_report.json"
    running = {
        "schema_version": "mv-postprocess/v2", "status": "running", "title": title,
        "producer": producer, "input": clean_video.name, "output": output.name,
        "input_sha256": file_sha256(clean_video), "warnings": warnings,
    }
    atomic_write_json(report_path, running)
    overlay_dir = run_dir / "overlays"
    overlay_dir.mkdir(parents=True, exist_ok=True)
    probe = _probe_media(clean_video)
    tmp = output.with_name(output.stem + ".tmp" + output.suffix)
    try:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(clean_video)]
        for idx, event in enumerate(events):
            path = overlay_dir / f"overlay_{idx:02d}.png"
            if event["kind"] == "lyric":
                _lyric_image(event["text"], path)
            else:
                align = opening_card_align if not event["closing"] else "center"
                _card_image(event["title"], event["producer"], path, event["closing"], align=align)
            event["overlay"] = path.name
            cmd += ["-i", str(path)]
        filters = []
        current = "[0:v]"
        for idx, event in enumerate(events, start=1):
            overlay_label = f"[ov{idx}]"
            output_label = f"[v{idx}]"
            enable = f"gte(t,{event['start']:.3f})*lt(t,{event['end']:.3f})"
            filters.append(f"[{idx}:v]scale={probe['width']}:{probe['height']}{overlay_label}")
            filters.append(f"{current}{overlay_label}overlay=0:0:enable='{enable}'{output_label}")
            current = output_label
        filters.append(f"{current}format=yuv420p[v]")
        cmd += [
            "-filter_complex", ";".join(filters), "-map", "[v]", "-map", "0:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "copy", "-movflags", "+faststart", "-shortest", str(tmp),
        ]
        subprocess.run(cmd, check=True)
        output_probe = _probe_media(tmp)
        if output_probe["audio_streams"] < 1:
            raise RuntimeError("后期成片缺少音频流")
        if abs(output_probe["duration"] - duration) > 0.75:
            raise RuntimeError(
                f"后期成片与歌曲时长不一致：实际 {output_probe['duration']:.3f}s，歌曲 {duration:.3f}s"
            )
        checks = []
        for event in [events[0], next(item for item in events if item["kind"] == "lyric"), events[-1]]:
            timestamp = (event["start"] + event["end"]) / 2
            difference = _frame_difference(clean_video, tmp, timestamp, overlay_dir)
            checks.append({"kind": event["kind"], "time": timestamp, "difference": round(difference, 3)})
            if difference < 0.5:
                raise RuntimeError(f"后期画面未检测到有效叠加：{event['kind']}@{timestamp:.2f}s")
        os.replace(tmp, output)
        report = {
            **running,
            "status": "succeeded",
            "lyric_count": sum(event["kind"] == "lyric" for event in events),
            "card_count": sum(event["kind"] == "card" for event in events),
            "output_sha256": file_sha256(output),
            "audio_streams": output_probe["audio_streams"],
            "visibility_checks": checks,
            "events": events,
        }
        atomic_write_json(report_path, report)
        return report
    except BaseException as exc:
        tmp.unlink(missing_ok=True)
        atomic_write_json(report_path, {**running, "status": "failed", "error_type": type(exc).__name__})
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="为现有 MV 叠加精确歌词与制作人署名")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--producer", required=True)
    parser.add_argument("--input", default="final_clean.mp4")
    parser.add_argument("--output", default="final_credited.mp4")
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    lyrics = json.loads((run_dir / "lyrics.json").read_text(encoding="utf-8"))
    meta = json.loads((run_dir / "song_v1_meta.json").read_text(encoding="utf-8"))
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(run_dir / "song_v1.mp3"),
    ], text=True).strip())
    clean = _safe_cli_path(run_dir, args.input)
    output = _safe_cli_path(run_dir, args.output)
    report = burn_lyrics_and_credit(clean, output, meta,
                                    lyrics["title"], args.producer, duration)
    print(f"后期完成：{report['output']}，歌词 {report['lyric_count']} 行，{report['producer']}")


if __name__ == "__main__":
    main()
