"""Export the Alpine O-ring CAD and its comparison with Alpine Single."""

import json
import zlib
from pathlib import Path

import numpy as np
import trimesh as tm

from design.core.geometry import mesh
from design.products.keychains.poppy_square.compact import compact
from design.products.keychains.poppy_square.rocker import finish_tree

from ..single import spiral
from ..single.viewer import FINISH as PREVIOUS
from ..single.viewer import encoded, motion_data
from . import band, mechanism

HERE = Path(__file__).resolve().parent
SINGLE = HERE.parent / "single" / "Alpine-single.glb"
FINISH = {
    **PREVIOUS,
    "O-ring": ("O-ring", "F04028"),
}


def finish(tree):
    finish_tree(tree)
    tree["scenes"][0].update(
        name="Alpine O-ring",
        extras={
            "use": "Keychain prototype only. Never use for climbing or load support.",
            "pose": "Grips released. The rubber O-ring is installed under tension.",
            "axes": "Y toward the crown. Z along the pivot. Positive Z is the front.",
        },
    )


def geometry():
    scene = tm.Scene(base_frame="Alpine O-ring")
    solids = mechanism.assembly()
    for name, solid in solids.items():
        kind, _, side = name.partition(" ")
        role, color = FINISH[kind]
        side = side or {"Screw": "R", "Nut": "L"}.get(kind, "")
        label = role + {"R": " - front", "L": " - rear", "": ""}[side]
        source = band.mesh(0, 0) if kind == "O-ring" else mesh(solid)
        view = tm.graph.smooth_shade(source, np.deg2rad(32), facet_minarea=None)
        view.apply_scale(0.001)
        view.metadata.clear()
        view.visual = tm.visual.TextureVisuals(
            material=tm.visual.material.PBRMaterial(
                name=role,
                baseColorFactor=list(bytes.fromhex(color)) + [255],
                metallicFactor=0.72 if kind in ("Screw", "Nut") else 0.02,
                roughnessFactor=0.64 if kind == "O-ring" else 0.40,
            )
        )
        scene.add_geometry(view, geom_name=label, node_name=label)
    raw = tm.exchange.gltf.export_glb(
        scene, include_normals=True, tree_postprocessor=finish
    )
    path = HERE / "Alpine-oring.glb"
    path.write_bytes(raw)
    model = tm.load_scene(path, process=False)
    assert len(model.geometry) == len(solids)
    assert np.allclose(model.bounds, scene.bounds, atol=1e-7)
    print("GLB dimensions (mm)", (1000 * model.extents).round(3))
    # The GLB holds the full installed assembly. The browser sweeps a new
    # circular cross section along the O-ring path for each pair of grip angles.
    return compact(raw, skip=["O-ring"]), model


def ring_data():
    return {
        "color": list(bytes.fromhex(FINISH["O-ring"][1])),
        "diameter": band.ID,
        "cord": band.CORD,
        "peg": band.PEG_R,
        "axle": band.AXLE_R,
        "distance": band.ARM,
        "angle": 90 - band.CLOCK,
        "z": band.Z,
        "steps": band.ARC_STEPS,
        "sections": band.SECTION,
    }


def build():
    raw, model = geometry()
    previous = tm.load_scene(SINGLE, process=False)
    travel = mechanism.LIMIT
    assert 2 * travel <= spiral.MAX
    crown = np.asarray(mechanism.crown().exterior.coords)
    angles = np.deg2rad(np.arange(travel + 1))
    reach = (crown @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)
    data = {
        "max": travel,
        "reach": reach.round(5).tolist(),
        "single": motion_data(previous, spiral, 2 * travel, [("Spiral spring", 1)]),
        "ring": ring_data(),
    }
    page = (HERE / "viewer.html.in").read_text()
    for code, content in {
        "__MOTION__": json.dumps(data, separators=(",", ":")),
        "__CAD_BINARY__": encoded(raw),
        "__SINGLE__": encoded(zlib.compress(compact(SINGLE.read_bytes()), 9)),
        "__THICKNESS__": f"{1000 * model.extents[2]:.1f}",
        "__PRINTS__": str(len(mechanism.printable())),
        "__RING_SIZE__": f"{band.ID:g} × {band.CORD:g} mm",
    }.items():
        assert code in page
        page = page.replace(code, content)
    dest = HERE / "Alpine-oring.html"
    dest.write_text(page)
    print(dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    build()
