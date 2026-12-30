"""Provider selection and configuration checks; no network."""

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from pydantic import SecretStr

from src.config._llm import LLMMixin
from src.config.settings import config
from src.llm import get_provider, llm_status
from src.llm.ollama import OllamaProvider
from src.llm.openrouter import OpenRouterProvider


def _tags(*names: str) -> MagicMock:
    response = MagicMock()
    response.json.return_value = {"models": [{"name": name} for name in names]}
    return response


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("", "ollama"), ("OLLAMA", "ollama"), (" openrouter ", "openrouter")],
)
def test_provider_name_is_normalised(raw: str, expected: str) -> None:
    assert LLMMixin(llm_provider=raw).llm_provider == expected


def test_ollama_is_the_default() -> None:
    assert LLMMixin().llm_provider == "ollama"


@pytest.mark.parametrize(
    ("name", "cls"), [("ollama", OllamaProvider), ("openrouter", OpenRouterProvider)]
)
def test_get_provider_picks_the_strategy(
    monkeypatch: pytest.MonkeyPatch, name: str, cls: type
) -> None:
    monkeypatch.setattr(config, "llm_provider", name)
    assert isinstance(get_provider(), cls)


async def test_unknown_provider_is_a_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "llm_provider", "olama")
    status = await llm_status()
    assert not status.ready
    assert status.problem and "olama" in status.problem


async def test_status_names_provider_and_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config, "llm_provider", "openrouter")
    monkeypatch.setattr(config, "openrouter_api_key", SecretStr("key"))
    status = await llm_status()
    assert status.ready and status.external
    assert status.models["vision"] == config.vision_model_name


@pytest.mark.parametrize("key", [None, SecretStr(""), SecretStr("  ")])
async def test_openrouter_needs_a_key(
    monkeypatch: pytest.MonkeyPatch, key: SecretStr | None
) -> None:
    monkeypatch.setattr(config, "openrouter_api_key", key)
    problem = await OpenRouterProvider().problem()
    assert problem and "AGENTIC_HIRE_OPENROUTER_API_KEY" in problem


def test_openrouter_models_per_role(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "openrouter_api_key", SecretStr("key"))
    provider = OpenRouterProvider()
    assert provider.chat_model("tailor").temperature == config.tailor_temperature
    assert provider.chat_model("scout").temperature == 0
    assert provider.chat_model("vision").max_tokens == config.vision_max_tokens
    assert provider.embeddings().model == config.embedded_model_name


async def test_ollama_accepts_latest_tag() -> None:
    reply = AsyncMock(return_value=_tags("qwen3.5:9b", "bge-m3:latest"))
    with patch("src.llm.ollama.httpx.AsyncClient.get", reply):
        assert await OllamaProvider().problem() is None


async def test_ollama_names_the_missing_model() -> None:
    reply = AsyncMock(return_value=_tags("qwen3.5:9b"))
    with patch("src.llm.ollama.httpx.AsyncClient.get", reply):
        assert "ollama pull bge-m3" in str(await OllamaProvider().problem())


async def test_ollama_unreachable() -> None:
    reply = AsyncMock(side_effect=httpx.ConnectError("refused"))
    with patch("src.llm.ollama.httpx.AsyncClient.get", reply):
        assert "Cannot reach Ollama" in str(await OllamaProvider().problem())


def test_ollama_model_settings() -> None:
    provider = OllamaProvider()
    vision = provider.chat_model("vision")
    assert vision.num_ctx == config.ollama_context_length
    assert vision.num_predict == config.vision_max_tokens
    assert vision.reasoning is False
    assert provider.chat_model("tailor").temperature == config.tailor_temperature
    assert provider.embeddings().model == config.ollama_embedding_model_name


async def test_malformed_ollama_url_is_a_problem_not_a_crash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(config, "ollama_base_url", "http://localhost:abc")
    assert "Cannot reach Ollama" in str(await OllamaProvider().problem())


async def test_unreachable_message_names_the_docker_setting() -> None:
    reply = AsyncMock(side_effect=httpx.ConnectError("refused"))
    with patch("src.llm.ollama.httpx.AsyncClient.get", reply):
        assert "DOCKER_OLLAMA_BASE_URL" in str(await OllamaProvider().problem())


@pytest.mark.parametrize("model", ["gpt-oss:120b-cloud", "kimi-k2:cloud"])
async def test_ollama_cloud_models_count_as_external(
    monkeypatch: pytest.MonkeyPatch, model: str
) -> None:
    """Ollama forwards these to its own servers, so CV data leaves the machine."""
    monkeypatch.setattr(config, "llm_provider", "ollama")
    monkeypatch.setattr(config, "ollama_chat_model_name", model)
    reply = AsyncMock(return_value=_tags(model, "qwen3.5:9b", "bge-m3:latest"))
    with patch("src.llm.ollama.httpx.AsyncClient.get", reply):
        assert (await llm_status()).external is True


def test_local_ollama_models_are_not_external() -> None:
    assert OllamaProvider().external is False
