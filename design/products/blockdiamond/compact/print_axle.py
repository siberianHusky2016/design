"""Screw-free B4 trial using identical double snap shafts in the stock bushings.

Z follows the axles. The planar underside of each horizontal print faces the
thumb loop. The two stops on each shaft engage the flat sides of the cap throat.
"""

import argparse
import json
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import manifold3d as md
import numpy as np
import trimesh as tm
from shapely.geometry import Polygon, box

from design.components.printing import bambu
from design.core.geometry import circle, mesh_of, post, prism

from ...mildcountry.printing import AXLE_SETTINGS
from .. import plates as base
from . import cam, plates, snap_paths, stack

OUT = cam.OUT.parent / "printed-axles"
R = 1.80
FLAT = 1.28
SPLIT = 1.10
ROOT = 7.65
SHAFT_END = 15.65
NECK_HALF = 1.34
THROAT = 1.50
THROAT_R = 1.68
SQUEEZE = 0.40
RELIEF = 1.55
FLOOR = 1.20
PLAY = 0.12
PLATE = 3.00
WELL = 4.70
SHOULDER = stack.CAP + FLOOR + PLAY
LAND = 0.42
END = 18.65
NOSE = 1.24
BOSS = 3.98
WEB = 4.40


@lru_cache(None)
def axle():
    # Keep each lip inside the shank diameter. Loose ends can then pass through
    # the bridge and all twelve bushing/spacer apertures without deflection.
    rod = post(2 * R, 2 * END, -END).trim_by_plane((0, 1, 0), -FLAT)
    for side in (-1, 1):

        def end(g, side=side):
            return g if side == 1 else g.mirror((0, 0, 1))

        slot = md.Manifold.cube((SPLIT, 8, 16)).translate((-SPLIT / 2, -4, ROOT))
        slot += post(SPLIT, 8, -4).rotate((90, 0, 0)).translate((0, 0, ROOT))
        rod -= end(slot)
        outside = md.Manifold.cube((8, 8, 8)).translate((-4, -4, SHAFT_END))
        throat = post(
            3.10, SHOULDER - SHAFT_END + 0.002, SHAFT_END - 0.001
        ) ^ md.Manifold.cube((2 * NECK_HALF, 6, 9)).translate(
            (-NECK_HALF, -3, SHAFT_END - 0.001)
        )
        relief = post(RELIEF * 2, 9, SHOULDER).translate((SQUEEZE, 0, 0)) + post(
            RELIEF * 2, 9, SHOULDER
        ).translate((-SQUEEZE, 0, 0))
        ramp = prism(
            Polygon(
                [
                    (-R - 0.01, SHOULDER),
                    (R + 0.01, SHOULDER),
                    (R + 0.01, SHOULDER + LAND),
                    (NOSE, END),
                    (-NOSE, END),
                    (-R - 0.01, SHOULDER + LAND),
                ]
            ),
            8,
            -4,
        ).rotate((90, 0, 0))
        onset = SHOULDER + LAND
        lead = post(2 * R, LAND + 0.001, SHOULDER - 0.001) + md.Manifold.cylinder(
            END - onset, R, 1.50, 96
        ).translate((0, 0, onset))
        tip = relief ^ ramp ^ lead
        rod -= end(outside - (throat + tip))
    return rod.simplify(0.0001)


def aperture(extra=0):
    return circle(2 * (THROAT_R + extra)) & box(-THROAT - extra, -2, THROAT + extra, 2)


@lru_cache(None)
def plate():
    # The broad underside bears against 10. The upper edge is chamfered.
    from design.core.geometry import turn

    boss = turn(
        [(0, 0), (BOSS, 0), (BOSS, PLATE - 0.45), (BOSS - 0.45, PLATE), (0, PLATE)]
    )
    g = prism(box(-stack.HALF, -WEB / 2, stack.HALF, WEB / 2), PLATE - 0.48)
    for x in (-stack.HALF, stack.HALF):
        g += boss.translate((x, 0, 0))
    for x in (-stack.HALF, stack.HALF):
        pocket = post(WELL, PLATE, FLOOR) + prism(aperture(), PLATE + 1, -0.1)
        g -= pocket.translate((x, 0, 0))
    return g.simplify(0.0001)


