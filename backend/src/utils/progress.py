"""
Lightweight progress-event bus for streaming agent status to the UI.

Agents call `await emit(node, message)` during execution. The streaming
workflow endpoint sets the queue before running the graph; the queue is
propagated to all agent coroutines via Python's ContextVar mechanism.
In non-streaming mode (ainvoke, CLI) the queue is None and emit is a no-op.
"""

import asyncio
from contextvars import ContextVar
from typing import Any, Literal

from src.schema.state import JobOffer

JobStage = Literal["found", "active", "expired", "scored", "ready"]

_queue_var: ContextVar[asyncio.Queue[Any] | None] = ContextVar(
    "progress_queue", default=None
)


async def emit(node: str, message: str, **extra: object) -> None:
    progress_queue = _queue_var.get()
    if progress_queue is not None:
        data = {"message": message} | extra
        await progress_queue.put({"type": "log", "node": node, "data": data})


async def emit_job(node: str, job: JobOffer, stage: JobStage, **extra: object) -> None:
    """Report one offer reaching a stage, for the dashboard job board."""
    progress_queue = _queue_var.get()
    if progress_queue is not None:
        data = job.model_dump(include={"id", "title", "company", "url"})
        await progress_queue.put(
            {"type": "job", "node": node, "data": data | {"stage": stage} | extra}
        )


def set_progress_queue(progress_queue: asyncio.Queue[Any]) -> None:
    # Call BEFORE asyncio.create_task() so the spawned task inherits this value
    # in its context snapshot. Direct await-chains inherit it automatically.
    # Does NOT propagate across thread boundaries (run_in_executor etc.).
    _queue_var.set(progress_queue)
