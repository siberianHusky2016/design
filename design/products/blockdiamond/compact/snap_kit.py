"""Package the screw-free Blue .3 variant without duplicate grip or head parts."""

import argparse
import json
import tempfile
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import trimesh as tm

from .. import plates as base
from ..direct import plates as direct
from . import cam, click, plates
from . import print_axle as snap


def read(path):
    return json.loads(path.read_text())


def trigger(env):
    # The standard K02 also includes the pinned loop. Keep the same trigger
    # orientation, profile and support-blocking paint in this one-part job.
    path = cam.OUT / "blue/stl/05_trigger_x1.stl"
    parts = {5: (path, {"color": "black"}, tm.load_mesh(path))}
    plan = replace(plates.heads("blue")[0], name="Snap-trigger-A1", rows=((5,),))
    job = direct.generate(plan, parts, snap.OUT)
    job.update(material="PETG", source="blue")
    with tempfile.TemporaryDirectory() as temp:
        d = Path(temp)
        result = base.invoke(snap.OUT / job["file"], d, env)
        plates.inspect(job, d, parts)
        job["changes"] = result["filament_change_times"]
    (snap.OUT / "checks/trigger.json").write_text(json.dumps(job, indent=2) + "\n")


def alignment_sheets():
    """Reuse the size-specific 1:1 gauges, identifying sides by lobe type."""
    from io import BytesIO
    from itertools import combinations

    from matplotlib.backends.backend_pdf import PdfPages

    from . import alignment

    labels = {
        "Screw heads   ·   Cap 11   ·   Two 06": "Side 06   ·   Two lobes 06",
        "Hex nuts   ·   Cap 12   ·   Two 07": "Side 07   ·   Two lobes 07",
        "Use two 06 lobes on the screw side and two 07": "Use two 06 lobes on side 06 and two 07",
        "lobes on the nut side. Flip the inner lobe over.": "lobes on side 07. Flip the inner lobe over.",
        "Use short caps with 1½ in screws or long caps with 2 in screws. Guide and thumb pins use part 04.": "Face the guide diamond toward you, head up. Side 06 is on your left. Both axle flats face the loop.",
        "Look from the thumb toward the head, screw side up. For each": "Look from the thumb toward the head, side 06 up. For each",
    }
    spec = cam.SIZES["blue"]
    with PdfPages(
        snap.OUT / "Blue-03-cables-A4.pdf",
        metadata={"CreationDate": None, "ModDate": None},
    ) as pdf:
        for draw in [alignment.open_sheet, alignment.wire_sheet]:
            p = draw(spec)
            for item in p.ax.texts:
                t = item.get_text()
                t = (
                    labels.get(t, t)
                    .replace("cap 11 or 12", "plate 25")
                    .replace("Cap 11", "Side 06")
                    .replace("Cap 12", "Side 07")
                    .replace("STUDY 11", "PRINTED AXLES")
                )
                item.set_text(t)
            p.fig.canvas.draw()
            for a, b in combinations(p.ax.texts, 2):
                assert not a.get_window_extent().overlaps(b.get_window_extent()), (
                    a.get_text(),
                    b.get_text(),
                )
            p.finish(pdf, BytesIO())


def pack():
    alignment_sheets()
    folder = cam.OUT / "plates"
    entries = read(folder / "verification.json")["jobs"]
    stock = [
        next(j for j in entries if code in j["file"])
        for code in ("K03-head-blue", "K05-bushings", "K01-frame")
    ]
    kit = read(cam.OUT / "kit.json")
    spiral = "B4-J07-protector-black.3mf"
    parts = [(folder, j) for j in stock] + [
        (snap.OUT, read(snap.OUT / "checks/slice.json")),
        (snap.OUT, read(snap.OUT / "checks/trigger.json")),
        (
            folder / "common",
            {
                "file": spiral,
                "sha256": kit["sleeve_hashes"][spiral],
                "seconds": kit["sleeve_slice"]["estimate_seconds"],
                "grams": kit["sleeve_slice"]["estimate_g"],
            },
        ),
        (click.OUT, read(click.OUT / "checks/loop.json")),
    ]
    dest = snap.OUT / "B4-Blue-03-Screwless-A1.zip"
    manifest = []
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as bundle:
        for i, (where, job) in enumerate(parts, 1):
            project = where / job["file"]
            assert sha256(project.read_bytes()).hexdigest() == job["sha256"], project
            with ZipFile(project) as z:
                assert z.testzip() is None
                settings = json.loads(z.read("Metadata/project_settings.config"))
                assert (
                    settings["filament_type"] == ["PETG"]
                    and settings["enable_prime_tower"] == "0"
                )
            name = f"{i:02} - {project.name}"
            bundle.write(project, name)
            manifest.append(
                {
                    "file": name,
                    "seconds": job["seconds"],
                    "grams": job["grams"],
                    "sha256": job["sha256"],
                }
            )
        bundle.write(snap.OUT / "Blue-03-snap.html", "1 - Axle assembly.html")
        bundle.write(click.OUT / "viewer/Blue-03-latch.html", "2 - Thumb loop.html")
        bundle.write(snap.OUT / "Blue-03-cables-A4.pdf", "Blue-03-cables-A4.pdf")
        bundle.write(Path(__file__).with_name("screwless.md"), "README.md")
        bundle.writestr("projects.json", json.dumps(manifest, indent=2))
    with ZipFile(dest) as z:
        assert z.testzip() is None
    print(
        dest,
        round(sum(r["seconds"] for r in manifest)),
        round(sum(r["grams"] for r in manifest), 2),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice-env", type=Path)
    args = ap.parse_args()
    if args.slice_env:
        trigger(args.slice_env.resolve())
    pack()
