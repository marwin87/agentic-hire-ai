"""Progress of the latest CV ingestion per user, shown in the dashboard log.

ponytail: kept in process memory, so it is lost on restart and not shared between
workers. Move it to the database if either starts to matter.
"""

import time
from uuid import UUID

_started: dict[UUID, float] = {}
_lines: dict[UUID, list[dict[str, int | str]]] = {}


def start(user_id: UUID, message: str) -> None:
    """Begin a new log for the user, dropping the previous one."""
    _started[user_id] = time.monotonic()
    _lines[user_id] = []
    add(user_id, message)


def add(user_id: UUID, message: str) -> None:
    """Append a line. Only section names and counts belong here, never CV text."""
    elapsed_seconds = int(
        time.monotonic() - _started.setdefault(user_id, time.monotonic())
    )
    _lines.setdefault(user_id, []).append({"at": elapsed_seconds, "message": message})


def lines(user_id: UUID) -> list[dict[str, int | str]]:
    return list(_lines.get(user_id, []))
