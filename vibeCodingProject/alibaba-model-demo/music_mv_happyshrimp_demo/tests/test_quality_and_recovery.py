from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import clients  # noqa: E402
import config  # noqa: E402
import mv_from_song  # noqa: E402
import pipeline  # noqa: E402
import qa  # noqa: E402
from capabilities import DEFAULT_MUSIC, DEFAULT_VIDEO, PROFILES  # noqa: E402
from planner import compile_execution_plan  # noqa: E402
from runtime import RunLedger, atomic_write_json  # noqa: E402


class MusicQualityTests(unittest.TestCase):
    def setUp(self):
        self.lyrics = "[Verse]\n小小的一片云\n慢慢地走过来"
        self.timed = [
            {"text": "小小的一片云", "start_ms": 0, "end_ms": 3000},
            {"text": "慢慢地走过来", "start_ms": 3000, "end_ms": 6000},
        ]

    def test_exact_lyrics_pass(self):
        report = clients.verify_song("小小的一片云，慢慢地走过来", self.lyrics, self.lyrics, self.timed)
        self.assertTrue(report["pass"])
        self.assertEqual(report["structure_issues"], [])

    def test_homophone_and_number_reading_remain_accepted(self):
        lyrics = "[Verse]\n00后出发\n1701的灯"
        report = clients.verify_song("零零后出发，一七零一的灯", lyrics)
        self.assertTrue(report["pass"])
        self.assertTrue(all(row["via"] == "pinyin" for row in report["line_results"]))

    def test_extra_asr_without_timestamps_fails(self):
        report = clients.verify_song("第一句第二句额外唱一句", "[Verse]\n第一句\n第二句")
        self.assertFalse(report["pass"])
        self.assertTrue(report["structure_issues"])

    def test_repeated_reference_line_must_appear_twice(self):
        lyrics = "[Chorus]\n同一句\n同一句"
        report = clients.verify_song("同一句", lyrics)
        self.assertFalse(report["pass"])

    def test_missing_repeated_timed_line_fails_even_with_repeated_asr(self):
        lyrics = "[Chorus]\n同一句\n同一句"
        report = clients.verify_song("同一句同一句", lyrics, lyrics, [{"text": "同一句"}])
        self.assertFalse(report["pass"])
        self.assertIn("逐句时间戳中存在缺失演唱", report["structure_issues"])

    def test_returned_lyrics_drift_fails_even_with_clean_asr(self):
        returned = self.lyrics.replace("一片云", "一朵云")
        report = clients.verify_song("小小的一片云，慢慢地走过来", self.lyrics, returned, self.timed)
        self.assertFalse(report["pass"])
        self.assertIn("接口返回歌词与原始锁定歌词不一致", report["structure_issues"])

    def test_extra_repeated_timed_line_fails(self):
        repeated = [self.timed[0], self.timed[0], self.timed[1]]
        report = clients.verify_song("小小的一片云，慢慢地走过来", self.lyrics, self.lyrics, repeated)
        self.assertFalse(report["pass"])
        self.assertTrue(report["extra_timed_lines"])


