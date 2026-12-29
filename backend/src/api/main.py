"""FastAPI application entry point for AgenticHire AI."""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from src.agents.agents import get_agent_factory
from src.api.routes import (
    search,
    auth,
    cv,
    workflows,
    jobs,
    testing,
)
from src.config.logging import setup_logging
from src.config.settings import config
from src.db import init_db, close_db


@asynccontextmanager
async def lifespan(app: FastAPI) -> Any:
    """Manage FastAPI application lifecycle (startup/shutdown)."""
    setup_logging(
        debug=config.debug_mode or config.environment == "development",
        log_level=config.log_level,
        json_logs=config.json_logs,
    )

    # Startup: initialize database
    logger.info("FastAPI startup: initializing database...")
    await init_db(config)
    logger.info(
        f"Database initialized: {config.database_url.get_secret_value().split('@')[-1]}"
    )
    logger.info("Note: Run 'alembic upgrade head' to apply pending migrations")

    # Startup: initialize agent factory singleton
    logger.info("FastAPI startup: initializing AgentFactory...")
    get_agent_factory()
    logger.info(
        f"AgentFactory initialized with LLM models: scout={config.scout_model_name}, orchestrator={config.orchestrator_model_name}, tailor={config.tailor_model_name}"
    )

    yield

    # Shutdown: cleanup
    logger.info("FastAPI shutdown: closing database connections...")
    await close_db()
    logger.info("FastAPI shutdown: cleanup complete")


app = FastAPI(
    title="AgenticHire AI API",
    version="1.0.0",
    description="Autonomous multi-agent job application system",
    lifespan=lifespan,
)


def add_cors(application: FastAPI) -> None:
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )


add_cors(app)


@app.middleware("http")
async def logging_middleware(request: Request, call_next: Any) -> Any:
    """Log all incoming HTTP requests and responses."""
    logger.info(f"HTTP {request.method} {request.url.path} from {request.client}")
    response = await call_next(request)
    logger.info(f"HTTP {request.method} {request.url.path} → {response.status_code}")
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, error: Exception) -> JSONResponse:
    """Global exception handler returning structured JSON error responses."""
    logger.opt(exception=error).error(
        f"Unhandled exception in {request.method} {request.url.path}: {error}"
    )
    # In production, don't expose implementation details; log the full error server-side
    detail = "Internal server error"
    if config.debug_mode:
        detail = str(error)
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "detail": detail,
            "code": "INTERNAL_SERVER_ERROR",
        },
    )


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint for container orchestration and monitoring."""
    return {"status": "ok"}


# Register route routers
app.include_router(auth.router)
app.include_router(search.router)
app.include_router(cv.router)
app.include_router(workflows.router)
app.include_router(jobs.router)


def include_testing_router(application: FastAPI) -> None:
    """Add /api/internal (seeding and deleting users without login) for E2E tests."""
    if config.debug_mode:
        logger.warning("Debug mode: unauthenticated /api/internal endpoints are on")
        application.include_router(testing.router)


include_testing_router(app)
