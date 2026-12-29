"""Job portals the Scout searches: listing page -> offer pages -> JobPosting data."""

import asyncio
import json
import re
import unicodedata
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Any, Literal, NamedTuple
from urllib.parse import quote, urlencode

import httpx
from bs4 import BeautifulSoup
from loguru import logger
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright
from pydantic import BaseModel, Field

from src.config.settings import config
from src.schema.state import JobOffer


def _text(value: object) -> str:
    """Plain text of a JSON-LD value, whatever shape the portal gave it."""
    if isinstance(value, str):
        return BeautifulSoup(value, "html.parser").get_text(" ", strip=True)
    if isinstance(value, list):
        return ", ".join(filter(None, map(_text, value)))
    if isinstance(value, dict):
        return _text(
            value.get("description") or value.get("value") or value.get("name")
        )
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
            graph = item.get("@graph")
            for node in graph if isinstance(graph, list) else [item]:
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
        unit = _text(value.get("unitText"))
        if low is not None and high is not None:
            value = f"{low}-{high}"
        else:
            value = value.get("value") or low or high
    if not value:
        return None
    parts = [str(value), _text(base.get("currency")), f"/ {unit}" if unit else ""]
    return " ".join(filter(None, parts))[:100]


def _locality(location: object) -> str:
    places = location if isinstance(location, list) else [location]
    addresses = [place.get("address") for place in places if isinstance(place, dict)]
    towns = [
        _text(address.get("addressLocality"))
        for address in addresses
        if isinstance(address, dict)
    ]
    return ", ".join(dict.fromkeys(filter(None, towns)))


def _terms(posting: dict[str, Any], salary: str | None) -> str:
    """Pay, contract and place, which the user's preferences are checked against."""
    remote = posting.get("jobLocationType") == "TELECOMMUTE"
    facts = [
        ("Salary", salary),
        ("Contract", _text(posting.get("employmentType"))),
        ("Work mode", "remote" if remote else ""),
        ("Location", _locality(posting.get("jobLocation"))),
    ]
    return "\n".join(f"{label}: {value}" for label, value in facts if value)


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
    salary = _salary(posting.get("baseSalary"))
    if description:
        # at the end: the first characters are the CV search query
        terms = _terms(posting, salary)
        room = config.scraper_description_max_chars - len(terms) - 2
        description = "\n\n".join(filter(None, [description[:room], terms]))
    return JobOffer(
        id=url,
        title=title[:255],
        company=_text(organization)[:255] or "Unknown",
        description=description or None,
        url=url,
        salary_range=salary,
        valid_through=_text(posting.get("validThrough")) or None,
    )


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
    links: Callable[[str], list[str]]  # offer URLs on a listing page
    fetcher: Callable[[], AbstractAsyncContextManager[Get]]


def _slug(city: str) -> str:
    plain = unicodedata.normalize("NFKD", city.lower().replace("ł", "l"))
    return quote(plain.encode("ascii", "ignore").decode().replace(" ", "-"))


def _justjoin_url(query: SearchQuery) -> str:
    place = _slug(query.city) if query.city else "all-locations"
    # justjoin's search for "C#" returns mostly C/C++ offers
    keyword = ".NET" if query.keyword.strip().lower() == "c#" else query.keyword
    params = {"keyword": keyword}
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
    # pracuj reads an encoded slash as a path: "CI/CD" would search for "CD"
    keyword = quote(query.keyword.replace("/", " "), safe="")
    url = f"https://www.pracuj.pl/praca/{keyword};kw"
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


def _justjoin_links(html: str) -> list[str]:
    paths = re.findall(r"/job-offer/[a-z0-9\-]+", html)
    return ["https://justjoin.it" + path for path in paths]


def _nofluffjobs_links(html: str) -> list[str]:
    # without results the page lists unrelated "offers of the day"
    if "<nfj-no-offers-found-header" in html:
        return []
    paths = re.findall(r'(?<=href=")/pl/job/[^"?#]+', html)
    return ["https://nofluffjobs.com" + path for path in paths]


def _pracuj_links(html: str) -> list[str]:
    """Search results only: the page also links adverts and promoted offers."""
    script = BeautifulSoup(html, "html.parser").find("script", id="__NEXT_DATA__")
    try:
        data = json.loads(getattr(script, "string", None) or "")
        queries = data["props"]["pageProps"]["dehydratedState"]["queries"]
        results = next(q for q in queries if q["queryKey"][0] == "jobOffers")
        return [
            offer["offerAbsoluteUri"].split("?")[0]
            for group in results["state"]["data"]["groupedOffers"]
            for offer in group["offers"][:1]  # the rest are other locations
        ]
    except (ValueError, KeyError, IndexError, TypeError, StopIteration) as error:
        raise PortalError("unknown listing page layout") from error


PORTALS: dict[str, Portal] = {
    "justjoin": Portal(_justjoin_url, _justjoin_links, _http),
    "nofluffjobs": Portal(_nofluffjobs_url, _nofluffjobs_links, _http),
    "pracuj": Portal(_pracuj_url, _pracuj_links, _browser),
}


async def _offer(get: Get, url: str) -> JobOffer | None:
    try:
        return parse_offer(await get(url), url)
    except (
        httpx.HTTPError,
        PlaywrightError,
        PortalError,
        TypeError,  # a posting shaped unlike any seen so far
        ValueError,
    ) as error:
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
            links = list(dict.fromkeys(portal.links(listing)))[:limit]
            if not links:
                raise PortalError("no offer links for this search")
            offers = await asyncio.gather(*(_offer(get, link) for link in links))
    except (httpx.HTTPError, PlaywrightError) as error:
        raise PortalError(str(error)) from error
    jobs = [offer for offer in offers if offer]
    if not jobs:
        raise PortalError(f"{len(links)} offer pages, none readable")
    return jobs
