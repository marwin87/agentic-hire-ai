"""CV chunks are tagged with the embedding model and searched by it."""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from langchain_core.documents import Document

from src.tools.vectordb import CVVectorManager


def _manager(cache_dir: str) -> CVVectorManager:
    embeddings = MagicMock()
    embeddings.embed_query.return_value = [0.1]
    embeddings.aembed_query = AsyncMock(return_value=[0.1])
    return CVVectorManager(
        MagicMock(), embeddings, uuid4(), cache_dir, embedding_model="bge-m3"
    )


async def test_stored_chunks_name_their_model(tmp_path: str) -> None:
    with (
        patch("src.tools.vectordb.get_session_factory"),
        patch("src.tools.vectordb.CVEmbeddingRepository") as repository,
    ):
        repository.delete_by_user = AsyncMock()
        repository.bulk_insert = AsyncMock()
        await _manager(str(tmp_path))._store_chunks([Document(page_content="x")])
    rows = repository.bulk_insert.call_args.args[1]
    assert [row.embedding_model for row in rows] == ["bge-m3"]


async def test_search_asks_for_the_same_model(tmp_path: str) -> None:
    with (
        patch("src.tools.vectordb.get_session_factory"),
        patch("src.tools.vectordb.CVEmbeddingRepository") as repository,
    ):
        repository.search_by_user_and_query = AsyncMock(return_value=[])
        await _manager(str(tmp_path)).get_context_async("python")
    call = repository.search_by_user_and_query.call_args
    assert call.kwargs["embedding_model"] == "bge-m3"
