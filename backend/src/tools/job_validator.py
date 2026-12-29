import asyncio
import time
from typing import cast
from langchain_core.language_models import BaseChatModel
import httpx
from bs4 import BeautifulSoup
from src.schema.state import JobOffer
from src.schema.validation import JobValidationResult, ValidationFailureReason
from src.config.settings import config
from pydantic import BaseModel, Field
from loguru import logger

_EXPIRATION_CHECK_PROMPT = """\
Analyze the following text extracted from a job posting webpage.
Determine if the job posting is still active or if it has expired, closed, or the position has been filled.
Pay attention to phrases indicating the job is no longer available in ANY language.

Webpage Text:
{text}
"""


class ExpirationCheck(BaseModel):
    is_active: bool = Field(
        description="True if the job posting is currently active and accepting applications. False if it is expired, closed, not found, or filled."
    )
    reason: str = Field(
        description="A short explanation of why the job is considered active or expired."
    )


class JobValidator:
    """
    Validates job postings to ensure they are accessible and currently active.
    Includes caching, retries, and configurable timeouts.
    """

    def __init__(self, llm: BaseChatModel) -> None:
        self.checker = llm.with_structured_output(ExpirationCheck)
        # (result, monotonic_timestamp) — evicted on read when older than validator_cache_ttl_s
        self._cache: dict[str, tuple[bool, float]] = {}

    def _cache_get(self, url: str) -> bool | None:
        """Returns cached result or None if absent or expired."""
        entry = self._cache.get(url)
        if entry is None:
            return None
        result, cached_at = entry
        if time.monotonic() - cached_at > config.validator_cache_ttl_s:
            del self._cache[url]
            return None
        return result

    def _cache_set(self, url: str, result: bool) -> None:
        self._cache[url] = (result, time.monotonic())

    async def validate_job_with_reason(self, job: JobOffer) -> JobValidationResult:
        """Validate a job and return a structured result with failure reason and duration.

        Used by the API endpoint. Unlike is_job_valid(), does not catch unexpected
        exceptions — callers must handle asyncio.TimeoutError for total-job timeout.
        """
        start_ms = int(time.monotonic() * 1000)

        def elapsed_ms() -> int:
            return int(time.monotonic() * 1000) - start_ms

        def accept() -> JobValidationResult:
            return JobValidationResult(is_valid=True, duration_ms=elapsed_ms())

        def reject(code: ValidationFailureReason, text: str) -> JobValidationResult:
            return JobValidationResult(
                is_valid=False,
                reason_code=code,
                reason_text=text,
                duration_ms=elapsed_ms(),
            )

        if not job.url or job.url == "N/A" or not job.url.startswith("http"):
            logger.warning(
                f"[JOB_VALIDATOR] Invalid URL format for job '{job.title}': {job.url}"
            )
            return reject(
                ValidationFailureReason.URL_INVALID, f"Invalid URL: {job.url!r}"
            )

        if config.validator_cache_enabled:
            cached = self._cache_get(job.url)
            if cached is not None:
                logger.debug(f"[JOB_VALIDATOR] Cache hit for {job.url}: {cached}")
                if cached:
                    return accept()
                return reject(
                    ValidationFailureReason.HTTP_ERROR,
                    "Previously validated as invalid (cached)",
                )

        try:
            failure = await self._find_failure(job.title, job.url)
        except httpx.TimeoutException:
            logger.error(
                f"[JOB_VALIDATOR] Timeout ({config.validator_timeout}s) for {job.url}"
            )
            failure = (
                ValidationFailureReason.VALIDATION_TIMEOUT,
                f"HTTP request timed out after {config.validator_timeout}s",
            )
        except httpx.HTTPError as error:
            logger.error(f"[JOB_VALIDATOR] Request failed for {job.url}: {error}")
            failure = (
                ValidationFailureReason.HTTP_ERROR,
                f"HTTP request failed: {error}",
            )
        # Per lessons.md: unexpected exceptions (connectivity, auth, system state)
        # are not caught here — callers handle them specifically.

        if config.validator_cache_enabled:
            self._cache_set(job.url, failure is None)
        return accept() if failure is None else reject(*failure)

    async def _find_failure(
        self, job_title: str, url: str
    ) -> tuple[ValidationFailureReason, str] | None:
        """Fetch the posting; None when it is active, otherwise why it is not."""
        logger.info(f"[JOB_VALIDATOR] Validating job '{job_title}' at URL: {url}")
        headers = {"User-Agent": config.scraper_user_agent}
        async with httpx.AsyncClient(timeout=config.validator_timeout) as client:
            response = await client.get(url, headers=headers)

        if response.status_code >= 400:
            logger.warning(
                f"[JOB_VALIDATOR] HTTP Error {response.status_code} when accessing {url}"
            )
            return (
                ValidationFailureReason.HTTP_ERROR,
                f"HTTP {response.status_code} error accessing job page",
            )

        soup = BeautifulSoup(response.text, "html.parser")
        for script in soup(["script", "style"]):
            script.decompose()
        page_text = soup.get_text(separator=" ", strip=True)
        check = await self._invoke_llm_with_retry(
            job_title, page_text[: config.validator_content_max_chars]
        )

        if check and check.is_active:
            logger.info(f"[JOB_VALIDATOR] Job '{job_title}' is active.")
            return None
        reason = check.reason if check else "LLM could not determine posting status"
        logger.info(
            f"[JOB_VALIDATOR] Job '{job_title}' is expired/inactive. Reason: {reason}"
        )
        return ValidationFailureReason.JOB_EXPIRED, reason

    async def is_job_valid(self, job: JobOffer) -> bool:
        """Backward-compatible wrapper used by the LangGraph graph node."""
        try:
            result = await self.validate_job_with_reason(job)
            return result.is_valid
        except Exception as error:
            logger.error(
                f"[JOB_VALIDATOR] Validation error for {job.url}: {str(error)}"
            )
            return False

    async def _invoke_llm_with_retry(
        self, job_title: str, text_to_analyze: str
    ) -> ExpirationCheck | None:
        """Invoke LLM with exponential backoff retry logic."""
        prompt = _EXPIRATION_CHECK_PROMPT.format(text=text_to_analyze)

        for attempt in range(config.validator_max_retries):
            try:
                logger.debug(
                    f"[JOB_VALIDATOR] LLM expiration check for '{job_title}' (attempt {attempt + 1})"
                )
                result = cast(ExpirationCheck, await self.checker.ainvoke(prompt))
                return result
            except Exception as error:
                if attempt < config.validator_max_retries - 1:
                    backoff = 2**attempt
                    logger.warning(
                        f"[JOB_VALIDATOR] LLM call failed, retrying in {backoff}s: {str(error)}"
                    )
                    await asyncio.sleep(backoff)
                else:
                    logger.error(
                        f"[JOB_VALIDATOR] LLM call failed after {config.validator_max_retries} attempts: {str(error)}"
                    )
                    return None
        return None
