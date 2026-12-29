"""Demo data and helpers shared by the media scripts (site_screenshots.py, demo_video.py).

Every /api/* call they mock is answered with the data below, and agent runs are replayed
in the browser: no OrioSearch or LLM calls, and real data is never touched. If the API or
the SSE event format changes, update the demo data here.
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

from playwright.sync_api import Page, Route
from playwright.sync_api._generated import SetCookieParam

ROOT: Path = Path(__file__).resolve().parents[1]
OUT_DIR: Path = ROOT / "assets"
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
        data = {key: value for key, value in job(index).items() if key != "match_score"}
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
            **job(index),
            "analysis": None,
            "strengths": strengths,
            "gaps": [gap],
            "evaluation": f"example.com -> https://example.com/jobs/{index}\n\n{text}",
            "error": None,
        }
        for index, text, (strengths, gap) in zip((1, 2), EVALUATIONS, FIT, strict=True)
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
      window.fetch = (url, options) => {
        if (url !== '/api/workflow/stream') return realFetch(url, options);
        return Promise.resolve(new Response(new ReadableStream({ async start(controller) {
          for (const event of events) {
            await new Promise(resolve => setTimeout(resolve, %d * (event.status === 'log' ? 2 : 1)));
            controller.enqueue(new TextEncoder().encode('data: ' + JSON.stringify(event) + '\\n\\n'));
          }
          controller.close();
        }})));
      };
    })();""" % (json.dumps(demo_events()), delay_ms)  # noqa: UP031


def mock_api(page: Page, state: dict[str, bool]) -> None:
    def cv_status(route: Route) -> None:
        body: dict[str, Any] = {"has_cv": state["has_cv"]}
        if state["has_cv"]:
            body |= {"ingestion_status": "completed", "filename": CV_NAME}
        route.fulfill(json=body)

    jobs = [job(index) for index in range(len(JOBS))]
    page.route("**/api/cv/status", cv_status)
    page.route(
        "**/api/jobs?*",
        lambda route: route.fulfill(
            json={"page": 1, "page_size": 10, "total_count": len(jobs), "jobs": jobs}
        ),
    )


def shot(page: Page, name: str, full: bool = False, still: bool = True) -> None:
    # wait for pictures and for one-off transitions; looping animations never end
    page.wait_for_function(
        "() => [...document.images].every(image => image.complete && image.naturalWidth)"
        " && document.getAnimations().every(animation => animation.playState !== 'running'"
        " || animation.effect.getComputedTiming().iterations === Infinity)"
    )
    page.screenshot(
        path=OUT_DIR / f"{name}.jpg",
        quality=90,
        full_page=full,
        animations="disabled" if still else "allow",
    )
    print("saved", OUT_DIR / f"{name}.jpg")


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
