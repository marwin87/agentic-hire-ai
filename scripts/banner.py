"""Renders the README banner (assets/banner.jpg). Font: Space Grotesk (Google Fonts).

uv run --project backend python scripts/banner.py
"""

import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT: Path = Path(__file__).resolve().parents[1]
OUT: Path = ROOT / "assets" / "banner.jpg"
PHOTO: Path = ROOT / "assets" / "background.jpeg"  # the app's hero photo, 1344×756
SCALE: float = 1808 / 1344  # it covers the banner's width, bottom-aligned

# name, what it does, the figure's centre in the photo (left to right)
CREW: list[tuple[str, str, int]] = [
    ("Validator", "Drops expired ones", 655),
    ("Scout", "Finds offers", 808),
    ("Orchestrator", "Scores the fit", 938),
    ("Tailor", "Gives the verdict", 1075),
]

STYLE = """<!doctype html><meta charset=utf-8>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&display=block">
<style>
*{margin:0;box-sizing:border-box}
body{width:1808px;height:592px;overflow:hidden;position:relative;color:#101c24;font-family:"Space Grotesk",system-ui;
background:linear-gradient(90deg,#eef3f5 28%,rgba(238,243,245,.7) 38%,rgba(238,243,245,0) 50%),url(PHOTO) center bottom/cover}
.t{position:absolute;left:96px;top:96px;width:700px}
.logo{font-size:28px;font-weight:700;letter-spacing:.02em;text-transform:uppercase} .logo b,h1 b{color:#0b7f95}
h1{font-size:88px;line-height:1.04;letter-spacing:-.025em;margin:44px 0 28px} h1 b{display:block}
.s{font-size:25px;color:#4d5f6b;line-height:1.55}
.a{position:absolute;bottom:8px;transform:translateX(-50%);background:#ffffffe6;border-radius:12px;
  padding:6px 12px;text-align:center;box-shadow:0 8px 22px #0b1b2340}
.a h3{font-size:17px;line-height:1.3} .a p{font-size:14px;color:#0b7f95;font-weight:500;white-space:nowrap;line-height:1.3}
</style>
"""

TEXT = """<div class="t"><p class="logo">Agentic Hire <b>AI</b></p>
<h1>Let agents do<b>the searching.</b></h1>
<p class="s">A team of AI agents that searches, checks<br>and scores job offers against your CV.</p></div>
"""


def agents() -> str:
    return "".join(
        f'<section class="a" style="left:{round(centre * SCALE)}px">'
        f"<h3>{name}</h3><p>{does}</p></section>"
        for name, does, centre in CREW
    )


def main() -> None:
    with tempfile.TemporaryDirectory() as temp_dir, sync_playwright() as playwright:
        card = Path(temp_dir) / "banner.html"
        style = STYLE.replace("PHOTO", PHOTO.as_uri())
        card.write_text(style + TEXT + agents(), encoding="utf-8")
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1808, "height": 592}, device_scale_factor=2
        )
        page.goto(card.as_uri(), wait_until="networkidle")
        page.screenshot(path=OUT, type="jpeg", quality=88)
        browser.close()


if __name__ == "__main__":
    main()
