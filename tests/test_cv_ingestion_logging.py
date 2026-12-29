"""A provider error with braces in it must not crash the error logging itself."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from src.api.routes.cv import _ingest_cv_background


def test_ingestion_failure_with_braces_is_logged_not_raised() -> None:
    manager = MagicMock()
    manager.ingest_cv_async = AsyncMock(
        side_effect=RuntimeError("Error code: 402 - {'error': {'code': 402}}")
    )
    session = AsyncMock()
    cv_file = MagicMock(ingestion_error=None)
    session.get.return_value = cv_file
    factory = MagicMock()
    factory.return_value.__aenter__.return_value = session

    with patch("src.api.routes.cv.get_session_factory", return_value=factory):
        asyncio.run(_ingest_cv_background(uuid4(), "cv.pdf", manager))

    assert cv_file.ingestion_error == "CV processing failed. Please try again."
