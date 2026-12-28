"""可恢复任务状态、内容指纹与线程安全的分阶段耗时账本。"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def stable_hash(payload: object) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_task_id(path: Path, signature: str) -> str | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if data.get("signature") != signature:
        return None
    if data.get("status") not in {"SUBMITTED", "RUNNING", "SUCCEEDED", "POLL_TIMEOUT", "POLL_UNKNOWN"}:
        return None
    return data.get("task_id")


def reject_legacy_task(path: Path) -> None:
    """旧任务没有请求指纹，禁止静默重提造成重复计费。"""
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    if data.get("task_id") and not data.get("signature"):
        raise RuntimeError(f"{path.name} 是旧版未签名任务，禁止自动重提；请换新输出目录或手工迁移")


def write_task_state(path: Path, *, task_id: str, signature: str, model: str,
                     status: str, artifact: str | None = None, error_type: str | None = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    try:
        previous = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        previous = {}
    payload = {
        "schema_version": "mv-task/v1",
        "task_id": task_id,
        "signature": signature,
        "model": model,
        "status": status,
        "created_at": previous.get("created_at") or previous.get("updated_at") or now,
        "updated_at": now,
    }
    if status in {"SUCCEEDED", "FAILED"}:
        payload["completed_at"] = previous.get("completed_at") or now
    if artifact:
        payload["artifact"] = artifact
    if error_type:
        payload["error_type"] = error_type
    atomic_write_json(path, payload)


class RunLedger:
    def __init__(self, workdir: Path, run_id: str | None = None, mode: str = "production"):
        self.path = workdir / "timings.json"
        try:
            previous = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}
        history = list(previous.get("history") or [])
        if previous.get("stages") or previous.get("run_id"):
            history.append({
                "run_id": previous.get("run_id"),
                "mode": previous.get("mode", "legacy"),
                "stages": previous["stages"],
            })
        self.data = {
            "schema_version": "mv-timing/v2",
            "run_id": run_id,
            "mode": mode,
            "stages": {},
            "history": history[-50:],
        }
        self._lock = threading.Lock()

    @contextmanager
    def stage(self, name: str):
        started = time.perf_counter()
        started_at = datetime.now(timezone.utc).isoformat()
        status = "succeeded"
        try:
            yield
        except BaseException:
            status = "failed"
            raise
        finally:
            elapsed = round(time.perf_counter() - started, 3)
            with self._lock:
                self.data["stages"][name] = {
                    "status": status,
                    "started_at": started_at,
                    "elapsed_sec": elapsed,
                }
                atomic_write_json(self.path, self.data)
