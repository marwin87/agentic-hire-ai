"""Graph wiring and the validation node."""

from typing import Any, cast
from unittest.mock import patch

from src.graph import build_graph, validate_and_limit_jobs_node
from src.schema.state import AgenticHireState, JobOffer


async def test_validate_drops_expired_and_empty_then_limits() -> None:
    def job(job_id: str, **fields: object) -> JobOffer:
        base = {
            "id": job_id,
            "title": "T",
            "company": "C",
            "url": job_id,
            "description": "d",
        }
        return JobOffer.model_validate(base | fields)

    found = [
        job("old", valid_through="2000-01-01T00:00:00Z"),
        job("empty", description=None),
        job("a", valid_through="2999-01-01T00:00:00Z"),
        job("b"),
        job("c"),
    ]
    result = await validate_and_limit_jobs_node(
        cast(AgenticHireState, {"found_jobs": found, "max_offers": 2})
    )
    assert [kept.id for kept in result["valid_jobs"]] == ["a", "b"]
    assert [dropped.id for dropped in result["rejected_jobs"]] == ["old", "empty"]


@patch("src.graph.get_agent_factory")
def test_graph_is_linear(get_factory: Any) -> None:
    async def scout(state: AgenticHireState) -> dict[str, Any]:
        return {}

    get_factory.return_value.scout = scout
    edges = {(edge.source, edge.target) for edge in build_graph().get_graph().edges}
    assert edges == {
        ("__start__", "scout"),
        ("scout", "validate_jobs"),
        ("validate_jobs", "orchestrator"),
        ("orchestrator", "tailor"),
        ("tailor", "__end__"),
    }
