"""Scout: one planning call, then the portal adapters."""

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.agents.scout import ScoutAgent, ScoutError
from src.schema.state import AgenticHireState, JobOffer, build_job_id
from src.tools.portals import PortalError, SearchQuery


def job(url: str, title: str = "Dev", company: str = "Acme") -> JobOffer:
    return JobOffer(id=url, title=title, company=company, description="d", url=url)


def scout(keyword: str = "python") -> ScoutAgent:
    llm = MagicMock()
    llm.with_structured_output.return_value.ainvoke = AsyncMock(
        return_value=SearchQuery(keyword=keyword)
    )
    return ScoutAgent(llm)


STATE: AgenticHireState = cast(
    AgenticHireState, {"target_criteria": "python", "resume_context": "cv"}
)


async def test_interleaves_portals_and_drops_duplicates() -> None:
    results = [
        [job("p1", "A"), job("p2", "B")],
        [job("n1", "C"), job("n2", "c", "ACME")],  # same offer, other region
        PortalError("HTTP 403"),
    ]
    with patch("src.agents.scout.search_portal", AsyncMock(side_effect=results)):
        update = await scout()(STATE)
    assert [found.url for found in update["found_jobs"]] == ["p1", "n1", "p2"]


async def test_ids_are_per_user() -> None:
    user_id = uuid4()
    with patch(
        "src.agents.scout.search_portal",
        AsyncMock(side_effect=[[job("u1")], [], []]),
    ):
        update = await scout()(cast(AgenticHireState, {**STATE, "user_id": user_id}))
    found = update["found_jobs"][0]
    assert found.id == build_job_id(user_id, job("u1"))


async def test_all_portals_failing_is_an_error() -> None:
    failing = AsyncMock(side_effect=PortalError("HTTP 500"))
    with (
        patch("src.agents.scout.search_portal", failing),
        pytest.raises(ScoutError, match="justjoin: HTTP 500"),
    ):
        await scout()(STATE)


async def test_unexpected_errors_are_not_hidden() -> None:
    failing = AsyncMock(side_effect=RuntimeError("bug"))
    with patch("src.agents.scout.search_portal", failing), pytest.raises(RuntimeError):
        await scout()(STATE)


async def test_no_keyword_asks_for_one() -> None:
    search = AsyncMock()
    with (
        patch("src.agents.scout.search_portal", search),
        pytest.raises(ScoutError, match="which job"),
    ):
        await scout(keyword="  ")(STATE)
    search.assert_not_awaited()
