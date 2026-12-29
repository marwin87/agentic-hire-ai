"""Outcome of validating one job posting."""

from enum import StrEnum

from pydantic import BaseModel


class ValidationFailureReason(StrEnum):
    """Machine-readable reason codes for job validation failure."""

    URL_INVALID = "URL_INVALID"
    HTTP_ERROR = "HTTP_ERROR"
    JOB_EXPIRED = "JOB_EXPIRED"
    VALIDATION_TIMEOUT = "VALIDATION_TIMEOUT"


class JobValidationResult(BaseModel):
    """Result returned by JobValidator.validate_job_with_reason()."""

    is_valid: bool
    reason_code: ValidationFailureReason | None = None
    reason_text: str = ""
    duration_ms: int = 0
