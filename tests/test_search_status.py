"""The dashboard warns when the search service does not answer."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import httpx

from src.api.routes.search import search_status


def status(get: AsyncMock) -> dict[str, bool]:
    with patch("src.api.routes.search.httpx.AsyncClient") as client:
        client.return_value.__aenter__.return_value.get = get
        return asyncio.run(search_status(user=MagicMock()))


def test_any_answer_means_reachable() -> None:
    assert status(AsyncMock(return_value=MagicMock(status_code=404))) == {
        "reachable": True
    }


def test_connection_error_means_unreachable() -> None:
    get = AsyncMock(side_effect=httpx.ConnectError("refused"))
    assert status(get) == {"reachable": False}
