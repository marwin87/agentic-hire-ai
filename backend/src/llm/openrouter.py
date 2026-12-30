"""Cloud models through OpenRouter."""

from typing import Any

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from src.config.settings import config
from src.llm.base import LLMProvider, Role


class OpenRouterProvider(LLMProvider):
    @property
    def external(self) -> bool:
        return True

    @property
    def embedding_model_name(self) -> str:
        return config.embedded_model_name

    def models(self) -> dict[str, str]:
        return {
            "scout": config.scout_model_name,
            "orchestrator": config.orchestrator_model_name,
            "tailor": config.tailor_model_name,
            "vision": config.vision_model_name,
            "embeddings": self.embedding_model_name,
        }

    async def problem(self) -> str | None:
        key = config.openrouter_api_key
        if key is None or not key.get_secret_value().strip():
            return (
                "OpenRouter is selected but AGENTIC_HIRE_OPENROUTER_API_KEY is empty."
            )
        return None

    def chat_model(self, role: Role) -> ChatOpenAI:
        options: dict[str, Any] = {}
        if role == "vision":
            # OpenRouter reserves credit for the whole allowance, per parallel page
            options["max_completion_tokens"] = config.vision_max_tokens
        return ChatOpenAI(
            model=self.models()[role],
            temperature=config.tailor_temperature if role == "tailor" else 0,
            base_url=config.openrouter_base_url,
            api_key=config.openrouter_api_key,
            **options,
        )

    def embeddings(self) -> OpenAIEmbeddings:
        return OpenAIEmbeddings(
            model=self.embedding_model_name,
            base_url=config.openrouter_base_url,
            api_key=config.openrouter_api_key,
        )
