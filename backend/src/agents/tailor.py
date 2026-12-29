from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.language_models import BaseChatModel
from src.schema.state import AgenticHireState, Application, NodeName
from src.utils.progress import emit, emit_job
from urllib.parse import urlparse
from loguru import logger
from typing import Any

_ADVISOR_SYSTEM_PROMPT = "You are a candid Career Advisor."

_EVALUATION_PROMPT_TEMPLATE = """\
The candidate's match with this job has already been assessed. Explain that verdict;
do not judge it again.

VERDICT: {verdict}

CANDIDATE CV CONTEXT:
{resume_context}

TARGET JOB:
Title: {title}
Company: {company}
Description: {description}

MATCH REASONING (from Orchestrator):
{analysis}

MAIN GAP: {gaps}

INSTRUCTIONS:
Write EXACTLY ONE concise sentence: what in the CV speaks for this job and, if there is
a gap, what to prepare before applying. Be honest about gaps without advising against
the verdict. The verdict is shown before your sentence, so do not repeat it.

EXAMPLE OUTPUT:
"Your 3 years of Python backend work covers the required stack; prepare an example of running services on Kubernetes."\
"""


def _verdict(score: float) -> str:
    """Decided by the match score, so the text can never contradict it."""
    if score >= 0.8:
        return "Worth applying"
    if score >= 0.6:
        return "Worth applying, with gaps"
    return "A stretch"


class TailorAgent:
    """
    The Tailor takes the shortlisted jobs and the candidate's CV context
    to generate highly personalized application materials.
    """

    def __init__(self, llm: BaseChatModel) -> None:
        self.llm = llm

    async def __call__(self, state: AgenticHireState) -> dict[str, Any]:
        logger.info("--- [NODE] EXECUTING TAILOR (CONTENT GENERATION) ---")

        shortlisted_jobs = state.get("shortlisted_jobs", [])
        resume_context = state.get("resume_context", "")

        if not shortlisted_jobs:
            logger.warning(
                "[TAILOR] No shortlisted jobs found. Tailor has nothing to do."
            )
            return {"status": "Tailor skipped: No jobs to process."}

        applications: dict[str, Application] = {}

        logger.debug(
            f"Tailoring applications for {len(shortlisted_jobs)} shortlisted jobs."
        )

        for job in shortlisted_jobs:
            await emit(
                NodeName.TAILOR, f"Writing insight for: {job.title} @ {job.company}"
            )
            logger.info(
                f"[TAILOR] Generating application materials for: {job.title} at {job.company}..."
            )

            verdict = _verdict(job.match_score)
            prompt = _EVALUATION_PROMPT_TEMPLATE.format(
                verdict=verdict,
                resume_context=resume_context,
                title=job.title,
                company=job.company,
                description=job.description or "",
                analysis=job.analysis or "",
                gaps=", ".join(job.gaps) or "none named",
            )

            # Generate the content
            logger.debug("Requesting LLM to generate tailor analysis...")
            response = await self.llm.ainvoke(
                [
                    SystemMessage(content=_ADVISOR_SYSTEM_PROMPT),
                    HumanMessage(content=prompt),
                ]
            )

            # Extract portal from URL
            portal = "Unknown Portal"
            if job.url:
                try:
                    portal = urlparse(job.url).netloc.replace("www.", "")
                except Exception as error:
                    logger.debug(f"Failed to parse URL {job.url}: {error}")

            found_job_offer = f"{portal} -> {job.url}\n\n{verdict} — {response.content}"

            applications[job.id] = {
                "found_job_offer": found_job_offer,
                "job_title": job.title,
                "company": job.company,
            }
            await emit_job(NodeName.TAILOR, job, "ready")
            logger.info(f"[TAILOR] {found_job_offer}")
            logger.debug(f"Tailored application generated for {job.id}")

        logger.info(
            f"[TAILOR] Generated {len(applications)} personalized applications."
        )
        return {
            "applications": applications,
            "status": f"Tailor generated {len(applications)} personalized applications.",
        }
