import asyncio
import urllib.parse
import uuid
from datetime import datetime
from typing import Any
from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
    BaseMessage,
    ToolCall,
)
from langchain_core.language_models import BaseChatModel
from src.schema.state import AgenticHireState, JobOffer, NodeName, build_job_id
from src.tools.search import job_search_tool
from src.tools.scrape import scrape_webpage_tool, JOB_LINKS_PREFIX, JOB_POSTING_PREFIX
from src.tools.job_parser import JobParser
from src.utils.progress import emit, emit_job
from src.config.settings import config
from loguru import logger


def _system_prompt(search_variation: str) -> str:
    portals_list = "\n".join(f"  - {portal}" for portal in config.preferred_job_portals)
    return (
        "You are a professional Recruitment Scout. Your task is to find CONCRETE, ACTIVE job offers, not just search portal pages.\n"
        f"Today's date is {datetime.now():%Y-%m-%d}. Use this to determine if a job posting is old or expired.\n"
        f"PREFERRED PORTALS: Always search these portals first before exploring other sources:\n{portals_list}\n"
        "PRIORITY RULES:\n"
        "1. The “target_criteria” is the PRIMARY source of truth and MUST be strictly followed.\n"
        "2. The CV is SECONDARY and should be used only to refine relevance (skills, experience level, technologies).\n"
        "3. If there is any conflict between the CV and target_criteria, ALWAYS follow the target_criteria.\n"
        "STEPS:\n"
        "Step 1: Use the 'job_search_tool' to find job portals or specific job openings that match the candidate's CV. IMPORTANT: Do NOT restrict your search queries using 'site:' operators (e.g., site:linkedin.com). Search the broader web to find diverse opportunities across all company career pages and job boards.\n"
        "Step 2: Use the 'scrape_webpage_tool' to open URLs found in Step 1. Handle the result based on what it returns:\n"
        "  - If the result contains job content (Title, Company, Description), proceed to Step 3.\n"
        "  - If the result starts with 'JOB_LINKS:' followed by URLs (one per line), it found a listing page — call 'scrape_webpage_tool' on each of those URLs individually to retrieve the actual job content, then proceed to Step 3.\n"
        "  - If the result starts with 'Error:', skip that URL and try the next one.\n"
        "Step 3: IMPORTANT: Check the scraped content of each job offer for signs that it is expired, closed, or no longer accepting applications (e.g., 'offer expired', 'job is closed', 'position filled'). If it is expired, discard it and search for another one.\n"
        "Step 4: Once you have identified valid, active jobs, write a comprehensive final message containing the exact Title, Company, FULL Description, and concrete URL for ONLY the approved active jobs. Do not mention or include discarded jobs in this final summary."
        f"{search_variation}"
    )


