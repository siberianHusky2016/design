"""Study 07 uses the checked Study 06 mechanism with three replacement solids."""

import json
from functools import lru_cache

import numpy as np
import trimesh as tm

from design.core.geometry import mesh, mesh_of

from .. import assembly as a
from .. import model as m
from ..rings import head
from ..sculpt import cam as prior
from ..sculpt import trim as old
from . import trim

OUT = a.OUT / "isosceles"
STEEL = m.STEEL


@lru_cache(None)
def designs():
    return {
        **prior.designs(),
        "02_thumb": m.Part(trim.thumb(), 1, "black", (0, -90, 0)),
        **trim.caps(),
    }


def replace_parts(parts):
    new = designs()
    for i, p in enumerate(parts):
        if p.label.startswith(("11_", "12_")):
            solid = new[p.label].solid
            if p.side < 0:
                solid = solid.rotate((0, 180, 0))
            parts[i] = a.Item(
                p.label,
                solid.translate((0, 0, p.side * head.CAP)),
                m.BLACK,
                "fixed",
                p.side,
            )
        elif p.label == "02_thumb":
            parts[i] = a.Item(p.label, new[p.label].solid, m.BLACK)
    return parts


def head_parts(t, play=0.0):
    return replace_parts(head.build(t, play))


def build(t, play=0.0):
    items, paths = prior.build(t, play)
    return replace_parts(items), paths


def display_parts(items, t):
    yield from items
    yield a.Item("18_badge", old.mark(0.095), m.WHITE)
    yield a.Item("18_size", old.size_paint(), m.WHITE)
    yield a.Item("18_model", trim.reverse(0.095), m.WHITE)
    yield a.Item("18_pin_paint", trim.pin_paint(), m.WHITE)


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
