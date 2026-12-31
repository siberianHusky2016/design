"""Export the actual desk solids, hardware envelopes and elastic paths."""

from io import BytesIO

import numpy as np
import trimesh as tm

from design.core.geometry import mesh_of

from .. import model as m
from ..check import turn
from . import large_logo
from .model import CAM_BAND, HANDLE_BAND, cam_limit, hardware, kit


def records(cam=0, handle=0, cover=0):
    assert cam <= cam_limit(handle) and cover <= m.SWING
    items = []
    for p in [*kit(), large_logo.letters(), *hardware()]:
        body = p.body
        if p.group == "handle":
            body = turn(body, m.H, handle)
        if p.group in ("rotor", "handle"):
            body = turn(body, m.C, -cam)
        if p.group == "cover":
            body = turn(body, m.P, -cover)
        items.append(
            {"name": p.name, "mesh": mesh_of(body), "color": p.color, "group": p.group}
        )
    for name, body in (
        ("Cam loop", CAM_BAND.solid(cam)),
        ("Handle loop", turn(HANDLE_BAND.solid(handle), m.C, -cam)),
    ):
        items.append(
            {"name": name, "mesh": mesh_of(body), "color": "#009a85", "group": "rubber"}
        )
    return items


def glb(directory):
    """One named node per piece, +Y up. glTF uses metres."""
    scene = tm.Scene()
    for item in records():
        part = tm.graph.smooth_shade(
            item["mesh"], angle=np.deg2rad(32), facet_minarea=None
        )
        part.remove_unreferenced_vertices()
        part.apply_translation([-30, -51.5, -22])
        part.apply_scale(0.001)
        name = item["name"]
        steel = name.endswith(("screw", "nut"))
        part.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=name,
                baseColorFactor=[*bytes.fromhex(item["color"][1:]), 255],
                metallicFactor=0.72 if steel else 0.0,
                roughnessFactor=0.28 if steel else 0.48,
            )
        )
        scene.add_geometry(part, geom_name=name, node_name=name)

    def finish(doc):
        doc["scenes"][0]["extras"] = {"use": "V4.1 desk model. Never use for climbing."}
        for accessor in doc["accessors"]:
            doc["bufferViews"][accessor["bufferView"]]["target"] = (
                34963 if accessor["type"] == "SCALAR" else 34962
            )
        for mat in doc["materials"]:
            pbr = mat["pbrMetallicRoughness"]
            srgb = np.array(pbr["baseColorFactor"][:3])
            rgb = np.where(
                srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4
            )
            pbr["baseColorFactor"] = [*rgb.tolist(), 1.0]

    data = tm.exchange.gltf.export_glb(
        scene, include_normals=True, tree_postprocessor=finish
    )
    restored = tm.load_scene(BytesIO(data), file_type="glb", process=False)
    np.testing.assert_allclose(restored.extents * 1000, [60, 103, 44], atol=0.01)
    assert len(restored.geometry) == len(scene.geometry) == 20
    (directory / "Desk.glb").write_bytes(data)


def render(directory, draft=False):
    """Two poses side by side at equal scale in the repository studio."""
    from .. import render as r

    closed = r.on_paper(records(), -9)
    opened = r.on_paper(records(13, 78, 101), 4)
    dx = r.bounds(closed)[1, 0] - r.bounds(opened)[0, 0] + 23
    r.move(opened, tm.transformations.translation_matrix([dx, 0, 0]))
    items = closed + opened
    x, y, _ = r.bounds(items).mean(0)
    r.move(items, tm.transformations.translation_matrix([-x, -y, 0]))
    w, h, samples = (960, 540, 9) if draft else (1920, 1080, 144)
    image = r.mi.render(r.studio(items, w, h, samples, "open"), spp=samples, seed=412)
    bitmap = r.mi.Bitmap(image).convert(
        r.mi.Bitmap.PixelFormat.RGB, r.mi.Struct.Type.UInt8, srgb_gamma=True
    )
    bitmap.write(str(directory / "Desk.png"))
