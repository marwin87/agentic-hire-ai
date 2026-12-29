"""Demo data for the demo stack. demo_stack.py runs this inside its API container.

Replaces the demo user's jobs and CV record. Dates are relative to today.
The companies are made up.
"""

import asyncio
import json
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from src.config.settings import config
from src.db import close_db, get_session_factory, init_db
from src.db.models import CVFile, Evaluation, Job, User


async def seed(email: str, jobs: list[tuple[str, str, float]]) -> None:
    await init_db(config)
    now = datetime.now(UTC)
    async with get_session_factory()() as session:
        user_id = (
            await session.execute(select(User.id).where(User.email == email))
        ).scalar_one()
        await session.execute(delete(Job).where(Job.user_id == user_id))
        await session.execute(delete(CVFile).where(CVFile.user_id == user_id))
        session.add(
            CVFile(
                user_id=user_id,
                file_path=f"{config.cv_upload_dir}/{user_id}/demo_cv.pdf",
                file_hash="demo",
                ingested_at=now - timedelta(days=3),
            )
        )
        for index, (title, company, score) in enumerate(jobs):
            found = now - timedelta(days=index // 2, hours=index + 1)
            session.add(
                Job(
                    id=f"job-{index}",
                    user_id=user_id,
                    title=title,
                    company=company,
                    url=f"https://example.com/jobs/{index}",
                    discovered_at=found,
                    created_at=found,
                )
            )
            await session.flush()
            session.add(
                Evaluation(
                    user_id=user_id,
                    job_id=f"job-{index}",
                    match_score=score,
                    evaluated_at=found,
                )
            )
        await session.commit()
    await close_db()
    print(f"seeded {len(jobs)} jobs for {email}")


if __name__ == "__main__":
    data = json.loads(sys.argv[1])
    asyncio.run(seed(data["email"], data["jobs"]))
