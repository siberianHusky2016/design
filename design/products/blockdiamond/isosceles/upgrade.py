"""One black PETG A1 project for owners of a Study 06 cam.

Retain the existing pins, trigger, guide and spiral. Replace parts 02, 11 and 12.
Run python -m design.products.blockdiamond.isosceles.upgrade --slice-env "$BAMBU_ENV".
"""

import argparse
import json
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from design.components.hardware import screw
from design.components.printing.profiles import a1_petg

from .. import plates as base
from ..direct import plates as direct
from ..rings import plates as legacy
from ..sculpt import plates as previous
from . import plates

UPDATE = base.Plate("G00-update", "black", ((2, 11, 12),), layer=0.20, brim=4)


def inspect(job, d, parts, out):
    rows, first = direct.controls(job, d)
    paths = legacy.Paths(rows)
    checks = {}
    clear = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        mesh = parts[n][2]
        contact, bores = direct.profile_checks(paths, mesh, x, y)
        obj.update(bed_contacts_mm2=contact, vertical_bores_mm=bores)
        if n == 2:
            checks.update(direct.verify_thumb(paths, x, y, mesh, job["layer_mm"]))
            checks.update(plates.check_back(paths, x, y, mesh, out))
        else:
            assert n in (11, 12) and len(bores) == 2
            for _, _, nominal, through in bores:
                assert 3.8 < nominal < 4.3 and through > screw.THREAD, (
                    n,
                    nominal,
                    through,
                )
                clear.append(through)
    assert len(clear) == 4 and not np.any(paths.support)
    checks.update(screw_count=4, screw_clear_diameter_mm=min(clear))
    checks.update(plates.cap_coverage(job, paths, out, parts))
    # Compare with the two pins actually sliced for the earlier F06 plate.
    report = previous.DEFAULT / "plates/verification.json"
    jobs = json.loads(report.read_text())["jobs"]
    pins = next(j for j in jobs if j["file"] == "B4-F06-caps-black.3mf")
    dimensions = pins["checks"]["both_pin_shaft_cap_diameters_mm"]
    assert len(dimensions) == 2
    shaft, cap = np.max(dimensions, axis=0)
    pin_gap = checks["thumb_pin_clear_diameter_mm"] - shaft
    head_gap = checks["thumb_counterbore_clear_diameter_mm"] - cap
    assert min(pin_gap, head_gap) > 0
    checks.update(
        f06_project_sha256=pins["sha256"],
        f06_pin_dimensions_mm=dimensions,
        thumb_pin_diametral_margin_mm=round(float(pin_gap), 4),
        thumb_counterbore_diametral_margin_mm=round(float(head_gap), 4),
    )
    job["checks"] = checks
    return first


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=plates.DEFAULT)
    parser.add_argument(
        "--slice-env", type=Path, help="Offline Bambu Studio runtime shell setup"
    )
    args = parser.parse_args()
    root = args.root.resolve()
    out = root / "upgrade"
    out.mkdir(parents=True, exist_ok=True)
    parts = plates.inventory(root)
    job = base.generate(UPDATE, parts, out)
    assert [int(o["stl"][:2]) for o in job["objects"]] == [2, 11, 12]
    title = out / job["file"]
    total = {"projects": 1, "objects": 3}
    report = {
        "slicer": "Bambu Studio " + a1_petg()["version"],
        "machine": "Bambu A1 / 0.4 mm / textured PEI / PETG Basic",
        "mode": "Project checks only",
        "jobs": [job],
        "total": total,
    }
    if args.slice_env:
        with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as scratch:
            d = Path(scratch)
            base.invoke(title, d, args.slice_env.resolve(strict=True))
            first = inspect(job, d, parts, out)
        preview(out, job, first)
        report["mode"] = "Offline trial slice"
        total.update(seconds=job["seconds"], grams=job["grams"])
    with ZipFile(title) as z:
        assert z.testzip() is None and not any(
            n.lower().endswith(".gcode") for n in z.namelist()
        )
    assert sha256(title.read_bytes()).hexdigest() == job["sha256"]
    for obj in job["objects"]:
        assert (
            sha256((root / "stl" / obj["stl"]).read_bytes()).hexdigest()
            == obj["source_sha256"]
        )
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(job["file"], total, job.get("checks", {}), flush=True)


def preview(out, job, first):
    from matplotlib.collections import LineCollection
    from matplotlib.figure import Figure

    fig = Figure(figsize=(11.3, 6.9), facecolor=plates.PAPER)
    fig.text(
        0.04,
        0.913,
        "Study 06 to 07   /   Three replacement parts",
        size=19,
        weight="bold",
        color=plates.NAVY,
    )
    fig.text(
        0.04,
        0.846,
        f"G00   /   Black PETG     •     {job['grams']:.2f} g     •     {job['seconds'] / 60:.0f} min     •     0.20 mm layers     •     Tan marks the outer brim",
        size=11,
        color=plates.SLATE,
    )
    ax = fig.add_axes((0.04, 0.132, 0.92, 0.674))
    ax.set_aspect("equal")
    ax.set_axis_off()
    lines = np.array([[a, b] for _, _, a, b in first])
    lo = lines.min(axis=(0, 1)) - 1
    hi = lines.max(axis=(0, 1)) + 1
    ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]))
    scale = (
        min(
            ax.get_position().width * fig.get_figwidth() / (hi[0] - lo[0]),
            ax.get_position().height * fig.get_figheight() / (hi[1] - lo[1]),
        )
        * 72
    )
    ax.add_collection(
        LineCollection(
            lines,
            colors=["#c49f5b" if k == "Brim" else plates.BLACK for k, *_ in first],
            linewidths=[w * scale for _, w, *_ in first],
            capstyle="round",
        )
    )
    for obj, text in zip(
        job["objects"],
        ["02   Thumb rest", "11   Screw side", "12   Nut side"],
        strict=True,
    ):
        x, _ = obj["center"]
        ax.text(
            x,
            lo[1] - 2.5,
            text,
            ha="center",
            va="top",
            fontsize=10.8,
            color=plates.NAVY,
            weight="bold",
        )
    fig.text(
        0.04,
        0.03,
        "Keep the two black pins and all other parts from Study 06. This optional plate is for an existing cam only.",
        size=10.4,
        color=plates.SLATE,
    )
    fig.savefig(out / "first-layers.png", dpi=155)


if __name__ == "__main__":
    main()
