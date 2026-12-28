from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import postprocess  # noqa: E402
from PIL import Image  # noqa: E402


class PostprocessTests(unittest.TestCase):
    def test_events_skip_tags_and_include_two_cards(self):
        rows = [
            {"text": "[Verse]", "start_ms": 0, "end_ms": 100},
            {"text": "问题不大", "start_ms": 1000, "end_ms": 2500},
            {"text": "往前走", "start_ms": 3000, "end_ms": 4500},
        ]
        events = postprocess.build_events(rows, 10, "问题不大", "制作人：费可 Ethan")
        self.assertEqual(sum(event["kind"] == "lyric" for event in events), 2)
        self.assertEqual(sum(event["kind"] == "card" for event in events), 2)
        self.assertEqual(events[1]["start"], 1.0)
        self.assertEqual(events[-1]["start"], 5.3)
        self.assertEqual(events[-1]["producer"], "制作人：费可 Ethan")

    def test_bare_producer_name_is_normalized_once(self):
        rows = [{"text": "尾句", "start_ms": 9000, "end_ms": 10000}]
        events, _ = postprocess.build_event_plan(rows, 10, "问题不大", "费可 Ethan")
        self.assertEqual(events[0]["producer"], "制作人：费可 Ethan")
        self.assertEqual(postprocess.normalize_producer_credit(events[0]["producer"]), events[0]["producer"])

    def test_empty_timed_lyrics_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "缺少有效逐句歌词"):
            postprocess.build_event_plan([], 10, "问题不大", "制作人：费可 Ethan")

    def test_closing_card_is_skipped_when_tail_has_no_space(self):
        rows = [{"text": "尾句", "start_ms": 9000, "end_ms": 10000}]
        events, warnings = postprocess.build_event_plan(rows, 10, "问题不大", "制作人：费可 Ethan")
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1]["kind"], "lyric")
        self.assertTrue(warnings)

    def test_lyric_overlay_is_transparent_png_with_visible_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "lyric.png"
            postprocess._lyric_image("今晚再作 少年游", target)
            with Image.open(target) as image:
                self.assertEqual(image.mode, "RGBA")
                self.assertEqual(image.size, (1920, 1080))
                alpha = image.getchannel("A")
                self.assertGreater(alpha.getextrema()[1], 0)
                self.assertEqual(alpha.getextrema()[0], 0)
    def test_opening_card_can_use_left_alignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "card.png"
            postprocess._card_image("问题不大", "制作人：费可 Ethan", target, False, align="left")
            with Image.open(target) as image:
                self.assertLessEqual(image.getchannel("A").getbbox()[0], 140)

    def test_real_ffmpeg_720p_overlay_keeps_audio_and_visible_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            clean = run_dir / "clean.mp4"
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                "testsrc=size=1280x720:rate=24", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clean),
            ], check=True)
            meta = {"timed_lyrics": [{"text": "问题不大", "start_ms": 500, "end_ms": 1500}]}
            report = postprocess.burn_lyrics_and_credit(
                clean, run_dir / "credited.mp4", meta, "问题不大", "制作人：费可 Ethan", 2.0,
            )
            self.assertEqual(report["status"], "succeeded")
            self.assertEqual(report["audio_streams"], 1)
            self.assertEqual(report["lyric_count"], 1)
            self.assertTrue(report["visibility_checks"])
            self.assertTrue((run_dir / "credited.mp4").is_file())
            self.assertFalse((run_dir / "credited.tmp.mp4").exists())


if __name__ == "__main__":
    unittest.main()
