from datetime import date
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph
from src.schema.state import AgenticHireState, JobOffer, NodeName
from src.agents.agents import get_agent_factory
from src.config.settings import config
from src.utils.progress import emit, emit_job
from loguru import logger
from typing import Any


async def orchestrator_node(state: AgenticHireState) -> dict[str, Any]:
    """Wrapper to add logging around orchestrator agent invocation."""
    factory = get_agent_factory(user_id=state.get("user_id"))
    valid_jobs = state.get("valid_jobs", [])
    cv_context = state.get("resume_context", "")
    logger.info(
        f"[ORCHESTRATOR] Invoking Orchestrator with {len(valid_jobs)} valid jobs and {len(cv_context)} chars of CV context"
    )
    result = await factory.orchestrator(state)
    shortlisted = result.get("shortlisted_jobs", [])
    logger.info(f"[ORCHESTRATOR] Orchestrator complete: {len(shortlisted)} shortlisted")
    return result


async def tailor_node(state: AgenticHireState) -> dict[str, Any]:
    """Wrapper to add logging around tailor agent invocation."""
    factory = get_agent_factory(user_id=state.get("user_id"))
    shortlisted_jobs = state.get("shortlisted_jobs", [])
    logger.info(
        f"[ORCHESTRATOR] Invoking Tailor for {len(shortlisted_jobs)} shortlisted jobs"
    )
    result = await factory.tailor(state)
    logger.info("[ORCHESTRATOR] Tailor complete: evaluations generated")
    return result


async def validate_and_limit_jobs_node(state: AgenticHireState) -> dict[str, Any]:
    """Keep offers that have a description and have not expired."""
    max_offers = state.get("max_offers", config.max_valid_offers)
    today = date.today().isoformat()
    valid_jobs: list[JobOffer] = []
    rejected_jobs: list[JobOffer] = []
    found_jobs = state.get("found_jobs", [])
    await emit(NodeName.VALIDATE, f"Checking {len(found_jobs)} offer(s)")
    for job in found_jobs:
        if len(valid_jobs) >= max_offers:
            break
        expired = job.valid_through is not None and job.valid_through[:10] < today
        if job.description and not expired:
            valid_jobs.append(job)
            await emit_job(NodeName.VALIDATE, job, "active")
        else:
            rejected_jobs.append(job)
            await emit_job(NodeName.VALIDATE, job, "expired")
            reason = "expired" if expired else "no description"
            await emit(NodeName.VALIDATE, f"{job.title} @ {job.company}: {reason}")

    await emit(
        NodeName.VALIDATE, f"✓ {len(valid_jobs)} valid, {len(rejected_jobs)} rejected"
    )
    return {
        "valid_jobs": valid_jobs,
        "rejected_jobs": rejected_jobs,
        "status": f"Validated and limited to {len(valid_jobs)} jobs.",
    }


# state, context, input, output
WorkflowGraph = CompiledStateGraph[
    AgenticHireState, None, AgenticHireState, AgenticHireState
]


def build_graph() -> WorkflowGraph:
    factory = get_agent_factory()
    logger.info("[ORCHESTRATOR] Building LangGraph workflow")
    workflow = StateGraph(AgenticHireState)

    workflow.add_node(NodeName.SCOUT, factory.scout)
    workflow.add_node(NodeName.VALIDATE, validate_and_limit_jobs_node)
    workflow.add_node(NodeName.ORCHESTRATOR, orchestrator_node)
    workflow.add_node(NodeName.TAILOR, tailor_node)

    workflow.set_entry_point(NodeName.SCOUT)

    workflow.add_edge(NodeName.SCOUT, NodeName.VALIDATE)

    workflow.add_edge(NodeName.VALIDATE, NodeName.ORCHESTRATOR)
    workflow.add_edge(NodeName.ORCHESTRATOR, NodeName.TAILOR)
    workflow.add_edge(NodeName.TAILOR, END)

    return workflow.compile()


_graph: WorkflowGraph | None = None


def get_graph() -> WorkflowGraph:
    """Return the compiled LangGraph workflow, building it once on first call."""
    global _graph
    if _graph is None:
        _graph = build_graph()
    return _graph
