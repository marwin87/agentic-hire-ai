"""Screenshots for the project page (site/), taken on the Docker demo stack.

    uv run --project backend python scripts/demo_stack.py up
    uv run --project backend python scripts/site_screenshots.py [out_dir]     # default: assets/

Login, CV status and job history come from the stack's API and database. The agent
run is replayed in the browser (screenshots.replay_stream): no LLM or search calls.
"""

import sys
from pathlib import Path

from playwright.sync_api import Browser, Page, expect, sync_playwright

import demo_stack as stack
import screenshots

WIDTH: int = 1208
HEIGHT: int = 1000


def login(page: Page) -> None:
    page.goto("/login")
    page.get_by_label("Email").fill(screenshots.EMAIL)
    page.get_by_label("Password", exact=True).fill(stack.PASSWORD)
    page.get_by_role("button", name="Sign In").click()
    expect(page.get_by_role("heading", name="do the searching")).to_be_visible(
        timeout=30000
    )


def steps(browser: Browser) -> None:
    context = browser.new_context(
        base_url=stack.WEB_URL,
        viewport={"width": WIDTH, "height": HEIGHT},
        locale="en-US",
    )
    context.add_init_script(screenshots.replay_stream(250))
    page = context.new_page()
    login(page)

    expect(page.get_by_text("CV ready")).to_be_visible()
    page.get_by_label("Job criteria").fill(screenshots.CRITERIA)
    screenshots.shot(page, "search")

    page.get_by_role("button", name="Find jobs").click()
    expect(page.get_by_text("Round 2/5")).to_be_visible(timeout=60000)
    expect(page.locator(".agent.working")).to_contain_text("Checking", timeout=60000)
    page.locator(".stage").evaluate("element => element.scrollIntoView()")
    page.wait_for_timeout(1000)  # let the light and the screen fade in
    page.screenshot(path=screenshots.OUT_DIR / "agents.jpg", quality=90)

    expect(page.get_by_role("button", name="Search again")).to_be_visible(timeout=60000)
    page.wait_for_timeout(1500)  # the page scrolls to the report by itself
    screenshots.shot(page, "results")

    page.evaluate("window.scrollTo(0, 0)")
    for theme in ("Light", "Dark", "Cyber"):
        page.get_by_role("button", name=theme, exact=True).click()
        screenshots.shot(page, f"theme_{theme.lower()}")

    page.get_by_role("button", name="Light", exact=True).click()
    page.goto("/dashboard/jobs")
    expect(page.get_by_text(f"{len(screenshots.JOBS)} positions total")).to_be_visible()
    screenshots.shot(page, "jobs")
    context.close()


def main() -> None:
    screenshots.OUT_DIR = Path(
        sys.argv[1] if len(sys.argv) > 1 else screenshots.ROOT / "assets"
    )
    screenshots.OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        steps(browser)
        browser.close()


if __name__ == "__main__":
    main()
