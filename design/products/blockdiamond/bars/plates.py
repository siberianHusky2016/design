"""Generate the black two-bar replacement and full-build pin/bar projects.

Run python -m design.products.blockdiamond.bars.plates --slice-env "$BAMBU_ENV".
All Studio work occurs in disposable directories and never contacts a printer.
"""

import argparse
import json
import tempfile
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import numpy as np
import shapely as sh
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure

from design.components.hardware import screw
from design.components.printing.profiles import a1_petg

from .. import model as m
from .. import plates as base
from ..extend import plates as checked
from ..isosceles import plates as prior
from ..rings import head
from ..rings import plates as legacy

DEFAULT = base.DEFAULT / "bars"
KIT = replace(prior.PLATES[1], name="H06-bars")
UPDATE = base.Plate("H00-bars", "black", ((11, 12),), layer=0.10)
SEAT = m.HEAD_SEAT - head.CAP


def nut_shape(x, y, af):
    """Same 30° orientation as the captive nut pocket, centered at the bore."""
    angle = np.deg2rad(np.arange(30, 390, 60))
    return sh.Polygon(np.c_[np.cos(angle), np.sin(angle)] * (af / np.sqrt(3)) + [x, y])


def hardware_checks(job, p):
    """Use all bead widths above each land, including arcs approximated as chords."""
    checks = job["checks"]
    assert not p.support.any()
    bore = []
    heads = []
    nuts = []
    depths = []
    land_heights = []
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        if n == 4:
            continue
        assert n in (11, 12)
        cx, cy = obj["center"]
        for side in m.SIDES:
            x = cx + side * m.HALF
            y = cy
            dist = p.distances(x, y)
            bore.append(float(2 * dist.min()))
            floor = p.z[p.model & (dist < 3.2)].max()
            assert abs(floor - SEAT) < 0.011, (floor, SEAT)
            land_heights.append(round(float(floor), 4))
            above = p.model & (p.z > floor + 0.001)
            depth = obj["toolpath_height_mm"] - floor
            depths.append(round(float(depth), 4))
            # Confirm a complete annular seating ledge under each fastener.
            angles = np.deg2rad(np.arange(0, 360, 3))
            pts = np.c_[np.cos(angles), np.sin(angles)] * 2.80 + [x, y]
            seat = p.q[p.layer(floor) & (dist < 3.3)]
            lines = sh.linestrings(seat[:, :4].reshape(-1, 2, 2))
            gaps = sh.distance(sh.points(pts)[:, None], lines) - seat[:, 4] / 2
            assert np.max(np.min(gaps, axis=1)) < 0.10
            if n == 11:
                heads.append(float(2 * dist[above].min()))
                assert depth > screw.HEAD_HEIGHT
            else:
                assert depth > screw.NUT_H
                # A round gauge alone misses extrusion at hex corners.
                nearby = above & (dist < 5.2)
                low, high = screw.NUT_AF, 9.0
                assert p.clearance(nut_shape(x, y, low), nearby) > 0
                assert p.clearance(nut_shape(x, y, high), nearby) < 0
                for _ in range(18):
                    af = (low + high) / 2
                    if p.clearance(nut_shape(x, y, af), nearby) > 0:
                        low = af
                    else:
                        high = af
                nuts.append(float(low))
    assert len(bore) == 4 and min(bore) > screw.THREAD
    assert len(heads) == len(nuts) == 2 and min(heads) > screw.HEAD_DIAMETER
    checks.update(
        through_clear_diameters_mm=np.round(bore, 4).tolist(),
        screw_head_clear_diameters_mm=np.round(heads, 4).tolist(),
        nut_clear_across_flats_mm=np.round(nuts, 4).tolist(),
        seat_floor_height_mm=land_heights,
        pocket_depths_mm=depths,
        minimum_screw_head_radial_gap_mm=round(
            (min(heads) - screw.HEAD_DIAMETER) / 2, 4
        ),
        minimum_nut_flat_gap_mm=round((min(nuts) - screw.NUT_AF) / 2, 4),
        model_scope="Projected extrusion widths. No shrinkage, wear or physical fit test. The outer rings are intentionally exposed.",
    )


