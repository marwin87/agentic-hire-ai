"""The previous CV must survive until the new one has been read successfully."""

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from src.api.routes.cv import _ingest_cv_background, cv_status

REPO: str = "src.api.routes.cv.CVFileRepository"


def files(tmp_path: Path, user_id: Any) -> tuple[Path, Path, Path, Path]:
    old = tmp_path / "resume_20260101_000000.docx"
    new = tmp_path / "resume_20260202_000000.pdf"
    old_text = tmp_path / f"cv_text_{user_id}_oldhash.md"
    new_text = tmp_path / f"cv_text_{user_id}_newhash.md"
    for path in (old, new, old_text, new_text):
        path.write_text("x")
    return old, new, old_text, new_text


def run_ingestion(new: Path, user_id: Any, old: Path, error: Any = None) -> AsyncMock:
    manager = MagicMock(user_id=user_id)
    manager.ingest_cv_async = AsyncMock(side_effect=error)
    session = AsyncMock()
    session.get.return_value = MagicMock(
        user_id=user_id, file_hash="newhash", ingestion_error=None
    )
    factory = MagicMock()
    factory.return_value.__aenter__.return_value = session
    with (
        patch("src.api.routes.cv.get_session_factory", return_value=factory),
        patch(
            f"{REPO}.list_older",
            AsyncMock(return_value=[MagicMock(file_path=str(old))]),
        ),
    ):
        asyncio.run(_ingest_cv_background(uuid4(), str(new), manager))
    return session


def test_successful_read_removes_the_previous_cv(tmp_path: Path) -> None:
    user_id = uuid4()
    old, new, old_text, new_text = files(tmp_path, user_id)

    session = run_ingestion(new, user_id, old)

    assert not old.exists() and not old_text.exists()
    assert new.exists() and new_text.exists()
    session.delete.assert_awaited_once()


def test_failed_read_keeps_the_previous_cv(tmp_path: Path) -> None:
    user_id = uuid4()
    old, new, old_text, _ = files(tmp_path, user_id)

    session = run_ingestion(new, user_id, old, error=RuntimeError("402"))

    assert old.exists() and old_text.exists()
    session.delete.assert_not_awaited()


def test_status_of_a_failed_upload_names_the_cv_still_in_use() -> None:
    failed = MagicMock(file_path="d/new.pdf", ingestion_error="boom", ingested_at=None)
    previous = MagicMock(file_path="d/old.docx")
    with (
        patch(f"{REPO}.get_latest_by_user", AsyncMock(return_value=failed)),
        patch(f"{REPO}.get_latest_ingested", AsyncMock(return_value=previous)),
    ):
        body = asyncio.run(cv_status(user=MagicMock(), session=AsyncMock()))

    assert body["ingestion_status"] == "failed"
    assert body["previous_filename"] == "old.docx"
