from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from capabilities import (  # noqa: E402
    DEFAULT_MUSIC,
    DEFAULT_VIDEO,
    PROFILES,
    MusicCapabilities,
    VideoCapabilities,
    resolve_capabilities,
)
from planner import compile_execution_plan, compile_manual_execution_plan  # noqa: E402


class ScalabilityTests(unittest.TestCase):
    def assert_contiguous(self, plan):
        self.assertEqual(plan.shot_windows[0].start_sec, 0)
        for previous, current in zip(plan.shot_windows, plan.shot_windows[1:]):
            self.assertEqual(previous.end_sec, current.start_sec)
        self.assertEqual(sum(w.duration for w in plan.shot_windows), plan.shot_windows[-1].end_sec)
        for window in plan.shot_windows:
            caps = plan.video_capabilities
            self.assertGreaterEqual(window.duration, caps["min_shot_seconds"])
            self.assertLessEqual(window.duration, caps["max_shot_seconds"])

    def test_current_model_uses_45_second_native_units(self):
        plan = compile_execution_plan(89.99, None, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["quality"])
        self.assertEqual(plan.orchestration_mode, "model_native")
        self.assertEqual(plan.prompt_mode, "native_sequence")
        self.assertEqual(len(plan.shot_windows), 2)
        self.assertEqual(sum(w.duration for w in plan.shot_windows), 90)
        self.assertTrue(all(w.duration == 45 for w in plan.shot_windows))
        self.assert_contiguous(plan)

    def test_manual_windows_are_authoritative_and_report_lyric_cut(self):
        shots = [
            {"start_sec": 0, "end_sec": 24, "duration": 24},
            {"start_sec": 24, "end_sec": 45, "duration": 21},
            {"start_sec": 45, "end_sec": 68, "duration": 23},
            {"start_sec": 68, "end_sec": 87, "duration": 19},
        ]
        timed = [{"text": "唱句", "start_ms": 21000, "end_ms": 23520}]
        plan = compile_manual_execution_plan(
            shots, 87.03, timed, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["quality"],
        )
        self.assertEqual(plan.plan_source, "manual_shots_file")
        self.assertEqual([w.duration for w in plan.shot_windows], [24, 21, 23, 19])
        self.assertFalse(plan.warnings)
        shots[0]["end_sec"] = shots[1]["start_sec"] = 22
        shots[0]["duration"], shots[1]["duration"] = 22, 23
        plan = compile_manual_execution_plan(
            shots, 87.03, timed, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["quality"],
        )
        self.assertIn("22s", plan.warnings[0])

    def test_future_native_model_collapses_to_one_unit(self):
        future = VideoCapabilities(
            model="future-native", min_shot_seconds=8, preferred_shot_seconds=90,
            max_shot_seconds=120, native_multi_shot=True,
        )
        music = MusicCapabilities(model="future-music", max_song_seconds=120)
        plan = compile_execution_plan(90, None, future, music, PROFILES["quality"])
        self.assertEqual(plan.orchestration_mode, "model_native")
        self.assertEqual(plan.prompt_mode, "native_sequence")
        self.assertEqual(plan.reference_policy, "optional")
        self.assertEqual(len(plan.shot_windows), 1)
        self.assertEqual(plan.shot_windows[0].duration, 90)
        self.assert_contiguous(plan)

    def test_lyric_boundaries_do_not_break_duration_constraints(self):
        timed = [
            {"text": "第一句", "start_ms": 10800, "end_ms": 13200},
            {"text": "第二句", "start_ms": 33000, "end_ms": 35000},
            {"text": "第三句", "start_ms": 56000, "end_ms": 58000},
        ]
        plan = compile_execution_plan(89.99, timed, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["balanced"])
        self.assert_contiguous(plan)
        self.assertEqual(sum(w.duration for w in plan.shot_windows), 90)

    def test_external_capability_file_adds_models_without_pipeline_changes(self):
        payload = {
            "schema_version": 1,
            "video_models": {"future-native": {
                "api_format": "happywan_async_v1", "min_shot_seconds": 8,
                "preferred_shot_seconds": 90, "max_shot_seconds": 120, "native_multi_shot": True,
                "supports_first_frame": True, "supports_reference_image": True,
                "supports_negative_prompt": True, "supports_prompt_extend": True,
                "supports_audio": True, "supports_watermark": True,
            }},
            "music_models": {"future-music": {
                "max_song_seconds": 120, "supported_section_tags": ["[Intro]", "[Verse]", "[Outro]"],
                "supports_reference_audio": True,
            }},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "capabilities.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            video, music = resolve_capabilities("future-native", "future-music", path)
        plan = compile_execution_plan(90, None, video, music, PROFILES["quality"])
        self.assertEqual(len(plan.shot_windows), 1)
        self.assertEqual(music.supported_section_tags[0], "[Intro]")
        self.assertEqual(plan.schema_version, "mv-plan/v1")
        self.assertEqual(plan.to_dict()["video_model"], "future-native")

    def test_greedy_snap_failure_falls_back_to_equal_split(self):
        caps = VideoCapabilities(model="snap-test", min_shot_seconds=8,
                                 preferred_shot_seconds=9, max_shot_seconds=45)
        plan = compile_execution_plan(
            27, [{"text": "歌词", "start_ms": 11000, "end_ms": 11500}],
            caps, DEFAULT_MUSIC, PROFILES["draft"],
        )
        self.assertEqual([w.duration for w in plan.shot_windows], [9, 9, 9])
        self.assert_contiguous(plan)

    def test_actual_song_duration_cannot_exceed_declared_limit(self):
        with self.assertRaisesRegex(ValueError, "实际时长"):
            compile_execution_plan(90.6, None, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["quality"])

    def test_unknown_model_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "未知视频模型"):
            resolve_capabilities("undeclared-model", DEFAULT_MUSIC.model)

    def test_song_shorter_than_model_minimum_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "短于模型最小生成时长"):
            compile_execution_plan(5, None, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["draft"])


if __name__ == "__main__":
    unittest.main()
