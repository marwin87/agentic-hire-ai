from src.config.settings import config
from pydantic import BaseModel
from src.llm import build_chat_model
from src.schema.state import JobOffer
from loguru import logger


class JobOfferList(BaseModel):
    """A collection of job offers extracted from search results."""

    offers: list[JobOffer]


class JobParser:
    """
    Specialized parser that takes raw search snippets and
    converts them into structured JobOffer objects.
    """

    def __init__(self, model_name: str | None = None) -> None:
        self.llm = build_chat_model(model_name or config.parser_model_name)

        self.structured_llm = self.llm.with_structured_output(JobOfferList)

    async def parse(self, raw_search_results: str) -> list[JobOffer]:
        """
        Processes raw text and returns a list of JobOffer objects.
        """
        system_prompt = """
        You are an expert Data Extraction Agent.
        Your task is to take raw search engine results and extract structured job posting information.
        If a specific field (like salary) is missing, leave it as 'N/A'.
        Ensure the 'id' is a short, unique string (e.g., 'company-title-hash').
        """

        human_prompt = f"Extract all job postings from these search results:\n\n{raw_search_results}"

        try:
            # The result is automatically an instance of JobOfferList (Pydantic)
            response = await self.structured_llm.ainvoke(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": human_prompt},
                ]
            )
            if isinstance(response, JobOfferList):
                return response.offers
            return []
        except Exception as error:
            logger.error(f"Error during job parsing: {error}")
            return []
