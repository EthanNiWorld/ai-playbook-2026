"""独立视觉验收：确定性技术检查 + VLM 抽帧评审 + 结构化局部修复意见。"""
from __future__ import annotations

import base64
import json
import subprocess
from fractions import Fraction
from pathlib import Path

import requests

import clients
import config
from runtime import atomic_write_json, file_sha256

QA_PROMPT_VERSION = "mv-visual-rubric/v2"
DIMENSIONS = {"480P": (854, 480), "720P": (1280, 720), "1080P": (1920, 1080)}


def probe_video(video_path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,r_frame_rate",
        "-of", "json", str(video_path),
    ], text=True)
    data = json.loads(raw)
    video = next(stream for stream in data.get("streams", []) if stream.get("codec_type") == "video")
    return {
        "duration": float(data["format"]["duration"]),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "frame_rate": video.get("r_frame_rate"),
    }


def media_duration(media_path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(media_path),
    ], text=True)
    duration = float(out.strip())
    if duration <= 0:
        raise ValueError(f"媒体时长无效：{media_path.name}")
    return duration


def valid_video(video_path: Path) -> bool:
    if not video_path.is_file():
        return False
    try:
        probe = probe_video(video_path)
        return probe["duration"] > 0 and probe["width"] > 0 and probe["height"] > 0
    except (OSError, ValueError, StopIteration, KeyError, json.JSONDecodeError, subprocess.CalledProcessError):
        return False


def _fps(value: str | None) -> float:
    if not value:
        return 0.0
    return float(Fraction(value))


def _extract_frames(video_path: Path, duration: float, output_dir: Path) -> tuple[list[Path], list[str]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths, uris = [], []
    for idx, ratio in enumerate((0.1, 0.5, 0.9), start=1):
        target = output_dir / f"frame_{idx}.jpg"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{duration * ratio:.3f}",
            "-i", str(video_path), "-frames:v", "1", "-vf", "scale=768:-2",
            "-q:v", "3", str(target),
        ], check=True)
        paths.append(target)
        uris.append(f"data:image/jpeg;base64,{base64.b64encode(target.read_bytes()).decode('ascii')}")
    return paths, uris


def _motion_warnings(video_path: Path) -> list[str]:
    result = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(video_path),
        "-vf", "blackdetect=d=0.8:pix_th=0.05,freezedetect=n=-50dB:d=1.5",
        "-an", "-f", "null", "-",
    ], capture_output=True, text=True, check=True)
    warnings = []
    for line in result.stderr.splitlines():
        if "black_start:" in line:
            warnings.append("检测到持续黑帧，需确认是否为剧情需要")
        elif "freeze_start:" in line:
            warnings.append("检测到持续冻结帧，需确认是否为静态镜头")
    return sorted(set(warnings))


