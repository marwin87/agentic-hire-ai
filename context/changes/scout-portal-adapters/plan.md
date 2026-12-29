# Scout Portal Adapters Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Scout sam znajduje prawdziwe oferty na pracuj.pl, NoFluffJobs i JustJoin, a LLM niczego o nich nie zmyśla.

**Architecture:** Jedno wywołanie LLM zamienia kryteria i CV na `SearchQuery`. Kod buduje adres listy na każdym portalu, pobiera strony ofert i czyta schema.org `JobPosting`. Graf staje się liniowy: scout → validate_jobs (bez LLM) → orchestrator → tailor.

**Tech Stack:** Python 3.13, LangGraph, httpx, BeautifulSoup, Playwright (tylko pracuj.pl), Pydantic, pytest; Next.js (usunięcie dwóch elementów UI).

**Spec:** `context/changes/scout-portal-adapters/spec.md`

## Odstępstwa od spec (do akceptacji razem z planem)

1. Filtry remote/seniority/miasto są w **adresie listy**, nie w `validate_jobs`. Portale same filtrują, a w JSON-LD pracuj.pl tych danych brakuje.
2. Duplikaty usuwa `scout` przed pokazaniem ofert, żeby nie wisiały na tablicy w stanie „found”.
3. Awaria wszystkich portali rzuca `ScoutError` z opisem, zamiast krawędzi warunkowej. Graf jest liniowy.
4. **Orchestrator dostaje kryteria użytkownika** (Task 4). Spec mówi „bez zmian”, ale bez tego „Avoid: …”, płaca i forma umowy przestałyby działać, bo dziś czyta je tylko agentowy Scout.

## Global Constraints

- **Nigdy `git commit`.** Po każdym tasku `git add` i propozycja komunikatu (Conventional Commits). Commituje użytkownik.
- **Nie tworzyć ani nie zmieniać brancha bez zgody.** Proponowany: `feat/scout-portal-adapters`.
- Type hints na wszystkich funkcjach i zmiennych modułowych; `uv run mypy src/` przechodzi.
- Testy: tylko `unittest.mock`, żadnej sieci. CI wymaga pokrycia ≥ 80%.
- Konfiguracja przez `AppConfig`; każde ustawienie w `.env.example` (pilnuje `tests/config/test_env_example.py`).
- Nazwy opisowe, bez jednoliterowych i skrótów.
- Łapiemy konkretne wyjątki, nigdy `except Exception` wokół sieci (`lessons.md`).
- Żadnych technik omijania zabezpieczeń portali.
- Komendy `uv` uruchamiane z `backend/`.

## Review Focus

1. Kryteria bez zawodu („coś zdalnie”) i puste CV: czytelna prośba o doprecyzowanie, nie losowe oferty (Task 3).
2. Miasto z polskimi znakami („Łódź”): poprawny adres na każdym portalu (Task 2).
3. Hasło ze znakami `C#`, `CI/CD`: zakodowane w adresie, nie ucina go (Task 2).
4. Nietypowy JSON-LD (firma jako napis, brak płacy, zepsuty skrypt): oferta parsowana albo pominięta, bez wyjątku (Task 1).
5. Wykluczenie „Avoid: …” wpływa na ocenę (Task 4).

## Pliki

| Plik | Odpowiedzialność |
|---|---|
| `backend/src/tools/portals.py` (nowy) | `SearchQuery`, adresy list, pobieranie, parser JSON-LD |
| `backend/src/agents/scout.py` (przepisany) | zapytanie → adaptery → scalenie |
| `backend/src/graph.py` | graf liniowy, walidacja bez LLM |
| `backend/scripts/check_portals.py` (nowy) | ręczny test żywych portali |

---

### Task 1: Parser oferty

**Files:**
- Create: `backend/src/tools/portals.py`
- Modify: `backend/src/schema/state.py` (pole w `JobOffer`)
- Test: `backend/tests/tools/test_portals.py`

**Interfaces:**
- Produces: `parse_offer(html: str, url: str) -> JobOffer | None`, `JobOffer.valid_through: str | None`

- [ ] **Step 1: Testy**

