"""Workflow endpoints - primary orchestration API."""

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.agents import AgentFactory
from src.api.dependencies import get_current_user, get_db
from src.api.schemas import (
    OrchestrateRequest,
    OrchestrateResponse,
    WorkflowStreamEvent,
)
from src.db import User
from src.graph import get_graph
from src.schema.state import AgenticHireState, NodeName
from src.services.workflow import (
    build_initial_state,
    build_response,
    load_cv_context,
    persist_results,
)
from src.utils.progress import set_progress_queue

router = APIRouter(prefix="/api", tags=["workflows"])


def _log_request(endpoint: str, request: OrchestrateRequest, user: User) -> None:
    logger.info(
        f"POST {endpoint} requested by {user.email} with "
        f"criteria={'yes' if request.criteria else 'no'}, "
        f"jobs={len(request.jobs) if request.jobs else 0}"
    )


def _require_user_id(user: User) -> UUID:
    if not user.id or not isinstance(user.id, UUID):
        logger.error(f"Invalid user identity for {user.email}")
        raise HTTPException(status_code=401, detail="Invalid user identity")
    return user.id


async def _prepare_state(
    request: OrchestrateRequest, user_id: UUID
) -> AgenticHireState:
    factory = AgentFactory(user_id=user_id)
    cv_context = await load_cv_context(
        factory.vector_manager, request.criteria, user_id
    )
    return build_initial_state(request, user_id, cv_context)


def _failed_response(status: str) -> OrchestrateResponse:
    return OrchestrateResponse(
        all_jobs=[],
        shortlisted_jobs=[],
        rejected_jobs=[],
        status=status,
        error_count=1,
    )


