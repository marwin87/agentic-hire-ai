"""The dashboard log tells the user what happens to the CV and what RAG returns."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from src.agents.orchestrator import describe_context
from src.tools.vectordb import CVVectorManager
from src.utils import cv_log

CV_TEXT: str = (
    "# Jane Doe\n## Skills\nPython, FastAPI, pgvector and more\n"
    "## Education\nWarsaw University of Technology, computer science"
)


def test_ingestion_reports_each_stage_without_cv_text(tmp_path: Path) -> None:
    user_id = uuid4()
    path = tmp_path / "cv.docx"
    path.write_bytes(b"x")
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.0]
    manager = CVVectorManager(MagicMock(), embeddings, user_id, str(tmp_path))
    factory = MagicMock()
    factory.return_value.__aenter__.return_value = AsyncMock()
    repository_path = "src.tools.vectordb.CVEmbeddingRepository"

    with (
        patch.object(CVVectorManager, "_docx_to_markdown", return_value=CV_TEXT),
        patch.object(CVVectorManager, "_detect_if_cv_from_text"),
        patch("src.tools.vectordb.get_session_factory", return_value=factory),
        patch(f"{repository_path}.delete_by_user", AsyncMock()),
        patch(f"{repository_path}.bulk_insert", AsyncMock()),
    ):
        cv_log.start(user_id, "Received")
        asyncio.run(manager.ingest_cv_async(str(path)))

    text = "\n".join(str(line["message"]) for line in cv_log.lines(user_id))
    for expected in (
        "looks like a CV",
        "Split into",
        "Skills 1",
        "Embedding",
        "pgvector",
    ):
        assert expected in text
    assert "Jane Doe" not in text and "Warsaw" not in text


def test_retrieved_fragments_are_described_by_count_and_section() -> None:
    context = "## Skills\nPython\n---\n### Developer at X\n---\n## Education\nMSc"
    assert describe_context(context) == "Retrieved 3 CV fragments (Skills, Education)"
    assert describe_context("") == "No CV context found, scoring the offer alone"
