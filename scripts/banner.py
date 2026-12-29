"""Renders the README banner (assets/banner.jpg) and the project page photo (assets/hero.jpg). Font: Space Grotesk (Google Fonts).

uv run --project backend python scripts/banner.py
"""

import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT: Path = Path(__file__).resolve().parents[1]
OUT: Path = ROOT / "assets" / "banner.jpg"
HERO: Path = ROOT / "assets" / "hero.jpg"  # same scene without any text
IMAGES: Path = ROOT / "frontend" / "public" / "images"

# avatar file, name, what it does, height, mirrored (as in the app's hero)
CREW: list[tuple[str, str, str, int, bool]] = [
    ("scout", "Scout", "Finds offers", 420, False),
    ("cpu", "Validator", "Drops expired ones", 262, False),
    ("orch", "Orchestrator", "Scores the fit", 378, False),
    ("tailor", "Tailor", "Gives the verdict", 420, True),
]

STYLE = """<!doctype html><meta charset=utf-8>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&display=block">
<style>
*{margin:0;box-sizing:border-box}
body{width:1808px;height:592px;overflow:hidden;position:relative;color:#101c24;font-family:"Space Grotesk",system-ui;
background:linear-gradient(90deg,#eef3f5 30%,rgba(238,243,245,.82) 46%,rgba(238,243,245,.1) 68%),url(PHOTO) center bottom/cover}
.t{position:absolute;left:96px;top:96px;width:700px}
.logo{font-size:28px;font-weight:700;letter-spacing:.02em;text-transform:uppercase} .logo b,h1 b{color:#0b7f95}
h1{font-size:88px;line-height:1.04;letter-spacing:-.025em;margin:44px 0 28px} h1 b{display:block}
.s{font-size:25px;color:#4d5f6b;line-height:1.55}
.crew{position:absolute;left:790px;right:40px;bottom:34px;display:flex;justify-content:space-between;align-items:flex-end}
.a{display:flex;flex-direction:column;align-items:center;gap:14px}
.a div{background:#ffffffe6;border-radius:14px;padding:9px 16px;text-align:center;box-shadow:0 8px 22px #0b1b2326}
.a h3{font-size:19px} .a p{font-size:15px;color:#0b7f95;font-weight:500;white-space:nowrap}
</style>
"""

TEXT = """<div class="t"><p class="logo">Agentic Hire <b>AI</b></p>
<h1>Let agents do<b>the searching.</b></h1>
<p class="s">A team of AI agents that searches, checks<br>and scores job offers against your CV.</p></div>
"""


def agents() -> str:
    html = ""
    for avatar, name, does, height, mirrored in CREW:
        image = (IMAGES / f"{avatar}_avatar.webp").as_uri()
        flip = "transform:scaleX(-1);" if mirrored else ""
        html += (
            f'<section class="a"><img src="{image}" style="height:{height}px;{flip}">'
            f"<div><h3>{name}</h3><p>{does}</p></div></section>"
        )
    return f'<main class="crew">{html}</main>'


def main() -> None:
    with tempfile.TemporaryDirectory() as temp_dir, sync_playwright() as playwright:
        card = Path(temp_dir) / "banner.html"
        style = STYLE.replace("PHOTO", (IMAGES / "background.webp").as_uri())
        card.write_text(style + TEXT + agents(), encoding="utf-8")
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1808, "height": 592}, device_scale_factor=2
        )
        page.goto(card.as_uri(), wait_until="networkidle")
        page.screenshot(path=OUT, type="jpeg", quality=88)
        # the project page puts its own headline and gradient over the photo
        page.add_style_tag(
            content=".t,.a div{display:none} .crew{left:900px;right:24px;bottom:30px}"
            " .a img{zoom:.9} body{background:url("
            f"{(IMAGES / 'background.webp').as_uri()}) center bottom/cover}}"
        )
        page.wait_for_load_state("networkidle")
        page.screenshot(path=HERO, type="jpeg", quality=86)
        browser.close()


if __name__ == "__main__":
    main()
