"""Capture the before/after diagram from a generated offline Toytem review.

Run from the repository root with Playwright and Chromium available.
"""

import base64
import gzip
import json
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
DEFAULT = HERE.parents[3] / "releases/toytem/v5.2/before-after.html"


def capture(page, mode, height, *, spread=0, angle="angle"):
    page.set_viewport_size({"width": 1080, "height": height})
    page.evaluate(
        """([mode,spread,angle])=>{
        document.querySelector('[data-mode="'+mode+'"]').click();
        document.querySelector('[data-angle="'+angle+'"]').click();
        const e = document.querySelector('#explode');
        e.value = spread;
        e.dispatchEvent(new Event('input'));
        return new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
        }""",
        [mode, spread, angle],
    )
    page.wait_for_function(
        "document.querySelector('canvas').height === innerHeight * devicePixelRatio"
    )
    image = page.screenshot()
    return "data:image/png;base64," + base64.b64encode(image).decode()


def diagram(source, browser):
    payload = re.search(
        r'<script id="assets"[^>]*>([^<]+)</script>', source.read_text()
    )[1]
    data = json.loads(gzip.decompress(base64.b64decode(payload)))
    assert data["comparison"] and len(data["kits"]) == 2
    old, new = data["kits"]
    assert old["logoPart"] == 16 and new["logoPart"] == 3
    assert len([p for p in new["parts"] if p["number"] == 3]) == 2
    assert len([p for p in new["parts"] if p["number"] == 16]) == 1
    improvement = new["forces"][-1] / old["forces"][-1] - 1
    page = browser.new_page(offline=True, device_scale_factor=1.5)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(source.as_uri())
    page.wait_for_function("document.querySelector('#loading').hidden")
    # The two viewports use one physical scale for each row.
    page.add_style_tag(
        content="""
        main>:not(#stage),#hint,#ruler,#readout{display:none!important}
        html,body,main{margin:0!important;min-height:0!important;height:100vh!important}
        #stage{min-height:0!important;background:#f3f5f2}
        #field{inset:0;background:none}
    """
    )
    head = capture(page, "seat", 352, spread=94)
    grip = capture(page, "trigger", 298, spread=89)
    rear = capture(page, "trigger", 178, angle="rear")
    for mode in ("lineup", "heads", "neck", "springs"):
        page.evaluate(
            "m=>document.querySelector('[data-mode=\"'+m+'\"]').click()", mode
        )
    page.locator("#pull").evaluate(
        "e=>{e.value=e.max;e.dispatchEvent(new Event('input'))}"
    )
    assert [r.inner_text() for r in page.locator(".reading b").all()] == [
        f"{k['forces'][-1]:.2f} N" for k in data["kits"]
    ]
    assert not errors, errors
    page.close()

    def cells(formatter):
        return (
            '<div class="pair">'
            + "".join(f"<div>{formatter(k)}</div>" for k in (old, new))
            + "</div>"
        )

    def head_note(k):
        w, d = k["section"]
        return (
            f"<strong>{w:.2f} × {d:.2f} mm spiral</strong>"
            f"<span>{k['wall']:.2f} mm wall at the spring pocket</span>"
        )

    def grip_note(k):
        if k["screws"] == 1:
            return "<strong>One screw · One cap</strong><span>Both tips stay on the body. The short plate closes over the pins.</span>"
        return "<strong>Two screws · Two caps</strong><span>The joint runs to both ends of the trigger.</span>"

    sheet = browser.new_page(
        offline=True, viewport={"width": 1080, "height": 1160}, device_scale_factor=1.5
    )
    sheet.set_content(f"""<!doctype html><meta charset="utf-8">
    <style>
    *{{box-sizing:border-box}}body{{margin:0;font:18px/1.28 Arial,sans-serif;color:#172e2e}}
    main{{width:1080px}}header,footer{{display:flex;align-items:center;justify-content:space-between;padding:22px 32px}}
    header{{border-top:6px solid #bd322a;font-weight:700;font-size:31px;letter-spacing:-.9px}}
    header small{{font:600 15px monospace;letter-spacing:1.6px;color:#a02c22}}
    .pair{{display:grid;grid-template-columns:1fr 1fr;border-top:1px solid #c3cfca}}
    .pair>div{{padding:14px 32px 17px}}.pair>div+div{{border-left:1px solid #c3cfca}}
    strong,span{{display:block}}strong{{font-size:22px;letter-spacing:-.4px}}span{{font-size:17px;color:#465b5a;margin-top:5px}}
    .pair>div+div strong{{color:#a12b21}}header+.pair{{background:#1b3434;color:white;font-size:21px;font-weight:600}}
    header+.pair div{{padding-block:12px}}header+.pair div+div{{background:#992f28;border-color:#992f28}}
    img{{display:block;width:100%}}footer{{border-top:1px solid #b9c8c2;font-size:16px;letter-spacing:.1px;background:#f3f5f2;color:#40514f}}
    footer b{{font-size:18px;color:#1f3936}}
    </style><main><header>Toytem Red 1.50<small>SPRING SEAT &amp; TRIGGER</small></header>
    <div class="pair"><div>Before &nbsp;·&nbsp; {old["version"]}</div><div>After &nbsp;·&nbsp; {new["version"]}</div></div>
    <img src="{head}">{cells(head_note)}
    <img src="{grip}">{cells(grip_note)}
    <img src="{rear}">
    <div class="pair"><div><strong>Rear nut cover</strong><span>The original white mark sits on the front cap.</span></div>
    <div><strong>Solid rear body</strong><span>The white mark is part of the body. The red cap stays plain.</span></div></div>
    <footer><b>Modeled full-pull force &nbsp; {old["forces"][-1]:.2f} → {new["forces"][-1]:.2f} N &nbsp; (+{improvement:.1%})</b>
    Tabletop toy only &nbsp;·&nbsp; Never use for climbing</footer></main>""")
    sheet.evaluate("Promise.all(Array.from(document.images,i=>i.decode()))")
    sheet.locator("main").screenshot(path=HERE / "before-after.png")
    sheet.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"),
            args=[
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
                "--disable-dev-shm-usage",
            ],
        )
        diagram(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT, chrome)
        chrome.close()
