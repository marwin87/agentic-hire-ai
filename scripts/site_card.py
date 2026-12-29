"""Renders the LinkedIn card (assets/site.png) in the style of the app.

Uses a real screenshot of site/index.html. The page shows its own headline, so the
left column carries a different one. Font: Space Grotesk (Google Fonts).

    uv run --project backend python scripts/site_card.py
"""

import shutil
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT: Path = Path(__file__).resolve().parents[1]
OUT: Path = ROOT / "assets" / "site.png"

CARD = """<!doctype html><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&display=block">
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{width:1200px;height:627px;overflow:hidden;position:relative;background:#eef3f5;color:#0f1c26;
  font-family:"Space Grotesk",system-ui,sans-serif}
.left{position:absolute;left:60px;top:0;height:627px;width:450px;display:flex;flex-direction:column;justify-content:center}
.brand{font-size:24px;font-weight:700;white-space:nowrap}
.brand b,h1 em{color:#0b7f96}
h1{font-size:50px;line-height:1.1;letter-spacing:-.025em;margin:30px 0}
h1 em{display:block;font-style:normal}
p{font-size:21px;line-height:1.55;color:#4c5f6f}
.win{position:absolute;left:525px;top:58px;width:655px;border-radius:18px;overflow:hidden;transform:rotate(-2deg);
  border:1px solid #dbe4e9;box-shadow:0 40px 80px -20px #0f284066}
.win img{display:block;width:100%}
</style>
<div class="left">
  <div class="brand">AGENTIC HIRE <b>AI</b></div>
  <h1>A team of agents <em>that job-hunts</em> for you.</h1>
  <p>AI agents that score jobs against your CV.<br>LangGraph · FastAPI · pgvector · Next.js</p>
</div>
<div class="win"><img src="shot.png"></div>"""


def main() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        work = Path(temp_dir)
        shutil.copy(ROOT / "site" / "index.html", work)
        shutil.copytree(
            ROOT / "assets",
            work / "assets",
            ignore=shutil.ignore_patterns("*.mp4", OUT.name),
        )
        render(work)


def render(work: Path) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1280, "height": 800}, device_scale_factor=2
        )
        page.goto((work / "index.html").as_uri(), wait_until="networkidle")
        page.evaluate(
            "document.querySelectorAll('video').forEach(video => {video.controls = false; video.removeAttribute('src'); video.load()})"
        )
        page.wait_for_function(
            "[...document.images].filter(image => image.loading !== 'lazy').every(image => image.complete && image.naturalWidth)"
        )
        # viewport stays 1280x800; the clip goes a bit below the fold so the window bleeds off the card
        page.screenshot(
            path=work / "shot.png",
            full_page=True,
            clip={"x": 0, "y": 0, "width": 1280, "height": 1000},
        )
        (work / "card.html").write_text(CARD, encoding="utf-8")
        card = browser.new_page(
            viewport={"width": 1200, "height": 627}, device_scale_factor=2
        )
        card.goto((work / "card.html").as_uri(), wait_until="networkidle")
        card.screenshot(path=OUT)
        browser.close()


if __name__ == "__main__":
    main()