@router.post("/workflows/search-jobs")
async def search_jobs_workflow(
    request: OrchestrateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrchestrateResponse:
    """Orchestrate job search, validation, scoring, and evaluation via LangGraph.

    Args:
        request: OrchestrateRequest with criteria and/or jobs list
        user: Authenticated user from JWT
        session: Database session for persistence

    Returns:
        OrchestrateResponse with all_jobs, shortlisted_jobs, rejected_jobs
    """
    _log_request("/workflows/search-jobs", request, user)
    if not request.criteria and not request.jobs:
        logger.warning("Workflow called with neither criteria nor jobs")
        return _failed_response("Error: provide either criteria or jobs")

    try:
        user_id = _require_user_id(user)
        state = await _prepare_state(request, user_id)

        try:
            results = await get_graph().ainvoke(state)
        except Exception as error:
            logger.opt(exception=True).error(
                f"Graph execution failed: {type(error).__name__}: {error!r}"
            )
            return _failed_response("Graph execution failed")

        await persist_results(session, user_id, results)
        return build_response(results, request.score_threshold, include_unscored=True)

    except HTTPException:
        raise

    except Exception as error:
        logger.opt(exception=True).error(
            f"Unexpected error in workflow: {type(error).__name__}: {error!r}"
        )
        return _failed_response("Workflow failed")


def _extract_node_summary(
    node_name: str, node_update: dict[str, Any]
) -> dict[str, Any]:
    """Extract a human-readable summary dict from a LangGraph node update."""
    if node_name == NodeName.SCOUT:
        return {
            "jobs_found": len(node_update.get("found_jobs", [])),
            "scout_run": node_update.get("scout_runs", 0),
        }
    if node_name == NodeName.VALIDATE:
        return {
            "jobs_valid": len(node_update.get("valid_jobs", [])),
            "jobs_rejected": len(node_update.get("rejected_jobs", [])),
        }
    if node_name == NodeName.ORCHESTRATOR:
        return {
            "jobs_shortlisted": len(node_update.get("shortlisted_jobs", [])),
        }
    if node_name == NodeName.TAILOR:
        return {
            "evaluations": len(node_update.get("applications", {})),
        }
    return {}


def _merge_update(
    results: dict[str, Any], node_name: str, node_update: dict[str, Any]
) -> None:
    """Collect the state from per-node updates, as ainvoke() would return it."""
    if node_name == NodeName.SCOUT:
        results["found_jobs"] += node_update.get("found_jobs", [])
    elif node_name == NodeName.VALIDATE:
        results["valid_jobs"] = node_update.get("valid_jobs", [])
        results["rejected_jobs"] += node_update.get("rejected_jobs", [])
    elif node_name == NodeName.ORCHESTRATOR:
        results["shortlisted_jobs"] = node_update.get("shortlisted_jobs", [])
        results["rejected_jobs"] += node_update.get("rejected_jobs", [])
    elif node_name == NodeName.TAILOR:
        results["applications"] = node_update.get("applications", {})


async def _run_workflow(
    progress_queue: asyncio.Queue[dict[str, Any] | None],
    state: AgenticHireState,
    user_id: UUID,
    session: AsyncSession,
) -> None:
    """Run the graph, reporting each step and the final result to the queue."""
    results: dict[str, Any] = {
        "found_jobs": [],
        "rejected_jobs": [],
        "valid_jobs": [],
        "shortlisted_jobs": [],
        "applications": {},
    }
    try:
        logger.info("[STREAM] Starting graph.astream()")
        async for event in get_graph().astream(state, stream_mode="updates"):
            for node_name, node_update in event.items():
                logger.info(f"[STREAM] Node complete: {node_name}")
                _merge_update(results, node_name, node_update)
                await progress_queue.put(
                    {
                        "type": "node_complete",
                        "node": node_name,
                        "data": _extract_node_summary(node_name, node_update),
                    }
                )

        logger.info("[STREAM] Graph complete; building final response")
        await persist_results(session, user_id, results)
        response = build_response(
            results, state["score_threshold"], include_unscored=False
        )
        await progress_queue.put(
            {"type": "workflow_complete", "data": response.model_dump()}
        )
    except Exception as error:
        logger.opt(exception=True).error(
            f"[STREAM] Graph failed: {type(error).__name__}: {error!r}"
        )
        await progress_queue.put(
            {
                "type": "error",
                "node": "workflow",
                "data": {"message": "Workflow error"},
            }
        )
    finally:
        await progress_queue.put(None)  # sentinel — signals generator to stop


def _to_sse(item: dict[str, Any]) -> str | None:
    """Format a queue item as a server-sent event; None for unknown types."""
    item_type = item.get("type", "log")
    node = item.get("node", "workflow")

    if item_type in ("log", "job"):
        status = item_type
    elif item_type == "node_complete":
        status = "complete"
    elif item_type == "workflow_complete":
        node, status = "workflow", "complete"
    elif item_type == "error":
        status = "error"
    else:
        return None

    event = WorkflowStreamEvent(node=node, status=status, data=item.get("data", {}))
    return f"data: {event.model_dump_json()}\n\n"


async def _stream_events(
    state: AgenticHireState, user_id: UUID, session: AsyncSession
) -> AsyncGenerator[str]:
    # One queue receives both progress events (from agents via emit())
    # and node-completion events (from _run_workflow).
    progress_queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    set_progress_queue(progress_queue)
    task = asyncio.create_task(_run_workflow(progress_queue, state, user_id, session))

    try:
        while (item := await progress_queue.get()) is not None:
            if event := _to_sse(item):
                yield event
    finally:
        if not task.done():
            task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await asyncio.shield(task)


@router.post("/workflows/search-jobs/stream")
async def search_jobs_stream(
    request: OrchestrateRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream LangGraph workflow progress as Server-Sent Events.

    Emits one WorkflowStreamEvent per node completion, followed by a final
    'workflow' event carrying the complete OrchestrateResponse.

    Args:
        request: OrchestrateRequest with criteria and/or jobs list
        user: Authenticated user from JWT
        session: Database session for persistence

    Returns:
        StreamingResponse with text/event-stream content type
    """
    _log_request("/workflows/search-jobs/stream", request, user)
    if not request.criteria and not request.jobs:
        raise HTTPException(status_code=422, detail="Provide either criteria or jobs")
    user_id = _require_user_id(user)

    # Built before streaming starts, so errors surface as HTTP responses
    state = await _prepare_state(request, user_id)

    return StreamingResponse(
        _stream_events(state, user_id, session),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
