"""Behaviour of CV ingestion: reading, chunking and storing."""

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.config.settings import config
from src.tools.vectordb import CVDetectionResult, CVVectorManager
from src.utils import cv_log

PAGE = (
    "# Jane Doe\n\n## Experience\n\n### Dev at Acme\nBuilt APIs\n\n"
    "### Intern at Beta\nWrote tests\n\n## Skills\n\nPython"
)


@pytest.fixture
def stored() -> Iterator[list[str]]:
    """Chunks that would be written to pgvector."""
    chunks: list[str] = []

    async def bulk_insert(session: object, embeddings: list) -> None:
        chunks.extend(row.chunk_text for row in embeddings)

    with (
        patch("src.tools.vectordb.get_session_factory"),
        patch("src.tools.vectordb.CVEmbeddingRepository") as repository,
    ):
        repository.delete_by_user = AsyncMock()
        repository.bulk_insert = bulk_insert
        yield chunks


def build_manager(cache_dir: Path) -> CVVectorManager:
    vision = MagicMock()
    vision.invoke.return_value = MagicMock(content=PAGE)
    vision.with_structured_output.return_value.invoke.return_value = CVDetectionResult(
        is_cv=True, reason="cv"
    )
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.0]
    return CVVectorManager(vision, embeddings, uuid4(), str(cache_dir))


async def test_pdf_is_transcribed_chunked_stored_and_cached(
    tmp_path: Path, stored: list[str]
) -> None:
    cv = tmp_path / "cv.pdf"
    cv.write_bytes(b"%PDF fake")
    manager = build_manager(tmp_path)
    cv_log.start(manager.user_id, "start")

    with patch.object(CVVectorManager, "_pdf_to_base64_images", return_value=["img"]):
        result = await manager.ingest_cv_async(str(cv))

    assert result["chunks_stored"] == len(stored) == 4
    assert stored == [
        "# Jane Doe  \n## Experience",
        "### Dev at Acme\nBuilt APIs",
        "### Intern at Beta\nWrote tests",
        "## Skills  \nPython",
    ]
    messages = [line["message"] for line in cv_log.lines(manager.user_id)]
    assert "Split into 4 chunks: Experience 3, Skills 1" in messages
    assert len(list(tmp_path.glob("cv_text_*.md"))) == 1

    # the same file again: read from the text cache, no vision call
    manager.vision_model.invoke.reset_mock()
    first_run = list(stored)
    stored.clear()
    await manager.ingest_cv_async(str(cv))
    manager.vision_model.invoke.assert_not_called()
    assert stored == first_run


async def test_long_experience_entry_is_split_further(
    tmp_path: Path, stored: list[str]
) -> None:
    cv = tmp_path / "cv.docx"
    cv.write_bytes(b"docx")
    text = "## Experience\n\n### Dev\n" + "Built services. " * 100

    with patch.object(CVVectorManager, "_docx_to_markdown", return_value=text):
        await build_manager(tmp_path).ingest_cv_async(str(cv))

    assert len(stored) > 1
    assert max(map(len, stored)) <= config.rag_chunk_size


async def test_docx_without_text_is_rejected(tmp_path: Path) -> None:
    cv = tmp_path / "cv.docx"
    cv.write_bytes(b"docx")

    with (
        patch.object(CVVectorManager, "_docx_to_markdown", return_value="short"),
        pytest.raises(ValueError, match="no extractable text"),
    ):
        await build_manager(tmp_path).ingest_cv_async(str(cv))
