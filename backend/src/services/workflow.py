"""The job search use case, shared by the plain and the streaming endpoint."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.schemas import (
    OrchestrateJobResult,
    OrchestrateRequest,
    OrchestrateResponse,
)
from src.config.settings import config
from src.db import EvaluationRepository, Job, JobRepository
from src.schema.state import AgenticHireState, Application, JobOffer
from src.tools.vectordb import CVVectorManager


async def load_cv_context(
    vector_manager: CVVectorManager, criteria: str | None, user_id: UUID
) -> str:
    """CV fragments relevant to the search; empty when they cannot be read."""
    try:
        cv_context = await vector_manager.get_context_async(
            criteria or "job requirements"
        )
    except KeyError:
        logger.warning(f"CV not found for user {user_id}; continuing without it")
        return ""
    except Exception as error:
        # CV retrieval failure is recoverable
        logger.opt(exception=True).error(
            f"CV context retrieval failed (non-critical): "
            f"{type(error).__name__}: {error!r}"
        )
        return ""
    logger.debug(f"CV context retrieved: {len(cv_context)} characters")
    return cv_context


def _summary_of(applications: dict[str, Application], job_id: str) -> str:
    application = applications.get(job_id)
    return application["found_job_offer"] if application else ""


def build_initial_state(
    request: OrchestrateRequest, user_id: UUID, cv_context: str
) -> AgenticHireState:
    return {
        "user_id": user_id,
        "resume_context": cv_context,
        "target_criteria": request.criteria or "",
        "found_jobs": [],
        "valid_jobs": request.jobs or [],
        "shortlisted_jobs": [],
        "rejected_jobs": [],
        "applications": {},
        "status": "Starting orchestration...",
        "max_offers": len(request.jobs) if request.jobs else config.max_valid_offers,
        "scout_runs": 0,
        "seen_jobs": [],
        "score_threshold": request.score_threshold,
    }


async def persist_results(
    session: AsyncSession, user_id: UUID, results: Mapping[str, Any]
) -> None:
    """Save offers and evaluations. A failure is logged, never raised."""
    jobs: list[JobOffer] = results.get("valid_jobs", [])
    shortlisted: list[JobOffer] = results.get("shortlisted_jobs", [])
    applications: dict[str, Application] = results.get("applications", {})

    try:
        # Jobs must be written before evaluations (FK constraint)
        for job in jobs:
            await JobRepository.create_or_update(
                session,
                Job(
                    id=job.id,
                    user_id=user_id,
                    title=job.title,
                    company=job.company,
                    description=job.description,
                    url=job.url,
                    salary_range=job.salary_range,
                ),
            )
        for job in shortlisted:
            await EvaluationRepository.upsert(
                session,
                user_id=user_id,
                job_id=job.id,
                match_score=job.match_score,
                orchestrator_reasoning=job.analysis or None,
                tailor_summary=_summary_of(applications, job.id) or None,
            )
        await session.commit()
        logger.info(f"Persisted {len(jobs)} jobs, {len(shortlisted)} evaluations")
    except Exception as error:
        await session.rollback()
        logger.opt(exception=True).error(
            f"Persistence failed (non-critical): {type(error).__name__}: {error!r}"
        )


def _job_result(job: JobOffer, **extra: Any) -> OrchestrateJobResult:
    return OrchestrateJobResult(
        id=job.id,
        title=job.title,
        company=job.company,
        url=job.url,
        match_score=job.match_score,
        analysis=job.analysis,
        error=None,
        **extra,
    )


def build_response(
    results: Mapping[str, Any], score_threshold: float, *, include_unscored: bool
) -> OrchestrateResponse:
    """Turn the workflow's state into the API answer.

    include_unscored keeps the offers the validator rejected before scoring.
    """
    applications: dict[str, Application] = results.get("applications", {})

    shortlisted = [
        _job_result(
            job,
            strengths=job.strengths,
            gaps=job.gaps,
            evaluation=_summary_of(applications, job.id),
        )
        for job in results.get("shortlisted_jobs", [])
    ]
    rejected = [
        _job_result(job, evaluation=None)
        for job in results.get("rejected_jobs", [])
        if include_unscored or job.analysis is not None
    ]
    all_jobs = shortlisted + rejected

    matches = [job for job in shortlisted if job.match_score >= score_threshold]
    below = [job for job in all_jobs if job.match_score < score_threshold]
    status = (
        f"Workflow complete: {len(matches)} shortlisted, {len(below)} below threshold"
    )
    logger.info(status)

    return OrchestrateResponse(
        all_jobs=all_jobs,
        shortlisted_jobs=matches,
        rejected_jobs=below,
        status=status,
        error_count=0,
    )
