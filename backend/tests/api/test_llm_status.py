"""The status endpoint, and refusing work while no model can be used."""

from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import REUPLOAD_MESSAGE, get_current_user, get_db
from src.api.main import app
from src.llm import LLMStatus

BROKEN = LLMStatus(
    provider="openrouter", ready=False, external=True, problem="Key is empty."
)


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_current_user] = lambda: MagicMock(id=uuid4())
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_status_is_reported(client: TestClient) -> None:
    with patch("src.api.routes.llm.llm_status", AsyncMock(return_value=BROKEN)):
        response = client.get("/api/llm/status")
    assert response.json()["problem"] == "Key is empty."


def test_status_needs_a_signed_in_user() -> None:
    assert TestClient(app).get("/api/llm/status").status_code in (401, 403)


@pytest.mark.parametrize(
    "path", ["/api/workflows/search-jobs", "/api/workflows/search-jobs/stream"]
)
def test_search_is_refused_when_not_configured(client: TestClient, path: str) -> None:
    with patch("src.api.dependencies.llm_status", AsyncMock(return_value=BROKEN)):
        response = client.post(
            path, json={"criteria": "python", "score_threshold": 0.6}
        )
    assert response.status_code == 503
    assert response.json()["detail"] == "Key is empty."


def test_cv_upload_is_refused_when_not_configured(client: TestClient) -> None:
    with patch("src.api.dependencies.llm_status", AsyncMock(return_value=BROKEN)):
        response = client.post(
            "/api/upload_cv", files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
        )
    assert response.status_code == 503


@pytest.mark.parametrize(
    "path", ["/api/workflows/search-jobs", "/api/workflows/search-jobs/stream"]
)
def test_search_is_refused_with_a_cv_from_another_model(
    client: TestClient, path: str
) -> None:
    with patch("src.api.dependencies.needs_reupload", AsyncMock(return_value=True)):
        response = client.post(
            path, json={"criteria": "python", "score_threshold": 0.6}
        )
    assert response.status_code == 409
    assert response.json()["detail"] == REUPLOAD_MESSAGE