def review_shot(video_path: Path, shot: dict, workdir: Path,
                signature: str | None = None) -> dict:
    """失败优先：评审无效或未通过都需要人工，best-effort 产物不等于验收通过。"""
    probe = probe_video(video_path)
    defects = []
    expected_duration = float(shot["duration"])
    if abs(probe["duration"] - expected_duration) > 1.0:
        defects.append({
            "type": "duration_mismatch", "severity": "critical",
            "detail": f"实际 {probe['duration']:.2f}s，计划 {expected_duration:.2f}s",
            "repair_instruction": "按指定时长重新生成，避免用静帧或重复动作填充",
        })
    resolution = shot.get("resolution")
    if resolution in DIMENSIONS:
        expected_size = DIMENSIONS[resolution]
        if (probe["width"], probe["height"]) != expected_size:
            defects.append({
                "type": "resolution_mismatch", "severity": "critical",
                "detail": f"实际 {probe['width']}x{probe['height']}，计划 {expected_size[0]}x{expected_size[1]}",
                "repair_instruction": "严格按横版16:9与指定分辨率生成",
            })
    if probe.get("frame_rate") and abs(_fps(probe["frame_rate"]) - 24) > 0.1:
        defects.append({
            "type": "frame_rate_mismatch", "severity": "major",
            "detail": f"实际帧率 {probe['frame_rate']}，计划 24fps",
            "repair_instruction": "输出24fps视频",
        })

    warnings = _motion_warnings(video_path)
    frame_dir = workdir / "qa" / video_path.stem
    _, image_uris = _extract_frames(video_path, probe["duration"], frame_dir)
    expected_people = shot.get("expected_people")
    reference_images = shot.get("reference_images") or []
    if expected_people and reference_images:
        image_uris.extend(reference_images)
    system = (
        "你是独立于 MV 导演的视觉质检导演。根据首、中、尾三张抽样帧验收，只报告图像中能确认的问题。"
        "检查：是否匹配分镜、人物服装与道具是否合理、地标和地域物件是否正确、招牌与文字是否清晰正确、"
        "是否有乱码水印、明显畸形或三张构图完全重复。剧情需要的清晰招牌不是缺陷，不要要求删除所有文字。"
        "只输出 JSON：{\"pass\": 布尔, \"defects\": [{\"type\": 类型, \"severity\": \"critical|major|minor\", "
        "\"detail\": 中文问题, \"repair_instruction\": 可直接追加到视频 prompt 的修复要求}]}。"
        "存在 critical 或 major 时 pass 必须为 false；只有 minor 时可以 pass=true。"
        "无法从抽帧判断音画同步或运动连续性，不得编造此类问题。"
    )
    if expected_people:
        system += (
            "本镜头有人物硬约束，JSON 还必须包含 people_check："
            "{\"total_ok\": 布尔, \"gender_ok\": 布尔, \"identity_ok\": 布尔, \"detail\": 中文说明}。"
            "逐项核对实际人数、男女数量及与参考图的身份一致性，任一无法确认都对应 false。"
        )
    user = (
        f"镜头名称：{shot.get('name')}\n计划时长：{expected_duration}s\n"
        f"分镜指令：{shot['prompt']}\n三张图依次为前段、中段、尾段。"
    )
    if expected_people:
        user += (
            f"\n人物硬约束：总计 {expected_people['total']} 人，"
            f"男 {expected_people.get('male', 0)} 人，女 {expected_people.get('female', 0)} 人。"
            f"最后 {len(reference_images)} 张图是人物参考，不是成片抽帧。"
        )
    vlm_pass = None
    people_check = None
    try:
        raw_review = clients.chat_with_images(system, user, image_uris)
        try:
            review = clients.parse_json_block(raw_review)
            vlm_status = "ok"
        except (ValueError, TypeError):
            # 只允许带原图重审；纯文本修复可能翻转通过/失败语义，不能用于自动放行。
            raw_review = clients.chat_with_images(system, user, image_uris)
            review = clients.parse_json_block(raw_review)
            vlm_status = "ok_retry"
        if type(review.get("pass")) is not bool or not isinstance(review.get("defects"), list):
            raise ValueError("视觉质检缺少布尔 pass 或 defects 数组")
        if any(not isinstance(item, dict) or item.get("severity") not in {"critical", "major", "minor"}
               for item in review["defects"]):
            raise ValueError("视觉质检 defects 结构或 severity 无效")
        if expected_people:
            people_check = review.get("people_check")
            if (not isinstance(people_check, dict)
                    or any(type(people_check.get(key)) is not bool
                           for key in ("total_ok", "gender_ok", "identity_ok"))):
                raise ValueError("人物专项 QA 缺少 total/gender/identity 布尔结论")
            if not all(people_check[key] for key in ("total_ok", "gender_ok", "identity_ok")):
                review["defects"].append({
                    "type": "people_mismatch", "severity": "major",
                    "detail": people_check.get("detail") or "人数、性别或参考身份不一致",
                    "repair_instruction": "保持参考图人数、性别和人物身份，必要时转人工复核",
                })
                review["pass"] = False
                vlm_status = "people_mismatch"
        vlm_critical = [item for item in review["defects"] if item["severity"] in {"critical", "major"}]
        if review["pass"] == bool(vlm_critical):
            raise ValueError("视觉质检 pass 与 defects 自相矛盾")
        vlm_pass = review["pass"]
        defects.extend(review["defects"])
    except (RuntimeError, ValueError, TypeError, requests.RequestException) as exc:
        vlm_status = f"unavailable:{type(exc).__name__}"
        warnings.append("VLM 评审无效或不可用，本镜头需要人工抽帧复核")

    critical = [item for item in defects if item.get("severity") in {"critical", "major"}]
    passed = not critical and vlm_status in {"ok", "ok_retry"} and vlm_pass is True
    report = {
        "schema_version": "mv-visual-qa/v2",
        "qa_prompt_version": QA_PROMPT_VERSION,
        "qa_model": config.TEXT_MODEL,
        "signature": signature,
        "video_sha256": file_sha256(video_path),
        "video": video_path.name,
        "pass": passed,
        "retryable": bool(critical) and vlm_status != "people_mismatch",
        "needs_human_review": not passed or bool(warnings),
        "vlm_status": vlm_status,
        "probe": probe,
        "defects": defects,
        "warnings": sorted(set(warnings)),
    }
    if expected_people:
        report["people_check"] = people_check
    atomic_write_json(workdir / f"{video_path.stem}_qa.json", report)
    return report


def final_assessment(final: Path, song_duration: float, resolution: str,
                     reports: list[dict], visual_qa_enabled: bool) -> dict:
    probe = probe_video(final)
    defects = []
    if abs(probe["duration"] - song_duration) > 0.75:
        defects.append(f"成片 {probe['duration']:.2f}s 与歌曲 {song_duration:.2f}s 不一致")
    expected_size = DIMENSIONS[resolution]
    if (probe["width"], probe["height"]) != expected_size:
        defects.append("成片分辨率不符合执行计划")
    if probe.get("frame_rate") and abs(_fps(probe["frame_rate"]) - 24) > 0.1:
        defects.append("成片帧率不是24fps")
    overall_pass = (
        visual_qa_enabled and bool(reports)
        and all(report.get("pass") and not report.get("needs_human_review") for report in reports)
        and not defects
    )
    return {
        "overall_pass": overall_pass,
        "status": "succeeded" if overall_pass else "needs_human_review",
        "needs_human_review": not overall_pass or any(report.get("needs_human_review") for report in reports),
        "probe": probe,
        "defects": defects,
        "visual_qa_enabled": visual_qa_enabled,
    }
