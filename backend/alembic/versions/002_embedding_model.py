"""remember which model made each CV embedding

Revision ID: 002
Revises: 001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from src.config.settings import config

revision: str = "002"
down_revision: str | Sequence[str] | None = "001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Allow any vector size and record the model behind each vector."""
    op.add_column(
        "cv_embeddings",
        sa.Column("embedding_model", sa.String(255), nullable=False, server_default=""),
    )
    # everything stored so far came from OpenRouter
    op.execute(
        sa.text("UPDATE cv_embeddings SET embedding_model = :model").bindparams(
            model=config.embedded_model_name
        )
    )
    op.execute("ALTER TABLE cv_embeddings ALTER COLUMN embedding TYPE vector")


def downgrade() -> None:
    """Back to 1536 dimensions; vectors of other sizes cannot be kept."""
    op.execute("DELETE FROM cv_embeddings WHERE vector_dims(embedding) <> 1536")
    op.execute("ALTER TABLE cv_embeddings ALTER COLUMN embedding TYPE vector(1536)")
    op.drop_column("cv_embeddings", "embedding_model")
