"""Test-support endpoints — only active when debug_mode is enabled.

They act without login, so there are two guards: main.py registers the router
only in debug_mode (and production refuses that mode), and every request checks
debug_mode again.
"""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.dependencies import get_db
from src.config.settings import config
from src.db import CVFile, Job, User

router = APIRouter(prefix="/api/internal", tags=["testing"])


class TestEmailRequest(BaseModel):
    email: EmailStr


def _require_debug() -> None:
    if not config.debug_mode:
        raise HTTPException(status_code=404, detail="Not found")


async def _resolve_user(email: str, session: AsyncSession) -> User:
    result = await session.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.delete("/test-users", status_code=204)
async def delete_test_user(
    body: TestEmailRequest,
    session: AsyncSession = Depends(get_db),
    _: None = Depends(_require_debug),
) -> None:
    """Hard-delete a test user by email.

    Cascades to all related rows (cv_chunks, jobs, evaluations) via DB-level
    ON DELETE CASCADE. Intended for E2E test teardown only.
    """
    await session.execute(delete(User).where(User.email == body.email))
    await session.commit()


@router.post("/test-jobs", status_code=204)
async def seed_test_job(
    body: TestEmailRequest,
    session: AsyncSession = Depends(get_db),
    _: None = Depends(_require_debug),
) -> None:
    """Insert one synthetic Job row for a test user.

    Lets E2E tests seed User A's data without running the full workflow.
    """
    user = await _resolve_user(body.email, session)
    job = Job(
        id=f"test-job-{uuid4().hex}",
        user_id=user.id,
        title="Test Job (E2E seed)",
        company="Test Corp",
        url="https://example.com/test-job",
    )
    session.add(job)
    await session.commit()


@router.post("/test-cv-file", status_code=204)
async def seed_test_cv_file(
    body: TestEmailRequest,
    session: AsyncSession = Depends(get_db),
    _: None = Depends(_require_debug),
) -> None:
    """Insert one synthetic CVFile row for a test user.

    Flips has_cv to true in the CV status endpoint without a real upload.
    file_hash uses a uuid suffix to avoid unique-constraint collisions
    across parallel test runs.
    """
    user = await _resolve_user(body.email, session)
    cv_file = CVFile(
        user_id=user.id,
        file_path="test/synthetic-cv.pdf",
        file_hash=f"test-{uuid4().hex[:8]}",
    )
    session.add(cv_file)
    await session.commit()
