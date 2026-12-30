"""Records a short captioned demo video into assets/agentic-hire-ai-demo.mp4 (silent, 1280x1080).

    uv run --project backend --with imageio-ffmpeg python scripts/demo_video.py

Same setup and demo data as scripts/screenshots.py: only the frontend runs, so no
database, job portal or LLM calls. The agent run is replayed line by line in the
browser. To show another feature, edit film(). After a run look at
build/demo/sheet.jpg (one frame every 5 s), then watch the video. A failed run
leaves build/demo/fail.png.
"""

import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import imageio_ffmpeg  # type: ignore[import-not-found]
from playwright.sync_api import Locator, Page, Route, expect, sync_playwright
from playwright.sync_api._generated import FilePayload

import screenshots

OUT: Path = screenshots.ROOT / "assets" / "agentic-hire-ai-demo.mp4"
WORK_DIR: Path = screenshots.ROOT / "build" / "demo"
# slow enough for the bubble, which holds a message for 5 s, to keep up
EVENT_DELAY_MS: int = 600
PAGES: int = 3

# fake cursor + caption bar: a recording shows neither the mouse nor any explanation
OVERLAY: str = """document.addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = `nextjs-portal{display:none!important}
   #cursor{position:fixed;z-index:999999;width:18px;height:18px;margin:-9px;border-radius:50%;background:rgba(194,65,12,.6);border:2px solid #fff;box-shadow:0 0 6px #0008;pointer-events:none;left:-50px;top:-50px}
   #caption{position:fixed;z-index:999999;left:50%;bottom:22px;transform:translateX(-50%);background:#111827ee;color:#fff;font:600 19px system-ui;padding:11px 22px;border-radius:999px;pointer-events:none;white-space:nowrap}
   #caption:empty{display:none}`;
  document.head.appendChild(style);
  const cursor = document.createElement('div'); cursor.id = 'cursor';
  const captionBar = document.createElement('div'); captionBar.id = 'caption';
  captionBar.textContent = sessionStorage.caption || '';
  document.body.append(cursor, captionBar);
  addEventListener('mousemove', event => {
    cursor.style.left = event.clientX + 'px'; cursor.style.top = event.clientY + 'px';
  }, true);
});"""


def wait(page: Page, sec: float) -> None:
    page.wait_for_timeout(sec * 1000)  # pacing for the viewer, not waiting for state


def caption(page: Page, text: str, sec: float = 1.5) -> None:
    page.evaluate(
        "text => { sessionStorage.caption = text;"
        " const bar = document.getElementById('caption');"
        " if (bar) bar.textContent = text; }",
        text,
    )
    wait(page, sec)


def click(page: Page, target: Locator) -> None:
    target.scroll_into_view_if_needed()
    box = target.bounding_box()
    assert box
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=25)
    wait(page, 0.35)
    target.click()
    wait(page, 0.8)


def scroll_to(page: Page, selector: str, gap: int = 12) -> None:
    """Move the camera: bring a part of the dashboard to the top of the window."""
    page.locator(selector).evaluate(
        "(element, gap) => window.scrollTo({top: element.getBoundingClientRect().top + scrollY - gap,"
        " behavior: 'smooth'})",
        gap,
    )


def cv_reading(seconds: int) -> dict[str, Any]:
    """The CV status `seconds` after the upload, as the API reports it while reading."""
    log: list[dict[str, Any]] = [{"at": 0, "message": "Received your PDF file"}]
    log += [
        {"at": 3 + 2 * page, "message": f"Page {page}/{PAGES} transcribed"}
        for page in range(1, PAGES + 1)
        if 3 + 2 * page <= seconds
    ]
    body: dict[str, Any] = {
        "has_cv": True,
        "filename": screenshots.CV_NAME,
        "log": log,
    }
    if seconds >= 12:
        log.append({"at": 12, "message": "✓ Saved to pgvector, ready to search"})
        return body | {"ingestion_status": "completed"}
    if seconds < 3:
        stage, done, since = "checking", 0, seconds
    elif seconds < 9:
        stage, done, since = "reading", (seconds - 3) // 2, (seconds - 3) % 2
    else:
        stage, done, since = "saving", PAGES, seconds - 9
    progress = {
        "stage": stage,
        "pages_done": done,
        "pages_total": PAGES,
        "elapsed_seconds": seconds,
        "stage_seconds": since,
    }
    return body | {"ingestion_status": "processing", "progress": progress}


