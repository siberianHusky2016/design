"""Assemble the B4 Study 07 bench PDF and verify the offline archives."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SRC = Path(__file__).resolve().parent
OUT = SRC.parents[3] / "build" / "blockdiamond" / "isosceles"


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
            f"<section><header><span>BLOCKDIAMOND &nbsp; / &nbsp; 07 &nbsp; / &nbsp; BLUE .3</span><span>{tag}</span></header><h1>{title}</h1>{content}<footer><span>Unprinted souvenir. Never for climbing, protection or load support.</span><b>B4 &nbsp; / &nbsp; CENTERED GUARDS</b></footer></section>"
        )

    page(
        "GEOMETRY",
        "The two guards share one outline",
        section("The centered guards")
        + '<img class="wide" src="art/clearance.png" alt="Side and front views show the gap">',
    )
    page(
        "MARKINGS",
        "The reverse of the thumb rest",
        '<img class="wide" src="art/marks.png" alt="Size face and rear split diamond">'
        + section("Marking reference")
        + '<img class="plate" src="art/guide.png" alt="Optional paint on the rear guide pin">',
    )
    page(
        "THREE CHANGED PARTS",
        "Update an existing set",
        section("Update a Study 06 set")
        + '<img class="wide" src="upgrade/first-layers.png" alt="G00, the three-part update only">',
    )
    page(
        "A1  /  PETG",
        "Seven projects for one complete cam",
        section("A1 projects")
        + '<img class="wide" src="plates/first-layers.png" alt="G02 and G06">',
    )
    page(
        "GUIDE  /  TRIAL FIT",
        "Check the fit before you bond",
        section("Hardware") + "<h2>Guide and spiral</h2>" + section("Fit the guide"),
    )
    page(
        "HEAD  /  DRY FIT",
        "Build outward from the bridge",
        '<img class="wide" src="art/caps.png" alt="Caps from the screw side">'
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
        section("Fit the thumb and check return")
        + "<h2>What the model checks</h2>"
        + section("What was checked"),
    )
    css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#19334c;font:15.6px/1.43 Arial,sans-serif;-webkit-print-color-adjust:exact}section{width:210mm;height:296.8mm;padding:13mm 14mm 17mm;position:relative;break-after:page}section:last-child{break-after:auto}h1{font-size:36px;letter-spacing:-1.3px;line-height:1.1;margin:23px 0 20px}h2{font-size:22px;letter-spacing:-.6px;margin:22px 0 8px}header,footer{display:flex;justify-content:space-between;gap:10px}header{font:700 12px monospace;color:#155397;letter-spacing:.9px;border-bottom:1px solid #94acc2;padding-bottom:12px}footer{position:absolute;left:14mm;right:14mm;bottom:10mm;font-size:12px;color:#465b70;padding-top:10px;border-top:1px solid #acbdc9}img{display:block;object-fit:contain;width:100%;margin-bottom:16px}.wide{height:315px}.plate{height:300px}p{margin:11px 0}ol{padding-left:23px}li{padding-left:5px;margin-bottom:8px}li::marker{color:#125496;font-weight:bold}table{width:100%;border-collapse:collapse;font-size:14px;margin:16px 0}th,td{border-bottom:1px solid #cfd9e3;text-align:left;padding:8px}th{background:#e8f0f9;color:#174a86}td:first-child{font-weight:bold}.tip{margin-top:18px;font-size:14px;background:#edf4fa;padding:14px 18px;border-radius:9px}section{font-size:14.8px}section:nth-child(1) img{height:300px}section:nth-child(2) img{height:235px}section:nth-child(2) .plate{height:215px;margin-top:30px}section:nth-child(4) img{height:245px}section:nth-child(5),section:nth-child(6),section:nth-child(7){font-size:14.2px}section:nth-child(6) img{height:226px}section:nth-child(7) img{height:180px}li{margin-bottom:5px}td,th{padding:6px}a{color:#14578b}"""
    doc = OUT / "bench.html"
    doc.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>BlockDiamond B4 Blue .3 · Study 07</title><style>'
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
            OUT / "art/geometry.pdf",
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


def stage():
    """Keep a new build self-contained and retain the hashes of Study 06 projects."""
    from io import BytesIO

    from matplotlib.backends.backend_pdf import PdfPages

    from ..sculpt import alignment

    prior = OUT.parent / "sculpt"
    with PdfPages(
        OUT / "alignment.pdf",
        metadata={
            "Title": "B4 Study 07 · Cable gauges",
            "CreationDate": None,
            "ModDate": None,
        },
    ) as pdf:
        for draw in [alignment.open_sheet, alignment.wire_sheet]:
            p = draw()
            p.ax.texts[0].set_text("BLOCKDIAMOND    /    B4    /    STUDY 07")
            p.finish(pdf, BytesIO())
    for group in ("cover", "stl", "plates"):
        (OUT / group).mkdir(exist_ok=True)
    for name in (
        "cover/cover-guide.pdf",
        "cover/checks.json",
        "plates/ring-seats.pdf",
        "plates/cable-sections.pdf",
        "stl/13_protector_x1.stl",
        "plates/B4-F07-protector-black.3mf",
    ):
        shutil.copyfile(prior / name, OUT / name)
    jobs = json.loads((OUT / "plates/verification.json").read_text())["jobs"]
    for job in json.loads((prior / "plates/verification.json").read_text())["jobs"]:
        name = job["file"]
        if name[4:6] not in ("02", "06"):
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
    assert sorted(p["stl"][:2] for p in extra[0]["objects"]) == ["02", "11", "12"]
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
    shared = ["bench.pdf", "alignment.pdf", "art/study.pdf"]

    def paths(pattern):
        return [str(f.relative_to(OUT)) for f in sorted(OUT.glob(pattern))]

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
        "ring-motion.csv",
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
    assert sum(f.endswith(".stl") for f in workshop) == 13
    for name, files in [
        ("B4-07-A1.zip", full),
        ("B4-07-update.zip", update),
        ("B4-07-workshop.zip", workshop),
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
