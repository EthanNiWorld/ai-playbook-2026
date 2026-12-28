from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import clients  # noqa: E402
import mv_agent  # noqa: E402
from capabilities import DEFAULT_MUSIC, DEFAULT_VIDEO, PROFILES  # noqa: E402
from recipe import SCHEMA_VERSION, validate_recipe  # noqa: E402
from runtime import file_sha256  # noqa: E402


class RecipeAgentTests(unittest.TestCase):
    def test_mixed_recipe_supports_independent_transitions(self):
        recipe = {
            "schema_version": SCHEMA_VERSION,
            "segments": [
                {"id": "a", "type": "image_motion", "asset": "p1", "duration": 3.25},
                {"id": "b", "type": "image_motion", "asset": "p2", "duration": 3.25},
                {"id": "main", "type": "video_clip", "asset": "v", "source_start": 6, "duration": 81},
            ],
            "transitions": [{"type": "fade", "duration": 0.5}, {"type": "cut", "duration": 0}],
            "postprocess": {"lyrics": True, "opening_card_align": "left"},
        }
        result = validate_recipe(recipe, 87.03, DEFAULT_VIDEO, "1080P")
        self.assertEqual(len(result["transitions"]), 2)
        self.assertEqual(result["transitions"][1]["type"], "cut")
        self.assertNotIn("transition", result)

    def test_transition_chunks_keep_cut_exact(self):
        transitions = [{"type": "fade", "duration": 0.5}, {"type": "cut", "duration": 0}]
        chunks, fades = mv_agent.transition_chunks(transitions, [1.25, 1.25, 1])
        self.assertEqual(chunks, [[0], [1, 2]])
        self.assertEqual(fades, [0.5])

    def test_fade_cannot_exceed_either_input(self):
        recipe = {
            "schema_version": SCHEMA_VERSION,
            "segments": [
                {"id": "short", "type": "image_motion", "asset": "a", "duration": 1},
                {"id": "long", "type": "image_motion", "asset": "b", "duration": 10},
            ],
            "transitions": [{"type": "fade", "duration": 1.5}],
        }
        with self.assertRaisesRegex(ValueError, "各自的时长"):
            validate_recipe(recipe, 10, DEFAULT_VIDEO, "1080P")

    def test_generated_reference_assets_are_logical_ids(self):
        payload = {
            "schema_version": SCHEMA_VERSION,
            "segments": [{"id": "one", "type": "generated_video", "duration": 45,
                          "prompt": "四人朋友", "reference_assets": ["ensemble"]}],
        }
        result = validate_recipe(payload, 45, DEFAULT_VIDEO, "1080P")
        self.assertEqual(result["segments"][0]["reference_assets"], ["ensemble"])

    def test_unknown_operator_is_rejected(self):
        recipe = {"schema_version": SCHEMA_VERSION, "segments": [
            {"id": "bad", "type": "custom_python", "duration": 87},
        ]}
        with self.assertRaisesRegex(ValueError, "未声明算子"):
            validate_recipe(recipe, 87, DEFAULT_VIDEO, "1080P")

    def test_llm_plan_is_recipe_not_executable_code(self):
        payload = {
            "schema_version": SCHEMA_VERSION,
            "segments": [
                {"id": "one", "type": "generated_video", "duration": 45, "prompt": "快乐聚会"},
                {"id": "two", "type": "generated_video", "duration": 42, "prompt": "清晨出发"},
            ],
            "transitions": [{"type": "cut", "duration": 0}],
            "postprocess": {"lyrics": True},
        }
        with patch.object(clients, "chat_text", return_value=json.dumps(payload, ensure_ascii=False)):
            result = mv_agent.plan_recipe(
                "做欢快 MV", {}, {"timed_lyrics": []}, {"title": "测试", "lyrics": "快乐"},
                87, DEFAULT_VIDEO, PROFILES["quality"],
            )
        self.assertEqual(result, payload)
        self.assertEqual(len(validate_recipe(result, 87, DEFAULT_VIDEO, "1080P")["segments"]), 2)

    def test_real_mixed_media_recipe_runs_without_scenario_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            run_dir, source_dir = root / "run", root / "song"
            source_dir.mkdir()
            audio = source_dir / "song_v1.mp3"
            source_video = root / "source.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                "-t", "3", "-c:a", "libmp3lame", str(audio),
            ], check=True)
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                "testsrc=size=1280x720:rate=24", "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(source_video),
            ], check=True)
            images = []
            for idx, color in enumerate(((255, 210, 120), (160, 220, 255)), start=1):
                path = root / f"private-uuid-{idx}.jpg"
                Image.new("RGB", (800, 1200), color).save(path)
                images.append(path)
            (source_dir / "lyrics.json").write_text(json.dumps({
                "title": "快乐", "lyrics": "[Verse]\n快乐",
            }), encoding="utf-8")
            (source_dir / "song_v1_meta.json").write_text(json.dumps({
                "timed_lyrics": [{"text": "快乐", "start_ms": 500, "end_ms": 1500}],
            }), encoding="utf-8")
            (source_dir / "asr_verify_v1.json").write_text('{"pass": true}', encoding="utf-8")
            recipe = {
                "schema_version": SCHEMA_VERSION,
                "segments": [
                    {"id": "a", "type": "image_motion", "asset": "a", "duration": 1.25},
                    {"id": "b", "type": "image_motion", "asset": "b", "duration": 1.25},
                    {"id": "main", "type": "video_clip", "asset": "main", "source_start": 1, "duration": 1},
                ],
                "transitions": [{"type": "fade", "duration": 0.5}, {"type": "cut", "duration": 0}],
                "postprocess": {"lyrics": True, "opening_card_align": "left"},
            }
            assets = {
                "a": {"id": "a", "type": "image", "path": images[0], "sha256": file_sha256(images[0])},
                "b": {"id": "b", "type": "image", "path": images[1], "sha256": file_sha256(images[1])},
                "main": {"id": "main", "type": "video", "path": source_video, "sha256": file_sha256(source_video)},
            }
            delivery = mv_agent.run_recipe(
                recipe, assets, run_dir, source_dir, "费可 Ethan", DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["draft"],
            )
            self.assertEqual(delivery["status"], "needs_human_review")
            self.assertTrue(delivery["technical_pass"])
            self.assertEqual(delivery["postprocess"]["audio_streams"], 1)
            probe = mv_agent.qa.probe_video(run_dir / "final_credited.mp4")
            self.assertAlmostEqual(probe["duration"], 3.0, delta=0.15)
            approved = mv_agent.approve_local_segments(run_dir, "offline-test", "混合素材与转场已复核")
            self.assertEqual(approved["status"], "succeeded")
            self.assertTrue((run_dir / "final_credited.mp4").is_file())
            self.assertNotIn("private-uuid", (run_dir / "asset_manifest.json").read_text(encoding="utf-8"))
            approved["status"] = "failed"
            (run_dir / "delivery_report.json").write_text(json.dumps(approved), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "needs_human_review"):
                mv_agent.approve_local_segments(run_dir, "offline-test", "失败重跑不得继承批准")


if __name__ == "__main__":
    unittest.main()