def film(page: Page) -> None:
    state = {"has_cv": False}
    screenshots.mock_api(page, state)

    def login(route: Route) -> None:
        page.context.add_cookies([screenshots.auth_cookie(page.url)])
        route.fulfill(json={"success": True})

    uploaded_at: list[float] = []

    def upload(route: Route) -> None:
        uploaded_at.append(time.monotonic())
        route.fulfill(status=202, json={})

    def cv_status(route: Route) -> None:
        if not uploaded_at:
            route.fulfill(json={"has_cv": False})
            return
        route.fulfill(json=cv_reading(int(time.monotonic() - uploaded_at[0])))

    page.route("**/api/cv/status", cv_status)  # replaces the one from mock_api
    page.route("**/api/auth/login", login)
    page.route("**/api/cv/upload", upload)

    page.goto("/login")
    caption(page, "AgenticHire AI: a team of agents that searches jobs for you", 1)
    for label, text in (("Email", screenshots.EMAIL), ("Password", "demo-password")):
        field = page.get_by_label(label, exact=True)
        click(page, field)
        field.press_sequentially(text, delay=15)
    click(page, page.get_by_role("button", name="Sign In"))
    expect(page.get_by_role("heading", name="Let agents do")).to_be_visible()
    wait(page, 1.5)

    caption(page, "Add your CV: PDF or DOCX")
    with page.expect_file_chooser() as chooser:
        click(page, page.get_by_text("Drop your CV here"))
    cv: FilePayload = {
        "name": screenshots.CV_NAME,
        "mimeType": "application/pdf",
        "buffer": b"%PDF",
    }
    chooser.value.set_files(cv)
    scroll_to(page, "#workspace")
    caption(page, "The CV is read page by page, by a model on your own machine", 0)
    expect(page.get_by_text("Your CV has been uploaded")).to_be_visible(timeout=60000)
    wait(page, 1.5)
    click(page, page.get_by_role("button", name="Continue to preferences"))
    scroll_to(page, "#workspace")
    wait(page, 0.8)

    caption(page, "Say what job you are looking for")
    title = page.get_by_label("Job title")
    click(page, title)
    title.press_sequentially("Python AI Developer", delay=30)
    location = page.get_by_label("Location")
    click(page, location)
    location.press_sequentially("Warsaw, Poland", delay=30)
    scroll_to(page, "#workspace form", 76)
    wait(page, 0.8)
    click(page, page.get_by_role("button", name="Remote", exact=True))
    click(page, page.get_by_role("button", name="Continue to search settings"))
    scroll_to(page, "#workspace form", 76)
    wait(page, 0.8)

    caption(
        page, "Scout searches three job boards, Validator drops expired offers", 0.5
    )
    click(page, page.get_by_role("button", name="Find my next job"))
    scroll_to(page, "#workspace")
    orchestrator = page.get_by_role("listitem", name="Orchestrator")
    expect(orchestrator).to_contain_text("Working", timeout=60000)
    caption(page, "Orchestrator scores each offer against your CV", 0)
    tailor = page.get_by_role("listitem", name="Tailor")
    expect(tailor).to_contain_text("Working", timeout=60000)
    caption(page, "Tailor explains why each match is worth applying for", 0)
    found = page.get_by_text("Your AI team found")
    expect(found).to_be_visible(timeout=60000)
    caption(page, "The results: what fits, what is missing, is it worth it", 3)
    page.mouse.wheel(0, 500)
    caption(page, "The team activity log: every step, with its time", 1.5)
    click(page, page.get_by_text("Team activity log", exact=True))
    scroll_to(page, ".log", 76)
    wait(page, 2)
    caption(page, "Filter it by agent", 0.5)
    tools = page.get_by_role("group", name="Filter log")
    click(page, tools.get_by_role("button", name="Validator"))
    wait(page, 1)

    caption(page, "", 0)
    page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
    wait(page, 1)
    click(page, page.get_by_role("navigation").get_by_role("button", name="My Jobs"))
    expect(page.get_by_text(f"{len(screenshots.JOBS)} positions total")).to_be_visible()
    caption(page, "Every discovered job is kept with its match score", 2)

    click(page, page.get_by_role("button", name="Search", exact=True))
    expect(page.get_by_text("Your AI team found")).to_be_visible()
    caption(page, "Light and dark themes", 0.5)
    for name in ("Dark mode", "Light mode"):
        click(page, page.get_by_role("button", name=name))
        wait(page, 0.6)

    # last, and on screen long enough to read: which models run, and where
    caption(page, "Runs on Ollama: local models, your CV stays on your machine", 0.5)
    click(page, page.get_by_role("button", name="Account: demo"))
    click(page, page.get_by_role("link", name="About"))
    expect(page.get_by_text("Ollama connection")).to_be_visible()
    wait(page, 7)


def encode(source: Path) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    run = [ffmpeg, "-y", "-loglevel", "error", "-i"]
    subprocess.run(
        run
        + [str(source), "-c:v", "libx264", "-crf", "30", "-pix_fmt", "yuv420p"]
        + ["-movflags", "+faststart", str(OUT)],
        check=True,
    )
    # contact sheet, to check the film without watching it
    subprocess.run(
        run
        + [str(OUT), "-vf", "fps=1/5,scale=426:-1,tile=3x8", "-frames:v", "1"]
        + ["-update", "1", str(WORK_DIR / "sheet.jpg")],
        check=True,
    )
    info = subprocess.run(
        [ffmpeg, "-i", str(OUT)], capture_output=True, text=True
    ).stderr
    duration = [line.strip() for line in info.splitlines() if "Duration" in line]
    print(duration, OUT, OUT.stat().st_size // 1024, "KB")


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    videos = Path(tempfile.mkdtemp())
    with screenshots.frontend() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        # compile every page first, so the film has no dev-server delays
        warm = browser.new_context(base_url=url)
        warm.add_cookies([screenshots.auth_cookie(url)])
        page = warm.new_page()
        for path in ("/login", "/dashboard", "/dashboard/jobs"):
            page.goto(path)
            page.wait_for_load_state("networkidle")
        warm.close()

        context = browser.new_context(
            base_url=url,
            viewport={"width": 1280, "height": 1080},
            locale="en-US",
            record_video_dir=videos,
            record_video_size={"width": 1280, "height": 1080},
        )
        context.add_init_script(OVERLAY)
        context.add_init_script(screenshots.replay_stream(EVENT_DELAY_MS))
        page = context.new_page()
        try:
            film(page)
        except Exception:
            page.screenshot(path=WORK_DIR / "fail.png")
            raise
        finally:
            context.close()
        browser.close()
    encode(next(videos.glob("*.webm")))


if __name__ == "__main__":
    main()
