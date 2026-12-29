from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path
from pydantic import Field, field_validator, model_validator

from src.config._llm import LLMMixin
from src.config._db import DatabaseMixin
from src.config._auth import AuthMixin
from src.config._scraper import ScraperMixin


class AppConfig(LLMMixin, DatabaseMixin, AuthMixin, ScraperMixin, BaseSettings):
    """
    Application configuration. All fields are loaded from the environment
    (prefix: AGENTIC_HIRE_) or a .env file. Fields are grouped in four modules:

      _llm.py    — LLM providers and per-agent model names
      _db.py     — PostgreSQL, pgvector, and RAG chunking
      _auth.py   — JWT tokens and password-policy rules
      _scraper.py — OrioSearch API, web scraper, and job validator
    """

    model_config = SettingsConfigDict(
        # the repo-root .env, shared with docker compose; absent in the container
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
        env_prefix="AGENTIC_HIRE_",
        case_sensitive=False,
        extra="ignore",
    )

    # General settings
    debug_mode: bool = Field(
        False, description="Enable debug mode for more verbose logging and features."
    )
    log_level: str = Field(
        "DEBUG", description="Log level: DEBUG, INFO, WARNING, ERROR"
    )
    environment: Literal["development", "production"] = Field(
        "development", description="Runtime environment: development or production"
    )

    json_logs: bool = Field(
        False, description="Structured JSON logs on stderr instead of plain text."
    )
    agent_factory_cache_size: int = Field(
        256, description="How many per-user agent sets are kept in memory."
    )

    # Web pages allowed to call the API from a browser. The Next.js app calls it
    # from its server, so CORS only concerns direct browser clients.
    cors_allowed_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        description="Override with a JSON array in AGENTIC_HIRE_CORS_ALLOWED_ORIGINS.",
    )

    # CV upload
    cv_upload_dir: str = Field(
        "../data/cv",
        description="Where uploaded CVs are stored, relative to backend/.",
    )
    cv_max_file_bytes: int = Field(
        10 * 1024 * 1024, description="Largest CV accepted by the upload endpoint."
    )

    cv_ocr_dpi: int = Field(150, description="Resolution of PDF pages sent to OCR.")
    cv_ocr_jpeg_quality: int = Field(
        85, description="JPEG quality (1-95) of PDF pages sent to OCR."
    )
    cv_min_docx_text_chars: int = Field(
        100, description="A DOCX with less text than this is rejected as empty."
    )
    cv_classification_sample_chars: int = Field(
        2000, description="How much of a document is checked to confirm it is a CV."
    )
    cv_context_chunks: int = Field(
        5, description="CV fragments given to the Scout as search context."
    )

    # Workflow settings
    default_score_threshold: float = Field(
        0.6, description="Minimum match score to shortlist a job.", ge=0.0, le=1.0
    )
    max_valid_offers: int = Field(
        10, description="Maximum number of valid job offers to process."
    )
    max_scout_runs: int = Field(
        3, description="Maximum number of iterations for the job scout agent."
    )
    scout_max_iterations: int = Field(
        10, description="Max LLM interaction iterations per scout run."
    )
    scout_rate_limit_delay: float = Field(
        0.5,
        description="Delay (seconds) between scout tool calls to avoid rate limiting.",
    )
    preferred_job_portals: list[str] = Field(
        default=[
            "https://pracuj.pl",
            "https://nofluffjobs.com/pl",
            "https://justjoin.it/",
            "https://linkedin.com",
        ],
        description=(
            "Ordered list of job portals Scout should search first. "
            "Override via AGENTIC_HIRE_PREFERRED_JOB_PORTALS env var as a JSON array."
        ),
    )

    @field_validator("cors_allowed_origins")
    @classmethod
    def reject_wildcard_origin(cls, origins: list[str]) -> list[str]:
        # credentials are allowed, so "*" would let any website act for a user
        if "*" in origins:
            raise ValueError("CORS origins must be listed explicitly, not '*'.")
        return origins

    @model_validator(mode="after")
    def reject_unsafe_production_settings(self) -> "AppConfig":
        if self.environment == "production":
            if self.debug_mode:
                # exposes /api/internal and error details to anyone
                raise ValueError("AGENTIC_HIRE_DEBUG_MODE must be off in production.")
            url_val = self.database_url.get_secret_value()
            if "dev_password" in url_val:
                raise ValueError(
                    "AGENTIC_HIRE_DATABASE_URL must be set explicitly in production. "
                    "The default dev_password credential is not permitted outside development."
                )
        return self


config = AppConfig()  # type: ignore[call-arg]
