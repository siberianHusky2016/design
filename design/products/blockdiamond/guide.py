"""Build an offline bench guide and a portable print-only archive.

Run after rendering and checks. Requires markdown-it-py, Playwright with Chromium,
and Poppler pdfunite. The physical scale template is merged without resizing it.
"""

import hashlib
import json
import re
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parent
OUT = SRC.parents[2] / "build" / "blockdiamond"


def build():
    md = MarkdownIt("commonmark").enable("table")
    source = (SRC / "README.md").read_text()

    def part(start, stop):
        s = source.split(start, 1)[1].split(stop, 1)[0]
        s = s[s.index("\n") + 1 :]
        return md.render(re.sub(r"\[([^\]]+)\]\((?!https:)[^)]+\)", r"\1", s.strip()))

    sections = []

    def page(tag, title, html):
        sections.append(
            f"<section><header><span>BLOCKDIAMOND &nbsp; / &nbsp; B4</span><span>{tag}</span></header><h1>{title}</h1>{html}<footer><span>Unprinted souvenir · Never for climbing, protection or load support</span><b>BLUE .3 &nbsp; / &nbsp; DRAFT 01</b></footer></section>"
        )

    page(
        "DESIGN  /  01",
        "A sleeve that opens four lobes",
        """
    <div class="lead">The black spiral is the spring. Four cables close the head. A single blue collar transfers the spring force to a pin on each lobe.</div>
    <div class="grid"><img src="art/hero.jpg"><div>
    <img src="art/detail.jpg">
    <h2>Why blue?</h2><p>Blue is the first standard Z4 size with two axles. The green 0 in the reference photo uses one. This enlarged .3 souvenir keeps the two-axle silhouette and uses the available PETG colors.</p>
    <h2>What changed?</h2><p>The separate flat springs are gone. A sliding collar carries four fingers. Each finger pushes a pin on one lobe. The cables pass beside the coil. Their larger attachment radius gives the trigger more travel.</p>
    </div></div>
    <div class="numbers"><div><b>16.16 mm</b> Trigger travel</div><div><b>3.91 mm</b> Spring compression</div><div><b>46°</b> Lobe rotation</div></div>
    <p class="hint">First trial · Print the black sleeve alone. The estimate is 29 min and 3.09 g. Check that every turn stays separate before the full build. Keep a good sleeve for the assembly.</p>
    <p class="fine">All dimensions are CAD targets. The full set uses 24 printed parts, three identical screws, three hex nuts, four cables and eight new crimp tubes. No physical return or durability data are available.</p>""",
    )
    page(
        "PARTS  /  02",
        "Three identical screws",
        '<img class="full" src="art/exploded.jpg">'
        + part("## Hardware for one cam", "## Filament and plates"),
    )
    page(
        "PRINT  /  03",
        "Seven A1 projects",
        part("## Filament and plates", "## Build and check")
        + """<h2>How to read the plates</h2>
    <p><b>White bridge.</b> Keep the 6 mm brim. Inspect both horizontal axle holes. Two short bridges form the internal screw seat. Check that the center screw reaches the nut before fitting the spring.</p>
    <p><b>Black grip.</b> Only the trigger needs tree supports. Keep the thumb socket and nut pocket clear. Remove the supports after cooling. Check both sides of the curved wings.</p>
    <p><b>Blue collar and lobes.</b> Keep the collar on its own plate. Inspect each fingertip for bends or cracks. Sort the lobe pairs with their pins facing up.</p>
    <p><b>White bearings and black caps.</b> Keep the 0.10 mm layers after the first layer. Sort the short bushings, long bushings and spacers before removing them from the plate.</p>
    <p class="hint">The single-sleeve guide and the full-scale marking sheet follow the assembly pages. The timing includes one startup per plate. No G-code is included.</p>""",
    )
    page(
        "DRY FIT  /  04",
        "Test the return path",
        "<h2>1  ·  Check the spring</h2>"
        + part("### 1. Check the spring", "### 2. Check the head")
        + "<h2>2  ·  Check the head without tension</h2>"
        + part("### 2. Check the head", "### 3. Fit the upper"),
    )
    page(
        "ASSEMBLY  /  05",
        "Fit the four leads and sleeve",
        '<img class="detail" src="art/detail.jpg"><h2>3  ·  Upper loops and stem</h2>'
        + part("### 3. Fit the upper", "### 4. Set the lower")
        + '<p class="hint">Face the screw heads toward you, with the stem down. The two outer collar fingers sit left of center. They must land under both outer pins. The two inner fingers sit right of center.</p>',
    )
    page(
        "ASSEMBLY  /  06",
        "Set the trigger and test return",
        "<h2>4  ·  Lower loops</h2>"
        + part("### 4. Set the lower", "### 5. Test return")
        + "<h2>5  ·  Test return</h2>"
        + part("### 5. Test return", "## Design decisions")
        + '<p class="hint">Do not compensate for a jam with more preload. A high pin or stiff bearing can tilt the shared collar. Isolate the individual lobe before changing the spring.</p>',
    )
    page(
        "REFERENCE  /  07",
        "What carries over",
        part("## Design decisions from", "## Z4 color")
        + "<h2>Standard Z4 sizes</h2>"
        + part("## Z4 color reference", "## Verification"),
    )
    page(
        "CHECKS  /  08",
        "Limits of the motion check",
        '<img class="detail" src="art/markings.jpg">'
        + part("## Verification and limits", "## Rebuild")
        + '<h2>How to inspect the mechanism</h2><p>Open index.html in a WebGL browser. Choose Spring path for a cutaway or Axle stack for the spacer order. The spring and the active pin turn amber only in the cutaway.</p><p class="fine">Reference · <a href="https://blackdiamondequipment.com/products/camalot-z4">Black Diamond Camalot Z4</a> and <a href="https://patents.google.com/patent/US11083934B2/en">US11083934B2</a>. The commercial sleeve protects the trigger cables. The B4 prototype uses the sleeve as the return spring.</p>',
    )
    css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#1a2b3d;font:15.2px/1.43 Arial,sans-serif;-webkit-print-color-adjust:exact}section{width:210mm;height:296.84mm;position:relative;padding:13mm 14mm 16mm;break-after:page}section:last-child{break-after:auto}section:nth-child(4){font-size:14.4px}section:nth-child(4) li{margin-bottom:4px}section:nth-child(4) td{padding:6px 8px}header,footer,.numbers{display:flex;justify-content:space-between;align-items:center;gap:22px}header,footer{color:#28598b;font:700 12px/1.4 monospace;letter-spacing:1px;border-bottom:1px solid #98afc3;padding-bottom:12px}footer{position:absolute;left:14mm;right:14mm;bottom:10mm;border-top:1px solid #9aafc4;border-bottom:0;padding:9px 0 0;letter-spacing:0;font:12px Arial;color:#526678}h1{font-size:38px;line-height:1.06;margin:22px 0 17px;letter-spacing:-1.5px}h2{font-size:21px;margin:19px 0 6px;letter-spacing:-.65px}p{margin:10px 0}a{color:#185291}ol{padding-left:26px}li{padding-left:4px;margin-bottom:6px}li::marker{color:#22599c;font-weight:700}img{display:block;width:100%;object-fit:contain}img.full{height:366px}img.detail{height:282px;border-radius:6px}table{border-collapse:collapse;width:100%;margin:16px 0;font-size:14px}th,td{padding:8px 9px;border-bottom:1px solid #ced6df;text-align:left}th{background:#e9eff6;color:#1a416d}td:first-child{font-weight:600}.grid{display:grid;grid-template-columns: .84fr 1fr;gap:24px;align-items:center}.lead{font-size:19px;line-height:1.42;margin-bottom:20px}.numbers{border-block:1px solid #95aabd;padding:12px 0;margin:21px 0;color:#415568;font-size:13px}.numbers div{flex:1}.numbers b{display:block;font-size:26px;letter-spacing:-.9px;color:#194e8d}.hint{padding:13px 16px;background:#e9f0f8;border-radius:7px;font-size:14px;font-weight:600}.fine{font-size:13px;color:#4a6277}"""
    html = OUT / "bench.html"
    html.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>BlockDiamond B4 · Blue .3</title><style>'
        + css
        + "</style></head><body>"
        + "".join(sections)
        + "</body></html>"
    )
    work = OUT / "qa"
    work.mkdir(exist_ok=True)
    with sync_playwright() as w:
        browser = w.chromium.launch()
        page = browser.new_page(offline=True)
        page.goto(html.as_uri())
        page.emulate_media(media="print")
        assert page.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
        margins = page.evaluate(
            """Array.from(document.querySelectorAll('section'),s=>{let f=s.querySelector('footer');return Math.round(f.getBoundingClientRect().top-f.previousElementSibling.getBoundingClientRect().bottom)})"""
        )
        print("Footer gaps", margins, flush=True)
        assert min(margins) > 6
        page.pdf(
            path=work / "body.pdf", print_background=True, prefer_css_page_size=True
        )
        browser.close()
    subprocess.run(
        [
            "pdfunite",
            work / "body.pdf",
            OUT / "art/comparison.pdf",
            OUT / "spring/spring-guide.pdf",
            OUT / "alignment.pdf",
            OUT / "bench.pdf",
        ],
        check=True,
    )


