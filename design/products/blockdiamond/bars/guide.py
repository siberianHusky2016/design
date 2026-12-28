"""Assemble the B4 Study 08 bench PDF and verify the offline archives."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SRC = Path(__file__).resolve().parent
OUT = SRC.parents[3] / "build" / "blockdiamond" / "bars"


def book():
    from markdown_it import MarkdownIt
    from playwright.sync_api import sync_playwright

    (OUT / "qa").mkdir(exist_ok=True, parents=True)
    parser = MarkdownIt("commonmark").enable("table")
    text = (SRC / "README.md").read_text()

    def section(heading):
        s = text.split("## " + heading + "\n", 1)[1].split("\n## ", 1)[0]
        return parser.render(re.sub(r"\[([^\]]+)\]\((?!https://)[^)]+\)", r"\1", s))

    pages = []

    def page(tag, title, content):
        pages.append(
            f"<section><header><span>BLOCKDIAMOND &nbsp; / &nbsp; 08 &nbsp; / &nbsp; BLUE .3</span><span>{tag}</span></header><h1>{title}</h1>{content}<footer><span>Unprinted souvenir. Never for climbing, protection or load support.</span><b>B4 &nbsp; / &nbsp; AXLE BARS</b></footer></section>"
        )

    page(
        "AXLE BARS",
        "Two exposed outer O-rings",
        '<img class="wide" src="art/motion.png" alt="Open and pulled positions">'
        + section("Exposed returns")
        + "<h2>What was checked</h2>"
        + section("What was checked"),
    )
    page(
        "H00   /   REPLACEMENT ONLY",
        "Change the bars on an existing B4",
        '<img class="wide" src="art/ends.png" alt="Recesses from the screw and nut sides">'
        + section("Replace the two bars")
        + '<img class="plate" src="upgrade/first-layers.png" alt="First layer for two replacement bars">',
    )
    page(
        "COMPLETE KIT   /   A1",
        "Seven projects for one complete cam",
        section("A1 projects")
        + '<img class="wide" src="plates/first-layers.png" alt="H06 and both pins">',
    )
    page(
        "GUIDE   /   TRIAL FIT",
        "Check the fit before you bond",
        section("Hardware") + "<h2>Guide and spiral</h2>" + section("Fit the guide"),
    )
    page(
        "HEAD   /   DRY FIT",
        "Build outward from the bridge",
        '<img class="wide" src="art/ends.jpg" alt="Two sides of the finished head">'
        + section("Assemble the head"),
    )
    page(
        "FOUR CABLES",
        "Seat both crimps under the trigger",
        '<img class="wide" src="art/crimps.jpg" alt="Two crimp tubes beneath the trigger">'
        + section("Wire the lobes and trigger"),
    )
    page(
        "RETURN",
        "Check both pins and all four rings",
        '<img class="wide" src="art/hero.jpg" alt="Full B4 without shields">'
        + section("Fit the thumb and check return"),
    )
    css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#19334c;font:15.6px/1.43 Arial,sans-serif;-webkit-print-color-adjust:exact}section{width:210mm;height:296.8mm;padding:13mm 14mm 17mm;position:relative;break-after:page}section:last-child{break-after:auto}h1{font-size:36px;letter-spacing:-1.3px;line-height:1.1;margin:23px 0 20px}h2{font-size:22px;letter-spacing:-.6px;margin:22px 0 8px}header,footer{display:flex;justify-content:space-between;gap:10px}header{font:700 12px monospace;color:#155397;letter-spacing:.9px;border-bottom:1px solid #94acc2;padding-bottom:12px}footer{position:absolute;left:14mm;right:14mm;bottom:10mm;font-size:12px;color:#465b70;padding-top:10px;border-top:1px solid #acbdc9}img{display:block;object-fit:contain;width:100%;margin-bottom:16px}.wide{height:315px}.plate{height:300px}p{margin:11px 0}ol{padding-left:23px}li{padding-left:5px;margin-bottom:8px}li::marker{color:#125496;font-weight:bold}table{width:100%;border-collapse:collapse;font-size:14px;margin:16px 0}th,td{border-bottom:1px solid #cfd9e3;text-align:left;padding:8px}th{background:#e8f0f9;color:#174a86}td:first-child{font-weight:bold}.tip{margin-top:18px;font-size:14px;background:#edf4fa;padding:14px 18px;border-radius:9px}section{font-size:14.8px}section:nth-child(1) img{height:342px}section:nth-child(2) .wide{height:228px}section:nth-child(2) .plate{height:215px;margin-top:13px}section:nth-child(3) img{height:270px}section:nth-child(4),section:nth-child(5),section:nth-child(6){font-size:14.2px}section:nth-child(5) img{height:230px}section:nth-child(6) img{height:184px}section:nth-child(7) img{height:455px}li{margin-bottom:5px}td,th{padding:6px}a{color:#14578b}"""
    doc = OUT / "bench.html"
    doc.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>BlockDiamond B4 Blue .3 · Study 08</title><style>'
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
            OUT / "qa/body.pdf",
            OUT / "cover/cover-guide.pdf",
            OUT / "plates/cable-sections.pdf",
            OUT / "plates/ring-seats.pdf",
            OUT / "alignment.pdf",
            OUT / "bench.pdf",
        ],
        check=True,
    )