class ScoutAgent:
    """
    The ScoutAgent analyzes the candidate's CV and uses OrioSearch
    to find relevant job postings. It also scrapes the found portals to extract
    concrete job offers instead of just search pages.
    """

    def __init__(self, llm: BaseChatModel) -> None:
        self.llm = llm.bind_tools([job_search_tool, scrape_webpage_tool])
        self.parser = JobParser()

    @staticmethod
    def _normalize_url(url: str) -> str:
        if not url or url == "N/A":
            return url
        parsed = urllib.parse.urlparse(url)
        normalized = urllib.parse.urlunparse(
            (
                parsed.scheme,
                parsed.netloc.lower(),
                parsed.path.rstrip("/"),
                parsed.params,
                "",
                "",
            )
        )
        return normalized

    async def __call__(
        self, state: AgenticHireState, cv_context: str | None = None
    ) -> dict[str, Any]:
        scout_runs = state.get("scout_runs", 0) + 1
        logger.info(f"--- [NODE] EXECUTING SCOUT AGENT (Run {scout_runs}) ---")
        run_label = f" (Run {scout_runs})" if scout_runs > 1 else ""
        await emit(
            NodeName.SCOUT,
            f"🔍 Scout starting{run_label}...",
            run=scout_runs,
            max_runs=config.max_scout_runs,
        )

        resume_context = cv_context or state.get(
            "resume_context", "No resume context provided."
        )
        target_criteria = (
            state.get("target_criteria") or "open job roles matching the candidate's CV"
        )

        seen_urls = {self._normalize_url(url) for url in state.get("seen_jobs", [])}
        rejected_jobs = state.get("rejected_jobs", [])
        prior_jobs = state.get("found_jobs", []) + rejected_jobs
        urls_to_avoid = seen_urls | {
            self._normalize_url(job.url) for job in prior_jobs if job.url
        }
        titles_to_avoid = [job.title for job in prior_jobs if job.title]
        logger.debug(
            f"Previously evaluated jobs count: {len(titles_to_avoid)}, "
            f"seen jobs count: {len(seen_urls)}"
        )

        messages: list[BaseMessage] = [
            SystemMessage(
                content=_system_prompt(
                    self._search_variation(scout_runs, titles_to_avoid, urls_to_avoid)
                )
            ),
            HumanMessage(
                content=(
                    f"Candidate CV:\n{resume_context}\n\nPreferences: {target_criteria}"
                )
            ),
        ]
        await self._search_preferred_portals(target_criteria, messages)
        await self._run_tool_loop(messages)
        found_jobs = await self._parse_answers(messages, urls_to_avoid)

        if not found_jobs:
            found_jobs = await self._fallback_search(target_criteria, urls_to_avoid)

        # The parser LLM invents ids; they end up as the database primary key
        user_id = state.get("user_id")
        if user_id:
            found_jobs = [
                job.model_copy(update={"id": build_job_id(user_id, job)})
                for job in found_jobs
            ]

        seen_urls.update(self._normalize_url(job.url) for job in found_jobs if job.url)

        logger.info(f"[SCOUT] Found {len(found_jobs)} jobs.")
        for job in found_jobs:
            await emit_job(NodeName.SCOUT, job, "found")
        await emit(NodeName.SCOUT, f"✓ Found {len(found_jobs)} job offer(s)")
        return {
            "found_jobs": found_jobs,
            "scout_runs": scout_runs,
            "status": f"Scouted {len(found_jobs)} opportunities.",
            "seen_jobs": list(seen_urls),
        }

    @staticmethod
    def _search_variation(
        scout_runs: int, titles_to_avoid: list[str], urls_to_avoid: set[str]
    ) -> str:
        """Extra instructions for a repeated search, to get new results."""
        if scout_runs <= 1:
            return ""
        variation = (
            f" This is search attempt #{scout_runs}. Try finding different, more "
            "recent, or alternative job postings than before."
        )
        if titles_to_avoid or urls_to_avoid:
            variation += (
                "\nIMPORTANT: Skip these previously evaluated/rejected jobs: "
                f"{', '.join(titles_to_avoid)}. Also avoid any jobs from these URLs: "
                f"{', '.join(urls_to_avoid)}"
            )
        return variation

    async def _search_preferred_portals(
        self, target_criteria: str, messages: list[BaseMessage]
    ) -> None:
        """Run one search per preferred portal before the LLM starts.

        The results are added as tool calls the LLM seems to have made itself, so
        those domains always appear and it follows up on their JOB_LINKS.
        """
        for portal_url in config.preferred_job_portals:
            domain = urllib.parse.urlparse(portal_url).netloc
            query = f"{target_criteria} {domain}"
            logger.debug(f"[SCOUT] Pre-seeding portal search: {query}")
            await emit(NodeName.SCOUT, f"Searching {domain}...")
            try:
                search_result = await job_search_tool.ainvoke({"query": query})
            except Exception as error:
                logger.warning(f"[SCOUT] Pre-seed search failed for {domain}: {error}")
                continue
            tool_call_id = uuid.uuid4().hex
            messages.append(
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": tool_call_id,
                            "name": "job_search_tool",
                            "args": {"query": query},
                        }
                    ],
                )
            )
            messages.append(
                ToolMessage(
                    name="job_search_tool",
                    tool_call_id=tool_call_id,
                    content=str(search_result),
                )
            )

    async def _run_tool_loop(self, messages: list[BaseMessage]) -> None:
        """Let the LLM search and scrape until it answers without a tool call."""
        logger.info(
            f"[SCOUT] Starting LLM interaction loop "
            f"(max {config.scout_max_iterations} iterations)."
        )
        for iteration in range(1, config.scout_max_iterations + 1):
            logger.debug(f"LLM interaction loop iteration {iteration}")
            response = await self.llm.ainvoke(messages)
            messages.append(response)

            if not response.tool_calls:
                logger.debug("No tool calls made by the LLM. Exiting loop.")
                return

            for tool_call in response.tool_calls:
                if tool_message := await self._execute_tool(tool_call):
                    messages.append(tool_message)

        # The loop ran out while still calling tools: ask for the summary
        if messages[-1].type == "tool":
            logger.debug("Forcing final LLM summarization after tool executions.")
            messages.append(await self.llm.ainvoke(messages))

    async def _execute_tool(self, tool_call: ToolCall) -> ToolMessage | None:
        """Run one requested tool; None when there is nothing to answer."""
        name, call_id, args = tool_call["name"], tool_call["id"], tool_call["args"]
        if not (name and call_id and args):
            logger.warning(f"[SCOUT] Incomplete tool_call: {tool_call}")
            return None

        try:
            logger.debug(f"[SCOUT] Executing tool: {name} with {args}")
            result: ToolMessage | None = None
            if name == "job_search_tool":
                await emit(NodeName.SCOUT, f'Searching: "{args.get("query", "")}"')
                content = str(await job_search_tool.ainvoke(args))
                result = ToolMessage(name=name, tool_call_id=call_id, content=content)
            elif name == "scrape_webpage_tool":
                await emit(NodeName.SCOUT, f"Scraping: {args.get('url', '')}")
                content = str(await scrape_webpage_tool.ainvoke(args))
                await self._report_scrape(content)
                result = ToolMessage(name=name, tool_call_id=call_id, content=content)
            await asyncio.sleep(config.scout_rate_limit_delay)
            return result
        except Exception as error:
            logger.opt(exception=True).error(
                f"Tool execution failed: {type(error).__name__}: {error!r}"
            )
            return ToolMessage(
                name=name,
                tool_call_id=call_id,
                content=f"Error executing tool: {type(error).__name__}",
            )

    @staticmethod
    async def _report_scrape(content: str) -> None:
        if content.startswith(JOB_LINKS_PREFIX):
            link_count = len(content.strip().splitlines()) - 1
            await emit(
                NodeName.SCOUT,
                f"  → Found {link_count} job links, scraping individually...",
            )
        elif content.startswith(JOB_POSTING_PREFIX):
            await emit(NodeName.SCOUT, "  → Job offer found ✓")

    async def _parse_unseen(self, text: str, urls_to_avoid: set[str]) -> list[JobOffer]:
        return [
            job
            for job in await self.parser.parse(text)
            if not (job.url and self._normalize_url(job.url) in urls_to_avoid)
        ]

    async def _parse_answers(
        self, messages: list[BaseMessage], urls_to_avoid: set[str]
    ) -> list[JobOffer]:
        """Turn the LLM's written answers into offers."""
        answers = "".join(
            f"{message.content}\n\n"
            for message in messages
            if message.type == "ai"
            and not getattr(message, "tool_calls", [])
            and message.content
            and isinstance(message.content, str)
        )
        if not answers:
            return []
        try:
            jobs = await self._parse_unseen(answers, urls_to_avoid)
        except Exception as error:
            logger.opt(exception=True).error(
                f"Parser failed: {type(error).__name__}: {error!r}. "
                "Continuing with empty results."
            )
            return []
        logger.debug(f"Parsed {len(jobs)} jobs from messages.")
        return jobs

    async def _fallback_search(
        self, target_criteria: str, urls_to_avoid: set[str]
    ) -> list[JobOffer]:
        """One plain search, parsed directly, when the agent loop found nothing."""
        logger.warning(
            "[SCOUT] No jobs found through agent loop. Running fallback search..."
        )
        query = f"{target_criteria} open positions"
        try:
            await asyncio.sleep(config.scout_rate_limit_delay)
            raw_results = str(await job_search_tool.ainvoke({"query": query}))
            jobs = await self._parse_unseen(raw_results, urls_to_avoid)
        except Exception as error:
            logger.opt(exception=True).error(
                f"Fallback search failed: {type(error).__name__}: {error!r}"
            )
            return []
        logger.debug(f"Parsed {len(jobs)} jobs from fallback search.")
        return jobs
