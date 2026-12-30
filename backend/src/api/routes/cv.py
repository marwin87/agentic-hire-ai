"""CV upload and management endpoints."""

from datetime import datetime, UTC
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID
from zipfile import BadZipFile

from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, File, Depends
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.agents import build_vector_manager
from src.api.dependencies import (
    REUPLOAD_MESSAGE,
    get_db,
    get_current_user,
    needs_reupload,
    require_llm,
)
from src.api.schemas import UploadCVResponse, CVStatusResponse, IngestionStatus
from src.config.settings import config
from src.db import User, CVFile
from src.db.database import get_session_factory
from src.db.repositories import CVFileRepository
from src.tools.vectordb import CVVectorManager
from src.utils import cv_log
from src.utils.hashing import sha256_hex

router = APIRouter(prefix="/api", tags=["cv"])

ALLOWED_CONTENT_TYPES: dict[str, str] = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}


async def _remove_replaced_cvs(file_id: UUID, filepath: str, user_id: UUID) -> None:
    """Delete the CVs the new one replaces: rows, files and their text caches."""
    factory = get_session_factory()
    async with factory() as session:
        current = await session.get(CVFile, file_id)
        if current is None:
            return
        older = await CVFileRepository.list_older(session, user_id, filepath)
        for prior in older:
            await session.delete(prior)
        await session.commit()
        keep = f"cv_text_{user_id}_{current.file_hash}.md"

    for prior in older:
        Path(str(prior.file_path)).unlink(missing_ok=True)
    for cache in Path(filepath).parent.glob(f"cv_text_{user_id}*.md"):
        if cache.name != keep:
            cache.unlink(missing_ok=True)
    if older:
        logger.info(f"[CV] Removed {len(older)} replaced CV file(s)")


async def _update_cv_file(file_id: UUID, **changes: Any) -> None:
    """Change columns of a CVFile row in its own session, if the row still exists."""
    factory = get_session_factory()
    async with factory() as session:
        cv_file = await session.get(CVFile, file_id)
        if cv_file:
            for column, value in changes.items():
                setattr(cv_file, column, value)
            await session.commit()


async def _ingest_cv_background(
    file_id: UUID,
    filepath: str,
    vector_manager: CVVectorManager,
    replace_existing: bool = True,
) -> None:
    """Background task: run Vision LLM ingestion and stamp CVFile on completion."""
    try:
        await vector_manager.ingest_cv_async(filepath)
        await _update_cv_file(file_id, ingested_at=datetime.now(UTC))
        logger.info(f"[CV] Background ingestion completed for file {file_id}")
        if replace_existing:
            # the new CV is in use already: a failed cleanup must not fail the upload
            try:
                await _remove_replaced_cvs(file_id, filepath, vector_manager.user_id)
            except Exception as error:
                logger.opt(exception=error).error(
                    f"[CV] Could not remove old CVs: {error}"
                )
    except ValueError as error:
        # Intentional: ValueError messages are LLM-generated CV rejection
        # reasons (e.g. "text too short") — user-safe, not secrets.
        # Accepted risk: if future code ever raises ValueError with provider
        # error text embedded, this would leak. See testing-security-gate plan.
        await _update_cv_file(file_id, ingestion_error=str(error))
        cv_log.add(vector_manager.user_id, f"✗ {error}")
        logger.warning(f"[CV] Ingestion rejected for file {file_id}: {error}")
    except Exception as error:
        message = "CV processing failed. Please try again."
        await _update_cv_file(file_id, ingestion_error=message)
        cv_log.add(vector_manager.user_id, f"✗ {message}")
        logger.opt(exception=error).error(
            f"[CV] Ingestion failed for file {file_id}: {error}"
        )


def _validate_cv_upload(content_type: str | None, content: bytes, user_id: UUID) -> str:
    """Return the file extension, or raise 400 for anything but a PDF or DOCX."""
    if content_type not in ALLOWED_CONTENT_TYPES:
        logger.warning(f"Upload attempt with invalid file type: {content_type}")
        raise HTTPException(
            status_code=400,
            detail="Invalid file type. Only PDF and DOCX files are allowed.",
        )
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    # Reject oversized uploads before any type-specific parsing — DOCX
    # validation below unzips and parses XML, which must not run against
    # arbitrarily large attacker-controlled content ahead of a size gate.
    if len(content) > config.cv_max_file_bytes:
        logger.warning(
            f"Upload attempt with oversized file: {len(content)} bytes "
            f"from user {user_id}"
        )
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size is {config.cv_max_file_bytes / 1024 / 1024:.0f}MB.",
        )

    # content_type is client-supplied and trivially spoofed. PDF: magic bytes.
    # DOCX: the zip signature is not enough on its own (shared with
    # xlsx/pptx/odt), so also attempt a structural open with python-docx.
    invalid_file = HTTPException(
        status_code=400,
        detail="Invalid file. Only PDF and DOCX files are allowed.",
    )
    extension = ALLOWED_CONTENT_TYPES[content_type]
    if extension == ".pdf":
        if not content.startswith(b"%PDF"):
            raise invalid_file
    else:
        try:
            if not content.startswith(b"PK\x03\x04"):
                raise ValueError("not a zip-based Office document")
            DocxDocument(BytesIO(content))
        except (ValueError, PackageNotFoundError, BadZipFile) as error:
            logger.warning(f"Rejected invalid DOCX upload: {error}")
            raise invalid_file from error
    return extension


