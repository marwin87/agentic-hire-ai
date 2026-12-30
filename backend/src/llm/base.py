"""What the app needs from a model provider."""

from abc import ABC, abstractmethod
from typing import Literal

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel

Role = Literal["scout", "orchestrator", "tailor", "vision"]


class LLMStatus(BaseModel):
    """Whether the configured provider can be used, and with which models."""

    provider: str
    ready: bool
    external: bool  # True when user data leaves this machine
    problem: str | None = None
    models: dict[str, str] = {}


class LLMProvider(ABC):
    @property
    @abstractmethod
    def external(self) -> bool:
        """True when user data leaves this machine."""

    @property
    @abstractmethod
    def embedding_model_name(self) -> str: ...

    @abstractmethod
    def models(self) -> dict[str, str]:
        """Model name per role, plus "embeddings"."""

    @abstractmethod
    async def problem(self) -> str | None:
        """What is wrong with the configuration, or None."""

    @abstractmethod
    def chat_model(self, role: Role) -> BaseChatModel: ...

    @abstractmethod
    def embeddings(self) -> Embeddings: ...
