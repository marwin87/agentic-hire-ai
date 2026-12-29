"""Per-job stream events and fit/gap fields used by the dashboard job board."""

import asyncio
import json
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.agents.orchestrator import MatchRating, OrchestratorAgent
from src.agents.tailor import TailorAgent
from src.api.routes.workflows import search_jobs_stream
from src.api.schemas import OrchestrateRequest
from src.graph import validate_and_limit_jobs_node
from src.schema.state import AgenticHireState, JobOffer
from src.utils.progress import emit_job, set_progress_queue

JOB = JobOffer(id="j1", title="AI Dev", company="Acme", url="http://x.test/1")


def drain(progress_queue: "asyncio.Queue[Any]") -> list[dict[str, Any]]:
    return [progress_queue.get_nowait() for _ in range(progress_queue.qsize())]


def listen() -> "asyncio.Queue[Any]":
    progress_queue: asyncio.Queue[Any] = asyncio.Queue()
    set_progress_queue(progress_queue)
    return progress_queue


def job_data(progress_queue: "asyncio.Queue[Any]") -> list[dict[str, Any]]:
    return [event["data"] for event in drain(progress_queue) if event["type"] == "job"]


def state(**values: object) -> AgenticHireState:
    return cast(AgenticHireState, values)


def orchestrator_for(rating: MatchRating) -> OrchestratorAgent:
    vectors = MagicMock()
    vectors.get_context_async = AsyncMock(return_value="cv")
    agent = OrchestratorAgent(llm=MagicMock(), vector_manager=vectors, user_id=uuid4())
    agent.judge = MagicMock()
    agent.judge.ainvoke = AsyncMock(return_value=rating)
    return agent


@pytest.mark.asyncio
async def test_emit_job_shape() -> None:
    progress_queue = listen()
    await emit_job("scout", JOB, "found")
    assert drain(progress_queue) == [
        {
            "type": "job",
            "node": "scout",
            "data": {
                "id": "j1",
                "title": "AI Dev",
                "company": "Acme",
                "url": "http://x.test/1",
                "stage": "found",
            },
        }
    ]


@pytest.mark.asyncio
async def test_emit_job_without_queue_is_noop() -> None:
    set_progress_queue(cast("asyncio.Queue[Any]", None))
    await emit_job("scout", JOB, "found")


@pytest.mark.asyncio
async def test_validation_reports_active_and_expired() -> None:
    progress_queue = listen()
    factory = MagicMock()
    factory.job_validator.is_job_valid = AsyncMock(side_effect=[True, False])
    other = JOB.model_copy(update={"id": "j2", "url": "http://x.test/2"})
    with patch("src.graph.get_agent_factory", return_value=factory):
        await validate_and_limit_jobs_node(state(found_jobs=[JOB, other], max_offers=5))
    assert [(data["id"], data["stage"]) for data in job_data(progress_queue)] == [
        ("j1", "active"),
        ("j2", "expired"),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("score, shortlisted", [(0.85, True), (0.2, False)])
async def test_orchestrator_reports_score(score: float, shortlisted: bool) -> None:
    progress_queue = listen()
    agent = orchestrator_for(MatchRating(score=score, reasoning="r"))
    await agent(state(valid_jobs=[JOB]))
    [data] = job_data(progress_queue)
    assert (data["stage"], data["score"], data["shortlisted"]) == (
        "scored",
        score,
        shortlisted,
    )


@pytest.mark.asyncio
async def test_tailor_reports_ready() -> None:
    progress_queue = listen()
    llm = MagicMock()
    llm.ainvoke = AsyncMock(return_value=MagicMock(content="Worth applying."))
    await TailorAgent(llm=llm)(state(shortlisted_jobs=[JOB], resume_context=""))
    assert [data["stage"] for data in job_data(progress_queue)] == ["ready"]


@pytest.mark.asyncio
async def test_fit_and_gaps_are_trimmed() -> None:
    rating = MatchRating(
        score=0.9, reasoning="r", strengths=["a", "b", "c", "d"], gaps=["x", "y"]
    )
    result = await orchestrator_for(rating)(state(valid_jobs=[JOB]))
    [job] = result["shortlisted_jobs"]
    assert (job.strengths, job.gaps) == (["a", "b", "c"], ["x"])


@pytest.mark.asyncio
async def test_fit_and_gaps_default_to_empty() -> None:
    agent = orchestrator_for(MatchRating(score=0.9, reasoning="r"))
    [job] = (await agent(state(valid_jobs=[JOB])))["shortlisted_jobs"]
    assert (job.strengths, job.gaps) == ([], [])


def test_scout_parser_schema_has_no_fit_fields() -> None:
    properties = JobOffer.model_json_schema()["properties"]
    assert "strengths" not in properties and "gaps" not in properties
    # scoring fields belong to the orchestrator: a parser LLM must not invent them
    assert "match_score" not in properties and "analysis" not in properties


@pytest.mark.asyncio
async def test_stream_forwards_job_events_and_fit_fields() -> None:
    scored = JOB.model_copy(
        update={"match_score": 0.9, "strengths": ["Python"], "gaps": ["K8s"]}
    )

    async def astream(*args: object, **kwargs: object) -> Any:
        await emit_job("scout", JOB, "found")
        yield {"orchestrator": {"shortlisted_jobs": [scored]}}

    graph = MagicMock()
    factory = MagicMock()
    factory.vector_manager.get_context_async = AsyncMock(return_value="cv")
    graph.astream = astream
    routes = "src.api.routes.workflows"
    with (
        patch(f"{routes}.get_graph", return_value=graph),
        patch(f"{routes}.AgentFactory", return_value=factory),
        patch("src.services.workflow.JobRepository", AsyncMock()),
        patch("src.services.workflow.EvaluationRepository", AsyncMock()),
    ):
        response = await search_jobs_stream(
            OrchestrateRequest(criteria="ai"), MagicMock(id=uuid4()), AsyncMock()
        )
        events = [
            json.loads(cast(str, chunk)[len("data: ") :])
            async for chunk in response.body_iterator
        ]

    assert [event["data"]["stage"] for event in events if event["status"] == "job"] == [
        "found"
    ]
    [match] = events[-1]["data"]["shortlisted_jobs"]
    assert (match["strengths"], match["gaps"]) == (["Python"], ["K8s"])