def preview(out, job, first):
    fig = Figure(figsize=(10.4, 5.3), facecolor=prior.PAPER)
    title = (
        "H06    Two bars and two pins"
        if len(job["objects"]) == 4
        else "H00    Two replacement bars"
    )
    fig.text(0.04, 0.895, title, size=19, color=prior.NAVY, weight="bold")
    fig.text(
        0.04,
        0.815,
        f"Black PETG     /     {job['seconds'] / 60:.0f} min     /     {job['grams']:.2f} g     /     {job['layer_mm']:.2f} mm layers     /     "
        + ("Tan marks the outer brim" if job["brim_mm"] else "No brim or supports"),
        size=11,
        color=prior.SLATE,
    )
    ax = fig.add_axes([0.04, 0.255, 0.92, 0.49])
    ax.set_aspect("equal")
    ax.set_axis_off()
    lines = np.array([[a, b] for _, _, a, b in first])
    lo = lines.min(axis=(0, 1)) - 1
    hi = lines.max(axis=(0, 1)) + 1
    ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]))
    scale = 72 * min(
        ax.get_position().width * fig.get_figwidth() / (hi[0] - lo[0]),
        ax.get_position().height * fig.get_figheight() / (hi[1] - lo[1]),
    )
    ax.add_collection(
        LineCollection(
            lines,
            colors=["#b88f4d" if k == "Brim" else prior.BLACK for k, *_ in first],
            linewidths=[w * scale for _, w, *_ in first],
            capstyle="round",
        )
    )
    for obj in job["objects"]:
        n = int(obj["stl"][:2])
        x, y = obj["center"]
        if n == 4:
            ax.text(
                x,
                y - 7.3,
                "04",
                size=10,
                ha="center",
                va="top",
                color=prior.NAVY,
                weight="bold",
            )
        else:
            ax.text(
                x,
                y - 11.8 if job["brim_mm"] else lo[1] - 1.5,
                "11   Screw side" if n == 11 else "12   Nut side",
                size=11,
                ha="center",
                va="top",
                color=prior.NAVY,
                weight="bold",
            )
    note = "Fit the round recesses over the screw heads and the hexagonal recesses over the nuts."
    fig.text(0.04, 0.105, note, size=11, color=prior.NAVY, weight="bold")
    fig.text(
        0.04,
        0.045,
        "First-layer paths from an offline slice. Check the exposed outer O-rings by hand. Souvenir only.",
        size=10.5,
        color=prior.SLATE,
    )
    fig.savefig(out / "first-layers.png", dpi=155)


def generate(root, env, plate, folder, parts):
    out = root / folder
    out.mkdir(exist_ok=True, parents=True)
    job = base.generate(plate, parts, out)
    numbers = [int(o["stl"][:2]) for o in job["objects"]]
    assert numbers == ([4, 4, 11, 12] if folder == "plates" else [11, 12])
    report = {
        "slicer": "Bambu Studio " + a1_petg()["version"],
        "machine": "Bambu A1 / 0.4 mm / textured PEI / PETG Basic",
        "mode": "Project checks only",
        "jobs": [job],
        "total": {"projects": 1, "objects": len(numbers)},
    }
    if env:
        with tempfile.TemporaryDirectory(dir=out, prefix=".trial-") as tmp:
            d = Path(tmp)
            base.invoke(out / job["file"], d, env)
            first = checked.inspect(job, d, root)
            hardware_checks(job, legacy.Paths(list(base.paths(d / "plate_1.gcode"))))
        preview(out, job, first)
        report["mode"] = "Offline trial slice"
        report["total"].update(seconds=job["seconds"], grams=job["grams"])
    assert sha256((out / job["file"]).read_bytes()).hexdigest() == job["sha256"]
    for obj in job["objects"]:
        assert (
            sha256((root / "stl" / obj["stl"]).read_bytes()).hexdigest()
            == obj["source_sha256"]
        )
    (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(job["file"], report["total"], job.get("checks"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument(
        "--slice-env", type=Path, help="Shell file for offline Bambu Studio."
    )
    args = parser.parse_args()
    root = args.root.resolve()
    env = args.slice_env.resolve(strict=True) if args.slice_env else None
    parts = prior.inventory(root)
    for n, h in [(11, 5.1), (12, 6.15)]:
        assert np.allclose(parts[n][2].extents, [25.0, 11.8, h])
    for plate, folder in [(UPDATE, "upgrade"), (KIT, "plates")]:
        generate(root, env, plate, folder, parts)


if __name__ == "__main__":
    main()
