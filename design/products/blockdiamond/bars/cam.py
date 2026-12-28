"""Study 08. Keep the axle bars and remove both projecting shields."""

import json
from functools import lru_cache

import numpy as np
import trimesh as tm

from design.core.geometry import mesh, mesh_of, prism

from .. import assembly as a
from .. import model as m
from ..isosceles import cam as previous
from ..isosceles import trim
from ..rings import head
from ..sculpt import trim as seats

OUT = a.OUT / "bars"
STEEL = m.STEEL


@lru_cache(None)
def bar(nut):
    """Extrude only the two-hole bar. Both recess floors stay at the same depth."""
    height = m.HEAD_SEAT - head.CAP + (4.15 if nut else 3.10)
    blank = prism(trim.crown(), height)
    return m.main_holes(blank) - seats.pockets(nut)


@lru_cache(None)
def designs():
    return {
        **previous.designs(),
        "11_head_cap": m.Part(bar(False), 1, "black"),
        "12_nut_cap": m.Part(bar(True), 1, "black"),
    }


def fit_bars(parts):
    for i, p in enumerate(parts):
        if p.label not in ("11_head_cap", "12_nut_cap"):
            continue
        solid = designs()[p.label].solid
        if p.side < 0:
            solid = solid.rotate((0, 180, 0))
        parts[i] = a.Item(
            p.label,
            solid.translate((0, 0, p.side * head.CAP)),
            m.BLACK,
            "fixed",
            p.side,
        )
    return parts


def head_parts(t, play=0.0):
    return fit_bars(head.build(t, play))


def build(t, play=0.0):
    parts, leads = previous.build(t, play)
    return fit_bars(parts), leads


display_parts = previous.display_parts


def stls():
    d = OUT / "stl"
    d.mkdir(exist_ok=True, parents=True)
    inventory = {}
    for key, part in designs().items():
        obj = mesh_of(part.solid.rotate(part.bed))
        obj.apply_translation(-obj.bounds[0])
        fn = f"{key}_x{part.qty}.stl"
        obj.export(d / fn)
        mesh = tm.load_mesh(d / fn)
        assert (
            mesh.is_volume
            and mesh.is_watertight
            and mesh.is_winding_consistent
            and mesh.body_count == 1
        ), fn
        inventory[fn] = {
            "qty": part.qty,
            "color": part.color,
            "size_mm": np.round(mesh.extents, 3).tolist(),
            "solid_mm3": round(mesh.volume, 3),
            "faces": len(mesh.faces),
        }
        print(fn, inventory[fn]["size_mm"])
    (OUT / "parts.json").write_text(json.dumps(inventory, indent=2) + "\n")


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
