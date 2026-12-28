"""Assemble the B4 Study 06 bench PDF and verify the offline archives."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parent
OUT = SRC.parents[3] / "build" / "blockdiamond" / "sculpt"


def book():
    (OUT / "qa").mkdir(exist_ok=True, parents=True)
    parser = MarkdownIt("commonmark").enable("table")
    text = (SRC / "README.md").read_text()

    def section(heading):
        s = text.split("## " + heading + "\n", 1)[1].split("\n## ", 1)[0]
        return parser.render(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s))

    pages = []

    def page(tag, title, content):
        pages.append(
            f"<section><header><span>BLOCKDIAMOND &nbsp; / &nbsp; 06 &nbsp; / &nbsp; BLUE .3</span><span>{tag}</span></header><h1>{title}</h1>{content}<footer><span>Unprinted souvenir. Never for climbing, protection or load support.</span><b>B4 &nbsp; / &nbsp; EXTENDING SPIRAL</b></footer></section>"
        )

    page(
        "HARDWARE",
        "A shorter guide and a longer spiral",
        section("How the trigger works")
        + "<h2>One complete cam</h2>"
        + section("Hardware"),
    )
    page(
        "BAMBU A1 &nbsp; / &nbsp; PETG",
        "Try the spiral first",
        section("A1 projects")
        + '<img class="plate" src="plates/first-layers.png" alt="First layers of six body projects">',
    )
    page(
        "GUIDE &nbsp; / &nbsp; DRY FIT",
        "Check the fit before you bond",
        '<img class="wide" src="art/reveal.jpg" alt="With and without the black spiral">'
        + section("Fit the guide"),
    )
    page(
        "HEAD &nbsp; / &nbsp; DRY FIT",
        "Build outward from the bridge",
        '<img class="wide" src="art/caps.png" alt="Cap comparison">'
        + section("Assemble the head"),
    )
    page(
        "FOUR CABLES",
        "Seat both crimps under the trigger",
        '<img class="wide" src="art/crimps.jpg" alt="Underside of the trigger">'
        + '<div class="caption">View from the thumb end. The drawing omits the rail to show the pockets.</div>'
        + section("Wire the lobes and trigger"),
    )
    page(
        "PIN &nbsp; / &nbsp; RETURN",
        "Check both pins and all four rings",
        '<img class="wide" src="art/path-motion.png" alt="Open and pulled cable paths">'
        + section("Fit the thumb and check return"),
    )
    page(
        "DESIGN &nbsp; / &nbsp; TEST LIMITS",
        "What the model checks",
        section("Shape and fit")
        + '<img class="wide" src="art/marks.png" alt="Three recessed marks">'
        + '<div class="caption">Optional white paint highlights the guide symbol, the size and the model name.</div>'
        + "<h2>Motion and clearances</h2>"
        + section("What was checked"),
    )
    css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#19334c;font:15.6px/1.43 Arial,sans-serif;-webkit-print-color-adjust:exact}section{width:210mm;height:296.8mm;padding:13mm 14mm 17mm;position:relative;break-after:page}section:last-child{break-after:auto}h1{font-size:36px;letter-spacing:-1.3px;line-height:1.1;margin:23px 0 20px}h2{font-size:22px;letter-spacing:-.6px;margin:22px 0 8px}header,footer{display:flex;justify-content:space-between;gap:10px}header{font:700 12px monospace;color:#155397;letter-spacing:.9px;border-bottom:1px solid #94acc2;padding-bottom:12px}footer{position:absolute;left:14mm;right:14mm;bottom:10mm;font-size:12px;color:#465b70;padding-top:10px;border-top:1px solid #acbdc9}img{display:block;object-fit:contain;width:100%;margin-bottom:16px}.wide{height:315px}.plate{height:300px}p{margin:11px 0}ol{padding-left:23px}li{padding-left:5px;margin-bottom:8px}li::marker{color:#125496;font-weight:bold}table{width:100%;border-collapse:collapse;font-size:14px;margin:16px 0}th,td{border-bottom:1px solid #cfd9e3;text-align:left;padding:8px}th{background:#e8f0f9;color:#174a86}td:first-child{font-weight:bold}.tip{margin-top:18px;font-size:14px;background:#edf4fa;padding:14px 18px;border-radius:9px}section:nth-child(2),section:nth-child(3),section:nth-child(5){font-size:14.5px}section:nth-child(2) td{padding:6px}section:nth-child(3) img{height:242px}section:nth-child(5) img{height:218px;margin-bottom:4px}section:nth-child(6) img{height:340px}section:nth-child(7) img{height:185px;margin-bottom:4px}.caption{font-size:13px;color:#48617c;text-align:center;margin-bottom:15px}section:nth-child(4) img{height:244px}section:nth-child(4){font-size:14.4px}section:nth-child(4) li{margin-bottom:5px}section:nth-child(3) li,section:nth-child(5) li{margin-bottom:5px}section:nth-child(5) td{padding:4px}section:nth-child(5){font-size:14px}"""
    doc = OUT / "bench.html"
    doc.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>BlockDiamond B4 Blue .3 · Study 06</title><style>'
        + css
        + "</style></head><body>"
        + "".join(pages)
        + "</body></html>"
    )
    with sync_playwright() as p:
        b = p.chromium.launch()
        q = b.new_page(offline=True)
        q.goto(doc.as_uri())
        q.emulate_media(media="print")
        assert q.evaluate("Array.from(document.images).every(i=>i.naturalWidth>0)")
        gaps = q.evaluate(
            "Array.from(document.querySelectorAll('footer'),f=>Math.round(f.getBoundingClientRect().top-f.previousElementSibling.getBoundingClientRect().bottom))"
        )
        print("Footer gaps", gaps)
        assert min(gaps) > 8
        q.pdf(
            path=OUT / "qa/body.pdf", prefer_css_page_size=True, print_background=True
        )
        b.close()
    subprocess.run(
        [
            "pdfunite",
            OUT / "art/study.pdf",
            OUT / "qa/body.pdf",
            OUT / "plates/guard-sections.pdf",
            OUT / "plates/badge.pdf",
            OUT / "cover/cover-guide.pdf",
            OUT / "plates/cable-sections.pdf",
            OUT / "plates/ring-seats.pdf",
            OUT / "alignment.pdf",
            OUT / "bench.pdf",
        ],
        check=True,
    )


