"""Regenerates the README screenshots into assets/preview/ (same file names the README uses).

Run (once before: `uv run --project backend playwright install chromium`, `cd frontend && npm ci`):

    uv run --project backend python scripts/screenshots.py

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

ROOT: Path = Path(__file__).resolve().parents[1]
OUT_DIR: Path = Path(os.environ.get("SHOTS_OUT", ROOT / "assets" / "preview"))
WIDTH: int = 1440
HEIGHT: int = 1000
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
FIT: list[tuple[list[str], str]] = [
    (["Python", "FastAPI", "LangGraph"], "Kubernetes"),
    (["Python", "RAG", "pgvector"], "LLM monitoring"),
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


def demo_events() -> list[dict[str, Any]]:
    """One finished run: scout, validate, rescout, score, write verdicts."""
    events: list[dict[str, Any]] = []

    def log(node: str, message: str, **extra: int) -> None:
        data = {"message": message, **extra}
        events.append({"node": node, "status": "log", "data": data})

    def offer(node: str, index: int, stage: str, **extra: Any) -> None:
        data = {k: v for k, v in job(index).items() if k != "match_score"}
        data |= {"stage": stage, **extra}
        events.append({"node": node, "status": "job", "data": data})

    def complete(node: str) -> None:
        events.append({"node": node, "status": "complete", "data": {}})

    def scout(run: int, url: str, found: tuple[int, int]) -> None:
        log("scout", f"🔍 Scout starting (round {run})...", run=run, max_runs=5)
        for site in ("pracuj.pl", "nofluffjobs.com"):
            log("scout", f"Searching {site}...")
        log("scout", f"Scraping: {url}")
        for index in found:
            offer("scout", index, "found")
        log("scout", f"✓ Found {len(found)} job offer(s)")
        complete("scout")

    def validate(indexes: tuple[int, ...], footer: str) -> None:
        for index in indexes:
            log("validate_jobs", f"Checking: {JOBS[index][0]} @ {JOBS[index][1]}")
            active = index in (1, 2)
            log("validate_jobs", "✓ Active" if active else "✗ Inactive or expired")
            offer("validate_jobs", index, "active" if active else "expired")
        log("validate_jobs", footer)
        complete("validate_jobs")

    scout(1, "https://justjoin.it/warszawa/python/ai-ml", (1, 3))
    validate((1, 3), "✓ 1 valid, 1 rejected — rescouting...")
    scout(2, "https://nofluffjobs.com/pl/warszawa/ai", (2, 4))
    # the validator re-checks every offer found so far
    validate((1, 3, 2, 4), "✓ 2 valid, 2 rejected — proceeding")

    for index in (1, 2):
        title, company, score = JOBS[index]
        log("orchestrator", f"Scoring: {title} @ {company}")
        offer("orchestrator", index, "scored", score=score, shortlisted=True)
        log("orchestrator", f"→ {round(score * 100)}% match ✅")
    complete("orchestrator")

    for index in (1, 2):
        title, company, _ = JOBS[index]
        log("tailor", f"Writing insight for: {title} @ {company}")
        offer("tailor", index, "ready")
    complete("tailor")

    shortlisted = [
        {
            **job(i),
            "analysis": None,
            "strengths": strengths,
            "gaps": [gap],
            "evaluation": f"example.com -> https://example.com/jobs/{i}\n\n{text}",
            "error": None,
        }
        for i, text, (strengths, gap) in zip((1, 2), EVALUATIONS, FIT)
    ]
    result = {
        "all_jobs": shortlisted,
        "shortlisted_jobs": shortlisted,
        "rejected_jobs": [],
        "status": "complete",
        "error_count": 0,
    }
    events.append({"node": "workflow", "status": "complete", "data": result})
    return events


def replay_stream(delay_ms: int) -> str:
    """page.route() can only answer at once, so stream the run from inside the page."""
    return """(() => {
      const events = %s, realFetch = window.fetch;
      window.fetch = (url, opts) => {
        if (url !== '/api/workflow/stream') return realFetch(url, opts);
        return Promise.resolve(new Response(new ReadableStream({ async start(c) {
          for (const e of events) {
            await new Promise(r => setTimeout(r, %d * (e.status === 'log' ? 2 : 1)));
            c.enqueue(new TextEncoder().encode('data: ' + JSON.stringify(e) + '\\n\\n'));
          }
          c.close();
        }})));
      };
    })();""" % (json.dumps(demo_events()), delay_ms)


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


def shot(page: Page, name: str, full: bool = False, still: bool = True) -> None:
    # wait for pictures and for one-off transitions; looping animations never end
    page.wait_for_function(
        "() => [...document.images].every(i => i.complete && i.naturalWidth)"
        " && document.getAnimations().every(a => a.playState !== 'running'"
        " || a.effect.getComputedTiming().iterations === Infinity)"
    )
    page.screenshot(
        path=OUT_DIR / f"{name}.jpg",
        quality=90,
        full_page=full,
        animations="disabled" if still else "allow",
    )
    print("saved", OUT_DIR / f"{name}.jpg")


def steps(page: Page) -> None:
    state = {"has_cv": False}
    mock_api(page, state)
    page.add_init_script(replay_stream(250))

    page.goto("/dashboard")
    expect(page.get_by_text("Drop your CV here")).to_be_visible()
    shot(page, "prev_main")

    page.goto("/dashboard/jobs")
    expect(page.get_by_text(f"{len(JOBS)} positions total")).to_be_visible()
    shot(page, "prev_my_jobs")

    state["has_cv"] = True
    page.goto("/dashboard")
    expect(page.get_by_text(CV_NAME)).to_be_visible()
    page.get_by_label("Job criteria").fill(CRITERIA)
    page.get_by_role("button", name="Find jobs").click()

    # agents in action: the Validator in the second round, effects left running
    expect(page.get_by_text("Round 2/5")).to_be_visible(timeout=60000)
    expect(page.locator(".agent.working")).to_contain_text("Checking", timeout=60000)
    page.wait_for_timeout(1000)  # let the light and the screen fade in
    page.screenshot(path=OUT_DIR / "prev_mission.jpg", quality=90)
    print("saved", OUT_DIR / "prev_mission.jpg")

    expect(page.get_by_role("button", name="Search again")).to_be_visible(timeout=60000)
    page.evaluate("window.scrollTo(0, 0)")
    for button, suffix in (("Light", "light"), ("Dark", "dark"), ("Cyber", "cyber")):
        page.get_by_role("button", name=button, exact=True).click()
        shot(page, f"prev_results_{suffix}", full=True)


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
