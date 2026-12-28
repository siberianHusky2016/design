"""Assemble the B4 Study 03 bench PDF and verify the offline archives."""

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
OUT = SRC.parents[3] / "build" / "blockdiamond" / "rings"


def book():
    parser = MarkdownIt("commonmark").enable("table")
    text = (SRC / "README.md").read_text()

    def section(heading):
        s = text.split("## " + heading + "\n", 1)[1].split("\n## ", 1)[0]
        return parser.render(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s))

    pages = []

    def page(tag, title, content):
        pages.append(
            f"<section><header><span>BLOCKDIAMOND &nbsp; / &nbsp; 03 &nbsp; / &nbsp; BLUE .3</span><span>{tag}</span></header><h1>{title}</h1>{content}<footer><span>Unprinted souvenir. Never for climbing, protection or load support.</span><b>B4 &nbsp; / &nbsp; O-RING RETURN</b></footer></section>"
        )

    page(
        "HARDWARE",
        "What moves with the trigger",
        section("How it works")
        + "<h2>One complete cam</h2>"
        + section("Before printing"),
    )
    page(
        "BAMBU A1 &nbsp; / &nbsp; PETG",
        "Start with the ring seats",
        section("A1 projects")
        + '<img class="plate" src="plates/first-layers.png" alt="First layers of six body projects">',
    )
    page(
        "HEAD &nbsp; / &nbsp; DRY FIT",
        "Build outward from the bridge",
        '<img class="wide" src="art/cutaway.jpg">' + section("Assemble the head"),
    )
    page(
        "CENTRAL LOOP",
        "Keep the spiral around the wire",
        '<img class="wide" src="art/sleeve.jpg">'
        + section("Wire the spiral and trigger")
        + '<p class="tip">The upper bend and the lower splice both face cap 11. Thread these parts onto the rail before installing the thumb loop. Check both passes for rubbing inside the sleeve.</p>',
    )
    page(
        "FOUR SHORT LEADS",
        "Crimp against the open stops",
        '<img class="wide" src="art/detail.jpg">' + section("Wire the lobes"),
    )
    page(
        "FINISH &nbsp; / &nbsp; TEST",
        "Check the pin and all four rings",
        section("Fit the thumb and check return")
        + "<h2>What the model checks</h2>"
        + section("What was checked"),
    )
    css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#19334c;font:15.6px/1.43 Arial,sans-serif;-webkit-print-color-adjust:exact}section{width:210mm;height:296.8mm;padding:13mm 14mm 17mm;position:relative;break-after:page}section:last-child{break-after:auto}h1{font-size:36px;letter-spacing:-1.3px;line-height:1.1;margin:23px 0 20px}h2{font-size:22px;letter-spacing:-.6px;margin:22px 0 8px}header,footer{display:flex;justify-content:space-between;gap:10px}header{font:700 12px monospace;color:#155397;letter-spacing:.9px;border-bottom:1px solid #94acc2;padding-bottom:12px}footer{position:absolute;left:14mm;right:14mm;bottom:10mm;font-size:12px;color:#465b70;padding-top:10px;border-top:1px solid #acbdc9}img{display:block;object-fit:contain;width:100%;margin-bottom:16px}.wide{height:315px}.plate{height:300px}p{margin:11px 0}ol{padding-left:23px}li{padding-left:5px;margin-bottom:8px}li::marker{color:#125496;font-weight:bold}table{width:100%;border-collapse:collapse;font-size:14px;margin:16px 0}th,td{border-bottom:1px solid #cfd9e3;text-align:left;padding:8px}th{background:#e8f0f9;color:#174a86}td:first-child{font-weight:bold}.tip{margin-top:18px;font-size:14px;background:#edf4fa;padding:14px 18px;border-radius:9px}section:nth-child(2),section:nth-child(3),section:nth-child(5){font-size:14.5px}section:nth-child(2) td{padding:6px}section:nth-child(3) img{height:263px}section:nth-child(4) img{height:268px}section:nth-child(4){font-size:14.4px}section:nth-child(4) li{margin-bottom:5px}section:nth-child(3) li,section:nth-child(5) li{margin-bottom:6px}"""
    doc = OUT / "bench.html"
    doc.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>BlockDiamond B4 Blue .3 · Study 03</title><style>'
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
            OUT / "art/mechanism.pdf",
            OUT / "qa/body.pdf",
            OUT / "plates/ring-seats.pdf",
            OUT / "alignment.pdf",
            OUT / "bench.pdf",
        ],
        check=True,
    )


def pack():
    def verify(path, digest):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, path

    project = OUT.parent / "spring"
    sleeve = json.loads((project / "checks.json").read_text())
    jobs = json.loads((OUT / "plates/verification.json").read_text())
    model = json.loads((OUT / "parts.json").read_text())
    assert not sleeve["slice"]["plate_warning"] and jobs["total"]["objects"] == 23
    for n, digest in sleeve["sha256"].items():
        verify(project / n, digest)
    for src, name in [
        ("B4 spring A1.3mf", "plates/B4-R07-protector-black.3mf"),
        ("B4 spring.stl", "stl/13_protector_x1.stl"),
        ("checks.json", "plates/protector-checks.json"),
    ]:
        shutil.copyfile(project / src, OUT / name)
    projects = ["plates/B4-R07-protector-black.3mf"]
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
        "parts.json",
        "checks.json",
        "plates/verification.json",
        "plates/protector-checks.json",
        "plates/ring-seats.pdf",
        "art/mechanism.pdf",
    ]
    for p in ["head-checks.json", "ring-motion.csv"]:
        shutil.copyfile(OUT / "qa/head" / p, OUT / p)
        complete.append(p)
    for p in ["stl/*.stl", "art/*.jpg"]:
        complete.extend(sorted(str(f.relative_to(OUT)) for f in OUT.glob(p)))
    assert sum(p.endswith(".stl") for p in complete) == 13
    for n, files in [("B4-03-A1.zip", short), ("B4-03-workshop.zip", complete)]:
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
