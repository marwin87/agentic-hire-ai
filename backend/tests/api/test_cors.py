"""Which web pages may call the API from a browser."""

from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.main import add_cors
from src.config.settings import AppConfig, config


def allowed_origin(origin: str) -> str | None:
    app = FastAPI()
    with patch.object(config, "cors_allowed_origins", ["https://jobs.example.com"]):
        add_cors(app)
        reply = TestClient(app).options(
            "/", headers={"Origin": origin, "Access-Control-Request-Method": "GET"}
        )
    return reply.headers.get("access-control-allow-origin")


def test_configured_origin_is_allowed() -> None:
    assert allowed_origin("https://jobs.example.com") == "https://jobs.example.com"


def test_other_origin_is_refused() -> None:
    assert allowed_origin("http://localhost:3000") is None


def test_wildcard_origin_is_rejected() -> None:
    with pytest.raises(ValueError, match="CORS"):
        AppConfig(cors_allowed_origins=["*"])  # type: ignore[call-arg]
