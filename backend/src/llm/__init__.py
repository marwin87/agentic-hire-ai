"""The one place that knows how to reach the model provider."""

from src.config.settings import config
from src.llm.base import LLMProvider, LLMStatus, Role
from src.llm.ollama import OllamaProvider
from src.llm.openrouter import OpenRouterProvider

__all__ = ["LLMProvider", "LLMStatus", "Role", "get_provider", "llm_status"]

_PROVIDERS: dict[str, type[LLMProvider]] = {
    "ollama": OllamaProvider,
    "openrouter": OpenRouterProvider,
}


def get_provider() -> LLMProvider:
    """The strategy chosen by AGENTIC_HIRE_LLM_PROVIDER."""
    if config.llm_provider not in _PROVIDERS:
        raise ValueError(
            f"Unknown AGENTIC_HIRE_LLM_PROVIDER '{config.llm_provider}'. "
            "Use 'ollama' or 'openrouter'."
        )
    return _PROVIDERS[config.llm_provider]()


async def llm_status() -> LLMStatus:
    try:
        provider = get_provider()
    except ValueError as error:
        return LLMStatus(
            provider=config.llm_provider,
            ready=False,
            external=False,
            problem=str(error),
        )
    problem = await provider.problem()
    return LLMStatus(
        provider=config.llm_provider,
        ready=problem is None,
        external=provider.external,
        problem=problem,
        models=provider.models(),
    )