class RecoveryTests(unittest.TestCase):
    def test_asr_lineage_detects_missing_and_changed_audio(self):
        timed = [{"text": "看海", "start_ms": 0, "end_ms": 1000}]
        missing, mismatched = mv_from_song.asr_lineage_status({}, "看海", timed, "audio-hash")
        self.assertEqual(len(missing), 3)
        self.assertFalse(mismatched)
        report = {"song_sha256": "other", "lyrics_sha256": "x", "timed_lyrics_sha256": "y"}
        missing, mismatched = mv_from_song.asr_lineage_status(report, "看海", timed, "audio-hash")
        self.assertFalse(missing)
        self.assertIn("song_sha256", mismatched)

    def test_assembly_lineage_rejects_swapped_clean_master(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp).resolve()
            (workdir / "shot_01.mp4").write_bytes(b"shot")
            clean = workdir / "final_clean.mp4"
            clean.write_bytes(b"clean")
            assembly = mv_from_song.write_assembly_report(workdir, ["shot_01.mp4"], clean, "audio")
            reports = [{"video": "shot_01.mp4", "video_sha256": assembly["video_files"][0]["sha256"]}]
            mv_from_song.validate_assembly_lineage(assembly, reports, workdir, "audio", clean)
            clean.write_bytes(b"swapped")
            with self.assertRaisesRegex(ValueError, "干净母版"):
                mv_from_song.validate_assembly_lineage(assembly, reports, workdir, "audio", clean)

    def test_lyrics_cache_never_calls_llm(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            user = f"主题：海边\n请创作一首 {DEFAULT_MUSIC.max_song_seconds} 秒以内的中文叙事歌曲。"
            signature = pipeline._llm_signature(pipeline.lyrics_system(DEFAULT_MUSIC), user)
            cached = {
                "title": "海", "style_prompt": "民谣", "lyrics": "[Verse]\n看海", "_signature": signature,
            }
            atomic_write_json(workdir / "lyrics.json", cached)
            with patch.object(clients, "chat_text", side_effect=AssertionError("不得调用 LLM")):
                result = pipeline.step_write_lyrics("海边", workdir, DEFAULT_MUSIC)
            self.assertEqual(result["title"], "海")

    def test_storyboard_cache_preserves_legacy_array_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            plan = compile_execution_plan(90, None, DEFAULT_VIDEO, DEFAULT_MUSIC, PROFILES["draft"])
            lyrics = {"title": "海", "lyrics": "[Verse]\n看海"}
            bible = {"visual_style": "写实", "characters": "同一女孩"}
            song = {"task_id": "fake-song-task"}
            user = json.dumps({
                "song_title": lyrics["title"], "song_duration_sec": plan.song_duration_sec,
                "locked_lyrics": lyrics["lyrics"], "timed_lyrics": None,
                "visual_bible": bible, "shot_windows": plan.to_dict()["shot_windows"],
            }, ensure_ascii=False)
            signature = pipeline._llm_signature(pipeline.director_system(plan), user)
            shots = [{"name": "one", "prompt": "看海", "start_sec": 0, "end_sec": 90, "duration": 90}]
            atomic_write_json(workdir / "shots_manifest.json", {
                "schema_version": "mv-shots/v2", "signature": signature, "shots": shots,
            })
            with patch.object(clients, "chat_text", side_effect=AssertionError("不得调用 LLM")):
                result = pipeline.step_director(song, lyrics, bible, plan, workdir)
            self.assertEqual(result, shots)
            self.assertIsInstance(json.loads((workdir / "shots.json").read_text(encoding="utf-8")), list)

    def test_unavailable_vlm_requires_human_without_paid_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            shot = {"name": "one", "duration": 10, "prompt": "看海"}
            (workdir / "shot.mp4").write_bytes(b"offline-video")
            with (
                patch.object(qa, "probe_video", return_value={"duration": 10, "width": 1920, "height": 1080}),
                patch.object(qa, "_motion_warnings", return_value=[]),
                patch.object(qa, "_extract_frames", return_value=([], ["data:image/jpeg;base64,AA=="])),
                patch.object(clients, "chat_with_images", side_effect=RuntimeError("offline")),
            ):
                report = qa.review_shot(workdir / "shot.mp4", shot, workdir)
            self.assertFalse(report["pass"])
            self.assertFalse(report["retryable"])
            self.assertTrue(report["needs_human_review"])

    def test_invalid_vlm_json_retries_with_images_not_text_rewrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "shot.mp4").write_bytes(b"offline-video")
            with (
                patch.object(qa, "probe_video", return_value={"duration": 10, "width": 1920, "height": 1080}),
                patch.object(qa, "_motion_warnings", return_value=[]),
                patch.object(qa, "_extract_frames", return_value=([], [])),
                patch.object(clients, "chat_with_images", side_effect=[
                    '{"pass": true, "defects": []', '{"pass": true, "defects": []}',
                ]) as retry,
                patch.object(clients, "chat_text", side_effect=AssertionError("禁止纯文本改写评审")),
            ):
                report = qa.review_shot(workdir / "shot.mp4", {"duration": 10, "prompt": "看海"}, workdir)
            self.assertTrue(report["pass"])
            self.assertEqual(report["vlm_status"], "ok_retry")
            self.assertEqual(retry.call_count, 2)

    def test_contradictory_vlm_response_is_not_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "shot.mp4").write_bytes(b"offline-video")
            with (
                patch.object(qa, "probe_video", return_value={"duration": 10, "width": 1920, "height": 1080}),
                patch.object(qa, "_motion_warnings", return_value=[]),
                patch.object(qa, "_extract_frames", return_value=([], [])),
                patch.object(clients, "chat_with_images", return_value='{"pass": false, "defects": []}'),
            ):
                report = qa.review_shot(workdir / "shot.mp4", {"duration": 10, "prompt": "看海"}, workdir)
            self.assertFalse(report["pass"])
            self.assertTrue(report["needs_human_review"])
            self.assertTrue(report["vlm_status"].startswith("unavailable"))

    def test_people_check_missing_requires_human(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "shot.mp4").write_bytes(b"offline-video")
            shot = {"duration": 10, "prompt": "四人", "expected_people": {"total": 4, "male": 2, "female": 2}}
            with (
                patch.object(qa, "probe_video", return_value={"duration": 10, "width": 1920, "height": 1080}),
                patch.object(qa, "_motion_warnings", return_value=[]),
                patch.object(qa, "_extract_frames", return_value=([], [])),
                patch.object(clients, "chat_with_images", return_value='{"pass": true, "defects": []}'),
            ):
                report = qa.review_shot(workdir / "shot.mp4", shot, workdir)
            self.assertFalse(report["pass"])
            self.assertFalse(report["retryable"])
            self.assertTrue(report["needs_human_review"])

    def test_people_mismatch_does_not_auto_retry_video(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "shot.mp4").write_bytes(b"offline-video")
            shot = {"duration": 10, "prompt": "四人", "expected_people": {"total": 4, "male": 2, "female": 2}}
            response = '{"pass": true, "defects": [], "people_check": {"total_ok": false, "gender_ok": true, "identity_ok": true, "detail": "人数不符"}}'
            with (
                patch.object(qa, "probe_video", return_value={"duration": 10, "width": 1920, "height": 1080}),
                patch.object(qa, "_motion_warnings", return_value=[]),
                patch.object(qa, "_extract_frames", return_value=([], [])),
                patch.object(clients, "chat_with_images", return_value=response),
            ):
                report = qa.review_shot(workdir / "shot.mp4", shot, workdir)
            self.assertFalse(report["pass"])
            self.assertFalse(report["retryable"])
            self.assertEqual(report["vlm_status"], "people_mismatch")

    def test_valid_vlm_positive_path_is_reachable(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            (workdir / "shot.mp4").write_bytes(b"offline-video")
            with (
                patch.object(qa, "probe_video", return_value={"duration": 10, "width": 1920, "height": 1080}),
                patch.object(qa, "_motion_warnings", return_value=[]),
                patch.object(qa, "_extract_frames", return_value=([], [])),
                patch.object(clients, "chat_with_images", return_value='{"pass": true, "defects": []}'),
            ):
                report = qa.review_shot(workdir / "shot.mp4", {"duration": 10, "prompt": "看海"}, workdir)
            self.assertTrue(report["pass"])
            self.assertFalse(report["needs_human_review"])

    def test_system_exit_is_recorded_as_failed_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = RunLedger(Path(tmp))
            with self.assertRaises(SystemExit):
                with ledger.stage("music"):
                    raise SystemExit("quality failed")
            self.assertEqual(ledger.data["stages"]["music"]["status"], "failed")

    def test_ledger_preserves_previous_run_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            first = RunLedger(workdir, run_id="first", mode="generation")
            with first.stage("video"):
                pass
            second = RunLedger(workdir, run_id="second", mode="cache_replay")
            self.assertEqual(second.data["schema_version"], "mv-timing/v2")
            self.assertEqual(second.data["history"][0]["run_id"], "first")
            self.assertIn("video", second.data["history"][0]["stages"])

    def test_artifact_path_blocks_escape_and_rebinds_legacy_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            workdir = Path(tmp)
            self.assertEqual(
                pipeline._artifact_path(workdir, "/old/private/run/song.wav"), workdir.resolve() / "song.wav"
            )
            with self.assertRaisesRegex(ValueError, "逃逸"):
                pipeline._artifact_path(workdir, "../outside.wav")


if __name__ == "__main__":
    unittest.main()
