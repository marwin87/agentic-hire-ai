"""Availability of the job search service."""

import httpx
from fastapi import APIRouter, Depends

from src.api.dependencies import get_current_user
from src.config.settings import config
from src.db import User

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search/status")
async def search_status(user: User = Depends(get_current_user)) -> dict[str, bool]:
    """Tell the dashboard whether the search service (OrioSearch) answers at all."""
    try:
        async with httpx.AsyncClient(
            timeout=config.oriosearch_status_timeout
        ) as client:
            await client.get(config.oriosearch_base_url)
    except httpx.HTTPError:
        return {"reachable": False}
    return {"reachable": True}
