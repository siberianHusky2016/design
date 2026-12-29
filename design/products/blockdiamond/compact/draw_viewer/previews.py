"""Record motion-study views in offline Chromium after building the viewer."""

from playwright.sync_api import sync_playwright

from .build_view import OUT

COMPARISON = """<!doctype html><html lang="en">
<head><meta charset="utf-8"><style>
*{box-sizing:border-box}
body{margin:0;font:16px/1.3 Arial,sans-serif;color:#17334c}
main{display:grid;grid-template-columns:1fr 1fr;gap:18px;padding:12px 16px}
h2{font-size:21px;margin:0 0 9px;display:flex;align-items:center;justify-content:space-between}
b{font:600 14px monospace;color:#0b5b9c}
img{display:block;width:100%;border-radius:9px}
</style></head><body><main>
<section><h2>Screw head seated <b>0.40 mm gap</b></h2><img src="ramp.png"></section>
<section><h2>Stem against stop <b>About ½ turn later</b></h2><img src="snug.png"></section>
</main></body></html>"""


def export():
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1200, "height": 835},
            device_scale_factor=1.5,
            offline=True,
        )
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto((OUT / "Blue-03-draw.html").as_uri())
        page.wait_for_function("window.ready")
        page.add_style_tag(
            content="#stage text{font-size:17px} #stage .tag{font-size:15px}"
        )
        for key in ("ramp", "snug", "bolt", "explode", "driver", "whole"):
            if key == "snug":
                page.locator("#snug").click()
            else:
                page.locator(f'[data-view="{key}"]').click()
            page.locator("#stage").screenshot(path=OUT / (key + ".png"))
        assert not errors, errors
        page.set_viewport_size({"width": 1220, "height": 475})
        page.set_content(COMPARISON)
        page.wait_for_function("Array.from(document.images).every(i => i.naturalWidth)")
        page.locator("main").screenshot(path=OUT / "comparison.png", scale="css")
        browser.close()


if __name__ == "__main__":
    export()
