"""Finds offers: the LLM says what to search for, the portal adapters do the search."""

import asyncio
from itertools import zip_longest
from typing import Any, cast

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger

from src.config.settings import config
from src.schema.state import AgenticHireState, JobOffer, NodeName, build_job_id
from src.tools.portals import PORTALS, PortalError, SearchQuery, search_portal
from src.utils.progress import emit, emit_job

_PLAN_PROMPT: str = """\
Turn a job seeker's request into a search query for Polish job portals.
keyword: the technology or role to type into the search box, 1-3 words, without
seniority, location or work mode. The request wins over the CV; if the request names
no job, take the main one from the CV; leave it empty if neither says.
seniority: junior, mid or senior; null if not stated or if several are.
remote: true only if remote work is asked for and hybrid and on-site are not.
city: a Polish city in Polish spelling, or null ("Poland" is not a city)."""


class ScoutError(Exception):
    """The search could not run; the message is shown to the user."""


def _merge(per_portal: list[list[JobOffer]]) -> list[JobOffer]:
    """Take one from each portal in turn and drop repeated offers."""
    seen: set[object] = set()
    merged: list[JobOffer] = []
    for row in zip_longest(*per_portal):
        for job in row:
            if job is None:
                continue
            keys = {job.url, (job.title.casefold(), job.company.casefold())}
            if not keys & seen:
                merged.append(job)
            seen |= keys
    return merged


class ScoutAgent:
    def __init__(self, llm: BaseChatModel) -> None:
        self.planner = llm.with_structured_output(SearchQuery)

    async def __call__(
        self, state: AgenticHireState, cv_context: str | None = None
    ) -> dict[str, Any]:
        logger.info("--- [NODE] EXECUTING SCOUT AGENT ---")
        await emit(NodeName.SCOUT, "🔍 Scout starting...")
        resume = cv_context or state.get("resume_context", "")
        query = cast(
            SearchQuery,
            await self.planner.ainvoke(
                [
                    SystemMessage(content=_PLAN_PROMPT),
                    HumanMessage(
                        content=f"Request: {state.get('target_criteria', '')}\n\nCV:\n{resume}"
                    ),
                ]
            ),
        )
        if not query.keyword.strip():
            raise ScoutError(
                "Say which job you are looking for, e.g. 'Python developer'."
            )

        names = config.preferred_job_portals
        await emit(
            NodeName.SCOUT, f'Searching {", ".join(names)} for "{query.keyword}"'
        )
        results = await asyncio.gather(
            *(
                search_portal(PORTALS[name], query, config.max_valid_offers)
                for name in names
            ),
            return_exceptions=True,
        )
        per_portal: list[list[JobOffer]] = []
        failures: list[str] = []
        for name, result in zip(names, results, strict=True):
            if isinstance(result, PortalError):
                failures.append(f"{name}: {result}")
                await emit(NodeName.SCOUT, f"⚠ {name} failed: {result}")
            elif isinstance(result, BaseException):
                raise result
            else:
                per_portal.append(result)
                await emit(NodeName.SCOUT, f"{name}: {len(result)} offer(s)")
        if not per_portal:
            raise ScoutError("No portal returned offers. " + "; ".join(failures))

        jobs = _merge(per_portal)
        if user_id := state.get("user_id"):
            jobs = [
                job.model_copy(update={"id": build_job_id(user_id, job)})
                for job in jobs
            ]
        for job in jobs:
            await emit_job(NodeName.SCOUT, job, "found")
        await emit(NodeName.SCOUT, f"✓ Found {len(jobs)} job offer(s)")
        return {"found_jobs": jobs, "status": f"Scouted {len(jobs)} opportunities."}
