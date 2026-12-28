"""Check the local viewer, including real WebGL displacements on high-DPI screens."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from ..rings.viewport import check_panel

OUT = Path(__file__).resolve().parents[4] / "build/blockdiamond/square"


def check(browser, width, height, density):
    page = browser.new_page(
        viewport={"width": width, "height": height},
        device_scale_factor=density,
        offline=True,
        reduced_motion="reduce",
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(12000)
    page.goto((OUT / "index.html").as_uri())
    page.wait_for_function("window.ready===true")
    check_panel(page)
    for name in ("sleeve", "pin", "cable", "head", "ring", "whole"):
        page.click("#" + name)
        assert page.locator("#" + name).get_attribute("aria-pressed") == "true"
        if name == "sleeve":
            assert page.locator("#length").inner_text() == "33.00 mm"
            page.click("#cycle")
            assert page.locator("#length").inner_text() == "48.83 mm"
            assert page.locator("#travel").inner_text() == "15.83 mm"
            assert page.evaluate("""()=>{
                const y=guard.attributes.position.array.filter((_,n)=>n%3===1);
                return Math.abs(Math.max(...y)+36.0)<.001&&Math.abs(Math.min(...y)+84.8348)<.001&&
                 items.find(p=>p.name==='03_fairlead').o.position.y===0&&items.find(p=>p.name==='04_guide_pin').o.position.y===0
            }""")
            page.click("#slice")
            assert page.locator("#transverse").is_visible()
            profile = page.locator("#cutProfile").get_attribute("d")
            page.click("#old")
            assert page.locator("#length").inner_text() == "48.83 mm"
            assert profile != page.locator("#cutProfile").get_attribute("d")
            page.click("#square")
            assert page.locator("#cutProfile").get_attribute("d") == profile
            page.click("#slice")
            page.click("#reveal")
            assert page.evaluate('!items.find(p=>p.kind==="helix").o.visible')
        if name == "pin":
            assert page.evaluate(
                'items.find(p=>p.name==="03_fairlead").o.material.transparent'
            )
            page.click("#reveal")
            assert page.evaluate(
                '!items.find(p=>p.name==="03_fairlead").o.material.transparent'
            )
        if name == "cable":
            before = page.evaluate("leads.map(l=>l.dot.position.y)")
            page.click("#cycle")
            after = page.evaluate("leads.map(l=>l.dot.position.y)")
            assert min(b - a for a, b in zip(before, after, strict=True)) > 10.0
            page.click("#anchors")
            assert page.evaluate("leads.every(l=>!l.dot.visible)")
        if name == "ring":
            assert page.evaluate("""()=>{
                const bars=items.filter(p=>p.id===11||p.id===12);
                return bars.length===2&&bars.every(({o})=>{
                    o.geometry.computeBoundingBox();
                    const b=o.geometry.boundingBox;
                    return o.visible && Math.abs(b.min.y+5.9)<.001 && Math.abs(b.max.y-5.9)<.001;
                })
            }""")
            page.click("#trace")
            assert page.evaluate(
                "items.filter(p=>p.kind==='ring'&&p.sign===1&&p.o.material.color.getHex()===0xff8c0a).length===2"
            )
            page.click("#opposite")
            assert page.evaluate("nut && yaw===Math.PI")
            page.click("#trace")
            page.click("#reveal")
            assert page.evaluate(
                "items.filter(p=>p.id===11||p.id===12).every(p=>!p.o.visible)"
            )
        if name == "head":
            assert page.evaluate(
                "items.find(p=>p.name==='18_model').o.visible && yaw<0"
            )
            page.click("#reveal")
            assert page.evaluate("yaw>0")
            page.click("#ink")
            assert page.evaluate("!items.find(p=>p.id===18).o.visible")
            page.click("#ink")
        check_panel(page)
    page.locator("#angle").press("End")
    assert page.locator("#stretch").inner_text() == "48.4%"
    page.get_by_role("button", name="Orange").click()
    page.click("summary")
    page.set_viewport_size({"width": 390 if width > 820 else 1128, "height": 610})
    check_panel(page)
    assert not errors, errors
    page.close()
    print(f"Passed {width}×{height} at {density}×", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN"),
            args=["--enable-unsafe-swiftshader"],
        )
        for case in [(1128, 610, 2), (821, 510, 1.5), (375, 830, 3), (1296, 835, 1)]:
            check(browser, *case)
        browser.close()
