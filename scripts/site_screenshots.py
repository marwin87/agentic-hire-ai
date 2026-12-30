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
    expect(page.get_by_role("heading", name="Let agents do")).to_be_visible(
        timeout=30000
    )


def top(page: Page) -> None:
    page.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")


def frame(page: Page) -> None:
    """Put the workspace right under the nav, so no sliver of the hero shows."""
    page.locator("#workspace").evaluate(
        "element => { document.body.style.paddingBottom = '400px';"  # room to scroll
        " window.scrollTo({behavior: 'instant',"
        " top: element.getBoundingClientRect().top + scrollY - 62}); }"
    )


def steps(browser: Browser) -> None:
    context = browser.new_context(
        base_url=stack.WEB_URL,
        viewport={"width": WIDTH, "height": HEIGHT},
        locale="en-US",
    )
    # slow enough for the bubble, which holds a message for 5 s, to keep up
    context.add_init_script(screenshots.replay_stream(2000))
    page = context.new_page()
    login(page)

    expect(page.get_by_text("Your CV has been uploaded")).to_be_visible()
    page.get_by_role("button", name="Continue to preferences").click()
    page.get_by_label("Job title").fill("Python AI Developer")
    page.get_by_label("Location").fill("Warsaw, Poland")
    page.get_by_role("button", name="Continue to search settings").click()
    top(page)
    screenshots.shot(page, "search")

    page.get_by_role("button", name="Find my next job").click()
    expect(page.get_by_text("I’m checking that each offer")).to_be_visible(
        timeout=60000
    )
    # the second live offer is in: two checked, two still waiting
    offer = page.get_by_role("listitem").filter(has_text=screenshots.JOBS[2][1])
    expect(offer).to_contain_text("live", ignore_case=True)
    frame(page)
    page.screenshot(
        path=screenshots.OUT_DIR / "agents.jpg", quality=90, animations="disabled"
    )

    expect(page.get_by_text("Your AI team found")).to_be_visible(timeout=180000)
    expect(page.get_by_text("Your results are ready")).to_be_hidden(timeout=15000)
    frame(page)
    screenshots.shot(page, "results")

    top(page)
    screenshots.shot(page, "theme_light")
    page.get_by_role("button", name="Dark mode").click()
    screenshots.shot(page, "theme_dark")
    page.get_by_role("button", name="Light mode").click()
    page.goto("/dashboard/jobs")
    expect(page.get_by_text(f"{len(screenshots.JOBS)} positions total")).to_be_visible()
    page.mouse.move(0, HEIGHT - 1)  # no hover state in the picture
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
