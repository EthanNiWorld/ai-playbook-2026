from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import clients  # noqa: E402
from capabilities import VideoCapabilities  # noqa: E402
from runtime import read_task_id  # noqa: E402


class FakeResponse:
    status_code = 200

    def json(self):
        return {"output": {"task_id": "fake-video-task"}}


class BrokenResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        return None

    def iter_content(self, _chunk_size):
        yield b"partial"
        raise requests.RequestException("https://signed.example.invalid/video?token=secret")


class OfflineClientTests(unittest.TestCase):
    def test_reference_route_uses_declared_capabilities(self):
        caps = VideoCapabilities(
            model="future-video", supports_negative_prompt=False, supports_prompt_extend=False,
            supports_audio=False, supports_watermark=False,
        )
        with (
            patch.object(clients.config, "load_credentials", return_value=("fake", "https://example.invalid", "https://example.invalid/v1")),
            patch.object(clients.requests, "post", return_value=FakeResponse()) as post,
            patch.object(clients, "_wait_task", return_value={"output": {"video_url": "https://example.invalid/video"}}),
            patch.object(clients, "download", return_value=Path("shot.mp4")),
        ):
            clients.generate_shot(
                "测试", 10, Path("."), "shot", reference_images=["data:image/jpeg;base64,AA=="],
                capabilities=caps,
            )
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "future-video")
        self.assertEqual(payload["input"]["media"][0]["type"], "reference_image")
        self.assertEqual(payload["parameters"]["reference_task_type"], "reference")
        self.assertNotIn("negative_prompt", payload["parameters"])
        self.assertNotIn("audio", payload["parameters"])

    def test_first_frame_and_reference_images_are_mutually_exclusive(self):
        with self.assertRaisesRegex(ValueError, "不能组合"):
            clients.generate_shot(
                "测试", 10, Path("."), "shot", first_frame="frame",
                reference_images=["reference"], capabilities=VideoCapabilities(model="future-video"),
            )

    def test_failed_task_retains_id_for_observability(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "shot_task.json"
            with (
                patch.object(clients.config, "load_credentials", return_value=("fake", "https://example.invalid", "https://example.invalid/v1")),
                patch.object(clients.requests, "post", return_value=FakeResponse()),
                patch.object(clients, "_wait_task", side_effect=clients.TaskTerminalError("failed")),
            ):
                with self.assertRaises(RuntimeError):
                    clients.generate_shot(
                        "测试", 10, Path(tmp), "shot", task_state_path=state_path, signature="sig",
                    )
            state = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertEqual(state["task_id"], "fake-video-task")
            self.assertEqual(state["status"], "FAILED")
            self.assertEqual(state["signature"], "sig")

    def test_poll_timeout_resumes_same_task_without_second_post(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "shot_task.json"
            with (
                patch.object(clients.config, "load_credentials", return_value=("fake", "https://example.invalid", "https://example.invalid/v1")),
                patch.object(clients.requests, "post", return_value=FakeResponse()),
                patch.object(clients, "_wait_task", side_effect=clients.TaskPollTimeout("timeout")),
            ):
                with self.assertRaises(clients.TaskPollTimeout):
                    clients.generate_shot("测试", 10, Path(tmp), "shot", task_state_path=state_path, signature="sig")
            self.assertEqual(read_task_id(state_path, "sig"), "fake-video-task")

            with (
                patch.object(clients.config, "load_credentials", return_value=("fake", "https://example.invalid", "https://example.invalid/v1")),
                patch.object(clients.requests, "post") as post,
                patch.object(clients, "_wait_task", return_value={"output": {"video_url": "https://example.invalid/video"}}),
                patch.object(clients, "download", return_value=Path("shot.mp4")),
            ):
                clients.generate_shot(
                    "测试", 10, Path(tmp), "shot", existing_task_id="fake-video-task",
                    task_state_path=state_path, signature="sig",
                )
            post.assert_not_called()

    def test_download_failure_preserves_old_file_and_hides_signed_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "shot.mp4"
            target.write_bytes(b"complete-old-file")
            with patch.object(clients.requests, "get", return_value=BrokenResponse()):
                with self.assertRaises(RuntimeError) as caught:
                    clients.download("https://signed.example.invalid/video?token=secret", target)
            self.assertEqual(target.read_bytes(), b"complete-old-file")
            self.assertFalse(target.with_name(target.name + ".part").exists())
            self.assertNotIn("signed.example", str(caught.exception))
            self.assertNotIn("token=secret", str(caught.exception))

    def test_effective_video_signature_covers_negative_prompt(self):
        caps = VideoCapabilities(model="future-video")
        with patch.object(clients.config, "NEGATIVE_PROMPT", "one"):
            first = clients.video_request_signature("测试", 10, "1080P", caps)
        with patch.object(clients.config, "NEGATIVE_PROMPT", "two"):
            second = clients.video_request_signature("测试", 10, "1080P", caps)
        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
