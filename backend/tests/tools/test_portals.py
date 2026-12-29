"""Portal adapters: parsing, listing URLs and failures. No network."""

import json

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
    parse_offer,
    search_portal,
)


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
                    "baseSalary": {
                        "currency": "PLN",
                        "value": {"value": 135, "unitText": "Hour"},
                    },
                },
            ]
        }
    )
    job = parse_offer(html, "https://nofluffjobs.com/pl/job/x")
    assert job is not None
    assert (job.title, job.company) == ("Senior Python Developer", "Connectis_")
    assert job.description == (
        "Skills: Python, Django\n\nBuild APIs\n\nSalary: 135 PLN / Hour"
    )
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
    assert (
        job.description
        == "Requirements: Python\n\nResponsibilities: Planning test cases"
    )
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


@pytest.mark.parametrize(
    ("name", "keyword", "encoded"),
    [
        ("nofluffjobs", "C#", "C%23"),
        ("pracuj", "C#", "C%23"),
        ("justjoin", "CI/CD", "CI%2FCD"),
        ("nofluffjobs", "CI/CD", "CI%2FCD"),
    ],
)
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

    return PORTALS["justjoin"]._replace(
        listing_url=lambda query: "list", fetcher=fetcher
    )


POSTING: str = page({"@type": "JobPosting", "title": "Dev", "description": "d"})
QUERY: SearchQuery = SearchQuery(keyword="python")


async def test_search_reads_offers_once_up_to_limit() -> None:
    listing = "/job-offer/one /job-offer/one /job-offer/gone /job-offer/three"
    portal = fake_portal(
        {
            "list": listing,
            "https://justjoin.it/job-offer/one": POSTING,
            "https://justjoin.it/job-offer/three": POSTING,
        }
    )
    jobs = await search_portal(portal, QUERY, limit=2)  # one + gone
    assert [job.url for job in jobs] == ["https://justjoin.it/job-offer/one"]


@pytest.mark.parametrize(
    ("pages", "reason"),
    [
        ({}, "404"),
        ({"list": "nothing here"}, "no offer links"),
        (
            {"list": "/job-offer/one", "https://justjoin.it/job-offer/one": "x"},
            "none readable",
        ),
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


def test_justjoin_has_no_usable_search_for_c_sharp() -> None:
    # its "C#" returns mostly C/C++ offers, ".NET" returns the C# ones
    assert url_for("justjoin", keyword="c#").endswith("?keyword=.NET")


def test_nofluffjobs_offers_of_the_day_are_not_results() -> None:
    offers = '<a href="/pl/job/unrelated-offer">x</a>'
    page_without_results = (
        f"<nfj-no-offers-found-header></nfj-no-offers-found-header>{offers}"
    )
    assert PORTALS["nofluffjobs"].links(page_without_results) == []
    assert PORTALS["nofluffjobs"].links(offers) == [
        "https://nofluffjobs.com/pl/job/unrelated-offer"
    ]


def pracuj_listing(*urls: str) -> str:
    def query(kind: str, offers: list[str]) -> dict[str, object]:
        groups = [{"offers": [{"offerAbsoluteUri": url}]} for url in offers]
        return {"queryKey": [kind], "state": {"data": {"groupedOffers": groups}}}

    queries = [
        query("jobOffers", list(urls)),
        query("positionedJobOffers", ["https://www.pracuj.pl/praca/promoted,oferta,2"]),
    ]
    data = {"props": {"pageProps": {"dehydratedState": {"queries": queries}}}}
    return (
        '<a href="https://www.pracuj.pl/praca/advert,oferta,1">ad</a>'
        f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(data)}</script>'
    )


def test_pracuj_takes_only_search_results() -> None:
    result = "https://www.pracuj.pl/praca/dev,oferta,3"
    assert PORTALS["pracuj"].links(pracuj_listing(f"{result}?s=x")) == [result]
    assert PORTALS["pracuj"].links(pracuj_listing()) == []


def test_pracuj_unknown_listing_layout_is_reported() -> None:
    with pytest.raises(PortalError, match="layout"):
        PORTALS["pracuj"].links("<html></html>")


def test_pracuj_slash_would_search_for_the_last_part_only() -> None:
    assert url_for("pracuj", keyword="CI/CD").endswith("/CI%20CD;kw")


def test_terms_of_the_offer_reach_the_scoring_text() -> None:
    html = page(
        {
            "@type": "JobPosting",
            "title": "Dev",
            "description": "Build APIs",
            "employmentType": ["CONTRACTOR"],
            "jobLocationType": "TELECOMMUTE",
            "jobLocation": [{"address": {"addressLocality": "Warszawa"}}],
            "baseSalary": {"currency": "PLN", "value": {"minValue": 0, "maxValue": 9}},
        }
    )
    job = parse_offer(html, "u")
    assert job is not None
    # after the body: the first characters are the CV search query
    assert job.description == (
        "Build APIs\n\nSalary: 0-9 PLN\nContract: CONTRACTOR\n"
        "Work mode: remote\nLocation: Warszawa"
    )


def test_terms_survive_truncation_and_do_not_replace_a_description() -> None:
    posting = {"@type": "JobPosting", "title": "Dev", "employmentType": "B2B"}
    long = parse_offer(page(posting | {"description": "x" * 9000}), "u")
    assert long is not None and long.description is not None
    assert long.description.endswith("Contract: B2B") and len(long.description) <= 5000
    empty = parse_offer(page(posting), "u")
    assert empty is not None and empty.description is None


@pytest.mark.parametrize(
    "extra",
    [
        {"@graph": None},
        {"baseSalary": {"currency": ["PLN"], "value": 1}},
        {"jobLocation": "Warszawa"},
        {"jobLocation": [None, {"address": "x"}]},
    ],
)
def test_odd_json_ld_does_not_abort_the_search(extra: dict[str, object]) -> None:
    parse_offer(page({"@type": "JobPosting", "title": "Dev"} | extra), "u")


async def test_one_unreadable_offer_does_not_lose_the_others() -> None:
    portal = fake_portal(
        {
            "list": "/job-offer/bad /job-offer/good",
            "https://justjoin.it/job-offer/bad": "bad",
            "https://justjoin.it/job-offer/good": POSTING,
        }
    )

    def parse(html: str, url: str) -> object:
        if html == "bad":
            raise TypeError("surprise")
        return parse_offer(html, url)

    with patch("src.tools.portals.parse_offer", parse):
        jobs = await search_portal(portal, QUERY, limit=5)
    assert [job.url for job in jobs] == ["https://justjoin.it/job-offer/good"]
