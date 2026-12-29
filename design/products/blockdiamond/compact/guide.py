"""Build the family guide and verify one complete inventory per screw option."""

import hashlib
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

SRC = Path(__file__).resolve().parent
ROOT = SRC.parents[3]
OUT = ROOT / "build/blockdiamond/compact"
KEYS = ("red", "orange", "blue")
J07 = "B4-J07-protector-black.3mf"
SLEEVE = "13_protector_x1.stl"


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def book():
    from markdown_it import MarkdownIt
    from playwright.sync_api import sync_playwright

    parser = MarkdownIt("commonmark").enable("table")
    source = (SRC / "README.md").read_text()

    def section(name):
        text = source.split("## " + name + "\n", 1)[1].split("\n## ", 1)[0]
        return parser.render(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text))

    pages = []

    def page(name, title, content):
        pages.append(f"""<section><header><b>BLOCKDIAMOND &nbsp; / &nbsp; B4 &nbsp; · &nbsp; STUDY 11</b><b>{name}</b></header>
        <h1>{title}</h1>{content}
        <footer><span>Unprinted souvenir. Never for climbing, protection or load support.</span><b>ASSEMBLY &nbsp; / &nbsp; {len(pages) + 1:02d}</b></footer></section>""")

    def img(name):
        return f'<img src="{name}" alt="">'

    page(
        "DIMENSIONS",
        "Two size ranges",
        img("art/ranges.jpg") + section("Two size ranges"),
    )
    page(
        "AXLES",
        "Choose one pair of bars",
        img("art/axles.jpg")
        + section("Choose the screws")
        + "<h2>Hardware and tools</h2>"
        + section("Hardware and tools"),
    )
    page(
        "BAMBU A1  /  0.4 MM",
        "Six projects for one cam",
        section("Print one cam") + img("art/heads.jpg"),
    )
    page(
        "DRY FIT",
        "Build outward from the bridge",
        img("stack.svg")
        + "<small>Blue .3 cut through both axles. Orange circles show the four rubber rings in section.</small>"
        + section("Dry-fit the head"),
    )
    page(
        "STEM",
        "Pin the guide and test the cuffs",
        section("Install the guide and spiral"),
    )
    page("CABLES", "Set the length at the open stops", section("Thread the cables"))
    page(
        "BENCH TEST",
        "Check all four lobes",
        img("art/motion.jpg")
        + section("Check the return")
        + "<h2>Checks and limits</h2>"
        + section("Checks and limits"),
    )
    css = """@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;color:#163047;font:15.8px/1.45 Arial,sans-serif;-webkit-print-color-adjust:exact}section{width:210mm;height:296.8mm;padding:13mm 14mm 17mm;position:relative;break-after:page}section:last-child{break-after:auto}h1{font-size:35px;letter-spacing:-1.3px;line-height:1.15;margin:21px 0 18px}h2{font-size:22px;letter-spacing:-.4px;margin:18px 0 8px}header,footer{display:flex;justify-content:space-between;gap:10px}header{font:700 12px monospace;color:#155397;letter-spacing:.9px;border-bottom:1px solid #94acc2;padding-bottom:12px}footer{position:absolute;left:14mm;right:14mm;bottom:10mm;font-size:12px;color:#465b70;padding-top:10px;border-top:1px solid #acbdc9}img{display:block;object-fit:contain;width:100%;margin:16px 0;height:310px}p{margin:12px 0}ol{padding-left:23px}li{padding-left:5px;margin-bottom:9px}li::marker{color:#125496;font-weight:bold}table{width:100%;border-collapse:collapse;font-size:14.2px;margin:15px 0}th,td{border-bottom:1px solid #cfd9e3;text-align:left;padding:7px}th{background:#e8f0f9;color:#174a86}td:first-child{font-weight:bold}small{display:block;text-align:center;color:#536879}section:nth-child(1) img{height:388px}section:nth-child(2) img{height:280px}section:nth-child(3) img{height:240px}section:nth-child(4) img{height:375px;margin:0 0 8px}section:nth-child(4),section:nth-child(7){font-size:14.5px}section:nth-child(4) td,section:nth-child(4) th{padding:5px 7px}section:nth-child(7) img{height:303px}"""
    doc = OUT / "bench.html"
    doc.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>BlockDiamond B4 · Study 11</title><style>'
        + css
        + "</style></head><body>"
        + "".join(pages)
        + "</body></html>"
    )
    with TemporaryDirectory(dir=OUT) as tmp:
        draft = Path(tmp) / "body.pdf"
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            page = b.new_page(offline=True)
            page.goto(doc.as_uri())
            page.emulate_media(media="print")
            assert page.evaluate(
                "Array.from(document.images).every(i=>i.naturalWidth>0)"
            )
            gaps = page.evaluate(
                "Array.from(document.querySelectorAll('footer'),f=>Math.round(f.getBoundingClientRect().top-f.previousElementSibling.getBoundingClientRect().bottom))"
            )
            print("Footer gaps", gaps)
            assert min(gaps) > 12
            page.pdf(path=draft, prefer_css_page_size=True, print_background=True)
            b.close()
        subprocess.run(
            [
                "pdfunite",
                OUT / "art/study.pdf",
                draft,
                OUT / "art/gauges.pdf",
                *(OUT / k / "alignment.pdf" for k in KEYS),
                OUT / "bench.pdf",
            ],
            check=True,
        )


