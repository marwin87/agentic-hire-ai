"""Behaviour of the Scout's search, scrape and parse cycle."""

from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from src.agents.scout import ScoutAgent
from src.config.settings import config
from src.schema.state import AgenticHireState, JobOffer

OFFER = JobOffer(id="a", title="Dev", company="Acme", url="https://acme.io/jobs/1")
SEEN = JobOffer(id="b", title="Old", company="Acme", url="https://acme.io/jobs/2")


def call(name: str, **args: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"id": name, "name": name, "args": args}])


@pytest.fixture
def tools() -> Iterator[tuple[MagicMock, MagicMock]]:
    with (
        patch("src.agents.scout.job_search_tool") as search,
        patch("src.agents.scout.scrape_webpage_tool") as scrape,
        patch.object(config, "scout_rate_limit_delay", 0),
        patch.object(config, "preferred_job_portals", ["https://portal.io"]),
    ):
        search.ainvoke = AsyncMock(return_value="results")
        scrape.ainvoke = AsyncMock(return_value="JOB_LINKS:\nhttps://acme.io/jobs/1")
        yield search, scrape


def build_agent(replies: list[AIMessage], parsed: list[JobOffer]) -> ScoutAgent:
    llm = MagicMock()
    llm.bind_tools.return_value = llm
    llm.ainvoke = AsyncMock(side_effect=replies)
    with patch("src.agents.scout.JobParser"):
        agent = ScoutAgent(llm=llm)
    agent.parser.parse = AsyncMock(return_value=parsed)
    return agent


def state(**extra: Any) -> AgenticHireState:
    return {"target_criteria": "python", "resume_context": "cv", **extra}  # type: ignore[typeddict-item]


def tool_outputs(agent: ScoutAgent) -> list[str]:
    messages: list[BaseMessage] = agent.llm.ainvoke.call_args.args[0]
    return [
        str(message.content) for message in messages if isinstance(message, ToolMessage)
    ]


async def test_runs_requested_tools_and_skips_already_seen_offers(
    tools: tuple[MagicMock, MagicMock],
) -> None:
    search, scrape = tools
    agent = build_agent(
        [
            call("job_search_tool", query="q"),
            call("scrape_webpage_tool", url="https://acme.io"),
            AIMessage(content="final list"),
        ],
        parsed=[OFFER, SEEN],
    )

    result = await agent(state(seen_jobs=[SEEN.url + "/"]))

    assert [job.url for job in result["found_jobs"]] == [OFFER.url]
    assert sorted(result["seen_jobs"]) == [OFFER.url, SEEN.url]
    assert search.ainvoke.await_args_list[0].args[0] == {"query": "python portal.io"}
    scrape.ainvoke.assert_awaited_once_with({"url": "https://acme.io"})
    assert tool_outputs(agent) == ["results", "results", scrape.ainvoke.return_value]
    agent.parser.parse.assert_awaited_once_with("final list\n\n")


async def test_failing_tool_is_reported_to_the_model(
    tools: tuple[MagicMock, MagicMock],
) -> None:
    _, scrape = tools
    scrape.ainvoke = AsyncMock(side_effect=RuntimeError("boom"))
    agent = build_agent(
        [call("scrape_webpage_tool", url="u"), AIMessage(content="done")], [OFFER]
    )

    await agent(state())

    assert tool_outputs(agent)[-1] == "Error executing tool: RuntimeError"


async def test_falls_back_to_a_plain_search_when_nothing_was_parsed(
    tools: tuple[MagicMock, MagicMock],
) -> None:
    search, _ = tools
    agent = build_agent([AIMessage(content="nothing")], [])
    agent.parser.parse = AsyncMock(side_effect=[[], [OFFER]])

    result = await agent(state())

    assert result["found_jobs"] == [OFFER]
    assert search.ainvoke.await_args.args[0] == {"query": "python open positions"}
