"""Records a short captioned demo video into data/preview/demo.mp4 (silent, 1280x800).

    uv run --with imageio-ffmpeg python scripts/demo_video.py

Same setup and demo data as scripts/screenshots.py: only the frontend runs, so no
database, OrioSearch or LLM calls. The agent run is replayed line by line in the
browser. To show another feature, edit film(). After a run look at
build/demo/sheet.jpg (one frame every 5 s), then watch the video. A failed run
leaves build/demo/fail.png.
"""

import json
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg  # type: ignore[import-not-found]
from playwright.sync_api import Locator, Page, Route, expect, sync_playwright
from playwright.sync_api._generated import FilePayload

import screenshots as s

OUT: Path = s.ROOT / "data" / "preview" / "demo.mp4"
WORK_DIR: Path = s.ROOT / "build" / "demo"
EVENT_DELAY_MS: int = 450

# fake cursor + caption bar: a recording shows neither the mouse nor any explanation
OVERLAY: str = """document.addEventListener('DOMContentLoaded', () => {
  const st = document.createElement('style');
  st.textContent = `nextjs-portal{display:none!important}
   #cur{position:fixed;z-index:999999;width:18px;height:18px;margin:-9px;border-radius:50%;background:rgba(79,70,229,.55);border:2px solid #fff;box-shadow:0 0 6px #0008;pointer-events:none;left:-50px;top:-50px}
   #cap{position:fixed;z-index:999999;left:50%;bottom:22px;transform:translateX(-50%);background:#111827ee;color:#fff;font:600 19px system-ui;padding:11px 22px;border-radius:999px;pointer-events:none;white-space:nowrap}
   #cap:empty{display:none}`;
  document.head.appendChild(st);
  const cur = document.createElement('div'); cur.id = 'cur';
  const cap = document.createElement('div'); cap.id = 'cap'; cap.textContent = sessionStorage.cap || '';
  document.body.append(cur, cap);
  addEventListener('mousemove', e => { cur.style.left = e.clientX + 'px'; cur.style.top = e.clientY + 'px'; }, true);
});"""


def replay_stream() -> str:
    """page.route() can only answer at once, so stream the run from inside the page."""
    chunks = [f"{c}\n\n" for c in s.sse_body().split("\n\n") if c]
    return """(() => {
      const chunks = %s, realFetch = window.fetch;
      window.fetch = (url, opts) => {
        if (url !== '/api/workflow/stream') return realFetch(url, opts);
        return Promise.resolve(new Response(new ReadableStream({ async start(c) {
          for (const chunk of chunks) {
            await new Promise(r => setTimeout(r, %d));
            c.enqueue(new TextEncoder().encode(chunk));
          }
          c.close();
        }})));
      };
    })();""" % (json.dumps(chunks), EVENT_DELAY_MS)


def wait(page: Page, sec: float) -> None:
    page.wait_for_timeout(sec * 1000)  # pacing for the viewer, not waiting for state


def caption(page: Page, text: str, sec: float = 1.5) -> None:
    page.evaluate(
        "t => { sessionStorage.cap = t; const c = document.getElementById('cap');"
        " if (c) c.textContent = t; }",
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


def film(page: Page) -> None:
    state = {"has_cv": False}
    s.mock_api(page, state)

    def login(route: Route) -> None:
        page.context.add_cookies([s.auth_cookie(page.url)])
        route.fulfill(json={"success": True})

    def upload(route: Route) -> None:
        state["has_cv"] = True
        route.fulfill(status=202, json={})

    page.route("**/api/auth/login", login)
    page.route("**/api/cv/upload", upload)

    page.goto("/login")
    caption(page, "AgenticHire AI: a team of agents that searches jobs for you", 2)
    for label, text in (("Email", s.EMAIL), ("Password", "demo-password")):
        field = page.get_by_label(label)
        click(page, field)
        field.press_sequentially(text, delay=60)
    click(page, page.get_by_role("button", name="Sign In"))
    expect(page.get_by_text("Your agent team is ready.")).to_be_visible()

    caption(page, "Upload your CV: PDF or DOCX")
    with page.expect_file_chooser() as chooser:
        click(page, page.get_by_text("browse"))
    cv: FilePayload = {
        "name": s.CV_NAME,
        "mimeType": "application/pdf",
        "buffer": b"%PDF",
    }
    chooser.value.set_files(cv)
    expect(page.get_by_role("button", name="Replace CV")).to_be_visible()
    wait(page, 1)

    caption(page, "Describe the role you're looking for")
    criteria = page.get_by_placeholder("e.g. Senior Python")
    click(page, criteria)
    criteria.press_sequentially(s.CRITERIA, delay=30)
    wait(page, 0.5)

    caption(page, "Scout searches, Validator drops expired offers, and retries", 0.5)
    click(page, page.get_by_role("complementary").get_by_role("button", name="Search"))
    expect(page.get_by_text("Scoring:").first).to_be_visible(timeout=60000)
    caption(page, "Orchestrator scores each job against your CV", 0)
    expect(page.get_by_text("Writing insight for:").first).to_be_visible()
    caption(page, "Tailor writes a short verdict for every match", 0)
    expect(page.get_by_text("Pipeline complete")).to_be_visible()
    wait(page, 4)

    caption(page, "", 0)
    click(page, page.get_by_role("navigation").get_by_role("button", name="My Jobs"))
    expect(page.get_by_text(f"{len(s.JOBS)} positions total")).to_be_visible()
    caption(page, "Every discovered job is kept with its match score", 3)

    caption(page, "Light, Dark and Cyber themes", 0.5)
    for theme in ("Dark", "Cyber", "Light"):
        click(page, page.get_by_role("button", name=theme, exact=True))
        wait(page, 1)
    wait(page, 1)


def encode(source: Path) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    run = [ffmpeg, "-y", "-loglevel", "error", "-i"]
    subprocess.run(
        run
        + [str(source), "-c:v", "libx264", "-crf", "22", "-pix_fmt", "yuv420p"]
        + ["-movflags", "+faststart", str(OUT)],
        check=True,
    )
    # contact sheet, to check the film without watching it
    subprocess.run(
        run
        + [str(OUT), "-vf", "fps=1/5,scale=426:-1,tile=3x6", "-frames:v", "1"]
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
    with s.frontend() as url, sync_playwright() as p:
        browser = p.chromium.launch()
        # compile every page first, so the film has no dev-server delays
        warm = browser.new_context(base_url=url)
        warm.add_cookies([s.auth_cookie(url)])
        page = warm.new_page()
        for path in ("/login", "/dashboard", "/dashboard/jobs"):
            page.goto(path)
            page.wait_for_load_state("networkidle")
        warm.close()

        context = browser.new_context(
            base_url=url,
            viewport={"width": 1280, "height": 800},
            locale="en-US",
            record_video_dir=videos,
            record_video_size={"width": 1280, "height": 800},
        )
        context.add_init_script(OVERLAY)
        context.add_init_script(replay_stream())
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
