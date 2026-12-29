"""Check the offline viewer's real WebGL geometry, movement and high-DPI layout."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from ..rings.viewport import check_panel

OUT = Path(__file__).resolve().parents[4] / "build/blockdiamond/compact"


def check(browser, width, height, density):
    page = browser.new_page(
        viewport={"width": width, "height": height},
        device_scale_factor=density,
        offline=True,
        reduced_motion="reduce",
    )
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(20000)
    page.goto((OUT / "index.html").as_uri())
    page.wait_for_function("window.ready===true")
    check_panel(page)
    assert page.evaluate("""()=>models.every(m=>
      m.base.visible&&m.base.scale.equals(V(1,1,1))&&m.base.rotation.equals(models[0].base.rotation)
      &&m.tag.getBoundingClientRect().top>document.querySelector('nav').getBoundingClientRect().bottom
      &&m.tag.getBoundingClientRect().right<=stage.getBoundingClientRect().right
    )""")
    assert page.locator("#metrics tr td:nth-child(2)").all_inner_texts() == [
        "27.00 mm",
        "31.50 mm",
        "36.00 mm",
    ]
    for choice, measured in [("long", 54.35), ("short", 41.65)]:
        page.click("#" + choice)
        assert page.locator("#width").inner_text() == f"{measured:.2f} mm across caps"
        assert page.evaluate(
            """width=>models.every(({items})=>{
          const bars=items.filter(p=>p.id===11||p.id===12);
          const z=bars.map(({o})=>{o.geometry.computeBoundingBox();return o.geometry.boundingBox});
          return Math.abs(Math.max(...z.map(b=>b.max.z))-Math.min(...z.map(b=>b.min.z))-width)<.001
        })""",
            measured,
        )
    page.click("#cycle")
    assert page.locator("#metrics tr td:nth-child(3)").all_inner_texts() == [
        "8.78 mm",
        "10.39 mm",
        "12.30 mm",
    ]
    assert page.evaluate("""()=>models.every(({guard,data,items})=>{
        const y=guard.attributes.position.array.filter((_,n)=>n%3===1),d=data.frames[46];
        return Math.abs(Math.max(...y)+33.2)<.001&&Math.abs(Math.min(...y)+65.4+d.travel)<.001
          && items.filter(p=>p.kind==='fan').every(p=>Math.abs(p.o.rotation.z+p.sign*d.angle*Math.PI/180)<1e-6)
          && items.find(p=>p.name==='03_fairlead').o.position.y===0
          && items.find(p=>p.name==='04_guide_pin').o.position.y===0
          && items.filter(p=>p.kind==='trigger').every(p=>Math.abs(p.o.position.y+d.travel)<.001)
    })""")
    for idx in [0, 1, 2]:
        page.click(f'#sizes button[data-id="{idx}"]')
        assert page.evaluate("n=>models.every(m=>m.base.visible===(m.n===n))", idx)
    for name in ("sleeve", "pin", "cable", "ring", "head", "whole"):
        page.click("#" + name)
        assert page.locator("#" + name).get_attribute("aria-pressed") == "true"
        if name == "sleeve":
            page.click("#reveal")
            assert page.evaluate("!models[2].items.find(p=>p.kind==='helix').o.visible")
        if name == "pin":
            assert page.evaluate(
                "models[2].items.find(p=>p.name==='03_fairlead').o.material.transparent"
            )
        if name == "cable":
            before = page.evaluate("models[2].leads.map(l=>l.dot.position.y)")
            page.click("#cycle")
            after = page.evaluate("models[2].leads.map(l=>l.dot.position.y)")
            assert min(b - a for a, b in zip(before, after, strict=True)) > 8.0
            page.click("#anchors")
            assert page.evaluate("models[2].leads.every(l=>!l.dot.visible)")
        if name == "ring":
            page.click("#trace")
            page.click("#opposite")
            page.click("#reveal")
            assert page.evaluate("""()=>nut&&yaw===Math.PI&&models[2].items.every(p=>
             (p.kind!=='ring'||p.sign!==1||p.o.material.color.getHex()===0x26d4c7)&&
             (![11,12,14,15].includes(p.id)||!p.o.visible)
            )""")
        if name == "head":
            page.click("#reveal")
            page.click("#ink")
            assert page.evaluate(
                "yaw>0&&models[2].items.filter(p=>p.id===18).every(p=>!p.o.visible)"
            )
    page.click('#sizes button[data-id="-1"]')
    page.locator("#angle").press("End")
    assert page.locator("#metrics tr td:nth-child(2)").all_inner_texts() == [
        "21.66 mm",
        "24.39 mm",
        "27.39 mm",
    ]
    page.click("summary")
    page.set_viewport_size({"width": 390 if width > 820 else 1128, "height": 610})
    check_panel(page)
    assert not errors, errors
    page.close()
    print(f"Passed {width} × {height} at {density}×", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_BIN"),
            args=["--enable-unsafe-swiftshader"],
        )
        for case in [(1128, 610, 2), (821, 510, 1.5), (375, 830, 3), (1296, 835, 1)]:
            check(browser, *case)
        browser.close()
