"""Which models the app runs on, and whether they can be used."""

from fastapi import APIRouter, Depends

from src.api.dependencies import get_current_user
from src.db import User
from src.llm import LLMStatus, llm_status

router = APIRouter(prefix="/api", tags=["llm"])


@router.get("/llm/status", response_model=LLMStatus)
async def get_llm_status(_: User = Depends(get_current_user)) -> LLMStatus:
    return await llm_status()
