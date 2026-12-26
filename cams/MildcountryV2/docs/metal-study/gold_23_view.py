"""Rebuild the original Gold viewer and optional A4 illustrations."""

import argparse
import base64
import os

import gold_23 as g

# isort: split
from design.products.mildcountry import viewer


def export():
    viewer.export(g.CAM, g.VIEW, g.GUIDE.name)


def shots():
    """Render the illustrations from the offline model without browser controls."""
    from playwright.sync_api import sync_playwright

    output = g.HERE / "gold-23-review"
    output.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN"),
            args=[
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        page = browser.new_page()
        page.goto(g.VIEW.as_uri())
        assert page.locator("canvas").count() == 1, "Chromium needs WebGL"
        # Width, height, view, center Y and vertical span in assembly mm.
        for name, w, h, view, y, span in (
            ("assembly", 960, 1200, "all", -79, 237),
            ("head", 1200, 900, "head", -5, 76),
            ("logo", 840, 840, "logo", -128, 45),
            ("number", 840, 840, "loop", -128, 45),
            ("split", 1800, 400, "split", 3, 88),
        ):
            data = page.evaluate(
                """([w,h,view,y,span]) => {
                    if (view === "split") splitHead();
                    else frame(view);
                    const c = camera.clone();
                    c.position.sub(center);
                    c.position.y += y;
                    c.left = -(c.right = span*w/(2*h));
                    c.bottom = -(c.top = span/2);
                    c.updateProjectionMatrix();
                    renderer.setSize(w,h,false);
                    renderer.render(scene,c);
                    const out = document.createElement("canvas");
                    out.width=w; out.height=h;
                    const ctx=out.getContext("2d");
                    const bg=ctx.createLinearGradient(0,0,w,h);
                    bg.addColorStop(0,"#f3f7f8");
                    bg.addColorStop(1,"#d9e3e7");
                    ctx.fillStyle=bg;
                    ctx.fillRect(0,0,w,h);
                    ctx.drawImage(renderer.domElement,0,0,w,h);
                    return out.toDataURL("image/webp",0.94);
                }""",
                [w, h, view, y, span],
            )
            header, payload = data.split(",", 1)
            assert header == "data:image/webp;base64"
            (output / f"{name}.webp").write_bytes(base64.b64decode(payload))
        page.goto(g.GUIDE.as_uri())
        page.emulate_media(media="print")
        assert page.evaluate(
            "Array.from(document.images).every(img => img.naturalWidth)"
        )
        # File URLs include the local checkout path. Keep only internal page links.
        page.locator('a:not([href^="#"])').evaluate_all(
            'items => items.forEach(a => a.removeAttribute("href"))'
        )
        page.pdf(
            path=g.GUIDE.with_suffix(".pdf"),
            print_background=True,
            prefer_css_page_size=True,
        )
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--shots",
        action="store_true",
        help="Render guide images and the two-page A4 PDF",
    )
    args = parser.parse_args()
    export()
    if args.shots:
        shots()