```python
"""Portal adapters: parsing, listing URLs and failures. No network."""

import json

from src.tools.portals import parse_offer


def page(data: object) -> str:
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'


def test_reads_posting_nested_in_graph() -> None:  # NoFluffJobs
    html = page(
        {
            "@graph": [
                {"@type": "Organization"},
                {
                    "@type": "JobPosting",
                    "title": "Senior Python Developer",
                    "hiringOrganization": {"name": "Connectis_"},
                    "description": "<span>Build APIs</span>",
                    "skills": [{"value": "Python"}, {"value": "Django"}],
                    "baseSalary": {"currency": "PLN", "value": {"value": 135, "unitText": "Hour"}},
                },
            ]
        }
    )
    job = parse_offer(html, "https://nofluffjobs.com/pl/job/x")
    assert job is not None
    assert (job.title, job.company) == ("Senior Python Developer", "Connectis_")
    assert job.description == "Skills: Python, Django\n\nBuild APIs"
    assert job.salary_range == "135 PLN / Hour"


def test_reads_pracuj_shape_without_description() -> None:
    html = page(
        {
            "@type": "JobPosting",
            "title": "Tester",
            "hiringOrganization": "Samsung",
            "description": None,
            "baseSalary": None,
            "responsibilities": "Planning test cases",
            "experienceRequirements": "Python",
            "validThrough": "2027-01-20T22:59:59Z",
        }
    )
    job = parse_offer(html, "https://www.pracuj.pl/praca/x,oferta,1")
    assert job is not None
    assert job.company == "Samsung"
    assert job.description == "Requirements: Python\n\nResponsibilities: Planning test cases"
    assert job.salary_range is None
    assert job.valid_through == "2027-01-20T22:59:59Z"


def test_salary_range() -> None:  # JustJoin / min-max
    html = page(
        {
            "@type": "JobPosting",
            "title": "Dev",
            "baseSalary": {"currency": "PLN", "value": {"minValue": 1, "maxValue": 2}},
        }
    )
    job = parse_offer(html, "u")
    assert job is not None and job.salary_range == "1-2 PLN"


def test_unusable_pages_give_nothing() -> None:
    assert parse_offer("<html>Just a moment...</html>", "u") is None
    assert parse_offer('<script type="application/ld+json">{oops</script>', "u") is None
    assert parse_offer(page({"@type": "JobPosting"}), "u") is None  # no title
    assert parse_offer(page(["text", 1]), "u") is None
```

- [ ] **Step 2:** `uv run pytest tests/tools/test_portals.py -v` → FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implementacja.** W `JobOffer`, po `salary_range`:

```python
    # Read from the page, never written by a model
    valid_through: SkipJsonSchema[str | None] = None
```

`backend/src/tools/portals.py`:

```python
"""Job portals the Scout searches: listing page -> offer pages -> JobPosting data."""

import json
from typing import Any

from bs4 import BeautifulSoup

from src.config.settings import config
from src.schema.state import JobOffer


def _text(value: object) -> str:
    """Plain text of a JSON-LD value, whatever shape the portal gave it."""
    if isinstance(value, str):
        return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    if isinstance(value, list):
        return ", ".join(filter(None, map(_text, value)))
    if isinstance(value, dict):
        return _text(value.get("description") or value.get("value") or value.get("name"))
    return ""


def _posting(html: str) -> dict[str, Any] | None:
    """The page's schema.org JobPosting: alone, in a list or inside @graph."""
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if not isinstance(item, dict):
                continue
            for node in item.get("@graph", [item]):
                if isinstance(node, dict) and node.get("@type") == "JobPosting":
                    return node
    return None


def _salary(base: object) -> str | None:
    if not isinstance(base, dict):
        return None
    value = base.get("value")
    unit = None
    if isinstance(value, dict):
        low, high = value.get("minValue"), value.get("maxValue")
        unit = value.get("unitText")
        value = f"{low}-{high}" if low and high else value.get("value") or low or high
    if not value:
        return None
    parts = [str(value), base.get("currency"), f"/ {unit}" if unit else None]
    return " ".join(filter(None, parts))[:100]


def parse_offer(html: str, url: str) -> JobOffer | None:
    """An offer built only from what the page states; None if it states none."""
    posting = _posting(html)
    if posting is None or not (title := _text(posting.get("title"))):
        return None
    organization = posting.get("hiringOrganization")
    if isinstance(organization, dict):
        organization = organization.get("name")
    # requirements first, so that truncation cuts the company's marketing last
    sections = [
        ("Skills: ", posting.get("skills")),
        ("Requirements: ", posting.get("experienceRequirements")),
        ("Responsibilities: ", posting.get("responsibilities")),
        ("", posting.get("description")),
    ]
    description = "\n\n".join(
        label + text for label, value in sections if (text := _text(value))
    )
    return JobOffer(
        id=url,
        title=title[:255],
        company=_text(organization)[:255] or "Unknown",
        description=description[: config.scraper_description_max_chars] or None,
        url=url,
        salary_range=_salary(posting.get("baseSalary")),
        valid_through=_text(posting.get("validThrough")) or None,
    )
```

- [ ] **Step 4:** `uv run pytest tests/tools/test_portals.py -v` → PASS.
- [ ] **Step 5:** `git add src/tools/portals.py src/schema/state.py tests/tools/test_portals.py`; propozycja: `feat(scout): parse job postings from portal pages`

---

### Task 2: Adresy list i wyszukiwanie na portalu

**Files:**
- Modify: `backend/src/tools/portals.py`
- Test: `backend/tests/tools/test_portals.py`

**Interfaces:**
- Consumes: `parse_offer`
- Produces:
  - `SearchQuery(keyword: str, seniority: Literal["junior","mid","senior"] | None, remote: bool, city: str | None)`
  - `PortalError(Exception)`
  - `PORTALS: dict[str, Portal]` z kluczami `"pracuj"`, `"nofluffjobs"`, `"justjoin"`
  - `search_portal(portal: Portal, query: SearchQuery, limit: int) -> list[JobOffer]` (async)