def stage():
    plates = OUT / "plates"
    manifest = read(plates / "verification.json")
    checks = read(OUT / "checks.json")
    jobs = manifest["jobs"]
    assert len(jobs) == 10 and all(not j["warnings"] for j in jobs)
    prior = OUT.parent / "fit/cover"
    sleeve = read(prior / "checks.json")
    assert not sleeve["slice"]["plate_warning"]
    for f in (SLEEVE, J07):
        assert digest(prior / f) == sleeve["sha256"][f]
    shutil.copyfile(prior / J07, plates / "common" / J07)
    for j in jobs:
        assert digest(plates / j["file"]) == j["sha256"]
        for obj in j["objects"]:
            assert (
                digest(OUT / obj["source"] / "stl" / obj["stl"]) == obj["source_sha256"]
            )
    for path in plates.glob("*/*.3mf"):
        with ZipFile(path) as z:
            assert z.testzip() is None and not any(
                f.endswith(".gcode") for f in z.namelist()
            )
    kit = {}
    for k in KEYS:
        d = OUT / k
        shutil.copyfile(prior / SLEEVE, d / "stl" / SLEEVE)
        regular = read(d / "parts.json")
        regular[SLEEVE] = {
            "color": "black",
            "qty": 1,
            "free_length_mm": sleeve["free_mm"],
            "pulled_mm": checks["sizes"][k]["sleeve_at_full_pull_mm"],
        }
        (d / "inventory.json").write_text(json.dumps(regular, indent=2) + "\n")
        kit[k] = {}
        for long in (False, True):
            chosen = [
                j
                for j in jobs
                if j["file"].split("/")[0] in ("common", k, "alternate")
                and (
                    "-K06-" not in j["file"]
                    or j["file"].startswith("alternate/") == long
                )
            ]
            assert len(chosen) == 5
            counts = Counter({SLEEVE: 1})
            for j in chosen:
                for obj in j["objects"]:
                    f = obj["stl"]
                    folder = OUT / "alternate" if long and f[:2] in ("11", "12") else d
                    assert digest(folder / "stl" / f) == obj["source_sha256"]
                    assert regular[f]["color"] == j["color"]
                    counts[f] += 1
            assert (
                counts == Counter({f: o["qty"] for f, o in regular.items()})
                and counts.total() == 25
            )
            kit[k]["2in" if long else "1.5in"] = {
                "projects": [j["file"] for j in chosen] + ["common/" + J07],
                "pieces": counts.total(),
                "seconds": round(
                    sum(j["seconds"] for j in chosen)
                    + sleeve["slice"]["estimate_seconds"]
                ),
                "grams": round(
                    sum(j["grams"] for j in chosen) + sleeve["slice"]["estimate_g"], 3
                ),
            }
    (OUT / "kit.json").write_text(
        json.dumps(
            {
                "kits": kit,
                "sleeve_hashes": sleeve["sha256"],
                "sleeve_slice": sleeve["slice"],
            },
            indent=2,
        )
        + "\n"
    )
    ranges = read(OUT / "art/ranges.json")["sources"]
    for f in (OUT / "art").glob("*.json"):
        for s in read(f).get("sources", []):
            assert digest(ROOT / s["file"]) == s["sha256"], (f, s["file"])
    assert len(ranges) == 6
    for field in ["head_width_mm", "lobe_span_mm", "body_length_mm"]:
        limit = min(x[field] for x in ranges[3:])
        assert max(x[field] for x in ranges[:3]) < limit
        if field == "head_width_mm":
            assert checks["long"]["width_mm"] < limit
    for s in ranges[:3]:
        assert (
            abs(s["lobe_span_mm"] - checks["sizes"][s["size"]]["open_lobes_mm"]) < 0.01
        )


def archive(name, files):
    assert len(files) == len(set(files))
    with ZipFile(OUT / name, "w", ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(files):
            z.write(OUT / f, f)
    with ZipFile(OUT / name) as z:
        assert z.testzip() is None and all(
            z.read(f) == (OUT / f).read_bytes() for f in files
        )
    print(name, len(files))


def pack(workshop):
    def paths(pat):
        return sorted(f.relative_to(OUT).as_posix() for f in OUT.glob(pat))

    shared = (
        ["bench.pdf", "art/gauges.pdf", "art/study.pdf", "stack.svg", "kit.json"]
        + paths("plates/common/*.3mf")
        + paths("plates/alternate/*.3mf")
    )
    family = shared.copy()
    for k in KEYS:
        extra = [k + "/alignment.pdf", k + "/wire-marks.json"] + paths(
            f"plates/{k}/*.3mf"
        )
        assert len(extra) == 4
        archive(f"B4-{k}-A1.zip", shared + extra)
        family += extra
    assert sum(f.endswith(".3mf") for f in family) == 11
    archive("B4-family-A1.zip", family)
    if workshop:
        files = family + [
            "bench.html",
            "index.html",
            "motion.mp4",
            "checks.json",
            "plates/verification.json",
            "alternate/parts.json",
        ]
        for pattern in (
            "*/stl/*.stl",
            "*/inventory.json",
            "*/*.glb",
            "art/*.json",
            "art/*.jpg",
            "art/*.png",
        ):
            files += paths(pattern)
        assert sum(f.endswith(".stl") for f in files) == 41
        assert sum(f.endswith(".glb") for f in files) == 9
        archive("B4-workshop.zip", files)


if __name__ == "__main__":
    import sys

    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode != "pack":
        stage()
        book()
    pack(mode != "print")
