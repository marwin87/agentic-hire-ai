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


def test_progress_follows_the_stages() -> None:
    user_id = uuid4()
    assert cv_log.progress(user_id) is None

    cv_log.start(user_id, "Received your PDF file")
    cv_log.set_stage(user_id, "checking", pages_total=3)
    cv_log.set_stage(user_id, "reading")
    cv_log.page_done(user_id)
    progress = cv_log.progress(user_id)

    assert progress is not None
    assert (progress["stage"], progress["pages_done"], progress["pages_total"]) == (
        "reading",
        1,
        3,
    )
    assert progress["elapsed_seconds"] >= 0


def test_a_new_upload_starts_the_progress_over() -> None:
    user_id = uuid4()
    cv_log.start(user_id, "first")
    cv_log.set_stage(user_id, "saving", pages_total=2)

    cv_log.start(user_id, "second")

    progress = cv_log.progress(user_id)
    assert progress is not None
    assert (progress["stage"], progress["pages_total"]) == ("checking", 0)


def test_stage_seconds_restart_with_every_step() -> None:
    user_id = uuid4()
    with patch("src.utils.cv_log.time.monotonic", return_value=100.0):
        cv_log.start(user_id, "Received your PDF file")
        cv_log.set_stage(user_id, "reading", pages_total=2)
    with patch("src.utils.cv_log.time.monotonic", return_value=170.0):
        waiting = cv_log.progress(user_id)
        cv_log.page_done(user_id)
        after_page = cv_log.progress(user_id)

    assert waiting is not None and after_page is not None
    assert (waiting["stage_seconds"], after_page["stage_seconds"]) == (70, 0)
    assert after_page["elapsed_seconds"] == 70
