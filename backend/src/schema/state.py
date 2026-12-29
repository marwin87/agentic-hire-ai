from enum import StrEnum
from typing import Annotated, TypedDict
import operator
from uuid import UUID, uuid5
from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema


class NodeName(StrEnum):
    """Workflow steps, as named in the graph and in progress events."""

    SCOUT = "scout"
    VALIDATE = "validate_jobs"
    ORCHESTRATOR = "orchestrator"
    TAILOR = "tailor"


class Application(TypedDict):
    """What the Tailor writes for one shortlisted job."""

    found_job_offer: str
    job_title: str
    company: str


class JobOffer(BaseModel):
    """
    Structured model for a single job posting.
    Using Pydantic allows for easy validation and LLM structured output.
    """

    id: str = Field(..., description="Unique identifier for the job post")
    title: str = Field(description="Job title")
    company: str = Field(description="Company name")
    description: str | None = Field(
        default=None, description="Full text of the job description"
    )
    url: str = Field(description="Direct link to the posting")
    salary_range: str | None = Field(
        default=None, description="Salary info if available"
    )
    # Set by the orchestrator only; hidden from the schema the scout parser fills in
    match_score: SkipJsonSchema[float] = Field(
        default=0.0, description="Semantic match score from 0 to 1"
    )
    analysis: SkipJsonSchema[str | None] = Field(
        default=None, description="Orchestrator's reasoning for this match"
    )
    strengths: SkipJsonSchema[list[str]] = Field(default_factory=list)
    gaps: SkipJsonSchema[list[str]] = Field(default_factory=list)


def build_job_id(user_id: UUID, job: JobOffer) -> str:
    """Primary key of an offer: stable across searches, never shared between users."""
    has_url = job.url and job.url != "N/A"
    identity = job.url if has_url else f"{job.title}@{job.company}"
    return str(uuid5(user_id, identity))


def deduplicate_seen_jobs(existing: list[str], new: list[str]) -> list[str]:
    """Reducer function to maintain a unique, insertion-ordered list of seen job URLs."""
    return list(dict.fromkeys((existing or []) + (new or [])))


class _AgenticHireStateRequired(TypedDict):
    """Fields that must be present when creating initial workflow state."""

    target_criteria: str
    resume_context: str
    found_jobs: Annotated[list[JobOffer], operator.add]
    valid_jobs: list[JobOffer]
    shortlisted_jobs: list[JobOffer]
    applications: dict[str, Application]
    status: str
    max_offers: int
    scout_runs: int
    rejected_jobs: Annotated[list[JobOffer], operator.add]
    seen_jobs: Annotated[list[str], deduplicate_seen_jobs]


class AgenticHireState(_AgenticHireStateRequired, total=False):
    """
    The shared state of the LangGraph workflow.

    Required fields are defined in _AgenticHireStateRequired (total=True).
    Optional fields below are absent from single-user/simple invocations.
    """

    # Multi-user isolation — absent in single-user (CLI) mode
    user_id: UUID

    # Minimum match score to shortlist a job (defaults to 0.6 inside orchestrator)
    score_threshold: float
