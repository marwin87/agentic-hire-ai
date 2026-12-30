from pydantic import BaseModel, Field, SecretStr, field_validator


class LLMMixin(BaseModel):
    """LLM provider URLs, API keys, and per-agent model selections."""

    openrouter_base_url: str = Field("https://openrouter.ai/api/v1")
    openrouter_api_key: SecretStr | None = None
    orchestrator_model_name: str = Field("openai/gpt-4o-mini")
    scout_model_name: str = Field("google/gemini-3-flash-preview")
    tailor_model_name: str = Field("openai/gpt-4o-mini")
    tailor_temperature: float = Field(0.7)
    vision_model_name: str = Field("openai/gpt-4o")
    vision_max_tokens: int = Field(4000)  # per transcribed CV page
    embedded_model_name: str = Field("text-embedding-3-small")
    llm_provider: str = Field("ollama")  # or "openrouter"
    ollama_base_url: str = Field("http://localhost:11434")
    ollama_chat_model_name: str = Field("qwen3.5:9b")
    ollama_vision_model_name: str = Field("qwen3.5:9b")
    ollama_embedding_model_name: str = Field("bge-m3")
    ollama_context_length: int = Field(8192)
    ollama_timeout_seconds: int = Field(600)  # parallel CV pages wait in a queue

    @field_validator("llm_provider")
    @classmethod
    def normalise_provider(cls, name: str) -> str:
        return name.strip().lower() or "ollama"
