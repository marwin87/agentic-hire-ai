"""Tests for LangGraph workflow orchestration and state management."""

import pytest
from typing import Any, cast
from unittest.mock import MagicMock, patch, AsyncMock

from src.graph import (
    orchestrator_node,
    tailor_node,
    build_graph,
)
from src.schema.state import AgenticHireState, JobOffer


@pytest.fixture
def initial_state() -> AgenticHireState:
    """Create a minimal initial state for testing."""
    return AgenticHireState(
        found_jobs=[],
        valid_jobs=[],
        rejected_jobs=[],
        shortlisted_jobs=[],
        applications={},
        resume_context="",
        target_criteria="",
        status="Initial",
        max_offers=3,
    )


@pytest.fixture
def mock_job_offer() -> JobOffer:
    """Create a sample JobOffer for testing."""
    return JobOffer(
        id="job-123",
        title="Python Engineer",
        company="Tech Corp",
        description="Build backend services with Python",
        url="https://example.com/jobs/123",
        salary_range="$120k-$150k",
    )


# ===== Tests for Node Invocations =====


@patch("src.graph.get_agent_factory")
@pytest.mark.asyncio
async def test_orchestrator_node_invocation(
    mock_get_factory: Any, initial_state: AgenticHireState, mock_job_offer: JobOffer
) -> None:
    """Orchestrator node should invoke factory.orchestrator and return result."""
    mock_factory = MagicMock()
    mock_factory.orchestrator = AsyncMock(
        return_value={"shortlisted_jobs": [mock_job_offer]}
    )
    mock_get_factory.return_value = mock_factory

    job1 = mock_job_offer.model_copy(update={"id": "job1"})
    state = cast(AgenticHireState, {**initial_state, "valid_jobs": [job1]})

    result = await orchestrator_node(state)

    mock_factory.orchestrator.assert_called_once()
    assert "shortlisted_jobs" in result


@patch("src.graph.get_agent_factory")
@pytest.mark.asyncio
async def test_tailor_node_invocation(
    mock_get_factory: Any, initial_state: AgenticHireState, mock_job_offer: JobOffer
) -> None:
    """Tailor node should invoke factory.tailor and return result."""
    mock_factory = MagicMock()
    mock_factory.tailor = AsyncMock(
        return_value={"applications": {"job1": {"evaluation": "Great fit"}}}
    )
    mock_get_factory.return_value = mock_factory

    job1 = mock_job_offer.model_copy(update={"id": "job1"})
    state = cast(AgenticHireState, {**initial_state, "shortlisted_jobs": [job1]})

    result = await tailor_node(state)

    mock_factory.tailor.assert_called_once()
    assert "applications" in result


# ===== End-to-End Workflow Test =====


@patch("src.graph.get_agent_factory")
@pytest.mark.asyncio
async def test_full_workflow_scout_to_applications(
    mock_get_factory: Any,
    mock_job_offer: JobOffer,
) -> None:
    """End-to-end: scout → validate → orchestrator → tailor produces applications."""
    scored_job = mock_job_offer.model_copy(
        update={"match_score": 0.85, "analysis": "Strong Python match"}
    )

    mock_factory = MagicMock()
    mock_factory.scout = AsyncMock(
        return_value={
            "found_jobs": [mock_job_offer],
            "status": "Scout found 1 job",
        }
    )
    mock_factory.orchestrator = AsyncMock(
        return_value={
            "shortlisted_jobs": [scored_job],
            "rejected_jobs": [],
            "status": "Orchestrator shortlisted 1 job.",
        }
    )
    mock_factory.tailor = AsyncMock(
        return_value={
            "applications": {
                mock_job_offer.id: {
                    "found_job_offer": "example.com -> https://example.com/jobs/123\n\nWorth applying.",
                    "job_title": mock_job_offer.title,
                    "company": mock_job_offer.company,
                }
            },
            "status": "Tailor generated 1 personalized applications.",
        }
    )
    mock_get_factory.return_value = mock_factory

    graph = build_graph()
    initial = cast(
        AgenticHireState,
        {
            "target_criteria": "Python developer roles",
            "resume_context": "Senior Python developer with 5 years experience",
            "found_jobs": [],
            "valid_jobs": [],
            "shortlisted_jobs": [],
            "rejected_jobs": [],
            "applications": {},
            "max_offers": 1,
            "status": "Starting",
        },
    )

    result = await graph.ainvoke(initial)

    assert "applications" in result
    assert mock_job_offer.id in result["applications"]
    app = result["applications"][mock_job_offer.id]
    assert app["job_title"] == mock_job_offer.title
    assert app["company"] == mock_job_offer.company

    mock_factory.scout.assert_called_once()
    mock_factory.orchestrator.assert_called_once()
    mock_factory.tailor.assert_called_once()
