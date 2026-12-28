"""Regenerates the README screenshots into data/preview/ (same file names the README uses).

Run (once before: `uv run playwright install chromium`, `cd frontend && npm ci`):

    uv run python scripts/screenshots.py

SHOTS_OUT=/some/dir writes there instead, leaving the README images untouched.

Only the frontend is started (`next dev`, random port). Every /api/* call is answered
in the browser with the demo data below: no database, OrioSearch or LLM calls, and
real data is never touched. If the API or the SSE event format changes, update the
demo data here. Look at the images after each run.
"""

import base64
import json
import os
import signal
import socket
import subprocess
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, Route, expect, sync_playwright
from playwright.sync_api._generated import SetCookieParam

ROOT: Path = Path(__file__).resolve().parent.parent
OUT_DIR: Path = Path(os.environ.get("SHOTS_OUT", ROOT / "data" / "preview"))
WIDTH: int = 1573
HEIGHT: int = 1295
EMAIL: str = "demo@demo.com"
CV_NAME: str = "demo_cv.pdf"
CRITERIA: str = (
    "Search for Python AI Developer. Job should be located in Warsaw, Poland "
    "or remote. Avoid Tech Lead, Architect and Tester positions."
)

# title, company, score (all companies are made up)
JOBS: list[tuple[str, str, float]] = [
    ("Python AI Developer", "Vistula Labs", 1.0),
    ("Generative AI Developer", "Northpeak Software", 0.85),
    ("Backend Developer (Python/AI)", "Lumen Data", 0.8),
    ("LLM Engineer", "Amberforge", 0.8),
    ("Python Agentic Developer", "Kestrel Works", 0.75),
    ("Mid-level AI Developer", "Baltic Byte", 0.7),
    ("AI Product Engineer", "Quillstone", 0.65),
]

EVALUATIONS: list[str] = [
    "Worth applying: your Python, FastAPI and LangGraph work maps directly onto "
    "the agent platform this role is building.",
    "Strong fit: the RAG and vector search experience in your CV covers the core "
    "requirements, with production LLM monitoring as the only gap.",
]


def job(index: int) -> dict[str, Any]:
    title, company, score = JOBS[index]
    return {
        "id": f"job-{index}",
        "title": title,
        "company": company,
        "url": f"https://example.com/jobs/{index}",
        "match_score": score,
    }


def sse_body() -> str:
    """One finished run: scout, validate, rescout, score, write insights."""
    events: list[dict[str, Any]] = []

    def add(node: str, logs: list[str], summary: dict[str, Any]) -> None:
        events.extend(
            {"node": node, "status": "log", "data": {"message": line}} for line in logs
        )
        events.append({"node": node, "status": "complete", "data": summary})

    def scout(run: str, urls: list[str], found: int) -> None:
        add(
            "scout",
            [f"🔍 Scout starting{run}..."]
            + [f"Searching {s}..." for s in ("pracuj.pl", "nofluffjobs.com")]
            + [f"Scraping: {u}" for u in urls]
            + [f"✓ Found {found} job offer(s)"],
            {"jobs_found": found},
        )

    checked: list[bool] = []  # the validator reports running totals

    def validate(checks: list[tuple[int, bool]], footer: str) -> None:
        logs: list[str] = []
        for index, active in checks:
            logs.append(f"Checking: {JOBS[index][0]} @ {JOBS[index][1]}")
            logs.append("✓ Active" if active else "✗ Inactive or expired")
        checked.extend(active for _, active in checks)
        valid = sum(checked)
        add(
            "validate_jobs",
            logs + [footer],
            {"jobs_valid": valid, "jobs_rejected": len(checked) - valid},
        )

    scout("", ["https://justjoin.it/warszawa/python/ai-ml"], 2)
    validate([(1, True), (3, False)], "✓ 1 valid, 1 rejected — rescouting...")
    scout(" (Run 2)", ["https://nofluffjobs.com/pl/warszawa/ai"], 2)
    validate([(2, True), (4, False)], "✓ 2 valid, 2 rejected — proceeding")

    shortlisted = [
        {**job(i), "analysis": None, "evaluation": text, "error": None}
        for i, text in zip((1, 2), EVALUATIONS)
    ]
    add(
        "orchestrator",
        [
            line
            for j in shortlisted
            for line in (
                f"Scoring: {j['title']} @ {j['company']}",
                f"→ {round(j['match_score'] * 100)}% match ✅",
            )
        ],
        {"jobs_shortlisted": 2},
    )
    add(
        "tailor",
        [f"Writing insight for: {j['title']} @ {j['company']}" for j in shortlisted],
        {"evaluations": 2},
    )
    result = {
        "all_jobs": shortlisted,
        "shortlisted_jobs": shortlisted,
        "rejected_jobs": [],
        "status": "complete",
        "error_count": 0,
    }
    events.append({"node": "workflow", "status": "complete", "data": result})
    return "".join(f"data: {json.dumps(e)}\n\n" for e in events)


