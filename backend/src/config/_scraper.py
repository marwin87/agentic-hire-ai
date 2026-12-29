from pydantic import BaseModel, Field


class ScraperMixin(BaseModel):
    """Portal scraper and RAG retrieval settings."""

    # Sent with every request to a job portal.
    scraper_user_agent: str = Field(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36",
        description="User-Agent header sent to job portals.",
    )

    # Job portal pages; the browser settings apply to pracuj.pl only
    scraper_browser_concurrency: int = Field(
        3, description="Max pages open at once in the Playwright browser."
    )
    scraper_page_timeout_ms: int = Field(
        15000, description="Page load timeout in milliseconds."
    )
    scraper_js_render_wait_ms: int = Field(
        2000, description="Wait time in milliseconds for JavaScript rendering."
    )
    scraper_description_max_chars: int = Field(
        5000, description="Max characters extracted from JSON-LD job description."
    )
    # Orchestrator / RAG retrieval
    orchestrator_description_snippet_chars: int = Field(
        200, description="Characters of job description used as RAG search query."
    )
    orchestrator_rag_context_chunks: int = Field(
        3, description="Number of CV chunks to retrieve from pgvector per job."
    )
