"""Renders the README banner (assets/banner.jpg). Fonts: Avenir Next (macOS).

uv run --project backend python scripts/banner.py
"""

import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT: Path = Path(__file__).resolve().parents[1]
OUT: Path = ROOT / "assets" / "banner.jpg"
AVATARS: Path = ROOT / "frontend" / "public" / "images"

# avatar file, name, what it does, colour, height, distance from the bottom
CREW: list[tuple[str, str, str, str, int, int]] = [
    ("scout", "Scout", "Finds offers", "#ff7a3d", 455, 90),
    ("cpu", "Validator", "Drops expired ones", "#3ddc97", 320, 82),
    ("orch", "Orchestrator", "Scores the fit", "#3cc8d6", 455, 90),
    ("tailor", "Tailor", "Gives the verdict", "#e8b04a", 455, 90),
]

STYLE = """<!doctype html><meta charset=utf-8><style>
*{margin:0;box-sizing:border-box}
body{width:1808px;height:592px;overflow:hidden;position:relative;background:#07090d;color:#f0eee9;font-family:"Avenir Next",system-ui}
body>div,body>i{position:absolute}
.n{width:1100px;height:1100px;border-radius:50%}
.planet{width:3600px;height:3600px;border-radius:50%;left:-700px;top:415px;background:radial-gradient(closest-side,#07090d 95%,#5a2a12 99.85%,#ff7a3d 99.9%,#ff7a3d 100%)}
.glow{width:3760px;height:3760px;border-radius:50%;left:-780px;top:335px;background:radial-gradient(closest-side,transparent 95.5%,#ff7a3d66 95.8%,transparent 100%)}
.orbit{width:2500px;height:700px;left:-350px;top:40px;border-radius:50%;border:1px solid #ff7a3d55;rotate:-7deg}
.t{left:84px;top:132px;width:640px}
.logo{font-size:30px;letter-spacing:.32em;text-transform:uppercase;font-weight:300} .logo b{color:#ff7a3d}
h1{font-size:74px;line-height:1.06;font-weight:200;letter-spacing:-.02em;margin:22px 0 26px} h1 b{display:block;font-weight:700;color:#ff7a3d}
.s{font-size:23px;color:#b6bbc3;line-height:1.5}
.a{top:0;width:262px;height:592px;text-align:center}
.a img{position:absolute;left:50%;translate:-50% 0;filter:drop-shadow(0 16px 16px #2b2d3144)}
.disc{position:absolute;left:19px;bottom:31px;width:224px;height:224px;border-radius:50%;transform:perspective(700px) rotateX(74deg);background:radial-gradient(closest-side,#1a1d22 55%,color-mix(in srgb,var(--tone) 40%,#1a1d22));box-shadow:0 0 0 4px var(--tone),0 30px 50px -10px #2b2d3155}
h3{position:absolute;bottom:46px;width:100%;font-size:19px;letter-spacing:.24em;text-transform:uppercase}
.a p{position:absolute;bottom:20px;width:100%;font-size:17px;font-weight:600;color:var(--tone)}
.w{top:452px;width:40px;height:5px;border-radius:5px;background:var(--tone)}
</style>
"""

BACKDROP = """<div class="n" style="left:-420px;top:-620px;background:radial-gradient(closest-side,#8a3a14cc,transparent)"></div>
<div class="n" style="right:-460px;top:-380px;background:radial-gradient(closest-side,#0f5f6bbb,transparent)"></div>
<div class="orbit"></div><div class="glow"></div><div class="planet"></div>
"""

TEXT = """<div class="t"><p class="logo">Agentic<b>Hire</b> AI</p>
<h1>Let agents do<b>the searching.</b></h1>
<p class="s">A team of AI agents that searches,<br>checks and scores job offers against your CV.</p></div>
"""


def agents() -> str:
    html = ""
    for index, (avatar, name, does, colour, height, bottom) in enumerate(CREW):
        image = (AVATARS / f"{avatar}_avatar.webp").as_uri()
        html += (
            f'<div class="a" style="--tone:{colour};left:{745 + index * 262}px">'
            f'<div class="disc"></div><img src="{image}" '
            f'style="height:{height}px;bottom:{bottom}px"><h3>{name}</h3><p>{does}</p></div>'
        )
        if index < len(CREW) - 1:
            html += (
                f'<i class="w" style="--tone:{colour};left:{980 + index * 262}px"></i>'
            )
    return html


def main() -> None:
    with tempfile.TemporaryDirectory() as temp_dir, sync_playwright() as playwright:
        card = Path(temp_dir) / "banner.html"
        card.write_text(STYLE + BACKDROP + TEXT + agents(), encoding="utf-8")
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1808, "height": 592}, device_scale_factor=2
        )
        page.goto(card.as_uri(), wait_until="networkidle")
        page.screenshot(path=OUT, type="jpeg", quality=88)
        browser.close()


if __name__ == "__main__":
    main()
