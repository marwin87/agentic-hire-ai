"""Renders the LinkedIn card (assets/site.png) in the style of assets/banner.jpg.

Uses a real screenshot of site/index.html. Fonts: Avenir Next (macOS).

    uv run --project backend python scripts/site_card.py
"""

import shutil
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT: Path = Path(__file__).resolve().parents[1]
OUT: Path = ROOT / "assets" / "site.png"

CARD = """<!doctype html><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box}
body{width:1200px;height:627px;overflow:hidden;position:relative;background:#07090d;color:#f0eee9;
  font-family:"Avenir Next",Avenir,-apple-system,sans-serif}
body>i{position:absolute;border-radius:50%}
.n1{width:900px;height:900px;left:-420px;top:-520px;background:radial-gradient(closest-side,#8a3a1499,transparent)}
.n2{width:900px;height:900px;left:720px;top:-330px;background:radial-gradient(closest-side,#0c5a6680,transparent)}
.planet{width:2600px;height:2600px;left:-700px;top:520px;
  background:radial-gradient(closest-side,#07090d 62%,#161e27 100%);
  box-shadow:0 -2px 0 #ff7a3d,0 -18px 60px -6px #ff7a3d,inset 0 30px 90px -30px #ff7a3d}
.orbit{width:1700px;height:520px;left:-250px;top:40px;border:1px solid #ff7a3d40;rotate:-9deg}
.left{position:absolute;left:60px;top:0;height:627px;width:430px;display:flex;flex-direction:column;justify-content:center}
.brand{font-size:30px;font-weight:200;letter-spacing:.2em;white-space:nowrap}
.brand b{font-weight:500;color:#ff7a3d}
h1{font-size:56px;font-weight:200;line-height:1.12;letter-spacing:-.01em;margin:26px 0 30px}
h1 em{display:block;font-style:normal;font-weight:700;color:#ff7a3d}
p{font-size:21px;line-height:1.55;color:#c3c7ce}
.win{position:absolute;left:530px;top:68px;width:830px;border-radius:18px;overflow:hidden;transform:rotate(-2deg);
  border:1px solid #ffffff38;box-shadow:0 40px 90px -10px #000e,0 0 70px -10px #ff7a3d59}
.win img{display:block;width:100%}
</style>
<i class="n1"></i><i class="n2"></i><i class="orbit"></i><i class="planet"></i>
<div class="left">
  <div class="brand">AGENTIC<b>HIRE</b> AI</div>
  <h1>Let agents do <em>the searching.</em></h1>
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
        (work / "card.html").write_text(CARD)
        card = browser.new_page(
            viewport={"width": 1200, "height": 627}, device_scale_factor=2
        )
        card.goto((work / "card.html").as_uri(), wait_until="networkidle")
        card.screenshot(path=OUT)
        browser.close()


if __name__ == "__main__":
    main()
