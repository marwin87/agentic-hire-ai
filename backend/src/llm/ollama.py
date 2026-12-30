"""Local models served by Ollama."""

import httpx
from langchain_ollama import ChatOllama, OllamaEmbeddings

from src.config.settings import config
from src.llm.base import LLMProvider, Role


def _tagged(model: str) -> str:
    """Ollama lists an untagged model as "name:latest"."""
    return model if ":" in model else f"{model}:latest"


class OllamaProvider(LLMProvider):
    @property
    def external(self) -> bool:
        """Ollama forwards "-cloud" and ":cloud" models to its own servers."""
        return any(
            name.endswith(("-cloud", ":cloud")) for name in self.models().values()
        )

    @property
    def embedding_model_name(self) -> str:
        return config.ollama_embedding_model_name

    def models(self) -> dict[str, str]:
        chat = config.ollama_chat_model_name
        return {
            "scout": chat,
            "orchestrator": chat,
            "tailor": chat,
            "vision": config.ollama_vision_model_name,
            "embeddings": self.embedding_model_name,
        }

    async def problem(self) -> str | None:
        url = config.ollama_base_url.rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                response = await client.get(f"{url}/api/tags")
            response.raise_for_status()
            installed = {_tagged(item["name"]) for item in response.json()["models"]}
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError):
            return (
                f"Cannot reach Ollama at {url}. Start Ollama or check "
                "AGENTIC_HIRE_OLLAMA_BASE_URL (with Docker: DOCKER_OLLAMA_BASE_URL)."
            )
        missing = sorted(
            {name for name in self.models().values() if _tagged(name) not in installed}
        )
        if missing:
            return "Missing Ollama models. Run: " + "; ".join(
                f"ollama pull {name}" for name in missing
            )
        return None

    def chat_model(self, role: Role) -> ChatOllama:
        return ChatOllama(
            model=self.models()[role],
            base_url=config.ollama_base_url,
            temperature=config.tailor_temperature if role == "tailor" else 0,
            num_ctx=config.ollama_context_length,
            num_predict=config.vision_max_tokens if role == "vision" else None,
            reasoning=False,  # "thinking" takes minutes per call on a laptop
            client_kwargs={"timeout": config.ollama_timeout_seconds},
        )

    def embeddings(self) -> OllamaEmbeddings:
        return OllamaEmbeddings(
            model=self.embedding_model_name,
            base_url=config.ollama_base_url,
            client_kwargs={"timeout": config.ollama_timeout_seconds},
        )