- [ ] **Step 1: Testy** (dopisać; importy na górę pliku)

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from src.tools.portals import (
    PORTALS,
    Get,
    PortalError,
    SearchQuery,
    _browser,
    _http,
    search_portal,
)


def url_for(name: str, **query: object) -> str:
    return PORTALS[name].listing_url(SearchQuery.model_validate(query))


def test_listing_urls_with_filters() -> None:
    query = {"keyword": "python", "seniority": "senior", "remote": True}
    assert url_for("justjoin", **query) == (
        "https://justjoin.it/job-offers/remote?keyword=python&experience-level=senior"
    )
    assert url_for("nofluffjobs", **query) == (
        "https://nofluffjobs.com/pl/praca-zdalna"
        "?criteria=keyword%3Dpython%20seniority%3Dsenior"
    )
    assert url_for("pracuj", **query) == (
        "https://www.pracuj.pl/praca/python;kw?et=18&wm=home-office"
    )


def test_listing_urls_with_polish_city() -> None:
    query = {"keyword": "python", "city": "Łódź"}
    assert "/job-offers/lodz?" in url_for("justjoin", **query)
    assert "/pl/lodz?" in url_for("nofluffjobs", **query)
    assert url_for("pracuj", **query).endswith("/python;kw/%C5%82%C3%B3d%C5%BA;wp")


@pytest.mark.parametrize("name", ["justjoin", "nofluffjobs", "pracuj"])
@pytest.mark.parametrize(("keyword", "encoded"), [("C#", "C%23"), ("CI/CD", "CI%2FCD")])
def test_listing_urls_encode_keyword(name: str, keyword: str, encoded: str) -> None:
    assert encoded in url_for(name, keyword=keyword)


def fake_portal(pages: dict[str, str]):  # type: ignore[no-untyped-def]
    async def get(url: str) -> str:
        if url not in pages:
            raise PortalError("HTTP 404")
        return pages[url]

    @asynccontextmanager
    async def fetcher() -> AsyncIterator[Get]:
        yield get

    return PORTALS["justjoin"]._replace(listing_url=lambda query: "list", fetcher=fetcher)


POSTING: str = page({"@type": "JobPosting", "title": "Dev", "description": "d"})
QUERY: SearchQuery = SearchQuery(keyword="python")


async def test_search_reads_offers_once_up_to_limit() -> None:
    listing = "/job-offer/one /job-offer/one /job-offer/gone /job-offer/three"
    portal = fake_portal(
        {"list": listing, "https://justjoin.it/job-offer/one": POSTING,
         "https://justjoin.it/job-offer/three": POSTING}
    )
    jobs = await search_portal(portal, QUERY, limit=2)  # one + gone
    assert [job.url for job in jobs] == ["https://justjoin.it/job-offer/one"]


@pytest.mark.parametrize(
    ("pages", "reason"),
    [
        ({}, "404"),
        ({"list": "nothing here"}, "no offer links"),
        ({"list": "/job-offer/one", "https://justjoin.it/job-offer/one": "x"}, "none readable"),
    ],
)
async def test_search_failures_are_loud(pages: dict[str, str], reason: str) -> None:
    with pytest.raises(PortalError, match=reason):
        await search_portal(fake_portal(pages), QUERY, limit=5)


async def test_http_error_status_raises() -> None:
    client = partial(
        httpx.AsyncClient,
        transport=httpx.MockTransport(lambda request: httpx.Response(403)),
    )
    with patch("src.tools.portals.httpx.AsyncClient", client):
        async with _http() as get:
            with pytest.raises(httpx.HTTPStatusError):
                await get("https://justjoin.it/x")


async def test_browser_challenge_page_raises() -> None:
    browser = AsyncMock()
    browser.new_page.return_value.goto.return_value = MagicMock(status=403)
    playwright = MagicMock()
    playwright.chromium.launch = AsyncMock(return_value=browser)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=playwright)
    context.__aexit__ = AsyncMock(return_value=False)
    with patch("src.tools.portals.async_playwright", return_value=context):
        async with _browser() as get:
            with pytest.raises(PortalError, match="403"):
                await get("https://www.pracuj.pl/x")
    browser.close.assert_awaited_once()
```

- [ ] **Step 2:** `uv run pytest tests/tools/test_portals.py -v` → FAIL (`ImportError`).

- [ ] **Step 3: Implementacja** (dopisać do `portals.py`; importy na górę)

```python
import asyncio
import re
import unicodedata
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Literal, NamedTuple
from urllib.parse import quote, urlencode

import httpx
from loguru import logger
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright
from pydantic import BaseModel, Field


class SearchQuery(BaseModel):
    """What to type into a portal's search and which of its filters to set."""

    keyword: str = Field(description="Technology or role, 1-3 words")
    seniority: Literal["junior", "mid", "senior"] | None = None
    remote: bool = False
    city: str | None = Field(None, description="Polish city, in Polish spelling")


