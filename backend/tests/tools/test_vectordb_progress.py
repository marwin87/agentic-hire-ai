"""Reading a PDF reports which stage it is at."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from src.tools.vectordb import CVVectorManager
from src.utils import cv_log


async def test_pdf_reading_counts_the_pages(tmp_path: str) -> None:
    vision = MagicMock()
    vision.invoke.return_value = MagicMock(content="text")
    manager = CVVectorManager(vision, MagicMock(), uuid4(), str(tmp_path))
    cv_log.start(manager.user_id, "Received your PDF file")
    stages: list[str] = []

    def check(_: str) -> None:
        stages.append(str(cv_log.progress(manager.user_id)))

    with (
        patch.object(manager, "_pdf_to_base64_images", return_value=["a", "b"]),
        patch.object(manager, "_detect_if_cv", side_effect=check),
    ):
        await manager._read_pdf("cv.pdf")

    progress = cv_log.progress(manager.user_id)
    assert "'checking'" in stages[0] and "'pages_total': 2" in stages[0]
    assert progress is not None
    assert (progress["stage"], progress["pages_done"]) == ("reading", 2)


async def test_saving_is_the_last_stage(tmp_path: str) -> None:
    manager = CVVectorManager(MagicMock(), MagicMock(), uuid4(), str(tmp_path))
    cv_log.start(manager.user_id, "Received your PDF file")

    with (
        patch("src.tools.vectordb.get_session_factory"),
        patch("src.tools.vectordb.CVEmbeddingRepository") as repository,
    ):
        repository.delete_by_user = AsyncMock()
        repository.bulk_insert = AsyncMock()
        await manager._store_chunks([])

    progress = cv_log.progress(manager.user_id)
    assert progress is not None and progress["stage"] == "saving"
