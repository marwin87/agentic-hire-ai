"""FastAPI dependency injection utilities."""

from uuid import UUID

from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import jwt as pyjwt

from src.db import get_session_factory, get_db, User  # noqa: F401 - re-exports get_db
from src.auth import decode_token
from src.db.repositories import CVEmbeddingRepository
from src.llm import get_provider, llm_status

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> User:
    """Extract and validate JWT token, return authenticated user.

    This dependency enforces JWT authentication on protected endpoints.
    Validates token signature, expiration, and user existence.

    Args:
        credentials: HTTP Bearer token from Authorization header (via HTTPBearer)

    Returns:
        User object from database

    Raises:
        HTTPException: 401 if token invalid/expired, 403 if missing credentials
    """
    token = credentials.credentials

    # Decode and validate token
    try:
        payload = decode_token(token)
    except (pyjwt.ExpiredSignatureError, pyjwt.DecodeError, pyjwt.InvalidTokenError):
        raise HTTPException(
            status_code=401, detail="Invalid or expired token"
        ) from None

    # Extract user_id from token
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token claims")

    # Query user from database
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user


async def require_llm(_: User = Depends(get_current_user)) -> None:
    """503 with the reason while no model can be used."""
    status = await llm_status()
    if not status.ready:
        raise HTTPException(status_code=503, detail=status.problem)


REUPLOAD_MESSAGE = "The AI model has changed. Upload your CV again."


async def needs_reupload(session: AsyncSession, user_id: UUID) -> bool:
    """True if the stored CV embeddings cannot be searched with the current model."""
    try:
        model = get_provider().embedding_model_name
    except ValueError:
        return False  # reported by require_llm
    return await CVEmbeddingRepository.has_other_model(session, user_id, model)


async def require_current_cv(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> None:
    """409 rather than scoring offers without the CV."""
    if await needs_reupload(session, user.id):
        raise HTTPException(status_code=409, detail=REUPLOAD_MESSAGE)
