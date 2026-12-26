"""Render the bench PDF and both README images from a full build. Requires Playwright and Chromium.

python design/products/mildcountry/bench/render.py family.html [output-directory]
Use CHROMIUM_BIN to select an existing Chromium installation.
"""

import argparse
import os
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

CSS = """
*{box-sizing:border-box}
body{margin:0;color:#182e38;font:17px/1.15 "Liberation Sans",Arial,sans-serif}
#head-travel,#lineup{background:radial-gradient(ellipse at 48% 45%,#fff 0%,#f6f8f7 53%,#e9efef 100%);width:1080px}
#lineup{display:grid;grid-template-columns:repeat(3,1fr);padding:8px 18px 28px}
section{position:relative;text-align:center}
img{display:block;width:100%;filter:drop-shadow(4px 9px 7px #1338401a) drop-shadow(1px 2px 1px #13384008)}
.tag{display:inline-flex;align-items:center;justify-content:center;gap:10px;font-weight:700;letter-spacing:-.5px;font-size:23px}
.tag b{width:14px;height:14px;display:inline-block;background:var(--ink);border-radius:50%}
#lineup .tag{margin-top:10px}
#head-travel{padding:0 20px 0 23px;overflow:hidden;background:linear-gradient(145deg,#f9fbfa,#edf2f3)}
.row,.specs{display:grid;grid-template-columns:89px repeat(3,1fr);align-items:center}
.specs{padding-top:23px; padding-bottom:21px}
.specs .tag{font-size:21px;gap:8px}
.specs .tag b{width:12px;height:12px}
.specs section{display:flex;justify-content:center;align-items:center;gap:13px}
.specs em{font-style:normal;color:#445f67;font-weight:400;line-height:21px;padding-left:13px;border-left:1px solid #b8cbcb;font-size:17px}
.row{position:relative;border-top:1px solid #b8cbcb}
.row:before{content:"";position:absolute;left:87px;right:0;top:127px;border-top:1px dashed #bbc9c9}
.rowhead{position:absolute;left:5px;font-size:19px;top:117px;font-weight:600;color:#304952;letter-spacing:-.1px;line-height:20px}
.head{position:relative;height:246px;overflow:hidden}
.head img{position:absolute;top:-4px;left:0;width:100%}
.row .head:nth-child(2){grid-column:2}
.pulled .head{height:278px}
"""


def sheets(cams):
    def tag(cam):
        return f'<span class="tag" style="--ink:{cam["accent"]}"><b></b>{escape(cam["label"])}</span>'

    lineup = "".join(
        f'<section><img src="{cam["lineup"]}">{tag(cam)}</section>' for cam in cams
    )
    yield "lineup", lineup

    heads = (
        '<div class="specs"><div></div>'
        + "".join(
            f"<section>{tag(cam)}<em>{cam['travel']} mm trigger travel</em></section>"
            for cam in cams
        )
        + "</div>"
    )
    for state in ("open", "pulled"):
        images = "".join(
            f'<div class="head"><img src="{cam[state]}"></div>' for cam in cams
        )
        heads += f'<div class="row {state}"><div class="rowhead">{state.title()}</div>{images}</div>'
    yield "head-travel", heads


def render(browser, source, output):
    viewer = browser.new_page(offline=True)
    viewer.goto(source.resolve().as_uri())
    sizes = viewer.evaluate("Object.keys(kits)")
    if len(sizes) != 3 or not viewer.evaluate('initialSize === "compare"'):
        raise ValueError("Build all three MildCountry sizes before rendering.")
    shot = Path(__file__).with_suffix(".js").read_text()
    cams = []
    for number in sizes:
        viewer.evaluate("id => location.hash = id", number)
        viewer.wait_for_function("id => size === id", arg=number)
        cams.append(viewer.evaluate(shot))
    viewer.close()

    output.mkdir(exist_ok=True, parents=True)
    page = browser.new_page(
        offline=True, viewport={"width": 1080, "height": 300}, device_scale_factor=2
    )
    for name, body in sheets(cams):
        page.set_content(
            f'<!doctype html><style>{CSS}</style><div id="{name}">{body}</div>'
        )
        page.evaluate("Promise.all([...document.images].map(img => img.decode()))")
        page.screenshot(path=output / f"{name}.png", full_page=True)
    page.goto(source.resolve().with_name("index.html").as_uri())
    page.evaluate("Promise.all([...document.images].map(img => img.decode()))")
    page.pdf(
        path=output / "bench.pdf", print_background=True, prefer_css_page_size=True
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to the built family.html")
    parser.add_argument(
        "output", type=Path, nargs="?", help="Defaults to the input folder."
    )
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_BIN"),
            args=[
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        render(browser, args.source, args.output or args.source.parent)
        browser.close()


if __name__ == "__main__":
    main()
