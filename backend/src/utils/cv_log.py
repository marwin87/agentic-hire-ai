"""Progress of the latest CV ingestion per user, shown in the dashboard log.

ponytail: kept in process memory, so it is lost on restart and not shared between
workers. Move it to the database if either starts to matter.
"""

import threading
import time
from typing import Literal, TypedDict
from uuid import UUID

Stage = Literal["checking", "reading", "saving"]


class Progress(TypedDict):
    stage: Stage
    pages_done: int
    pages_total: int  # 0 for a DOCX file or a cached text


class CvProgress(Progress):
    elapsed_seconds: int
    stage_seconds: int  # since the last stage or page change


_progress: dict[UUID, Progress] = {}
_page_lock: threading.Lock = threading.Lock()  # pages finish in worker threads
_started: dict[UUID, float] = {}
_changed: dict[UUID, float] = {}
_lines: dict[UUID, list[dict[str, int | str]]] = {}


def start(user_id: UUID, message: str) -> None:
    """Begin a new log for the user, dropping the previous one."""
    _started[user_id] = time.monotonic()
    _lines[user_id] = []
    _progress[user_id] = {"stage": "checking", "pages_done": 0, "pages_total": 0}
    _changed[user_id] = _started[user_id]
    add(user_id, message)


def add(user_id: UUID, message: str) -> None:
    """Append a line. Only section names and counts belong here, never CV text."""
    elapsed_seconds = int(
        time.monotonic() - _started.setdefault(user_id, time.monotonic())
    )
    _lines.setdefault(user_id, []).append({"at": elapsed_seconds, "message": message})


def lines(user_id: UUID) -> list[dict[str, int | str]]:
    return list(_lines.get(user_id, []))


def set_stage(user_id: UUID, stage: Stage, pages_total: int | None = None) -> None:
    current = _progress.setdefault(
        user_id, {"stage": stage, "pages_done": 0, "pages_total": 0}
    )
    current["stage"] = stage
    _changed[user_id] = time.monotonic()
    if pages_total is not None:
        current["pages_total"] = pages_total


def page_done(user_id: UUID) -> None:
    with _page_lock:
        if user_id in _progress:
            _progress[user_id]["pages_done"] += 1
            _changed[user_id] = time.monotonic()


def progress(user_id: UUID) -> CvProgress | None:
    """Where the latest ingestion is; None if there was none since the restart."""
    if user_id not in _progress:
        return None
    now = time.monotonic()
    return {
        **_progress[user_id],
        "elapsed_seconds": int(now - _started[user_id]),
        "stage_seconds": int(now - _changed.get(user_id, now)),
    }
