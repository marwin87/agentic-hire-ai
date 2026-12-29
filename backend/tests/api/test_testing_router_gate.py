"""The test-support endpoints must not exist outside debug mode."""

from unittest.mock import patch

import pytest
from fastapi import FastAPI

from src.api.main import include_testing_router
from src.config.settings import AppConfig, config


def internal_paths(debug_mode: bool) -> list[str]:
    app = FastAPI()
    with patch.object(config, "debug_mode", debug_mode):
        include_testing_router(app)
    return [path for path in app.openapi()["paths"] if "/internal/" in path]


def test_internal_routes_are_absent_without_debug_mode() -> None:
    assert internal_paths(debug_mode=False) == []


def test_internal_routes_are_registered_in_debug_mode() -> None:
    assert "/api/internal/test-users" in internal_paths(debug_mode=True)


def test_production_refuses_to_start_in_debug_mode() -> None:
    with pytest.raises(ValueError, match="DEBUG_MODE"):
        AppConfig(
            environment="production",
            debug_mode=True,
            database_url="postgresql+asyncpg://app:s3cret@db/app",
        )  # type: ignore[call-arg]