def pair():
    return [axle().translate((x, 0, 0)) for x in (-stack.HALF, stack.HALF)]


def caps():
    return [
        plate().translate((0, 0, stack.CAP)),
        plate().mirror((0, 0, 1)).translate((0, 0, -stack.CAP)),
    ]


@lru_cache(None)
def flex_mesh():
    return axle().refine_to_length(0.3)


def bend(pts, amount, side=1):
    q = pts.copy()
    t = np.maximum(0, (side * q[:, 2] - ROOT) / (SHOULDER - ROOT))
    fraction = np.where(t < 1, 0.5 * t * t * (3 - t), 1 + 1.5 * (t - 1))
    q[:, 0] -= np.sign(q[:, 0]) * amount * fraction
    return q


def squeezed(amount):
    return flex_mesh().warp_batch(lambda p: bend(p, amount))


def generate(folder):
    for sub in ("stl", "checks"):
        (OUT / sub).mkdir(exist_ok=True, parents=True)
    parts = {}
    for n, name, g, rotation in [
        (24, "snap_axle", axle(), (90, 0, 0)),
        (25, "end_plate", plate(), (0, 0, 0)),
        (4, "guide_pin", cam.stem.dowel(), (0, 90, 0)),
    ]:
        file = OUT / "stl" / f"{n:02}_{name}_x2.stl"
        shape = mesh_of(g.rotate(rotation))
        shape.apply_translation(-shape.bounds[0])
        shape.export(file)
        mesh = tm.load_mesh(file)
        assert mesh.is_volume and mesh.is_watertight and mesh.body_count == 1
        parts[n] = (file, {"color": "black"}, mesh)
    plan = base.Plate(
        "Snap-axles-A1", "black", ((24, 24), (25, 25), (4, 4)), 0.10, 3, slow=True
    )
    job = base.generate(plan, parts, OUT)
    path = OUT / job["file"]
    with ZipFile(path) as z:
        files = {name: z.read(name) for name in z.namelist()}
    meta = ET.fromstring(files[bambu.MODEL_SETTINGS])
    for obj in meta.findall("object"):
        if bambu.values(obj)["name"].startswith("24_"):
            for k, v in AXLE_SETTINGS.items():
                bambu.set_value(obj, k, v)
            bambu.set_value(obj, "brim_object_gap", "0.10")
    files[bambu.MODEL_SETTINGS] = ET.tostring(
        meta, encoding="utf-8", xml_declaration=True
    )
    bambu.archive(path, files)
    job.update(
        material="PETG",
        source="blue",
        sha256=plates.sha256(path.read_bytes()).hexdigest(),
    )
    (folder / "jobs.json").write_text(json.dumps(job, indent=2))
    return job


def trial(folder, env):
    job = generate(folder)
    plate_info = base.invoke(OUT / job["file"], folder, env)
    rows = plates.controls(job, folder)
    job["projection"] = snap_paths.inspect(job, rows)
    job.update(
        changes=plate_info["filament_change_times"],
        flush_s=plate_info["feature_type_times"]["Flush"],
    )
    (folder / "jobs.json").write_text(json.dumps(job, indent=2))
    (OUT / "checks/slice.json").write_text(json.dumps(job, indent=2) + "\n")
    print(job["seconds"], job["grams"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--slice-env", type=Path)
    p.add_argument("--keep", type=Path)
    arg = p.parse_args()
    with tempfile.TemporaryDirectory() as t:
        folder = Path(t)
        if arg.slice_env:
            trial(folder, arg.slice_env.resolve())
        else:
            generate(folder)
        if arg.keep:
            arg.keep.mkdir(exist_ok=True, parents=True)
            for f in folder.iterdir():
                if f.is_file():
                    shutil.copyfile(f, arg.keep / f.name)