def stage():
    """Keep a new build self-contained and retain the hashes of Study 07 projects."""
    from io import BytesIO

    from matplotlib.backends.backend_pdf import PdfPages

    from ..sculpt import alignment

    prior = OUT.parent / "isosceles"
    with PdfPages(
        OUT / "alignment.pdf",
        metadata={
            "Title": "B4 Study 08 · Cable gauges",
            "CreationDate": None,
            "ModDate": None,
        },
    ) as pdf:
        for draw in [alignment.open_sheet, alignment.wire_sheet]:
            p = draw()
            p.ax.texts[0].set_text("BLOCKDIAMOND    /    B4    /    STUDY 08")
            p.finish(pdf, BytesIO())
    for group in ("cover", "stl", "plates"):
        (OUT / group).mkdir(exist_ok=True)
    for name in (
        "art/crimps.jpg",
        "cover/cover-guide.pdf",
        "cover/checks.json",
        "plates/ring-seats.pdf",
        "plates/cable-sections.pdf",
        "stl/13_protector_x1.stl",
        "plates/B4-F07-protector-black.3mf",
    ):
        shutil.copyfile(prior / name, OUT / name)
    jobs = json.loads((OUT / "plates/verification.json").read_text())["jobs"]
    for job in json.loads((prior / "kit.json").read_text())["body_jobs"]:
        name = job["file"]
        if name[4:6] != "06":
            shutil.copyfile(prior / "plates" / name, OUT / "plates" / name)
            jobs.append(job)
    assert len(jobs) == 6
    sleeve = json.loads((OUT / "cover/checks.json").read_text())
    for name, digest in sleeve["sha256"].items():
        path = OUT / ("stl" if name.endswith(".stl") else "plates") / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    assert not sleeve["slice"]["plate_warning"]
    jobs.sort(key=lambda j: j["file"][4:6])
    total_s = sum(j["seconds"] for j in jobs) + sleeve["slice"]["estimate_seconds"]
    total_g = sum(j["grams"] for j in jobs) + sleeve["slice"]["estimate_g"]
    (OUT / "kit.json").write_text(
        json.dumps(
            {
                "body_jobs": jobs,
                "sleeve": sleeve,
                "total_seconds": total_s,
                "total_grams": total_g,
            },
            indent=2,
        )
        + "\n"
    )
    print("Kit:", round(total_s), round(total_g, 3))
    inventory = json.loads((OUT / "parts.json").read_text())
    inventory["13_protector_x1.stl"] = {
        "color": "black",
        "qty": 1,
        "free_length_mm": sleeve["free_mm"],
        "extended_mm": sleeve["pulled_mm"],
    }
    (OUT / "inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
    from collections import Counter

    counts = Counter({"13_protector_x1.stl": 1})
    extra = json.loads((OUT / "upgrade/verification.json").read_text())["jobs"]
    assert sorted(p["stl"][:2] for p in extra[0]["objects"]) == ["11", "12"]
    for dirname, batch in [("plates", jobs), ("upgrade", extra)]:
        for job in batch:
            path = OUT / dirname / job["file"]
            assert (
                hashlib.sha256(path.read_bytes()).hexdigest() == job["sha256"]
                and not job["warnings"]
            )
            for obj in job["objects"]:
                f = obj["stl"]
                assert inventory[f]["color"] == job["color"]
                assert (
                    hashlib.sha256((OUT / "stl" / f).read_bytes()).hexdigest()
                    == obj["source_sha256"]
                )
                if dirname == "plates":
                    counts[f] += 1
    assert (
        counts == Counter({name: p["qty"] for name, p in inventory.items()})
        and counts.total() == 25
    )
    for path in OUT.glob("*/*.3mf"):
        with ZipFile(path) as z:
            assert z.testzip() is None and not any(
                n.endswith(".gcode") for n in z.namelist()
            )


def pack():
    for meta in (OUT / "art").glob("*.json"):
        for ref in json.loads(meta.read_text()).get("sources", []):
            assert (
                hashlib.sha256((OUT.parent / ref["file"]).read_bytes()).hexdigest()
                == ref["sha256"]
            )
    shared = ["bench.pdf", "alignment.pdf"]

    def paths(pattern):
        return [str(f.relative_to(OUT)) for f in sorted(OUT.glob(pattern))]

    # Keep the historical comparison separate. The active build contains
    # the two new bars and has no earlier guard geometry or old print jobs.
    full = shared + paths("plates/*.3mf")
    assert len(full) == len(shared) + 7
    update = shared + paths("upgrade/*.3mf") + ["upgrade/first-layers.png"]
    workshop = full + [
        "index.html",
        "motion.mp4",
        "open.glb",
        "closed.glb",
        "inventory.json",
        "checks.json",
        "kit.json",
        "plates/verification.json",
        "cover/checks.json",
        "cover/cover-guide.pdf",
    ]
    for g in (
        "stl/*.stl",
        "art/*.png",
        "art/*.jpg",
        "plates/*.pdf",
        "plates/*.png",
        "upgrade/*",
    ):
        workshop += paths(g)
    workshop.remove("art/caps.jpg")
    workshop.remove("art/caps.png")
    assert sum(f.endswith(".stl") for f in workshop) == 13
    for name, files in [
        ("B4-08-A1.zip", full),
        ("B4-08-update.zip", update),
        ("B4-08-workshop.zip", workshop),
    ]:
        assert len(set(files)) == len(files)
        with ZipFile(OUT / name, "w", ZIP_DEFLATED, compresslevel=6) as z:
            for f in files:
                z.write(OUT / f, f)
        with ZipFile(OUT / name) as z:
            assert z.testzip() is None and all(
                z.read(f) == (OUT / f).read_bytes() for f in files
            )
        print(name, len(files))


if __name__ == "__main__":
    import sys

    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "stage"):
        stage()
    if mode in ("all", "book"):
        book()
        pack()
