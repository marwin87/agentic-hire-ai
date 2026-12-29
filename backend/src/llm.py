"""The one place that knows how to reach the LLM provider."""

from typing import Any

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from src.config.settings import config


def build_chat_model(
    model_name: str, temperature: float = 0, **options: Any
) -> ChatOpenAI:
    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        base_url=config.openrouter_base_url,
        api_key=config.openrouter_api_key,
        **options,
    )


def build_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=config.embedded_model_name,
        base_url=config.openrouter_base_url,
        api_key=config.openrouter_api_key,
    )
