"""Generate and trial-slice black PETG A1 projects for the B4 click joint."""

import argparse
import json
import shutil
import tempfile
from itertools import product
from pathlib import Path

import numpy as np
import shapely as sh
import trimesh as tm

from .. import plates as base
from ..rings.plates import Paths
from . import click as c
from . import plates as compact

JOBS = {
    "key": base.Plate("Click-key-A1", "black", ((21,),), 0.1, 3, slow=True),
    "sample": base.Plate(
        "Click-fit-A1", "black", ((22, 20, 21, 23),), 0.1, 3, slow=True
    ),
    "loop": base.Plate("Click-Blue-03-A1", "black", ((2, 20, 21),), 0.1, 3, slow=True),
}


def inspect(rows, job, parts):
    """Check the tapered key profile and, when present, the spring and test rail."""

    def lines(n):
        (obj,) = [o for o in job["objects"] if int(o["stl"][:2]) == n]
        x, y = obj["center"]
        dx, dy = parts[n][2].extents[:2] / 2 + 0.5
        local = Paths(
            [r for r in rows if abs(r[3][0] - x) < dx and abs(r[3][1] - y) < dy]
        )
        beads = local.q[local.model].copy()
        beads[:, [0, 2]] -= x
        beads[:, [1, 3]] -= y
        return beads

    # The longest edge is on the bed. At the top of each layer the
    # housing is narrowest. Compare the full bead width at that station
    # against the original exterior in a central longitudinal section.
    wedge = lines(21)
    half = c.KEY_WIDTH / 2
    assert abs(wedge[:, 5].max() - c.KEY_WIDTH) < 0.001
    section = sh.Polygon(c.grip._boot().rotate((0, 90, 0)).slice(0).to_polygons()[0])
    min_inset = float("inf")
    min_after_play = float("inf")
    for height in np.unique(wedge[:, 5]):
        layer = wedge[wedge[:, 5] == height]
        end = (np.abs(layer[:, [1, 3]]).max(axis=1) + layer[:, 4] / 2).max()
        station = c.KEY_CENTER + half - height
        for shift in (0, half - c.KEY_SLOT_HALF):
            at = -station - shift
            cut = section.intersection(sh.LineString([(-20, at), (20, at)]))
            inset = min(-cut.bounds[0], cut.bounds[2]) - end
            if shift == 0:
                min_inset = min(min_inset, inset)
            else:
                min_after_play = min(min_after_play, inset - c.KEY_WINDOW)
    assert min_after_play > 0, min_after_play
    checks = {
        "key_layers": len(np.unique(wedge[:, 5])),
        "key_min_nominal_end_inset_mm": round(float(min_inset), 4),
        "key_min_end_inset_with_play_mm": round(float(min_after_play), 4),
    }
    if 20 not in parts:
        return checks
    blade = lines(20)
    # Bed X corresponds to -Z. The highest bed Y is the start of the lift tab.
    blade[:, [0, 2]] *= -1
    blade[:, [1, 3]] = 104.42 + parts[20][2].extents[1] / 2 - blade[:, [1, 3]]
    tooth = blade[(blade[:, 5] > 2.399) & (blade[:, 1] < 111)]
    assert len(tooth) and abs(tooth[:, 5].max() - (c.ARM_R - c.TIP_R)) < 0.06
    profile = sh.union_all(
        sh.buffer(sh.linestrings(tooth[:, :4].reshape(-1, 2, 2)), tooth[:, 4] / 2)
    )
    checks.update(
        {
            "tooth_height_above_bed_mm": float(tooth[:, 5].max()),
            "projected_tooth_width_mm": round(profile.bounds[2] - profile.bounds[0], 4),
        }
    )
    if 23 in parts:
        # Conservatively bound each bead by a rectangle. The lowest print
        # surface on the same layer is the top of the preceding layer.
        q = lines(23)
        levels = np.unique(q[:, 5])
        bottom = np.r_[0, levels[:-1]][np.searchsorted(levels, q[:, 5])]
        station = c.SEAT - levels[-1]
        wall = (np.minimum(q[:, 0], q[:, 2]) - q[:, 4] / 2 < -1) & (
            abs(q[:, 5] + station - c.CROSS) < 2
        )
        outline = sh.union_all(
            sh.box(
                np.minimum(q[:, 1], q[:, 3])[wall] - q[wall, 4] / 2,
                bottom[wall] + station,
                np.maximum(q[:, 1], q[:, 3])[wall] + q[wall, 4] / 2,
                q[wall, 5] + station,
            )
        )
        gaps = [
            outline.distance(sh.affinity.translate(profile, xoff=z, yoff=s))
            for z, s in product((-0.41, 0.41), (-0.18, 0.18))
        ]
        assert min(gaps) > 0, gaps
        checks["projected_sample_hole_gap_at_combined_play_mm"] = round(min(gaps), 4)
    return checks


def run(name, env, keep):
    plan = JOBS[name]
    parts = {}
    for n in plan.rows[0]:
        (path,) = (c.OUT / "stl").glob(f"{n:02}_*.stl")
        m = tm.load_mesh(path)
        assert m.is_volume and m.is_watertight and m.body_count == 1
        parts[n] = (path, {"color": "black"}, m)
    job = base.generate(plan, parts, c.OUT)
    job.update(material="PETG", source="blue")
    if env:
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            report = base.invoke(c.OUT / job["file"], folder, env)
            rows = compact.controls(job, folder)
            job["slice_checks"] = inspect(rows, job, parts)
            job.update(
                startup_flush_s=report["feature_type_times"]["Flush"],
                changes=report["filament_change_times"],
            )
            if keep:
                dest = keep / name
                dest.mkdir(exist_ok=True, parents=True)
                for f in ("plate_1.gcode", "result.json", "effective.json"):
                    shutil.copyfile(folder / f, dest / f)
    print(job["file"], job.get("seconds"), job.get("grams"), flush=True)
    (c.OUT / "checks" / (name + ".json")).write_text(json.dumps(job, indent=2) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--slice-env", type=Path)
    ap.add_argument("--keep", type=Path)
    args = ap.parse_args()
    for name in JOBS:
        run(name, args.slice_env, args.keep)