class PortalError(Exception):
    """A portal gave no usable offers; the message says why."""


Get = Callable[[str], Awaitable[str]]


class Portal(NamedTuple):
    listing_url: Callable[[SearchQuery], str]
    link_pattern: str
    base: str  # prefix of relative offer links
    fetcher: Callable[[], AbstractAsyncContextManager[Get]]


def _slug(city: str) -> str:
    plain = unicodedata.normalize("NFKD", city.lower().replace("ł", "l"))
    return quote(plain.encode("ascii", "ignore").decode().replace(" ", "-"))


def _justjoin_url(query: SearchQuery) -> str:
    place = _slug(query.city) if query.city else "all-locations"
    params = {"keyword": query.keyword}
    if query.seniority:
        params["experience-level"] = query.seniority
    return (
        f"https://justjoin.it/job-offers/{'remote' if query.remote else place}"
        f"?{urlencode(params, quote_via=quote)}"
    )


def _nofluffjobs_url(query: SearchQuery) -> str:
    place = f"/{_slug(query.city)}" if query.city else ""
    criteria = f"keyword={query.keyword}"
    if query.seniority:
        criteria += f" seniority={query.seniority}"
    return (
        f"https://nofluffjobs.com/pl{'/praca-zdalna' if query.remote else place}"
        f"?criteria={quote(criteria, safe='')}"
    )


_PRACUJ_LEVELS: dict[str, int] = {"junior": 17, "mid": 4, "senior": 18}


def _pracuj_url(query: SearchQuery) -> str:
    url = f"https://www.pracuj.pl/praca/{quote(query.keyword, safe='')};kw"
    if query.city and not query.remote:
        url += f"/{quote(query.city.lower())};wp"
    params: dict[str, str | int] = {}
    if query.seniority:
        params["et"] = _PRACUJ_LEVELS[query.seniority]
    if query.remote:
        params["wm"] = "home-office"
    return f"{url}?{urlencode(params)}" if params else url


@asynccontextmanager
async def _http() -> AsyncIterator[Get]:
    async with httpx.AsyncClient(
        headers={"User-Agent": config.scraper_user_agent},
        timeout=config.scraper_page_timeout_ms / 1000,
        follow_redirects=True,
    ) as client:

        async def get(url: str) -> str:
            response = await client.get(url)
            response.raise_for_status()
            return response.text

        yield get


