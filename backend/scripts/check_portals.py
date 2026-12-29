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
