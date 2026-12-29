"""The logging settings must be applied when the API starts."""

from unittest.mock import AsyncMock, patch

import pytest

from src.api.main import app, lifespan
from src.config.settings import config


@pytest.mark.asyncio
async def test_startup_applies_logging_settings() -> None:
    with (
        patch("src.api.main.setup_logging") as setup,
        patch("src.api.main.init_db", new=AsyncMock()),
        patch("src.api.main.close_db", new=AsyncMock()),
        patch("src.api.main.get_agent_factory"),
        patch.object(config, "log_level", "WARNING"),
        patch.object(config, "json_logs", True),
    ):
        async with lifespan(app):
            pass

    assert setup.call_args.kwargs["log_level"] == "WARNING"
    assert setup.call_args.kwargs["json_logs"] is True
