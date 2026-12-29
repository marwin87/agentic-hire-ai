from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph
from src.schema.state import AgenticHireState, JobOffer, NodeName
from src.agents.agents import get_agent_factory
from src.config.settings import config
from src.utils.progress import emit, emit_job
from loguru import logger
from typing import Any

# Edge name constants — single source of truth to prevent typo-silent failures.
EDGE_RESCOUT = "rescout"
EDGE_PROCEED = "proceed"
EDGE_END = "end"


def should_rescout(state: AgenticHireState) -> str:
    """
    Conditional logic to decide whether to re-run the scout or proceed.
    """
    valid_jobs = state.get("valid_jobs", [])
    found_jobs = state.get("found_jobs", [])
    max_offers = state.get("max_offers", config.max_valid_offers)
    scout_runs = state.get("scout_runs", 0)

    logger.info(
        f"[ORCHESTRATOR] Evaluating should_rescout: found={len(found_jobs)}, valid={len(valid_jobs)}, target={max_offers}, runs={scout_runs}/{config.max_scout_runs}"
    )

    if scout_runs >= config.max_scout_runs:
        logger.warning(
            f"[ORCHESTRATOR] Max scout runs reached ({scout_runs}/{config.max_scout_runs}). Proceeding to orchestrator."
        )
        return EDGE_PROCEED

    if len(valid_jobs) >= max_offers:
        logger.info(
            f"[ORCHESTRATOR] Target of {max_offers} valid jobs reached ({len(valid_jobs)} current). Proceeding to orchestrator."
        )
        return EDGE_PROCEED

    if not found_jobs and scout_runs > 0:
        logger.warning(
            "[ORCHESTRATOR] No jobs found in scout attempt. Stopping to prevent infinite loop."
        )
        return EDGE_END

    logger.info(
        f"[ORCHESTRATOR] Proceeding to rescout. Need {max_offers - len(valid_jobs)} more jobs."
    )
    return EDGE_RESCOUT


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
    """
    Node to filter out invalid or expired job offers and limit the number.
    """
    factory = get_agent_factory(user_id=state.get("user_id"))
    found_jobs = state.get("found_jobs", [])
    max_offers = state.get("max_offers", config.max_valid_offers)

    logger.info(
        f"[ORCHESTRATOR] Validating {len(found_jobs)} found jobs, targeting {max_offers} max"
    )

    valid_jobs: list[JobOffer] = []
    rejected_jobs: list[JobOffer] = []
    for job in found_jobs:
        if len(valid_jobs) >= max_offers:
            break  # stop early — no point validating jobs we will discard anyway
        await emit(NodeName.VALIDATE, f"Checking: {job.title} @ {job.company}")
        is_valid = await factory.job_validator.is_job_valid(job)
        if is_valid:
            valid_jobs.append(job)
            await emit(NodeName.VALIDATE, "  ✓ Active")
            await emit_job(NodeName.VALIDATE, job, "active")
        else:
            rejected_jobs.append(job)
            await emit(NodeName.VALIDATE, "  ✗ Inactive or expired")
            await emit_job(NodeName.VALIDATE, job, "expired")

    logger.info(
        f"[VALIDATE] Validation complete: {len(valid_jobs)} valid, {len(rejected_jobs)} rejected"
    )
    needs_more = len(valid_jobs) < max_offers
    await emit(
        NodeName.VALIDATE,
        f"✓ {len(valid_jobs)} valid, {len(rejected_jobs)} rejected"
        + (
            f" — need {max_offers - len(valid_jobs)} more, rescouting..."
            if needs_more
            else ""
        ),
    )

    return {
        "valid_jobs": valid_jobs,
        "rejected_jobs": rejected_jobs,  # Include in state (appends via annotation)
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

    workflow.add_conditional_edges(
        NodeName.VALIDATE,
        should_rescout,
        {
            EDGE_RESCOUT: NodeName.SCOUT,
            EDGE_PROCEED: NodeName.ORCHESTRATOR,
            EDGE_END: END,
        },
    )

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
