"""Vectors of different sizes can live in one table and are kept apart."""

from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import CVEmbedding
from src.db.repositories import CVEmbeddingRepository, UserRepository


async def test_models_with_different_sizes_are_kept_apart(
    real_session: AsyncSession,
) -> None:
    user = await UserRepository.create(real_session, "dims@example.com", "hash")
    rows = [
        CVEmbedding(
            user_id=user.id,
            chunk_text=model,
            embedding=[0.1] * size,
            embedding_model=model,
        )
        for model, size in [("cloud", 1536), ("local", 1024)]
    ]
    await CVEmbeddingRepository.bulk_insert(real_session, rows)

    found = await CVEmbeddingRepository.search_by_user_and_query(
        real_session, user.id, [0.1] * 1024, limit=5, embedding_model="local"
    )

    assert [row.chunk_text for row in found] == ["local"]
    assert await CVEmbeddingRepository.has_other_model(real_session, user.id, "local")
