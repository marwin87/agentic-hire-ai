"""SQLAlchemy ORM models for PostgreSQL + pgvector."""

from collections.abc import Sequence
from datetime import datetime, UTC
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector  # type: ignore[import-untyped]
from sqlalchemy import (
    String,
    DateTime,
    Text,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """Base class of all ORM models."""


class User(Base):
    """User account model for authentication and isolation."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email})>"


class CVFile(Base):
    """CV file metadata for user-uploaded resume PDFs."""

    __tablename__ = "cv_files"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    file_path: Mapped[str] = mapped_column(String(512))
    file_hash: Mapped[str] = mapped_column(String(64))
    ingested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ingestion_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now
    )

    def __repr__(self) -> str:
        return f"<CVFile(id={self.id}, user_id={self.user_id})>"


class CVEmbedding(Base):
    """CV text chunks and their pgvector embeddings for semantic search."""

    __tablename__ = "cv_embeddings"
    __table_args__ = (Index("ix_cv_embeddings_user_id", "user_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    chunk_text: Mapped[str] = mapped_column(Text)
    # no fixed size: each embedding model has its own
    embedding: Mapped[Sequence[float]] = mapped_column(Vector())
    embedding_model: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=_utc_now
    )

    def __repr__(self) -> str:
        return f"<CVEmbedding(id={self.id}, user_id={self.user_id})>"


class Job(Base):
    """Job postings discovered by Scout agent, scoped per user."""

    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_user_id", "user_id"),
        Index("ix_jobs_url", "url"),
    )

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(255))
    company: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(String(512))
    salary_range: Mapped[str | None] = mapped_column(String(100))
    discovered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=_utc_now
    )
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=_utc_now
    )

    def __repr__(self) -> str:
        return f"<Job(id={self.id}, user_id={self.user_id}, title={self.title})>"


class Evaluation(Base):
    """Job match scores and evaluations from Orchestrator and Tailor agents."""

    __tablename__ = "evaluations"
    __table_args__ = (
        Index("ix_evaluations_user_id", "user_id"),
        Index("ix_evaluations_job_id", "job_id"),
        UniqueConstraint("user_id", "job_id", name="uq_evaluations_user_job"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    job_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("jobs.id", ondelete="CASCADE")
    )
    match_score: Mapped[float]
    orchestrator_reasoning: Mapped[str | None] = mapped_column(Text)
    tailor_summary: Mapped[str | None] = mapped_column(Text)
    evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=_utc_now
    )

    def __repr__(self) -> str:
        return (
            f"<Evaluation(id={self.id}, user_id={self.user_id}, job_id={self.job_id})>"
        )