def _save_cv_file(user_id: UUID, content: bytes, extension: str) -> Path:
    user_cv_dir = Path(config.cv_upload_dir) / str(user_id)
    user_cv_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    filepath = user_cv_dir / f"resume_{timestamp}{extension}"
    try:
        filepath.write_bytes(content)
    except Exception as error:
        logger.opt(exception=error).error(f"Error writing CV file: {error}")
        raise HTTPException(status_code=500, detail="Error saving file") from error
    logger.info(f"CV file saved to {filepath} for user {user_id}")
    return filepath


async def _record_cv_file(
    session: AsyncSession, user_id: UUID, filepath: Path, file_hash: str
) -> CVFile:
    """Commit the file's metadata before any background work starts."""
    try:
        cv_file = CVFile(user_id=user_id, file_path=str(filepath), file_hash=file_hash)
        session.add(cv_file)
        await session.flush()
        await session.commit()
    except Exception as error:
        await session.rollback()
        logger.opt(exception=error).error(f"Error storing CV record: {error}")
        raise HTTPException(
            status_code=500, detail="Error storing file metadata"
        ) from error
    logger.info(f"CVFile metadata created: {cv_file.id}")
    return cv_file


@router.get("/cv/status", response_model=CVStatusResponse)
async def cv_status(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CVStatusResponse:
    """Return CV upload state and ingestion status for the authenticated user."""
    user_id_val = user.id
    cv_file = await CVFileRepository.get_latest_by_user(session, user_id_val)
    if cv_file is None:
        return CVStatusResponse(has_cv=False)

    filename = Path(cv_file.file_path).name

    ingestion_status: IngestionStatus
    if cv_file.ingestion_error is not None:
        ingestion_status = "failed"
    elif cv_file.ingested_at is not None:
        ingestion_status = "completed"
    else:
        ingestion_status = "processing"

    if ingestion_status != "processing" and await needs_reupload(session, user_id_val):
        return CVStatusResponse(
            has_cv=True,
            log=cv_log.lines(user_id_val),
            filename=filename,
            ingestion_status="failed",
            ingestion_error=cv_file.ingestion_error or REUPLOAD_MESSAGE,
        )

    previous = (
        await CVFileRepository.get_latest_ingested(session, user_id_val)
        if ingestion_status == "failed"
        else None
    )

    return CVStatusResponse(
        has_cv=True,
        log=cv_log.lines(user_id_val),
        progress=cv_log.progress(user_id_val)
        if ingestion_status == "processing"
        else None,
        previous_filename=Path(previous.file_path).name if previous else None,
        filename=filename,
        ingestion_status=ingestion_status,
        ingestion_error=cv_file.ingestion_error,
    )


@router.post(
    "/upload_cv",
    response_model=UploadCVResponse,
    status_code=202,
    dependencies=[Depends(require_llm)],
)
async def upload_cv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    replace_existing: bool = True,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> UploadCVResponse:
    """Upload a CV file and queue the embedding pipeline as a background task.

    Returns 202 immediately. Poll GET /api/cv/status for ingestion_status.

    Raises:
        HTTPException: 400 for invalid file, 401 for auth failure
    """
    user_id = user.id
    content = await file.read()
    extension = _validate_cv_upload(file.content_type, content, user_id)

    filepath = _save_cv_file(user_id, content, extension)
    file_hash = sha256_hex(content)
    cv_file = await _record_cv_file(session, user_id, filepath, file_hash)

    # Build vector manager and enqueue ingestion — returns immediately
    vector_manager = build_vector_manager(user_id, str(filepath.parent))
    cv_log.start(user_id, f"Received your {extension[1:].upper()} file")
    background_tasks.add_task(
        _ingest_cv_background,
        cv_file.id,
        str(filepath),
        vector_manager,
        replace_existing,
    )
    logger.info(f"[CV] Ingestion queued for file {cv_file.id}")

    return UploadCVResponse(
        file_id=str(cv_file.id),
        file_path=str(filepath),
        file_hash=file_hash,
        status="processing",
    )