def pack():
    reports = json.loads((OUT / "plates/verification.json").read_text())
    helix = json.loads((OUT / "spring/checks.json").read_text())
    inventory = json.loads((OUT / "parts.json").read_text())
    assert "slice" in helix and reports["total"]["objects"] == 23

    def check(f, h):
        assert hashlib.sha256(f.read_bytes()).hexdigest() == h, f

    files = [OUT / "bench.pdf", OUT / "alignment.pdf", OUT / "plates/first-layers.png"]
    for row in reports["jobs"]:
        f = OUT / "plates" / row["file"]
        check(f, row["sha256"])
        for item in row["objects"]:
            check(OUT / "stl" / item["stl"], item["source_sha256"])
            inventory[item["stl"]]["qty"] -= 1
        files.append(f)
    assert all(record["qty"] == 0 for record in inventory.values())
    for n, h in helix["sha256"].items():
        check(OUT / "spring" / n, h)
    files.append(OUT / "spring/B4 spring A1.3mf")
    assert len([x for x in files if x.suffix == ".3mf"]) == 7
    for path in files:
        if path.suffix == ".3mf":
            with ZipFile(path) as z:
                assert z.testzip() is None and not any(
                    p.endswith(".gcode") for p in z.namelist()
                )
    fuller = [
        *files,
        OUT / "index.html",
        OUT / "open.glb",
        OUT / "closed.glb",
        OUT / "checks.json",
        OUT / "parts.json",
        OUT / "travel.csv",
        OUT / "spring/checks.json",
        OUT / "spring/B4 spring.stl",
        OUT / "spring/spring-guide.pdf",
        OUT / "plates/verification.json",
        *sorted((OUT / "stl").glob("*.stl")),
        *sorted((OUT / "art").glob("*.jpg")),
    ]
    if (OUT / "motion.mp4").exists():
        fuller.append(OUT / "motion.mp4")
    for paths, name in [(files, "B4-Blue-A1.zip"), (fuller, "B4-Blue-workshop.zip")]:
        with ZipFile(OUT / name, "w", ZIP_DEFLATED, compresslevel=7) as z:
            for f in paths:
                z.write(f, f.relative_to(OUT))
        with ZipFile(OUT / name) as z:
            assert z.testzip() is None
        print(name, len(paths), (OUT / name).stat().st_size)


if __name__ == "__main__":
    build()
    pack()
