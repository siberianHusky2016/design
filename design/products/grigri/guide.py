"""Illustrate the bench guide from the offline viewer with Playwright Chromium."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

from design.core.geometry import mesh_of

from .make import OUTPUT
from .model import guide_pin
from .viewer import geometry


def illustrate(page):
    page.goto((OUTPUT / "grigri.html").as_uri())
    page.wait_for_function("!!window.studio")
    tool = guide_pin()
    page.evaluate(
        """record => {
        const all = [...parts, makePart(record)];
        const normalPose=pose;
        let show=[], rubber=false, coil=false, assembled=false;
        const normalFit=fit;
        fit=(width,height)=>{
            normalFit(width,height);
            if(coil&&!view.release){
                const [x,y]=data.pivots.handle;
                group.position.set(-x,-y,-5);
                camera.left=-21;camera.right=21;camera.top=18.67;camera.bottom=-18.67;
                camera.updateProjectionMatrix();
            }
        };
        pose=()=>{
            normalPose();
            if(assembled||view.clip||view.mode==="reference"||view.release){all[all.length-1].model.visible=false;return;}
            for(const p of parts) {
                const mini=p.kind==="mini"||p.kind==="ring";
                p.model.visible=show.includes("mini") ? mini :
                    (!mini && !["clip","reference"].includes(p.kind) && show.includes(p.model.name.split(" ")[0]) && !p.cutaway);
            }
            band.visible=rubber;
        };
        parts.splice(0,parts.length,...all);
        window.fullAssembly=()=>{assembled=true;coil=false;};
        window.illustration=([numbers,yaw,tilt,zoom,loop,mode])=>{
            show=numbers.split(" "); rubber=loop;coil=mode==="spring";
            return studio.capture(540,480,{mode:"desk",yaw,tilt,zoom,
               inside:mode==="cut",cover:mode==="open"?84:0,rotor:mode==="open"?51:0,handle:mode==="open"?60:0});
        };
    }""",
        geometry(
            {
                "name": tool.name,
                "group": "fixed",
                "mesh": mesh_of(tool.body),
                "color": tool.color,
                "explode": [0, 0, 0],
            }
        ),
    )

    def capture(ids, yaw=21, tilt=24, zoom=1.11, rubber=False, mode=""):
        return page.evaluate("a=>illustration(a)", [ids, yaw, tilt, zoom, rubber, mode])

    images = {
        f"{i:02}": capture(
            f"{i:02}", -32 if i == 6 else 24, 55 if i in (3, 7, 9, 10) else 24
        )
        for i in range(1, 11)
    }
    images["loop"] = capture("01 10", 0, 0, 1.05, True, "cut")
    images["hub"] = capture("01 06 07 Cam", -9, 7, 1.17)
    images["rear"] = capture("01 02 03 04 05 Handle 06 07 Cam", 172, 10, 1.17)
    images["open"] = capture(
        "01 02 03 04 05 06 07 08 09 Handle Cover Cam", 10, 18, 1.16, True, "open"
    )
    images["mini"] = capture("mini", 24, 14, 1.18)
    images["coil"] = capture("02 03 05", 0, 0, 1.0, False, "spring")
    for key, handle, cam in [
        ("free", 100, 40),
        ("contact", 148, 40),
        ("stop", 174, 40),
        ("direct", 174, 0),
    ]:
        images[key] = page.evaluate(
            """([handle,cam])=>studio.capture(680,570,
          {mode:"desk",yaw:180,tilt:0,zoom:.98,release:true,inside:false,handle:100*handle/174,
           rotor:100*cam/40,cover:0,explode:0})""",
            [handle, cam],
        )
    page.evaluate("window.fullAssembly()")
    for key, mode, clip, yaw in [
        ("installed", "desk", True, 45),
        ("original", "reference", False, 0),
        ("desk", "desk", False, 0),
        ("small", "mini", False, 0),
    ]:
        images[key] = page.evaluate(
            """([mode,clip,yaw])=>studio.capture(550,760,
            {mode,clip,yaw,tilt:clip?-7:0,ring:false,zoom:1.18,release:false,inside:false,
            handle:0,rotor:0,cover:0,explode:0})""",
            [mode, clip, yaw],
        )
    return images


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_BIN"),
            args=[
                "--enable-unsafe-swiftshader",
                "--use-gl=angle",
                "--use-angle=swiftshader",
            ],
        )
        page = browser.new_page(offline=True)
        images = illustrate(page)
        html = Path(__file__).with_name("guide.html.in").read_text()
        for key, image in images.items():
            html = html.replace(f"@{key}@", image)
        page.set_content(html, wait_until="load")
        page.emulate_media(media="print")
        assert page.evaluate("""[...document.querySelectorAll('article')].every(
            el=>el.lastElementChild.getBoundingClientRect().bottom<=el.getBoundingClientRect().bottom-30)""")
        page.pdf(
            path=OUTPUT / "bench.pdf", print_background=True, prefer_css_page_size=True
        )
        browser.close()


if __name__ == "__main__":
    run()