@asynccontextmanager
async def _browser() -> AsyncIterator[Get]:
    """For pracuj.pl, which answers plain HTTP clients with a Cloudflare page."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        slots = asyncio.Semaphore(config.scraper_browser_concurrency)

        async def get(url: str) -> str:
            async with slots:
                page = await browser.new_page(user_agent=config.scraper_user_agent)
                try:
                    response = await page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=config.scraper_page_timeout_ms,
                    )
                    if response is None or response.status >= 400:
                        status = response.status if response else "no response"
                        raise PortalError(f"HTTP {status}")
                    await page.wait_for_timeout(config.scraper_js_render_wait_ms)
                    return await page.content()
                finally:
                    await page.close()

        try:
            yield get
        finally:
            await browser.close()


PORTALS: dict[str, Portal] = {
    "justjoin": Portal(
        _justjoin_url, r"/job-offer/[a-z0-9\-]+", "https://justjoin.it", _http
    ),
    "nofluffjobs": Portal(
        _nofluffjobs_url,
        r'(?<=href=")/pl/job/[^"?#]+',
        "https://nofluffjobs.com",
        _http,
    ),
    "pracuj": Portal(
        _pracuj_url,
        r'https://www\.pracuj\.pl/praca/[^"\\?#<> ]+,oferta,\d+',
        "",
        _browser,
    ),
}


async def _offer(get: Get, url: str) -> JobOffer | None:
    try:
        return parse_offer(await get(url), url)
    except (httpx.HTTPError, PlaywrightError, PortalError) as error:
        logger.warning(f"[PORTALS] Skipping {url}: {error}")
        return None


async def search_portal(
    portal: Portal, query: SearchQuery, limit: int
) -> list[JobOffer]:
    listing_url = portal.listing_url(query)
    logger.info(f"[PORTALS] Searching {listing_url}")
    try:
        async with portal.fetcher() as get:
            listing = await get(listing_url)
            found = re.findall(portal.link_pattern, listing)
            links = list(dict.fromkeys(portal.base + link for link in found))[:limit]
            if not links:
                raise PortalError("no offer links on the listing page")
            offers = await asyncio.gather(*(_offer(get, link) for link in links))
    except (httpx.HTTPError, PlaywrightError) as error:
        raise PortalError(str(error)) from error
    jobs = [offer for offer in offers if offer]
    if not jobs:
        raise PortalError(f"{len(links)} offer pages, none readable")
    return jobs
```

- [ ] **Step 4:** `uv run pytest tests/tools/test_portals.py -v && uv run mypy src/` → PASS.
- [ ] **Step 5:** `git add src/tools/portals.py tests/tools/test_portals.py`; propozycja: `feat(scout): search three job portals directly`

---

### Task 3: Nowy Scout i liniowy graf

Jeden task, bo stan, graf i agent zmieniają się razem.

**Files:**
- Rewrite: `backend/src/agents/scout.py`, `backend/tests/agents/test_scout_async.py`, `backend/tests/test_graph.py`
- Modify: `src/graph.py`, `src/schema/state.py`, `src/services/workflow.py`, `src/api/routes/workflows.py`, `src/agents/agents.py`, `src/config/settings.py`, `.env.example`
- Delete: `src/tools/{search,scrape,job_parser,job_validator}.py`, `src/schema/validation.py`, `tests/agents/test_scout_tool_loop.py`, `tests/tools/{test_scrape,test_search_retry,test_job_parser,test_validator_async}.py`
- Modify tests: `tests/test_graph_workflow.py`, `tests/test_job_events.py`, `tests/agents/{test_agent_factory,test_orchestrator_async,test_tailor_async}.py`, `tests/api/test_routes_workflows.py`, `tests/integration/test_streaming_resilience.py`

**Interfaces:**
- Consumes: `PORTALS`, `SearchQuery`, `PortalError`, `search_portal`
- Produces: `ScoutAgent(llm)`, `ScoutError(Exception)` w `src.agents.scout`; `config.preferred_job_portals: list[Literal["pracuj","nofluffjobs","justjoin"]]`

- [ ] **Step 1: Testy Scouta** (`tests/agents/test_scout_async.py`, cały plik)

```python
"""Scout: one planning call, then the portal adapters."""

from typing import cast
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from src.agents.scout import ScoutAgent, ScoutError
from src.schema.state import AgenticHireState, JobOffer, build_job_id
from src.tools.portals import PortalError, SearchQuery


def job(url: str, title: str = "Dev", company: str = "Acme") -> JobOffer:
    return JobOffer(id=url, title=title, company=company, description="d", url=url)


def scout(keyword: str = "python") -> ScoutAgent:
    llm = MagicMock()
    llm.with_structured_output.return_value.ainvoke = AsyncMock(
        return_value=SearchQuery(keyword=keyword)
    )
    return ScoutAgent(llm)


STATE: AgenticHireState = cast(
    AgenticHireState, {"target_criteria": "python", "resume_context": "cv"}
)


async def test_interleaves_portals_and_drops_duplicates() -> None:
    results = [
        [job("p1", "A"), job("p2", "B")],
        [job("n1", "C"), job("n2", "c", "ACME")],  # same offer, other region
        PortalError("HTTP 403"),
    ]
    with patch("src.agents.scout.search_portal", AsyncMock(side_effect=results)):
        update = await scout()(STATE)
    assert [found.url for found in update["found_jobs"]] == ["p1", "n1", "p2"]


async def test_ids_are_per_user() -> None:
    user_id = uuid4()
    with patch(
        "src.agents.scout.search_portal",
        AsyncMock(side_effect=[[job("u1")], [], []]),
    ):
        update = await scout()(cast(AgenticHireState, {**STATE, "user_id": user_id}))
    found = update["found_jobs"][0]
    assert found.id == build_job_id(user_id, job("u1"))


async def test_all_portals_failing_is_an_error() -> None:
    failing = AsyncMock(side_effect=PortalError("HTTP 500"))
    with patch("src.agents.scout.search_portal", failing):
        with pytest.raises(ScoutError, match="justjoin: HTTP 500"):
            await scout()(STATE)


async def test_unexpected_errors_are_not_hidden() -> None:
    failing = AsyncMock(side_effect=RuntimeError("bug"))
    with patch("src.agents.scout.search_portal", failing):
        with pytest.raises(RuntimeError):
            await scout()(STATE)


async def test_no_keyword_asks_for_one() -> None:
    search = AsyncMock()
    with patch("src.agents.scout.search_portal", search):
        with pytest.raises(ScoutError, match="which job"):
            await scout(keyword="  ")(STATE)
    search.assert_not_awaited()
```

- [ ] **Step 2:** `uv run pytest tests/agents/test_scout_async.py -v` → FAIL (`ImportError: ScoutError`).

- [ ] **Step 3: `src/agents/scout.py`** (cały plik)

```python
"""Finds offers: the LLM says what to search for, the portal adapters do the search."""

import asyncio
from itertools import zip_longest
from typing import Any, cast

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from loguru import logger

from src.config.settings import config
from src.schema.state import AgenticHireState, JobOffer, NodeName, build_job_id
from src.tools.portals import PORTALS, PortalError, SearchQuery, search_portal
from src.utils.progress import emit, emit_job

_PLAN_PROMPT: str = """\
Turn a job seeker's request into a search query for Polish job portals.
keyword: the technology or role to type into the search box, 1-3 words, without
seniority, location or work mode. The request wins over the CV; if the request names
no job, take the main one from the CV; leave it empty if neither says.
seniority: junior, mid or senior; null if not stated or if several are.
remote: true only if remote work is asked for and hybrid and on-site are not.
city: a Polish city in Polish spelling, or null ("Poland" is not a city)."""


class ScoutError(Exception):
    """The search could not run; the message is shown to the user."""


def _merge(per_portal: list[list[JobOffer]]) -> list[JobOffer]:
    """Take one from each portal in turn and drop repeated offers."""
    seen: set[object] = set()
    merged: list[JobOffer] = []
    for row in zip_longest(*per_portal):
        for job in row:
            if job is None:
                continue
            keys = {job.url, (job.title.casefold(), job.company.casefold())}
            if not keys & seen:
                merged.append(job)
            seen |= keys
    return merged


class ScoutAgent:
    def __init__(self, llm: BaseChatModel) -> None:
        self.planner = llm.with_structured_output(SearchQuery)

    async def __call__(
        self, state: AgenticHireState, cv_context: str | None = None
    ) -> dict[str, Any]:
        logger.info("--- [NODE] EXECUTING SCOUT AGENT ---")
        await emit(NodeName.SCOUT, "🔍 Scout starting...")
        resume = cv_context or state.get("resume_context", "")
        query = cast(
            SearchQuery,
            await self.planner.ainvoke(
                [
                    SystemMessage(content=_PLAN_PROMPT),
                    HumanMessage(
                        content=f"Request: {state.get('target_criteria', '')}\n\nCV:\n{resume}"
                    ),
                ]
            ),
        )
        if not query.keyword.strip():
            raise ScoutError(
                "Say which job you are looking for, e.g. 'Python developer'."
            )

        names = config.preferred_job_portals
        await emit(NodeName.SCOUT, f'Searching {", ".join(names)} for "{query.keyword}"')
        results = await asyncio.gather(
            *(
                search_portal(PORTALS[name], query, config.max_valid_offers)
                for name in names
            ),
            return_exceptions=True,
        )
        per_portal: list[list[JobOffer]] = []
        failures: list[str] = []
        for name, result in zip(names, results, strict=True):
            if isinstance(result, PortalError):
                failures.append(f"{name}: {result}")
                await emit(NodeName.SCOUT, f"⚠ {name} failed: {result}")
            elif isinstance(result, BaseException):
                raise result
            else:
                per_portal.append(result)
                await emit(NodeName.SCOUT, f"{name}: {len(result)} offer(s)")
        if not per_portal:
            raise ScoutError("No portal returned offers. " + "; ".join(failures))

        jobs = _merge(per_portal)
        if user_id := state.get("user_id"):
            jobs = [
                job.model_copy(update={"id": build_job_id(user_id, job)})
                for job in jobs
            ]
        for job in jobs:
            await emit_job(NodeName.SCOUT, job, "found")
        await emit(NodeName.SCOUT, f"✓ Found {len(jobs)} job offer(s)")
        return {"found_jobs": jobs, "status": f"Scouted {len(jobs)} opportunities."}
```

- [ ] **Step 4: Graf.** W `src/graph.py` usuń `EDGE_*`, `should_rescout`, import `JobValidator`-owych zależności; dodaj `from datetime import date`. Węzeł walidacji:

```python
async def validate_and_limit_jobs_node(state: AgenticHireState) -> dict[str, Any]:
    """Keep offers that have a description and have not expired."""
    max_offers = state.get("max_offers", config.max_valid_offers)
    today = date.today().isoformat()
    valid_jobs: list[JobOffer] = []
    rejected_jobs: list[JobOffer] = []
    for job in state.get("found_jobs", []):
        if len(valid_jobs) >= max_offers:
            break
        expired = job.valid_through is not None and job.valid_through[:10] < today
        if job.description and not expired:
            valid_jobs.append(job)
            await emit_job(NodeName.VALIDATE, job, "active")
        else:
            rejected_jobs.append(job)
            await emit_job(NodeName.VALIDATE, job, "expired")

    await emit(
        NodeName.VALIDATE, f"✓ {len(valid_jobs)} valid, {len(rejected_jobs)} rejected"
    )
    return {
        "valid_jobs": valid_jobs,
        "rejected_jobs": rejected_jobs,
        "status": f"Validated and limited to {len(valid_jobs)} jobs.",
    }
```

W `build_graph` zamiast `add_conditional_edges`:

```python
    workflow.add_edge(NodeName.VALIDATE, NodeName.ORCHESTRATOR)
```

- [ ] **Step 5: Stan, serwis, API, fabryka, konfiguracja**
  - `schema/state.py`: usuń `deduplicate_seen_jobs`, `scout_runs`, `seen_jobs`.
  - `services/workflow.py`, `build_initial_state`: usuń `scout_runs`, `seen_jobs`.
  - `api/routes/workflows.py`: w `_extract_node_summary` usuń `"scout_run"`. Import `from src.agents.scout import ScoutError`. W `search_jobs_workflow`, przed `except Exception` wokół `ainvoke`:

```python
        except ScoutError as error:
            return _failed_response(str(error))
```

   W `_run_workflow`, przed `except Exception`:

```python
    except ScoutError as error:
        await progress_queue.put(
            {"type": "error", "node": NodeName.SCOUT, "data": {"message": str(error)}}
        )
```

  - `agents/agents.py`: usuń import, pole i tworzenie `JobValidator` i `validator_llm`.
  - `config/settings.py`: usuń `max_scout_runs`, `scout_max_iterations`, `scout_rate_limit_delay`; zamień `preferred_job_portals`:

```python
    preferred_job_portals: list[Literal["pracuj", "nofluffjobs", "justjoin"]] = Field(
        default=["pracuj", "nofluffjobs", "justjoin"],
        description="Job portals to search, as a JSON array.",
    )
```

  - `.env.example`: usuń trzy wpisy, a portale opisz jako `# Job portals to search, as a JSON array.` + `# AGENTIC_HIRE_PREFERRED_JOB_PORTALS=["pracuj", "nofluffjobs", "justjoin"]`.
  - `git rm` plików z listy „Delete”.

- [ ] **Step 6: Pozostałe testy**
  - `test_graph.py`: zostaw testy `orchestrator_node`/`tailor_node`; usuń testy `should_rescout`, `deduplicate_seen_jobs`; testy walidacji i budowy grafu zastąp:

```python
async def test_validate_drops_expired_and_empty_then_limits() -> None:
    def job(job_id: str, **fields: object) -> JobOffer:
        base = {"id": job_id, "title": "T", "company": "C", "url": job_id, "description": "d"}
        return JobOffer.model_validate(base | fields)

    found = [
        job("old", valid_through="2000-01-01T00:00:00Z"),
        job("empty", description=None),
        job("a", valid_through="2999-01-01T00:00:00Z"),
        job("b"),
        job("c"),
    ]
    result = await validate_and_limit_jobs_node(
        cast(AgenticHireState, {"found_jobs": found, "max_offers": 2})
    )
    assert [kept.id for kept in result["valid_jobs"]] == ["a", "b"]
    assert [dropped.id for dropped in result["rejected_jobs"]] == ["old", "empty"]


@patch("src.graph.get_agent_factory")
def test_graph_is_linear(get_factory: Any) -> None:
    async def scout(state: AgenticHireState) -> dict[str, Any]:
        return {}

    get_factory.return_value.scout = scout
    edges = {(edge.source, edge.target) for edge in build_graph().get_graph().edges}
    assert edges == {
        ("__start__", "scout"),
        ("scout", "validate_jobs"),
        ("validate_jobs", "orchestrator"),
        ("orchestrator", "tailor"),
        ("tailor", "__end__"),
    }
```

  - `test_graph_workflow.py`: usuń testy `should_rescout` i walidacji (pokryte wyżej) oraz klucze `scout_runs`, `seen_jobs`; testy wywołujące `job_validator` przepisz tak, by podawały oferty z `description` zamiast mocka walidatora.
  - `test_job_events.py`: w `test_validation_reports_active_and_expired` usuń fabrykę i patch; druga oferta dostaje `"valid_through": "2000-01-01"`, pierwsza musi mieć `description`.
  - `test_agent_factory.py`: usuń patch `JobValidator` i asercję o nim.
  - `test_orchestrator_async.py`, `test_tailor_async.py`, `test_routes_workflows.py`: usuń klucze `scout_runs`, `seen_jobs`, `"scout_run"`.
  - `test_streaming_resilience.py`: popraw docstring (nie ma już bloków `except Exception` w Scoucie).
  - Dodaj w `test_routes_workflows.py`:

```python
async def test_scout_error_reaches_the_stream() -> None:
    graph = MagicMock()
    graph.astream.side_effect = ScoutError("justjoin: HTTP 500")
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    with patch("src.api.routes.workflows.get_graph", return_value=graph):
        await _run_workflow(queue, MagicMock(), uuid4(), AsyncMock())
    assert queue.get_nowait() == {
        "type": "error",
        "node": "scout",
        "data": {"message": "justjoin: HTTP 500"},
    }
```

- [ ] **Step 7:** `uv run pytest && uv run mypy src/ && uv run ruff format . && uv run ruff check .` → PASS (integracyjne wymagają PostgreSQL).
- [ ] **Step 8:** `git add -A backend .env.example`; propozycja: `feat(scout): replace the agent loop with portal adapters`

---

### Task 4: Kryteria w ocenie dopasowania

**Files:**
- Modify: `backend/src/agents/orchestrator.py`
- Test: `backend/tests/agents/test_prompt_content.py`, `test_orchestrator_async.py`

- [ ] **Step 1: Testy.** W `test_match_prompt_has_placeholders` dodaj `"{criteria}"`. W `test_orchestrator_async.py` dopisz test (wg istniejących fixture'ów pliku): stan z `target_criteria="Avoid: gambling"`, po wywołaniu `judge.ainvoke.await_args.args[0]` zawiera `"Avoid: gambling"`.
- [ ] **Step 2:** `uv run pytest tests/agents -v` → FAIL.
- [ ] **Step 3:** W `_MATCH_PROMPT_TEMPLATE`, po `{cv_context}`:

```text
CANDIDATE PREFERENCES:
{criteria}
If the job clearly breaks a preference (something listed under Avoid, the wrong work
mode or contract, pay below the stated salary), score it below 0.5. A detail the job
does not mention is not a breach.
```

i w `.format(...)`:

```python
                criteria=state.get("target_criteria") or "none stated",
```

- [ ] **Step 4:** `uv run pytest tests/agents -v` → PASS.
- [ ] **Step 5:** `git add`; propozycja: `feat(orchestrator): score offers against the user's preferences`

---

### Task 5: Usunięcie OrioSearch i licznika rund

**Files:**
- Delete: `backend/src/api/routes/search.py`, `backend/tests/api/test_search_status.py`, `frontend/app/api/search/status/route.ts`
- Modify: `backend/src/api/main.py`, `backend/src/config/_scraper.py`, `_llm.py`, `.env.example`, `docker-compose.yml`, `.github/workflows/ci.yml`, `scripts/{demo_stack,demo_video,screenshots}.py`, `frontend/app/dashboard/page.tsx`, `frontend/tests/ui/stub.ts`, `frontend/tests/e2e/seed.spec.ts`, `frontend/components/search/SearchingPanel.tsx`, `frontend/lib/{workflow-events,workflow-types}.ts`, `frontend/hooks/useWorkflowStream.ts`, `README.md`, `CLAUDE.md`, `AGENTS.md`

- [ ] **Step 1:** Backend: usuń router `search` z `main.py`; z `_scraper.py` usuń wszystkie `oriosearch_*`, `validator_*`, `scraper_min_job_links`, `scraper_text_max_chars` (zostają `scraper_user_agent`, `scraper_browser_concurrency`, `scraper_page_timeout_ms`, `scraper_js_render_wait_ms`, `scraper_description_max_chars`, `orchestrator_*`); z `_llm.py` `validator_model_name`, `parser_model_name`. Te same wpisy z `.env.example`, `docker-compose.yml` (zmienna i komentarz), CI (`AGENTIC_HIRE_ORIOSEARCH_BASE_URL`) i `demo_stack.py` (zmienna i komentarz).
- [ ] **Step 2:** Frontend: w `dashboard/page.tsx` usuń stan `searchDown`, `useEffect` z `/api/search/status` i baner; usuń gałąź ze `stub.ts`; usuń pole `round` i jego render „Round X of Y”; popraw komentarze o OrioSearch w skryptach i `seed.spec.ts`.
- [ ] **Step 3:** Dokumentacja: w README, CLAUDE.md, AGENTS.md usuń OrioSearch, rescout, walidator LLM i parser; opisz `portals.py` i liniowy graf.
- [ ] **Step 4:** `git grep -niE "oriosearch|max_scout|should_rescout|job_validator|job_parser|search/status" -- . ':!context'` → brak wyników.
- [ ] **Step 5:** `cd backend && uv run pytest && uv run mypy src/ && cd ../frontend && npm run lint && npm run format:check && npm run type-check && npm test --if-present` → PASS.
- [ ] **Step 6:** `git add -A`, najpierw sprawdzić `git status`; propozycja: `refactor(scout): remove OrioSearch and the rescout loop`

---

### Task 6: Sprawdzenie na żywych portalach

**Files:**
- Create: `backend/scripts/check_portals.py`

- [ ] **Step 1: Skrypt**

```python
"""Manual check against the live portals: uv run python -m scripts.check_portals."""

import asyncio

from src.tools.portals import PORTALS, PortalError, SearchQuery, search_portal

QUERIES: list[SearchQuery] = [
    SearchQuery(keyword="python", seniority="senior", remote=True),
    SearchQuery(keyword="project manager", seniority="mid", city="Łódź"),
    SearchQuery(keyword="C#"),
    SearchQuery(keyword="księgowy", city="Kraków"),
]


async def main() -> None:
    for query in QUERIES:
        print(f"\n## {query}")
        for name, portal in PORTALS.items():
            print(f"{name}: {portal.listing_url(query)}")
            try:
                jobs = await search_portal(portal, query, limit=5)
            except PortalError as error:
                print(f"  FAILED {error}")
                continue
            for job in jobs:
                size = len(job.description or "")
                print(f"  {job.title} | {job.company} | {size} chars | {job.url}")


if __name__ == "__main__":
    asyncio.run(main())
```

- [ ] **Step 2:** `uv run python -m scripts.check_portals`. Dla każdego portalu: oferty pasują do hasła, seniority, trybu i miasta; opisy niepuste; firma inna niż „Unknown”. Niedziałający filtr poprawić w funkcji `_*_url` razem z jej testem. Szczególnie: NoFluffJobs z hasłem dwuwyrazowym i seniority jednocześnie.
- [ ] **Step 3:** Pełny przebieg w UI dla „Senior Python Developer, remote”: oferty z trzech portali, oceny, opinie Tailora. To zużywa klucz OpenRouter.
- [ ] **Step 4:** `git add backend/scripts/check_portals.py`; propozycja: `chore(scout): add a live portal check script`
