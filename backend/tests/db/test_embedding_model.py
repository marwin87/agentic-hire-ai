"""CV embeddings of different models are never compared."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from src.api.dependencies import REUPLOAD_MESSAGE, needs_reupload, require_current_cv
from src.api.routes.cv import cv_status
from src.db.repositories import CVEmbeddingRepository
from src.utils import cv_log


def _session(found: object = None) -> AsyncMock:
    result = MagicMock()
    result.scalar_one_or_none.return_value = found
    result.scalars.return_value.all.return_value = []
    return AsyncMock(execute=AsyncMock(return_value=result))


async def test_search_reads_only_the_current_model() -> None:
    session = _session()
    await CVEmbeddingRepository.search_by_user_and_query(
        session, uuid4(), [0.1], limit=1, embedding_model="bge-m3"
    )
    statement = session.execute.call_args.args[0]
    assert "embedding_model" in str(statement.whereclause)


async def test_needs_reupload_when_another_model_was_used() -> None:
    assert await needs_reupload(_session(found=uuid4()), uuid4()) is True
    assert await needs_reupload(_session(), uuid4()) is False


async def test_unknown_provider_does_not_ask_for_a_new_upload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.config.settings.config.llm_provider", "olama")
    assert await needs_reupload(_session(found=uuid4()), uuid4()) is False


async def test_search_is_refused_until_the_cv_is_uploaded_again() -> None:
    with (
        patch("src.api.dependencies.needs_reupload", AsyncMock(return_value=True)),
        pytest.raises(HTTPException) as raised,
    ):
        await require_current_cv(user=MagicMock(id=uuid4()), session=AsyncMock())
    assert raised.value.status_code == 409
    assert raised.value.detail == REUPLOAD_MESSAGE


@pytest.mark.parametrize(
    ("error", "shown"), [(None, REUPLOAD_MESSAGE), ("Not a CV.", "Not a CV.")]
)
async def test_cv_status_asks_for_a_new_upload(error: str | None, shown: str) -> None:
    cv_file = MagicMock(file_path="/x/resume.pdf", ingestion_error=error)
    with (
        patch(
            "src.api.routes.cv.CVFileRepository.get_latest_by_user",
            AsyncMock(return_value=cv_file),
        ),
        patch("src.api.routes.cv.needs_reupload", AsyncMock(return_value=True)),
    ):
        result = await cv_status(user=MagicMock(id=uuid4()), session=AsyncMock())
    assert result.ingestion_status == "failed"
    assert result.ingestion_error == shown
    assert result.previous_filename is None


@pytest.mark.parametrize(("ingested_at", "shown"), [(None, True), ("2026", False)])
async def test_cv_status_reports_progress_only_while_processing(
    ingested_at: str | None, shown: bool
) -> None:
    user = MagicMock(id=uuid4())
    cv_log.start(user.id, "Received your PDF file")
    cv_file = MagicMock(
        file_path="/x/resume.pdf", ingestion_error=None, ingested_at=ingested_at
    )
    with (
        patch(
            "src.api.routes.cv.CVFileRepository.get_latest_by_user",
            AsyncMock(return_value=cv_file),
        ),
        patch("src.api.routes.cv.needs_reupload", AsyncMock(return_value=False)),
    ):
        result = await cv_status(user=user, session=AsyncMock())
    assert (result.progress is not None) is shown