def pack():
    def verify(path, digest):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, path

    project = OUT / "cover"
    sleeve = json.loads((project / "checks.json").read_text())
    jobs = json.loads((OUT / "plates/verification.json").read_text())
    model = json.loads((OUT / "parts.json").read_text())
    sweep = json.loads((OUT / "checks.json").read_text())
    assert (
        sweep["positions"] == 235
        and abs(sweep["cover_pulled_mm"] - sleeve["pulled_mm"]) < 0.0001
    )
    assert not sleeve["slice"]["plate_warning"] and jobs["total"]["objects"] == 24
    for n, digest in sleeve["sha256"].items():
        verify(project / n, digest)
    for src, name in [
        ("B4-F07-protector-black.3mf", "plates/B4-F07-protector-black.3mf"),
        ("13_protector_x1.stl", "stl/13_protector_x1.stl"),
        ("checks.json", "plates/protector-checks.json"),
    ]:
        shutil.copyfile(project / src, OUT / name)
    # The six body jobs read parts.json. Include a complete list for the
    # workshop instead, with the separately generated protector in the inventory.
    inventory = json.loads((OUT / "parts.json").read_text())
    assert inventory["03_fairlead_x1.stl"]["color"] == "blue"
    assert inventory["04_dowel_x2.stl"]["color"] == "black"
    inventory["13_protector_x1.stl"] = {
        "qty": 1,
        "color": "black",
        "project": "B4-F07-protector-black.3mf",
        "free_length_mm": sleeve["free_mm"],
        "installed_mm": sleeve["installed_mm"],
        "extended_mm": sleeve["pulled_mm"],
    }
    assert len(inventory) == 13 and sum(p["qty"] for p in inventory.values()) == 25
    (OUT / "inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
    projects = ["plates/B4-F07-protector-black.3mf"]
    for job in jobs["jobs"]:
        name = "plates/" + job["file"]
        verify(OUT / name, job["sha256"])
        projects.append(name)
        assert not job["warnings"]
        for obj in job["objects"]:
            verify(OUT / "stl" / obj["stl"], obj["source_sha256"])
            model[obj["stl"]]["qty"] -= 1
    assert all(v["qty"] == 0 for v in model.values()) and len(set(projects)) == 7
    for n in projects:
        with ZipFile(OUT / n) as z:
            assert z.testzip() is None and not any(
                f.endswith(".gcode") for f in z.namelist()
            )
    short = ["bench.pdf", "alignment.pdf", "plates/first-layers.png", *sorted(projects)]
    complete = short + [
        "index.html",
        "motion.mp4",
        "open.glb",
        "closed.glb",
        "inventory.json",
        "checks.json",
        "plates/verification.json",
        "plates/protector-checks.json",
        "plates/ring-seats.pdf",
        "art/study.pdf",
        "art/path-motion.png",
        "art/compare.png",
        "art/caps.png",
        "art/stem.png",
        "art/marks.png",
        "cover/ribs.png",
        "art/motion.png",
        "plates/guard-sections.pdf",
        "plates/badge.pdf",
        "plates/badge.png",
        "cover/cover-guide.pdf",
        "plates/cable-sections.pdf",
    ]
    for p in ["head-checks.json", "ring-motion.csv"]:
        complete.append(p)
    for p in ["stl/*.stl", "art/*.jpg"]:
        complete.extend(sorted(str(f.relative_to(OUT)) for f in OUT.glob(p)))
    for name in [
        "motion",
        "compare",
        "caps",
        "xray",
        "stem",
        "marks",
        "reveal",
        "detail",
        "hero",
        "crimps",
    ]:
        for ref in json.loads((OUT / "art" / f"{name}.json").read_text())["sources"]:
            verify(OUT.parent / ref["file"], ref["sha256"])
    assert sum(p.endswith(".stl") for p in complete) == 13
    for n, files in [("B4-06-A1.zip", short), ("B4-06-workshop.zip", complete)]:
        with ZipFile(OUT / n, "w", ZIP_DEFLATED, compresslevel=7) as z:
            for f in files:
                z.write(OUT / f, f)
        with ZipFile(OUT / n) as z:
            assert z.testzip() is None and len(z.namelist()) == len(set(files))
            assert all(z.read(f) == (OUT / f).read_bytes() for f in files)
        print(n, len(files), round((OUT / n).stat().st_size / 2**20, 2), "MiB")


if __name__ == "__main__":
    book()
    pack()