def mock_api(page: Page, state: dict[str, bool]) -> None:
    def cv_status(route: Route) -> None:
        body: dict[str, Any] = {"has_cv": state["has_cv"]}
        if state["has_cv"]:
            body |= {"ingestion_status": "completed", "filename": CV_NAME}
        route.fulfill(json=body)

    jobs = [job(i) for i in range(len(JOBS))]
    page.route("**/api/cv/status", cv_status)
    page.route(
        "**/api/jobs?*",
        lambda r: r.fulfill(
            json={"page": 1, "page_size": 10, "total_count": len(jobs), "jobs": jobs}
        ),
    )
    page.route(
        "**/api/workflow/stream",
        lambda r: r.fulfill(content_type="text/event-stream", body=sse_body()),
    )


def shot(page: Page, name: str) -> None:
    # wait for avatars and for the fade-in / theme transitions to finish
    for _ in range(100):
        if page.evaluate(
            "() => [...document.images].every(i => i.complete && i.naturalWidth)"
            " && document.getAnimations().every(a => a.playState !== 'running')"
        ):
            break
        time.sleep(0.1)
    else:
        raise RuntimeError(f"{name}: page never settled")
    page.screenshot(path=OUT_DIR / f"{name}.jpg", quality=90)
    print("saved", OUT_DIR / f"{name}.jpg")


def steps(page: Page) -> None:
    state = {"has_cv": False}
    mock_api(page, state)

    page.goto("/dashboard")
    expect(page.get_by_text("Drop your CV here")).to_be_visible()
    shot(page, "prev_main")

    page.goto("/dashboard/jobs")
    expect(page.get_by_text(f"{len(JOBS)} positions total")).to_be_visible()
    shot(page, "prev_my_jobs")

    state["has_cv"] = True
    page.goto("/dashboard")
    expect(page.get_by_text(CV_NAME)).to_be_visible()
    page.get_by_placeholder("e.g. Senior Python").fill(CRITERIA)
    page.get_by_role("complementary").get_by_role("button", name="Search").click()
    expect(page.get_by_text("Pipeline complete")).to_be_visible()

    # the feed scrolls inside the window: grow the window until nothing is hidden
    hidden = page.get_by_text("Criteria locked").evaluate(
        "el => { const f = el.closest('.feed-scroll');"
        " return f.scrollHeight - f.clientHeight; }"
    )
    page.set_viewport_size({"width": WIDTH, "height": HEIGHT + hidden})
    for button, suffix in (("Light", "light"), ("Dark", "dark"), ("Cyber", "cyber")):
        page.get_by_role("button", name=button, exact=True).click()
        shot(page, f"prev_results_{suffix}")


@contextmanager
def frontend() -> Iterator[str]:
    """Run `next dev` on a random port and yield its URL; always stops it."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://localhost:{port}"
    server = subprocess.Popen(
        ["npm", "run", "dev", "--", "-p", str(port)],
        cwd=ROOT / "frontend",
        stdout=subprocess.DEVNULL,
        start_new_session=True,  # npm starts next as a child: stop the whole group
    )
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"{url}/login", timeout=5)
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("the frontend never came up")
        yield url
    finally:
        os.killpg(server.pid, signal.SIGTERM)
        server.wait(timeout=10)


def auth_cookie(url: str) -> SetCookieParam:
    # the frontend only checks that the cookie exists and reads the email from it
    payload = base64.urlsafe_b64encode(json.dumps({"email": EMAIL}).encode())
    token = f"x.{payload.decode().rstrip('=')}.x"
    return {"name": "access_token", "value": token, "url": url}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with frontend() as url, sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            base_url=url, viewport={"width": WIDTH, "height": HEIGHT}
        )
        context.add_cookies([auth_cookie(url)])
        context.add_init_script(
            "document.addEventListener('DOMContentLoaded', () => {"
            "const s = document.createElement('style');"
            "s.textContent = 'nextjs-portal{display:none !important}';"
            "document.head.appendChild(s); });"
        )
        steps(context.new_page())
        browser.close()


if __name__ == "__main__":
    main()
