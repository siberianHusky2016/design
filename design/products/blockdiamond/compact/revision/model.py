"""Study 12. Authoritative print solids, assembled poses and inspection meshes."""

from functools import lru_cache

import numpy as np
import trimesh as tm

from design.core.geometry import mesh

from ... import assembly as a
from ... import model as m
from .. import cam, draw_lock, print_axle, snap_guide
from . import body, head, protector

OUT = cam.OUT.parent / "study12"
LOOP_BED = (0, -90, 0)


@lru_cache(None)
def designs():
    return {
        "01_frame": m.Part(body.frame(), 1, "white"),
        "02_loop": m.Part(body.loop(), 1, "black", LOOP_BED),
        "05_trigger": m.Part(protector.trigger(), 1, "black", (90, 0, 0)),
        **head.designs(),
        "13_guard_with_rails": m.Part(protector.bed(), 1, "black"),
    }


def samples():
    return {
        "21_lead_in": m.Part(body.test_tip(), 1, "black"),
        "22_socket": m.Part(body.test_socket(), 1, "black", LOOP_BED),
    }


def build(t=0.0, play=0.0):
    parts, paths = head.build(t, play)
    stroke = head.travel(t)
    return [
        *parts,
        a.Item("01_frame", body.frame(), m.WHITE),
        a.Item("02_loop", body.loop(), m.BLACK),
        a.Item(
            "05_trigger",
            protector.trigger().translate((0, -stroke, 0)),
            m.BLACK,
            "trigger",
        ),
        a.Item("13_sleeve", protector.sleeve(stroke), m.BLACK, "helix"),
    ], paths


def prior():
    """Intended complete build of the snap-guide recovery, including the wedge."""
    parts, paths = cam.build(head.BLUE, 0)
    keep = [p for p in parts if int(p.label[:2]) in (5, 6, 7, 8, 9, 10, 13, 16, 19)]
    bolt, nut = draw_lock.hardware()
    keep.extend(
        [
            a.Item("01_rail", snap_guide.rail(), m.WHITE),
            a.Item("02_loop", draw_lock.loop(), m.BLACK),
            a.Item("03_guide", snap_guide.guide(), m.BLUE),
            a.Item("04_pin", snap_guide.pin(), m.BLACK),
            a.Item("26_wedge", draw_lock.wedge(), m.BLACK),
            a.Item("27_bolt", bolt, m.STEEL),
            a.Item("28_nut", nut, m.STEEL),
            *(a.Item("24_snap", g, m.BLACK) for g in print_axle.pair()),
            *(a.Item("25_end", g, m.BLACK) for g in print_axle.caps()),
        ]
    )
    return keep, paths


def export(name, assembly):
    items, paths = assembly
    scene = tm.Scene()

    def add(label, shape, color):
        shape.apply_scale(0.001)
        shape.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=label,
                baseColorFactor=[*bytes.fromhex(color[1:]), 255],
                metallicFactor=0.65 if color == m.STEEL else 0.05,
                roughnessFactor=0.42,
            )
        )
        scene.add_geometry(shape, geom_name=f"{label}_{len(scene.geometry):02d}")

    for item in items:
        add(item.label, mesh(item.geom), item.color)
    for path in paths.values():
        add("17_cable", a.tubing(path), m.STEEL)
    f = OUT / (name + ".glb")
    scene.export(f)
    check = tm.load_scene(f)
    assert len(check.geometry) == len(items) + 4
    assert np.allclose(scene.extents, check.extents, atol=1e-6)
    print(f, len(scene.geometry), np.round(scene.extents * 1000, 3))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    export("prior", prior())
    export("open", build())
    export("closed", build(1.0))
