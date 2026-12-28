"""Study 09. Only part 13 changes from the open axle bar assembly."""

import shutil

import numpy as np
import trimesh as tm

from design.core.geometry import mesh

from .. import assembly as a
from .. import model as m
from ..bars import cam as previous
from ..sculpt import cam as core
from . import cover

OUT = a.OUT / "square"
STEEL = m.STEEL
BAR, BASE, TOP, LANE = core.BAR, core.BASE, core.TOP, core.LANE
trigger, guide, bridge, lead = core.trigger, core.guide, core.bridge, core.lead
travel = core.travel
display_parts = previous.display_parts


def build(t, play=0.0):
    items, paths = previous.build(t, play)
    part = next(i for i, k in enumerate(items) if k.label == "13_sleeve")
    length = BAR - TOP + travel(t)
    spring = (
        cover.sleeve(length).rotate((-90, 0, 0)).translate((0, -BAR - travel(t), 0))
    )
    items[part] = a.Item("13_sleeve", spring, m.BLACK, "helix")
    return items, paths


def stls():
    folder = OUT / "stl"
    folder.mkdir(exist_ok=True, parents=True)
    for p in (previous.OUT / "stl").glob("*.stl"):
        if not p.name.startswith("13_"):
            shutil.copyfile(p, folder / p.name)
    shutil.copyfile(previous.OUT / "parts.json", OUT / "parts.json")


def export(t, name):
    items, paths = build(t)
    scene = tm.Scene()

    def add(label, obj, color):
        assert np.isfinite(obj.vertices).all()
        obj.apply_scale(0.001)
        obj.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=label,
                baseColorFactor=[*bytes.fromhex(color[1:]), 255],
                metallicFactor=0.63 if color == STEEL else 0.065,
                roughnessFactor=0.4,
            )
        )
        scene.add_geometry(obj, geom_name=f"{label}_{len(scene.geometry):02d}")

    for p in display_parts(items, t):
        add(p.label, mesh(p.geom), p.color)
    for path in paths.values():
        add("17_cable", a.tubing(path), STEEL)
    scene.export(OUT / name)
    print(name, len(scene.geometry), np.round(scene.extents * 1000, 3))


if __name__ == "__main__":
    stls()
    export(0, "open.glb")
    export(1, "closed.glb")
